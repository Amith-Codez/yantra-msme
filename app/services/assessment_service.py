"""Machine health assessment service."""

from collections.abc import Sequence
from datetime import datetime

from app.domain.models import InvalidInputError, Machine, Reading
from app.domain.risk import Assessment, assess_machine
from app.services._protocols import KnowledgeProtocol


def assess_single_machine(
    machine: Machine,
    readings: Sequence[Reading],
    kb: KnowledgeProtocol,
    now: datetime | None = None,
) -> Assessment:
    """Validate machine class and run the full deterministic assessment."""
    class_spec = kb.machine_classes.get(machine.machine_class)
    if class_spec is None:
        raise InvalidInputError(f"Unknown machine_class '{machine.machine_class}'.")
    return assess_machine(machine, readings, class_spec, kb.faults, now=now)
