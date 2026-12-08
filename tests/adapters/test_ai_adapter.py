"""Tests for GeminiModel, TTL+LRU cache, and AI workorder/voice adapters."""

import asyncio
import json
import time
from types import SimpleNamespace

import pytest
from app.adapters.ai import parse_voice_ai, polish_workorder
from app.adapters.ai.cache import TTLLRUCache, make_cache_key
from app.adapters.ai.client import GeminiModel, GenAIClient
from app.adapters.ai.parser import VoiceEnrichmentSchema
from app.adapters.data_loader import load_knowledge_base
from app.domain.faults import FaultEvidence, FiredFault
from app.domain.models import Language, Machine, SoundLevel
from app.domain.workorder import StepKind, WorkOrderDraft, WorkOrderStep, build_workorder
from pydantic import BaseModel


class _FakeModel:
    """Fake TextModel for testing polish_workorder and parse_voice_ai."""

    def __init__(
        self,
        responses: list[str] | None = None,
        configured: bool = True,
        exc: Exception | None = None,
    ) -> None:
        self._responses = list(responses or [])
        self._configured = configured
        self._exc = exc
        self.calls = 0

    @property
    def is_configured(self) -> bool:
        return self._configured

    async def generate_json(
        self, system_prompt: str, user_prompt: str, response_schema: type[BaseModel]
    ) -> str:
        del system_prompt, user_prompt, response_schema
        self.calls += 1
        if self._exc is not None:
            raise self._exc
        return self._responses.pop(0)


def test_ttl_lru_cache_eviction_and_expiry() -> None:
    """Cache enforces LRU eviction, TTL expiration, and deterministic keys."""
    now = 10.0
    cache: TTLLRUCache[str] = TTLLRUCache(max_size=2, ttl_seconds=5, clock=lambda: now)
    k1, k2, k3 = make_cache_key("a", 1), make_cache_key("b", 2), make_cache_key("c", 3)
    assert k1 == make_cache_key("a", 1)
    cache.set(k1, "v1")
    cache.set(k2, "v2")
    assert cache.get(k1) == "v1"
    cache.set(k3, "v3")
    assert cache.get(k2) is None
    now = 16.0
    assert cache.get(k1) is None


class _FakeGenAIModels:
    """Fake google-genai models namespace."""

    def __init__(self, delay: float = 0.0) -> None:
        self._delay = delay

    def generate_content(self, *, model: str, contents: str, config: object) -> object:
        """Simulate synchronous content generation."""
        del model, contents, config
        if self._delay:
            time.sleep(self._delay)
        return SimpleNamespace(text='{"sound": "grinding"}')


class _FakeGenAIClient:
    """Fake google-genai client."""

    def __init__(self, delay: float = 0.0) -> None:
        self.models = _FakeGenAIModels(delay)


def test_gemini_model_mocked_client_and_timeout() -> None:
    """GeminiModel uses injected client, skips when unconfigured, and enforces timeout."""
    unconfigured = GeminiModel(api_key="")
    assert unconfigured.is_configured is False
    with pytest.raises(RuntimeError):
        asyncio.run(unconfigured.generate_json("s", "u", VoiceEnrichmentSchema))

    def _factory(_key: str) -> GenAIClient:
        return _FakeGenAIClient()  # type: ignore[return-value]

    ok_model = GeminiModel(api_key="test-key", client_factory=_factory)
    assert ok_model.is_configured is True
    out = asyncio.run(ok_model.generate_json("s", "u", VoiceEnrichmentSchema))
    assert out == '{"sound": "grinding"}'

    slow_model = GeminiModel(
        api_key="test-key",
        timeout_seconds=0.05,
        client_factory=lambda _k: _FakeGenAIClient(delay=0.3),  # type: ignore[arg-type, return-value]
    )
    with pytest.raises(TimeoutError):
        asyncio.run(slow_model.generate_json("s", "u", VoiceEnrichmentSchema))


def _sample_draft() -> tuple[Language, WorkOrderDraft]:
    """Create a sample work-order draft for AI polish tests."""
    kb = load_knowledge_base()
    machine = Machine("m1", "CNC 1", "medium_rigid", 20.0)
    fired = (FiredFault("lubrication", (FaultEvidence("zone", "C", "C"),)),)
    return Language.EN, build_workorder(machine, fired, kb.faults, kb.safety)


def test_polish_workorder_accepted_and_cached() -> None:
    """Valid polished workorder is accepted and cached by SHA-256 key."""
    lang, draft = _sample_draft()
    valid_payload = json.dumps(
        {
            "steps": [
                {"id": s.id, "text": f"Friendly: {s.text}", "how": ["Use a torch", "  "]}
                for s in draft.steps
            ]
        }
    )
    cache: TTLLRUCache[tuple[WorkOrderStep, ...]] = TTLLRUCache()
    model = _FakeModel([valid_payload])
    res1, src1 = asyncio.run(polish_workorder(draft, lang, model, cache))
    res2, src2 = asyncio.run(polish_workorder(draft, lang, model, cache))
    assert src1 == "gemini"
    assert src2 == "gemini"
    assert model.calls == 1
    for got, orig in zip(res1.steps, draft.steps, strict=True):
        assert got.how == ("Use a torch",)
        locked = orig.kind in {StepKind.SAFETY, StepKind.CLOSING}
        assert got.text == (orig.text if locked else f"Friendly: {orig.text}")
    assert res2 == res1


def test_polish_workorder_fallbacks() -> None:
    """Dropped safety step, bad JSON, timeout, and missing key fall back to template."""
    lang, draft = _sample_draft()
    dropped = json.dumps(
        {"steps": [{"id": s.id, "text": s.text, "how": []} for s in draft.steps[1:]]}
    )
    _, src_drop = asyncio.run(polish_workorder(draft, lang, _FakeModel([dropped]), TTLLRUCache()))
    _, src_bad = asyncio.run(polish_workorder(draft, lang, _FakeModel(["{bad"]), TTLLRUCache()))
    _, src_to = asyncio.run(
        polish_workorder(draft, lang, _FakeModel(exc=TimeoutError()), TTLLRUCache())
    )
    _, src_nokey = asyncio.run(
        polish_workorder(draft, lang, _FakeModel(configured=False), TTLLRUCache())
    )
    assert (src_drop, src_bad, src_to, src_nokey) == (
        "template",
        "template",
        "template",
        "template",
    )


def test_parse_voice_ai_enrichment_merge_and_fallback() -> None:
    """Voice AI only fills empty fields, caches results, and falls back to deterministic parser."""
    cache: TTLLRUCache[VoiceEnrichmentSchema] = TTLLRUCache()
    # Deterministic parser finds sound=GRINDING; AI tries to overwrite sound and add bearing_temp_c.
    ai_json = json.dumps({"machine_name": "vmc 1", "sound": "normal", "bearing_temp_c": 72.0})
    model = _FakeModel([ai_json])
    s1, src1 = asyncio.run(parse_voice_ai("grinding noise", ["VMC 1"], Language.EN, model, cache))
    s2, src2 = asyncio.run(parse_voice_ai("grinding noise", ["VMC 1"], Language.EN, model, cache))
    assert src1 == "gemini"
    assert src2 == "gemini"
    assert model.calls == 1
    assert s1.sound == SoundLevel.GRINDING  # deterministic preserved
    assert s1.machine_name == "VMC 1"
    assert s1.bearing_temp_c == 72.0
    assert s2 == s1

    _, src_err = asyncio.run(
        parse_voice_ai("grinding", ["VMC 1"], Language.EN, _FakeModel(["bad"]), TTLLRUCache())
    )
    _, src_to = asyncio.run(
        parse_voice_ai(
            "grinding", ["VMC 1"], Language.EN, _FakeModel(exc=TimeoutError()), TTLLRUCache()
        )
    )
    assert (src_err, src_to) == ("template", "template")
