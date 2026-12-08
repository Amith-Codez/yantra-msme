"""AI verdict explanation: validation, fallback, caching and the /api/explain endpoint."""

import asyncio
import json

from app.adapters.ai.cache import TTLLRUCache
from app.adapters.ai.explain import explain_with_ai, validate_insight
from app.domain.insight import Insight
from app.domain.models import Language
from app.main import create_app
from fastapi.testclient import TestClient
from pydantic import BaseModel

GOOD = json.dumps(
    {
        "summary": "Stop it now.",
        "reasons": ["Shaking 5.2 mm/s is zone D.", " "],
        "first_action": "Lock it out.",
    }
)


class _Model:
    def __init__(
        self, answer: str = GOOD, configured: bool = True, exc: Exception | None = None
    ) -> None:
        self.answer, self.configured, self.exc, self.calls = answer, configured, exc, 0
        self.last_provider = "groq"

    @property
    def is_configured(self) -> bool:
        return self.configured

    async def generate_json(
        self, system_prompt: str, user_prompt: str, schema: type[BaseModel]
    ) -> str:
        self.calls += 1
        assert "<machine_name>" in user_prompt
        if self.exc:
            raise self.exc
        return self.answer


def test_validate_insight_cleans_and_rejects() -> None:
    """Blank reasons are dropped; bad JSON or empty content is rejected."""
    ins = validate_insight(GOOD)
    assert ins == Insight("Stop it now.", ("Shaking 5.2 mm/s is zone D.",), "Lock it out.")
    assert validate_insight("{nope") is None
    assert (
        validate_insight(json.dumps({"summary": "x", "reasons": ["  "], "first_action": "y"}))
        is None
    )


def test_explain_with_ai_caches_and_names_provider() -> None:
    """Second identical request is served from cache with the provider name."""
    model, cache = _Model(), TTLLRUCache[Insight]()
    facts: dict[str, object] = {"zone": "D"}
    first = asyncio.run(explain_with_ai("CNC 1", facts, Language.EN, model, cache))
    second = asyncio.run(explain_with_ai("CNC 1", facts, Language.EN, model, cache))
    assert first == second
    assert first[1] == "groq"
    assert model.calls == 1


def test_explain_with_ai_falls_back_to_template() -> None:
    """No key, provider error, or invalid answer all mean (None, 'template')."""
    for m in (_Model(configured=False), _Model(exc=TimeoutError()), _Model(answer="[]")):
        assert asyncio.run(explain_with_ai("M", {}, Language.HI, m, TTLLRUCache())) == (
            None,
            "template",
        )


def test_explain_endpoint_without_keys_returns_template() -> None:
    """Without AI keys the endpoint still answers, telling the UI to use its own lines."""
    client = TestClient(create_app())
    fleet = client.get("/api/sample-fleet").json()
    m = fleet[0] if isinstance(fleet, list) else fleet["machines"][0]
    machine = {
        k: m[k] for k in ("id", "name", "machine_class", "rated_current_a", "criticality") if k in m
    }
    res = client.post(
        "/api/explain", json={"machine": machine, "readings": m["readings"], "lang": "en"}
    )
    assert res.status_code == 200
    body = res.json()
    assert body["source"] == "template"
    assert body["reasons"] == []
