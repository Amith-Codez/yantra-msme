"""Explain a machine's verdict: the rules engine decides, the AI chain only explains."""

from collections.abc import Sequence
from datetime import datetime

from app.domain.insight import Insight, build_facts
from app.domain.models import Language, Machine, Reading
from app.services._protocols import ExplainerProtocol, KnowledgeProtocol
from app.services.assessment_service import assess_single_machine


async def explain_machine(
    machine: Machine,
    readings: Sequence[Reading],
    kb: KnowledgeProtocol,
    lang: Language,
    explainer: ExplainerProtocol,
    now: datetime | None = None,
) -> tuple[Insight | None, str]:
    """Run the deterministic assessment, then ask for a plain-language explanation of it."""
    assessment = assess_single_machine(machine, readings, kb, now=now)
    spec = kb.machine_classes[machine.machine_class]
    limits = machine.custom_limits or spec.boundaries
    zone_limits = {"A_to_B": limits.ab, "B_to_C": limits.bc, "C_to_D": limits.cd}
    facts = build_facts(assessment, readings, kb.faults, zone_limits)
    return await explainer(machine.name, facts, lang)
