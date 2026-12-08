"""Unit tests for risk scoring, sorting, and maintenance scheduling."""

from datetime import UTC, datetime, timedelta

import pytest
from app.adapters.data_loader import load_knowledge_base
from app.domain.models import (
    Criticality,
    InvalidInputError,
    Machine,
    Reading,
    ReadingMode,
    Verdict,
)
from app.domain.risk import assess_machine, compute_risk, sort_assessments
from app.domain.scheduler import (
    MaintenanceWindow,
    UnplacedReason,
    default_windows,
    schedule_maintenance,
)

_NOW = datetime(2026, 12, 7, 10, 0, tzinfo=UTC)  # Monday


def test_consequence_clamping_and_priority_sorting() -> None:
    """Consequence stays in [1, 5] and tie-breaking orders by priority, days, then name."""
    kb = load_knowledge_base()
    cls = kb.machine_classes["medium_rigid"]
    low = compute_risk(
        100, Criticality(bottleneck=False, has_standby=True, downtime_cost_per_hour=0)
    )
    high = compute_risk(
        0, Criticality(bottleneck=True, has_standby=False, downtime_cost_per_hour=9000)
    )
    assert low.consequence == 1
    assert low.priority == 0.0
    assert high.consequence == 5
    assert high.priority == 5.0

    m_b = Machine("b", "Beta", "medium_rigid", 20.0, Criticality(False, True, 1000))
    m_a = Machine("a", "Alpha", "medium_rigid", 20.0, Criticality(False, True, 1000))
    r_c = [
        Reading(
            _NOW, ReadingMode.METER, 3.0, bearing_temp_c=45.0, ambient_temp_c=30.0, current_a=15.0
        )
    ]
    a_b = assess_machine(m_b, r_c, cls, kb.faults, now=_NOW)
    a_a = assess_machine(m_a, r_c, cls, kb.faults, now=_NOW)
    ordered = sort_assessments([a_b, a_a])
    assert [a.machine.name for a in ordered] == ["Alpha", "Beta"]


def test_assess_machine_empty_readings_raises() -> None:
    """Assessing a machine without readings raises InvalidInputError."""
    kb = load_knowledge_base()
    m = Machine("x", "Empty", "medium_rigid", 20.0)
    with pytest.raises(InvalidInputError):
        assess_machine(m, [], kb.machine_classes["medium_rigid"])


def test_default_windows_from_sunday_after_cutoff() -> None:
    """Default windows pick next Wednesday 14:00 (2h) and next Sunday 08:00 (4h)."""
    sun_late = datetime(2026, 12, 6, 9, 0, tzinfo=UTC)
    wins = default_windows(sun_late)
    assert len(wins) == 2
    assert wins[0].start == datetime(2026, 12, 9, 14, 0, tzinfo=UTC)
    assert wins[1].start == datetime(2026, 12, 13, 8, 0, tzinfo=UTC)


def test_scheduler_immediate_capacity_deadline_and_healthy() -> None:
    """Scheduler routes STOP_NOW to immediate, respects capacity/deadlines, skips HEALTHY."""
    kb = load_knowledge_base()
    assessments = [
        assess_machine(
            e.machine, e.readings, kb.machine_classes[e.machine.machine_class], kb.faults, now=_NOW
        )
        for e in kb.sample_fleet
    ]
    tight_windows = [
        MaintenanceWindow("w1", "Tue", _NOW + timedelta(days=2), 2.0),
        MaintenanceWindow("w2", "Thu", _NOW + timedelta(days=8), 2.0),
    ]
    plan = schedule_maintenance(
        assessments, kb.faults, windows=tight_windows, technicians=1, now=_NOW
    )
    assert [t.machine_name for t in plan.immediate] == ["CNC Lathe 1"]
    assert all(t.verdict != Verdict.HEALTHY for w in plan.windows for t in w.tasks)
    assert all(w.used_hours <= w.capacity_hours for w in plan.windows)
    assert any(u.reason == UnplacedReason.NO_CAPACITY for u in plan.unplaced)

    no_early_windows = [MaintenanceWindow("w_late", "Next month", _NOW + timedelta(days=30), 8.0)]
    plan_late = schedule_maintenance(assessments, kb.faults, windows=no_early_windows, now=_NOW)
    assert any(u.reason == UnplacedReason.AFTER_DEADLINE for u in plan_late.unplaced)

    with pytest.raises(InvalidInputError):
        schedule_maintenance(assessments, kb.faults, technicians=0, now=_NOW)
