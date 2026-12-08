"""Groq adapter and Gemini -> Groq fallback chain."""

import asyncio
import json

import pytest
from app.adapters.ai.chain import FallbackModel
from app.adapters.ai.groq_client import GROQ_URL, GroqModel
from pydantic import BaseModel


class _Out(BaseModel):
    ok: bool


class _Stub:
    def __init__(self, configured: bool, answer: str = "", exc: Exception | None = None) -> None:
        self._configured, self._answer, self._exc = configured, answer, exc

    @property
    def is_configured(self) -> bool:
        return self._configured

    async def generate_json(
        self, system_prompt: str, user_prompt: str, schema: type[BaseModel]
    ) -> str:
        if self._exc:
            raise self._exc
        return self._answer


def test_groq_sends_schema_and_returns_content() -> None:
    """Groq gets the JSON schema in the system prompt and its message content is returned."""
    seen: dict[str, object] = {}

    def transport(url: str, body: bytes, headers: dict[str, str], timeout: float) -> bytes:
        seen.update(url=url, body=json.loads(body), auth=headers["Authorization"], timeout=timeout)
        return json.dumps({"choices": [{"message": {"content": '{"ok": true}'}}]}).encode()

    model = GroqModel(" key ", timeout_seconds=3.0, transport=transport)
    assert model.is_configured
    assert asyncio.run(model.generate_json("sys", "user", _Out)) == '{"ok": true}'
    body = seen["body"]
    assert seen["url"] == GROQ_URL
    assert seen["auth"] == "Bearer key"
    assert seen["timeout"] == 3.0
    assert isinstance(body, dict)
    assert body["response_format"] == {"type": "json_object"}
    assert '"ok"' in body["messages"][0]["content"]


def test_groq_without_key_raises() -> None:
    """An unconfigured Groq model refuses to call out."""
    with pytest.raises(RuntimeError):
        asyncio.run(GroqModel("").generate_json("s", "u", _Out))


def test_chain_falls_back_to_next_provider_and_names_it() -> None:
    """Gemini failing means Groq answers, and the chain reports which provider answered."""
    chain = FallbackModel(
        [("gemini", _Stub(True, exc=TimeoutError())), ("groq", _Stub(True, "{}"))]
    )
    assert chain.is_configured
    assert asyncio.run(chain.generate_json("s", "u", _Out)) == "{}"
    assert chain.last_provider == "groq"


def test_chain_skips_unconfigured_and_raises_when_all_fail() -> None:
    """No keys means not configured; every provider failing re-raises the last error."""
    assert not FallbackModel([("gemini", _Stub(False)), ("groq", _Stub(False))]).is_configured
    chain = FallbackModel([("gemini", _Stub(False)), ("groq", _Stub(True, exc=ValueError("x")))])
    with pytest.raises(ValueError, match="x"):
        asyncio.run(chain.generate_json("s", "u", _Out))
