"""Unit tests for vibration zones and Quick Check mapping."""

from datetime import UTC, datetime, timedelta

import pytest
from app.adapters.data_loader import load_knowledge_base
from app.domain.constants import (
    MEASURED_EVIDENCE_HOLD_DAYS,
    QC_SEVERITY_A,
    QC_SEVERITY_B,
    QC_SEVERITY_C,
    QC_SEVERITY_D,
)
from app.domain.models import (
    Confidence,
    HeatLevel,
    InvalidInputError,
    QuickCheckInput,
    Reading,
    ReadingMode,
    ShakingLevel,
    SoundLevel,
    Verdict,
    Zone,
    ZoneBoundaries,
)
from app.domain.quick_check import assess_quick_check, resolve_latest_zone
from app.domain.risk import assess_machine
from app.domain.zones import classify_vibration, next_zone_boundary, zone_rank


@pytest.mark.parametrize(
    ("class_id", "vib", "expected"),
    [
        ("small_motor", 0.0, Zone.A),
        ("small_motor", 0.70, Zone.A),
        ("small_motor", 0.71, Zone.B),
        ("small_motor", 1.8, Zone.C),
        ("small_motor", 4.5, Zone.D),
        ("medium_rigid", 1.39, Zone.A),
        ("medium_rigid", 1.4, Zone.B),
        ("medium_rigid", 2.8, Zone.C),
        ("medium_rigid", 4.5, Zone.D),
        ("medium_flexible", 2.29, Zone.A),
        ("medium_flexible", 2.3, Zone.B),
        ("medium_flexible", 4.5, Zone.C),
        ("medium_flexible", 7.1, Zone.D),
        ("large_rigid", 2.3, Zone.B),
        ("large_rigid", 7.1, Zone.D),
    ],
)
def test_classify_vibration_boundaries(class_id: str, vib: float, expected: Zone) -> None:
    """Boundary values always belong to the higher severity zone across all classes."""
    kb = load_knowledge_base()
    boundaries = kb.machine_classes[class_id].boundaries
    assert classify_vibration(vib, boundaries) == expected


def test_classify_negative_vibration_raises() -> None:
    """Negative vibration raises InvalidInputError."""
    with pytest.raises(InvalidInputError):
        classify_vibration(-0.1, ZoneBoundaries(1.4, 2.8, 4.5))


def test_next_zone_boundary_and_rank() -> None:
    """Next zone transitions A->B->C->D->None and ranks increase strictly."""
    b = ZoneBoundaries(1.4, 2.8, 4.5)
    assert next_zone_boundary(Zone.A, b) == (Zone.B, 1.4)
    assert next_zone_boundary(Zone.B, b) == (Zone.C, 2.8)
    assert next_zone_boundary(Zone.C, b) == (Zone.D, 4.5)
    assert next_zone_boundary(Zone.D, b) == (None, None)
    assert [zone_rank(z) for z in (Zone.A, Zone.B, Zone.C, Zone.D)] == [0, 1, 2, 3]


@pytest.mark.parametrize(
    ("qc", "expected_sev", "expected_zone"),
    [
        (QuickCheckInput(), QC_SEVERITY_A, Zone.A),
        (QuickCheckInput(sound=SoundLevel.UNUSUAL), QC_SEVERITY_B, Zone.B),
        (QuickCheckInput(heat=HeatLevel.WARM), QC_SEVERITY_B, Zone.B),
        (QuickCheckInput(sound=SoundLevel.GRINDING), QC_SEVERITY_C, Zone.C),
        (QuickCheckInput(heat=HeatLevel.TOO_HOT), QC_SEVERITY_C, Zone.C),
        (QuickCheckInput(shaking=ShakingLevel.MORE), QC_SEVERITY_C, Zone.C),
        (QuickCheckInput(leak_or_smell=True), QC_SEVERITY_C, Zone.C),
        (QuickCheckInput(sound=SoundLevel.GRINDING, heat=HeatLevel.TOO_HOT), QC_SEVERITY_D, Zone.D),
        (QuickCheckInput(shaking=ShakingLevel.SEVERE), QC_SEVERITY_D, Zone.D),
    ],
)
def test_quick_check_mapping(qc: QuickCheckInput, expected_sev: int, expected_zone: Zone) -> None:
    """Quick Check sensory answers map deterministically with low confidence."""
    res = assess_quick_check(qc)
    assert res.severity == expected_sev
    assert res.zone == expected_zone
    assert res.confidence == Confidence.LOW


def test_resolve_latest_zone_modes_and_errors() -> None:
    """Resolve zone across meter, quick check, breakdown, and missing-payload errors."""
    b = ZoneBoundaries(1.4, 2.8, 4.5)
    ts = datetime(2026, 12, 7, 10, 0, tzinfo=UTC)
    assert resolve_latest_zone(Reading(ts, ReadingMode.METER, vibration_rms=2.0), b) == (
        Zone.B,
        Confidence.HIGH,
    )
    assert resolve_latest_zone(
        Reading(ts, ReadingMode.QUICK_CHECK, quick_check=QuickCheckInput(heat=HeatLevel.WARM)), b
    ) == (Zone.B, Confidence.LOW)
    assert resolve_latest_zone(Reading(ts, ReadingMode.BREAKDOWN, breakdown=True), b) == (
        Zone.D,
        Confidence.HIGH,
    )
    assert resolve_latest_zone(Reading(ts, ReadingMode.QUICK_CHECK, breakdown=True), b) == (
        Zone.D,
        Confidence.LOW,
    )
    with pytest.raises(InvalidInputError):
        resolve_latest_zone(Reading(ts, ReadingMode.METER), b)
    with pytest.raises(InvalidInputError):
        resolve_latest_zone(Reading(ts, ReadingMode.QUICK_CHECK), b)


def test_cnc_lathe_repro_normal_quick_check_cannot_clear_zone_d() -> None:
    """Exact bug repro: normal Quick Check after CNC Lathe 1 meter fault stays STOP_NOW."""
    kb = load_knowledge_base()
    entry = kb.sample_fleet[0]  # CNC Lathe 1: 5.2 mm/s (zone D), 94C
    cls = kb.machine_classes[entry.machine.machine_class]
    qc = Reading(
        entry.readings[-1].timestamp + timedelta(days=1),
        ReadingMode.QUICK_CHECK,
        quick_check=QuickCheckInput(),
    )
    res = assess_machine(entry.machine, [*entry.readings, qc], cls, kb.faults)
    assert res.verdict == Verdict.STOP_NOW
    assert res.zone == Zone.D
    assert res.confidence == Confidence.HIGH
    assert res.health <= 10
    assert res.held_by_measurement is not None
    assert res.held_by_measurement.zone == Zone.D
    assert "bearing_failure" in [f.fault_id for f in res.faults]


def test_hold_expiry_and_meter_clear() -> None:
    """Quick Check applies outside 14d, and a newer Zone-A meter clears prior faults."""
    kb = load_knowledge_base()
    entry = kb.sample_fleet[0]
    cls = kb.machine_classes[entry.machine.machine_class]
    base_ts = entry.readings[-1].timestamp
    stale_qc = Reading(
        base_ts + timedelta(days=MEASURED_EVIDENCE_HOLD_DAYS + 1),
        ReadingMode.QUICK_CHECK,
        quick_check=QuickCheckInput(),
    )
    stale_res = assess_machine(entry.machine, [*entry.readings, stale_qc], cls, kb.faults)
    assert stale_res.verdict == Verdict.HEALTHY
    assert stale_res.confidence == Confidence.LOW
    assert stale_res.held_by_measurement is None

    clear_m = Reading(base_ts + timedelta(days=1), ReadingMode.METER, vibration_rms=0.8)
    after_qc = Reading(
        base_ts + timedelta(days=2), ReadingMode.QUICK_CHECK, quick_check=QuickCheckInput()
    )
    cleared = assess_machine(entry.machine, [entry.readings[-1], clear_m, after_qc], cls, kb.faults)
    assert cleared.verdict == Verdict.HEALTHY
    assert cleared.held_by_measurement is None


def test_hold_escalation_and_same_zone_faults() -> None:
    """Worse Quick Check escalates; same-zone Quick Check preserves meter STOP_NOW."""
    kb = load_knowledge_base()
    entry = kb.sample_fleet[0]
    cls = kb.machine_classes[entry.machine.machine_class]
    base_ts = entry.readings[-1].timestamp
    c_hot = Reading(
        base_ts, ReadingMode.METER, vibration_rms=3.2, bearing_temp_c=95.0, current_a=30.0
    )
    c_qc = Reading(
        base_ts + timedelta(days=1),
        ReadingMode.QUICK_CHECK,
        quick_check=QuickCheckInput(shaking=ShakingLevel.MORE),
    )
    assert assess_machine(entry.machine, [c_hot, c_qc], cls, kb.faults).verdict == Verdict.STOP_NOW

    c_meter = Reading(base_ts, ReadingMode.METER, vibration_rms=3.2)
    worse_qc = Reading(
        base_ts + timedelta(days=1),
        ReadingMode.QUICK_CHECK,
        quick_check=QuickCheckInput(sound=SoundLevel.GRINDING, heat=HeatLevel.TOO_HOT),
    )
    escalated = assess_machine(entry.machine, [c_meter, worse_qc], cls, kb.faults)
    assert escalated.verdict == Verdict.STOP_NOW
    assert escalated.zone == Zone.D
    assert escalated.held_by_measurement is None
