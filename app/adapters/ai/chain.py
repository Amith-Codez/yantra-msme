"""Try AI providers in order (Gemini, then Groq) so one outage never breaks the app."""

import logging
from collections.abc import Sequence

from pydantic import BaseModel

from app.adapters.ai.client import TextModel

logger = logging.getLogger(__name__)


class FallbackModel:
    """TextModel that asks each configured provider in turn and remembers which one answered."""

    def __init__(self, providers: Sequence[tuple[str, TextModel]]) -> None:
        """Keep (name, model) pairs in priority order."""
        self._providers = list(providers)
        self.last_provider = "ai"

    @property
    def is_configured(self) -> bool:
        """True when at least one provider has credentials."""
        return any(model.is_configured for _, model in self._providers)

    async def generate_json(
        self, system_prompt: str, user_prompt: str, response_schema: type[BaseModel]
    ) -> str:
        """Return the first provider's answer; raise the last error if every provider fails."""
        last_error: Exception = RuntimeError("No AI provider is configured.")
        for name, model in self._providers:
            if not model.is_configured:
                continue
            try:
                text = await model.generate_json(system_prompt, user_prompt, response_schema)
            except Exception as exc:  # any provider failure: try the next one
                logger.warning("AI provider %s failed: %s", name, type(exc).__name__)
                last_error = exc
                continue
            self.last_provider = name
            return text
        raise last_error
