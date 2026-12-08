"""Hypothesis property-based tests for core domain invariants."""

from datetime import UTC, datetime, timedelta

from app.adapters.data_loader import load_knowledge_base
from app.domain.faults import FaultEvidence, FiredFault, Signals, build_signals, detect_faults
from app.domain.health import compute_health
from app.domain.models import (
    Criticality,
    Language,
    Machine,
    QuickCheckInput,
    Reading,
    ReadingMode,
    SeverityFlag,
    Zone,
    ZoneBoundaries,
)
from app.domain.risk import assess_machine
from app.domain.scheduler import MaintenanceWindow, schedule_maintenance
from app.domain.trend import compute_trend
from app.domain.workorder import StepKind, build_workorder
from app.domain.zones import classify_vibration
from hypothesis import given, settings
from hypothesis import strategies as st

_BOUNDARIES = ZoneBoundaries(ab=1.4, bc=2.8, cd=4.5)
_BASE = datetime(2026, 12, 1, 9, 0, tzinfo=UTC)


@given(
    vib=st.floats(min_value=0.0, max_value=50.0, allow_nan=False, allow_infinity=False),
    bearing=st.floats(min_value=-10.0, max_value=150.0, allow_nan=False, allow_infinity=False),
    ambient=st.floats(min_value=-10.0, max_value=60.0, allow_nan=False, allow_infinity=False),
    current=st.floats(min_value=0.0, max_value=2000.0, allow_nan=False, allow_infinity=False),
    hours=st.floats(min_value=0.0, max_value=100000.0, allow_nan=False, allow_infinity=False),
    breakdown=st.booleans(),
)
def test_health_always_bounded_0_to_100(
    vib: float, bearing: float, ambient: float, current: float, hours: float, breakdown: bool
) -> None:
    """Health score is always an integer in [0, 100]."""
    machine = Machine("m", "Lathe", "medium_rigid", rated_current_a=20.0)
    readings = [
        Reading(_BASE, ReadingMode.METER, vibration_rms=1.0),
        Reading(_BASE + timedelta(days=3), ReadingMode.METER, vibration_rms=1.1),
        Reading(
            _BASE + timedelta(days=6),
            ReadingMode.METER,
            vibration_rms=vib,
            bearing_temp_c=bearing,
            ambient_temp_c=ambient,
            current_a=current,
            hours_since_service=hours,
            breakdown=breakdown,
        ),
    ]
    zone = classify_vibration(vib, _BOUNDARIES)
    trend = compute_trend(readings, _BOUNDARIES)
    signals = build_signals(readings[-1], machine, zone, 2000)
    health = compute_health(signals, trend)
    assert 0 <= health <= 100


def _health_for_vib(vib: float, bearing: float, current: float) -> int:
    """Compute health score for a single candidate vibration reading."""
    machine = Machine("m", "Lathe", "medium_rigid", rated_current_a=20.0)
    history = [
        Reading(_BASE, ReadingMode.METER, vibration_rms=1.0),
        Reading(_BASE + timedelta(days=3), ReadingMode.METER, vibration_rms=1.0),
    ]
    latest = Reading(
        _BASE + timedelta(days=6),
        ReadingMode.METER,
        vibration_rms=vib,
        bearing_temp_c=bearing,
        ambient_temp_c=30.0,
        current_a=current,
        hours_since_service=500.0,
    )
    zone = classify_vibration(vib, _BOUNDARIES)
    return compute_health(
        build_signals(latest, machine, zone, 2000), compute_trend([*history, latest], _BOUNDARIES)
    )


@given(
    v_low=st.floats(min_value=0.0, max_value=25.0, allow_nan=False, allow_infinity=False),
    delta=st.floats(min_value=0.0, max_value=25.0, allow_nan=False, allow_infinity=False),
    bearing=st.floats(min_value=20.0, max_value=110.0, allow_nan=False, allow_infinity=False),
    current=st.floats(min_value=0.0, max_value=40.0, allow_nan=False, allow_infinity=False),
)
def test_health_monotonically_non_increasing_in_vibration(
    v_low: float, delta: float, bearing: float, current: float
) -> None:
    """Increasing latest vibration never increases health when all other inputs are fixed."""
    assert _health_for_vib(v_low + delta, bearing, current) <= _health_for_vib(
        v_low, bearing, current
    )


@settings(max_examples=40)
@given(
    vibs=st.lists(
        st.floats(min_value=0.1, max_value=8.0, allow_nan=False, allow_infinity=False),
        min_size=1,
        max_size=6,
    ),
    techs=st.integers(min_value=1, max_value=4),
    win_hours=st.floats(min_value=0.5, max_value=8.0, allow_nan=False, allow_infinity=False),
)
def test_scheduler_never_exceeds_window_capacity(
    vibs: list[float], techs: int, win_hours: float
) -> None:
    """Scheduled task hours in every window never exceed technicians * window.hours."""
    kb = load_knowledge_base()
    cls = kb.machine_classes["medium_rigid"]
    assessments = [
        assess_machine(
            Machine(
                f"m{i}", f"Machine {i}", "medium_rigid", 20.0, Criticality(i == 0, False, 3000)
            ),
            [Reading(_BASE, ReadingMode.METER, vibration_rms=v, hours_since_service=2100.0)],
            cls,
            kb.faults,
            now=_BASE,
        )
        for i, v in enumerate(vibs)
    ]
    windows = [MaintenanceWindow("w1", "Slot", _BASE + timedelta(days=1), win_hours)]
    plan = schedule_maintenance(
        assessments, kb.faults, windows=windows, technicians=techs, now=_BASE
    )
    for alloc in plan.windows:
        assert alloc.used_hours <= alloc.capacity_hours + 1e-6


@given(
    fault_ids=st.lists(
        st.sampled_from(
            [
                "bearing_failure",
                "lubrication",
                "mechanical_looseness_misalignment_imbalance",
                "overload",
                "underload_belt_slip",
                "service_due",
                "leak_or_smell",
                "breakdown",
            ]
        ),
        min_size=0,
        max_size=5,
    ),
    lang=st.sampled_from(list(Language)),
)
def test_workorder_safety_and_closing_invariants(fault_ids: list[str], lang: Language) -> None:
    """Every work order starts with S1-S4 (safety) and ends with C1-C2 (closing)."""
    kb = load_knowledge_base()
    machine = Machine("m1", "CNC 1", "medium_rigid", 20.0)
    fired = tuple(FiredFault(fid, (FaultEvidence("x", 1, 1),)) for fid in fault_ids)
    wo = build_workorder(machine, fired, kb.faults, kb.safety, lang=lang)
    assert [s.id for s in wo.steps[:4]] == ["S1", "S2", "S3", "S4"]
    assert all(s.kind == StepKind.SAFETY for s in wo.steps[:4])
    assert [s.id for s in wo.steps[-2:]] == ["C1", "C2"]
    assert all(s.kind == StepKind.CLOSING for s in wo.steps[-2:])


@given(
    sig=st.builds(
        Signals,
        zone=st.sampled_from(list(Zone)),
        temp_status=st.sampled_from(list(SeverityFlag)),
        current_status=st.sampled_from(list(SeverityFlag)),
        underload=st.booleans(),
        service_overdue=st.booleans(),
        changed_from_baseline=st.booleans(),
        temp_above_baseline=st.booleans(),
        breakdown=st.booleans(),
        quick_check=st.just(QuickCheckInput()),
    )
)
def test_rule_engine_is_deterministic(sig: Signals) -> None:
    """Evaluating faults.json rules on identical Signals always yields identical results."""
    rules = tuple(load_knowledge_base().faults.values())
    assert detect_faults(sig, rules) == detect_faults(sig, rules)
