"""FastAPI dependency providers for settings, knowledge base, and AI adapters."""

from collections.abc import Sequence
from functools import lru_cache
from typing import Annotated

from fastapi import Depends

from app.adapters.ai import parse_voice_ai, polish_workorder
from app.adapters.ai.cache import TTLLRUCache
from app.adapters.ai.chain import FallbackModel
from app.adapters.ai.client import GeminiModel, TextModel
from app.adapters.ai.explain import explain_with_ai
from app.adapters.ai.groq_client import GroqModel
from app.adapters.ai.parser import VoiceEnrichmentSchema
from app.adapters.data_loader import KnowledgeBase, load_knowledge_base
from app.config import Settings, get_settings
from app.domain.insight import Insight
from app.domain.models import Language
from app.domain.voice_parse import VoiceSuggestion
from app.domain.workorder import WorkOrderDraft, WorkOrderStep
from app.services._protocols import (
    ExplainerProtocol,
    VoiceParserAIProtocol,
    WorkOrderPolisherProtocol,
)


def get_app_settings() -> Settings:
    """Provide application Settings."""
    return get_settings()


def get_knowledge_base() -> KnowledgeBase:
    """Provide cached validated KnowledgeBase."""
    return load_knowledge_base()


@lru_cache(maxsize=4)
def _workorder_cache(max_size: int, ttl_seconds: int) -> TTLLRUCache[tuple[WorkOrderStep, ...]]:
    """Return cached TTL+LRU cache for work orders."""
    return TTLLRUCache(max_size=max_size, ttl_seconds=ttl_seconds)


@lru_cache(maxsize=4)
def _voice_cache(max_size: int, ttl_seconds: int) -> TTLLRUCache[VoiceEnrichmentSchema]:
    """Return cached TTL+LRU cache for voice enrichments."""
    return TTLLRUCache(max_size=max_size, ttl_seconds=ttl_seconds)


def get_text_model(
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> TextModel:
    """Provide the AI chain: Gemini first, Groq as backup (each only if its key is set)."""
    gemini = GeminiModel(
        api_key=settings.gemini_api_key.get_secret_value(),
        model_name=settings.gemini_model,
        timeout_seconds=settings.ai_timeout_seconds,
    )
    groq = GroqModel(
        api_key=settings.groq_api_key.get_secret_value(),
        model_name=settings.groq_model,
        timeout_seconds=settings.ai_timeout_seconds,
    )
    return FallbackModel([("gemini", gemini), ("groq", groq)])


def get_workorder_polisher(
    settings: Annotated[Settings, Depends(get_app_settings)],
    model: Annotated[TextModel, Depends(get_text_model)],
) -> WorkOrderPolisherProtocol:
    """Provide work-order polishing callable backed by TTL+LRU cache."""
    cache = _workorder_cache(settings.ai_cache_max_size, settings.ai_cache_ttl_seconds)

    async def _polish(draft: WorkOrderDraft, lang: Language) -> tuple[WorkOrderDraft, str]:
        return await polish_workorder(draft, lang, model=model, cache=cache)

    return _polish


def get_voice_parser(
    settings: Annotated[Settings, Depends(get_app_settings)],
    model: Annotated[TextModel, Depends(get_text_model)],
) -> VoiceParserAIProtocol:
    """Provide voice parsing callable backed by TTL+LRU cache."""
    cache = _voice_cache(settings.ai_cache_max_size, settings.ai_cache_ttl_seconds)

    async def _parse(
        text: str, fleet_names: Sequence[str], lang: Language
    ) -> tuple[VoiceSuggestion, str]:
        return await parse_voice_ai(text, fleet_names, lang, model=model, cache=cache)

    return _parse


@lru_cache(maxsize=4)
def _explain_cache(max_size: int, ttl_seconds: int) -> TTLLRUCache[Insight]:
    """Return cached TTL+LRU cache for explanations."""
    return TTLLRUCache(max_size=max_size, ttl_seconds=ttl_seconds)


def get_explainer(
    settings: Annotated[Settings, Depends(get_app_settings)],
    model: Annotated[TextModel, Depends(get_text_model)],
) -> ExplainerProtocol:
    """Provide the verdict explainer backed by the AI chain and a TTL+LRU cache."""
    cache = _explain_cache(settings.ai_cache_max_size, settings.ai_cache_ttl_seconds)

    async def _explain(
        name: str, facts: dict[str, object], lang: Language
    ) -> tuple[Insight | None, str]:
        return await explain_with_ai(name, facts, lang, model=model, cache=cache)

    return _explain
