"""AI model protocol and Gemini implementation."""

import asyncio
from collections.abc import Callable
from typing import Protocol

from google import genai
from google.genai import types
from pydantic import BaseModel


class _GenAIResponse(Protocol):
    """Subset of Gemini response used by GeminiModel."""

    @property
    def text(self) -> str | None:
        """Generated response text."""


class _GenAIModels(Protocol):
    """Subset of client.models used by GeminiModel."""

    def generate_content(
        self,
        *,
        model: str,
        contents: str,
        config: types.GenerateContentConfig,
    ) -> _GenAIResponse:
        """Execute synchronous content generation."""


class GenAIClient(Protocol):
    """Minimal protocol for google-genai Client to enable clean testing."""

    @property
    def models(self) -> _GenAIModels:
        """Models namespace."""


class TextModel(Protocol):
    """Protocol for structured JSON text generation adapters."""

    @property
    def is_configured(self) -> bool:
        """Whether the underlying model credentials are present."""

    async def generate_json(
        self,
        system_prompt: str,
        user_prompt: str,
        response_schema: type[BaseModel],
    ) -> str:
        """Generate structured JSON text matching response_schema."""


def _default_client_factory(api_key: str) -> GenAIClient:
    """Create a google-genai client for the given API key."""
    return genai.Client(api_key=api_key)


# The Gemini API rejects request deadlines under 10 s; our own asyncio timeout still caps the wait.
GEMINI_MIN_DEADLINE_MS = 10_000


class GeminiModel:
    """Gemini structured-output adapter with timeout and injected client support."""

    def __init__(
        self,
        api_key: str,
        model_name: str = "gemini-3.5-flash-lite",
        timeout_seconds: float = 8.0,
        client_factory: Callable[[str], GenAIClient] | None = None,
    ) -> None:
        """Initialize GeminiModel without performing network I/O."""
        self._api_key = api_key.strip()
        self._model_name = model_name
        self._timeout_seconds = timeout_seconds
        self._client_factory = client_factory or _default_client_factory
        self._client: GenAIClient | None = None

    @property
    def is_configured(self) -> bool:
        """Return True when a non-empty API key is configured."""
        return bool(self._api_key)

    def _get_client(self) -> GenAIClient:
        """Lazily construct the GenAI client."""
        if self._client is None:
            self._client = self._client_factory(self._api_key)
        return self._client

    def _generate_sync(
        self, system_prompt: str, user_prompt: str, response_schema: type[BaseModel]
    ) -> str:
        """Call Gemini SDK synchronously."""
        client = self._get_client()
        config = types.GenerateContentConfig(
            system_instruction=system_prompt,
            response_mime_type="application/json",
            # JSON Schema form: accepts strict models (additionalProperties: false)
            response_json_schema=response_schema.model_json_schema(),
            temperature=0.2,
            http_options=types.HttpOptions(
                timeout=max(GEMINI_MIN_DEADLINE_MS, int(self._timeout_seconds * 1000))
            ),
        )
        response = client.models.generate_content(
            model=self._model_name,
            contents=user_prompt,
            config=config,
        )
        return response.text or ""

    async def generate_json(
        self,
        system_prompt: str,
        user_prompt: str,
        response_schema: type[BaseModel],
    ) -> str:
        """Generate JSON asynchronously with enforced timeout."""
        if not self.is_configured:
            raise RuntimeError("Gemini API key is not configured.")
        return await asyncio.wait_for(
            asyncio.to_thread(self._generate_sync, system_prompt, user_prompt, response_schema),
            timeout=self._timeout_seconds,
        )
