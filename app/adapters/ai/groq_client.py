"""Groq (OpenAI-compatible) structured-JSON adapter used as the backup AI provider."""

import asyncio
import json
import urllib.request
from collections.abc import Callable

from pydantic import BaseModel

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"

Transport = Callable[[str, bytes, dict[str, str], float], bytes]


def _urllib_transport(url: str, body: bytes, headers: dict[str, str], timeout: float) -> bytes:
    """POST JSON with the standard library (no extra dependency)."""
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")  # noqa: S310
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310  # nosec B310
        data: bytes = resp.read()
        return data


class GroqModel:
    """Groq chat-completions adapter returning JSON text that must match a Pydantic schema."""

    def __init__(
        self,
        api_key: str,
        model_name: str = "openai/gpt-oss-120b",
        timeout_seconds: float = 8.0,
        transport: Transport | None = None,
    ) -> None:
        """Initialise without network I/O."""
        self._api_key = api_key.strip()
        self._model_name = model_name
        self._timeout_seconds = timeout_seconds
        self._transport = transport or _urllib_transport

    @property
    def is_configured(self) -> bool:
        """Return True when a non-empty API key is configured."""
        return bool(self._api_key)

    def _generate_sync(self, system_prompt: str, user_prompt: str, schema: type[BaseModel]) -> str:
        """Call Groq synchronously and return the assistant's JSON text."""
        shape = json.dumps(schema.model_json_schema(), ensure_ascii=False)
        payload = {
            "model": self._model_name,
            "temperature": 0.2,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": f"{system_prompt}\nReply in JSON: {shape}"},
                {"role": "user", "content": user_prompt},
            ],
        }
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
            "User-Agent": "yantra/0.1",  # Groq's edge rejects requests with no user agent
        }
        body = json.dumps(payload).encode()
        raw = self._transport(GROQ_URL, body, headers, self._timeout_seconds)
        content = json.loads(raw)["choices"][0]["message"]["content"]
        return str(content or "")

    async def generate_json(
        self, system_prompt: str, user_prompt: str, response_schema: type[BaseModel]
    ) -> str:
        """Generate JSON asynchronously with an enforced timeout."""
        if not self.is_configured:
            raise RuntimeError("Groq API key is not configured.")
        return await asyncio.wait_for(
            asyncio.to_thread(self._generate_sync, system_prompt, user_prompt, response_schema),
            timeout=self._timeout_seconds,
        )
