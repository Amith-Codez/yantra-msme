"""Weekly maintenance planning service."""

from collections.abc import Sequence
from datetime import datetime

from app.domain.models import Machine, Reading
from app.domain.scheduler import MaintenanceWindow, SchedulePlan, schedule_maintenance
from app.services._protocols import KnowledgeProtocol
from app.services.assessment_service import assess_single_machine


def build_weekly_plan(
    machines_with_readings: Sequence[tuple[Machine, Sequence[Reading]]],
    kb: KnowledgeProtocol,
    windows: Sequence[MaintenanceWindow] | None = None,
    technicians: int = 1,
    now: datetime | None = None,
) -> SchedulePlan:
    """Assess all machines and schedule maintenance across technician windows."""
    assessments = [
        assess_single_machine(machine, readings, kb, now=now)
        for machine, readings in machines_with_readings
    ]
    return schedule_maintenance(
        assessments=assessments,
        fault_specs=kb.faults,
        windows=windows,
        technicians=technicians,
        now=now,
    )
