"""Localized work-order generation service with optional AI polish."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

from app.domain.models import Language, Machine, Reading
from app.domain.workorder import WorkOrderDraft, build_workorder
from app.services._protocols import KnowledgeProtocol, WorkOrderPolisherProtocol
from app.services.assessment_service import assess_single_machine


@dataclass(frozen=True)
class WorkOrderResult:
    """Final work order paired with provenance ('gemini' or 'template')."""

    draft: WorkOrderDraft
    source: str


async def create_workorder(
    machine: Machine,
    readings: Sequence[Reading],
    kb: KnowledgeProtocol,
    lang: Language,
    polisher: WorkOrderPolisherProtocol,
    now: datetime | None = None,
) -> WorkOrderResult:
    """Assess machine, build deterministic draft, and optionally polish phrasing."""
    assessment = assess_single_machine(machine, readings, kb, now=now)
    draft = build_workorder(machine, assessment.faults, kb.faults, kb.safety, lang=lang)
    final_draft, source = await polisher(draft, lang)
    return WorkOrderResult(draft=final_draft, source=source)
