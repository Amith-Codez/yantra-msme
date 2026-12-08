"""Deterministic localized work-order draft builder."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum

from app.domain.constants import HOURS_ROUND_DIGITS
from app.domain.faults import FiredFault
from app.domain.models import Language, LocalizedText, Machine
from app.domain.rules_engine import RuleGroup


@dataclass(frozen=True)
class FaultTaskSpec:
    """Remediation task associated with a fault."""

    id: str
    title: LocalizedText
    est_hours: float
    parts: tuple[str, ...]


@dataclass(frozen=True)
class FaultSpec:
    """Fault signature metadata, declarative rule tree, and remediation guidance."""

    id: str
    cause: LocalizedText
    checks: tuple[LocalizedText, ...]
    task: FaultTaskSpec
    when: RuleGroup | None = None


class StepKind(StrEnum):
    """Section type for a work-order step."""

    SAFETY = "safety"
    CHECK = "check"
    TASK = "task"
    CLOSING = "closing"


@dataclass(frozen=True)
class SafetyStepSpec:
    """Fixed safety or closing instruction step."""

    id: str
    text: LocalizedText


@dataclass(frozen=True)
class SafetyProtocol:
    """Ordered safety and closing protocol steps."""

    safety_steps: tuple[SafetyStepSpec, ...]
    closing_steps: tuple[SafetyStepSpec, ...]


@dataclass(frozen=True)
class WorkOrderStep:
    """Single step in a generated work order."""

    id: str
    kind: StepKind
    text: str
    how: tuple[str, ...] = ()


@dataclass(frozen=True)
class WorkOrderDraft:
    """Complete template-built work order before optional AI phrasing polish."""

    machine_id: str
    machine_name: str
    lang: Language
    steps: tuple[WorkOrderStep, ...]
    est_hours: float
    parts: tuple[str, ...]


def _append_unique(items: list[str], seen: set[str], additions: Sequence[str]) -> None:
    """Append unseen strings to items in original order."""
    for value in additions:
        if value not in seen:
            seen.add(value)
            items.append(value)


def _collect_fault_steps(
    faults: Sequence[FiredFault],
    fault_specs: Mapping[str, FaultSpec],
    lang: Language,
) -> tuple[list[WorkOrderStep], list[WorkOrderStep], float, tuple[str, ...]]:
    """Build deduplicated check steps, task steps, hours, and parts."""
    check_texts: list[str] = []
    seen_checks: set[str] = set()
    tasks: list[WorkOrderStep] = []
    seen_tasks: set[str] = set()
    parts: list[str] = []
    seen_parts: set[str] = set()
    total_hours = 0.0

    for fired in faults:
        spec = fault_specs.get(fired.fault_id)
        if spec is None:
            continue
        _append_unique(check_texts, seen_checks, [c.for_lang(lang) for c in spec.checks])
        if spec.task.id not in seen_tasks:
            seen_tasks.add(spec.task.id)
            title = spec.task.title.for_lang(lang)
            tasks.append(WorkOrderStep(f"TSK-{len(tasks) + 1}", StepKind.TASK, title))
            total_hours += spec.task.est_hours
            _append_unique(parts, seen_parts, spec.task.parts)

    checks = [
        WorkOrderStep(f"CHK-{idx + 1}", StepKind.CHECK, txt) for idx, txt in enumerate(check_texts)
    ]
    return checks, tasks, round(total_hours, HOURS_ROUND_DIGITS), tuple(parts)


def build_workorder(
    machine: Machine,
    faults: Sequence[FiredFault],
    fault_specs: Mapping[str, FaultSpec],
    safety: SafetyProtocol,
    lang: Language = Language.EN,
) -> WorkOrderDraft:
    """Assemble a WorkOrderDraft with S1-S4, checks, tasks, and C1-C2."""
    safety_steps = [
        WorkOrderStep(step.id, StepKind.SAFETY, step.text.for_lang(lang))
        for step in safety.safety_steps
    ]
    checks, tasks, est_hours, parts = _collect_fault_steps(faults, fault_specs, lang)
    closing_steps = [
        WorkOrderStep(step.id, StepKind.CLOSING, step.text.for_lang(lang))
        for step in safety.closing_steps
    ]
    return WorkOrderDraft(
        machine_id=machine.id,
        machine_name=machine.name,
        lang=lang,
        steps=(*safety_steps, *checks, *tasks, *closing_steps),
        est_hours=est_hours,
        parts=parts,
    )
