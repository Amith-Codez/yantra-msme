"""Protocols decoupling services from adapter implementations."""

from collections.abc import Mapping, Sequence
from typing import Protocol

from app.domain.insight import Insight
from app.domain.models import Language, MachineClassSpec
from app.domain.voice_parse import VoiceSuggestion
from app.domain.workorder import FaultSpec, SafetyProtocol, WorkOrderDraft


class KnowledgeProtocol(Protocol):
    """Protocol for validated knowledge-base bundle."""

    @property
    def machine_classes(self) -> Mapping[str, MachineClassSpec]:
        """Machine class specs keyed by id."""

    @property
    def faults(self) -> Mapping[str, FaultSpec]:
        """Fault specs keyed by id."""

    @property
    def safety(self) -> SafetyProtocol:
        """Safety and closing protocol steps."""


class WorkOrderPolisherProtocol(Protocol):
    """Protocol for optional AI phrasing polish of work-order drafts."""

    async def __call__(self, draft: WorkOrderDraft, lang: Language) -> tuple[WorkOrderDraft, str]:
        """Return (possibly polished draft, source 'gemini' | 'template')."""


class VoiceParserAIProtocol(Protocol):
    """Protocol for deterministic + optional AI voice parsing."""

    async def __call__(
        self, text: str, fleet_names: Sequence[str], lang: Language
    ) -> tuple[VoiceSuggestion, str]:
        """Return (merged VoiceSuggestion, source 'gemini' | 'template')."""


class ExplainerProtocol(Protocol):
    """Protocol for the optional AI explanation of an already-decided verdict."""

    async def __call__(
        self, name: str, facts: dict[str, object], lang: Language
    ) -> tuple[Insight | None, str]:
        """Return (explanation or None, source provider name or 'template')."""
