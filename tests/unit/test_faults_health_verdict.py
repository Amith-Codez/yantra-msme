"""Unit tests for fault signatures, health penalties, and verdict rules."""

from datetime import UTC, datetime

from app.adapters.data_loader import load_knowledge_base
from app.domain.faults import build_signals, detect_faults
from app.domain.health import compute_health
from app.domain.models import (
    Confidence,
    HeatLevel,
    Machine,
    QuickCheckInput,
    Reading,
    ReadingMode,
    ShakingLevel,
    SoundLevel,
    Verdict,
    Zone,
)
from app.domain.trend import TrendResult, TrendStatus
from app.domain.verdict import LOW_CONFIDENCE_HINT, determine_verdict

_TS = datetime(2026, 12, 7, 10, 0, tzinfo=UTC)
_MACHINE = Machine(id="m1", name="Lathe", machine_class="medium_rigid", rated_current_a=20.0)


def _trend(status: TrendStatus = TrendStatus.STABLE, days: int | None = None) -> TrendResult:
    """Create a TrendResult fixture."""
    return TrendResult(status=status, slope_per_day=0.05, days_to_next_zone=days, next_zone=None)


def test_fault_rules_and_evidence() -> None:
    """Every fault rule fires with accurate field, value, and threshold evidence."""
    rules = load_knowledge_base().faults.values()
    r_bearing = Reading(_TS, ReadingMode.METER, 5.0, bearing_temp_c=92.0, ambient_temp_c=30.0)
    sig_b = build_signals(r_bearing, _MACHINE, Zone.D, 2000)
    faults_b = detect_faults(sig_b, rules)
    assert [f.fault_id for f in faults_b] == ["bearing_failure"]
    assert faults_b[0].evidence[1].field == "temp_level"

    r_lube = Reading(_TS, ReadingMode.METER, 3.0, bearing_temp_c=75.0, ambient_temp_c=30.0)
    faults_l = detect_faults(build_signals(r_lube, _MACHINE, Zone.C, 2000), rules)
    assert [f.fault_id for f in faults_l] == ["lubrication"]

    r_mech = Reading(
        _TS, ReadingMode.METER, 3.0, bearing_temp_c=50.0, ambient_temp_c=30.0, current_a=18.0
    )
    assert [
        f.fault_id for f in detect_faults(build_signals(r_mech, _MACHINE, Zone.C, 2000), rules)
    ] == ["mechanical_looseness_misalignment_imbalance"]


def test_current_service_qc_and_breakdown_faults() -> None:
    """Overload, underload, service_due, leak_or_smell, and breakdown rules fire properly."""
    rules = load_knowledge_base().faults.values()
    r_over = Reading(_TS, ReadingMode.METER, 1.0, current_a=26.0, hours_since_service=2000)
    ids_over = [
        f.fault_id for f in detect_faults(build_signals(r_over, _MACHINE, Zone.A, 2000), rules)
    ]
    assert ids_over == ["overload", "service_due"]

    r_under = Reading(_TS, ReadingMode.METER, 1.0, current_a=8.0)
    assert [
        f.fault_id for f in detect_faults(build_signals(r_under, _MACHINE, Zone.A, 2000), rules)
    ] == ["underload_belt_slip"]

    r_qc = Reading(
        _TS,
        ReadingMode.QUICK_CHECK,
        quick_check=QuickCheckInput(
            SoundLevel.GRINDING, HeatLevel.TOO_HOT, ShakingLevel.MORE, True
        ),
    )
    ids_qc = [f.fault_id for f in detect_faults(build_signals(r_qc, _MACHINE, Zone.D, 2000), rules)]
    assert set(ids_qc) == {"bearing_failure", "leak_or_smell"}

    r_brk = Reading(_TS, ReadingMode.BREAKDOWN, current_a=0.0, breakdown=True)
    ids_brk = [
        f.fault_id for f in detect_faults(build_signals(r_brk, _MACHINE, Zone.D, 2000), rules)
    ]
    assert "breakdown" in ids_brk
    assert "underload_belt_slip" not in ids_brk


def test_health_penalties_and_stop_verdict() -> None:
    """Health penalties sum, clamp to [0, 100], and health < 25 triggers STOP_NOW."""
    rules = load_knowledge_base().faults.values()
    r_bad = Reading(
        _TS,
        ReadingMode.METER,
        3.2,
        bearing_temp_c=88.0,
        ambient_temp_c=30.0,
        current_a=26.0,
        hours_since_service=2100,
    )
    sig_bad = build_signals(r_bad, _MACHINE, Zone.C, 2000)
    faults_bad = detect_faults(sig_bad, rules)
    health = compute_health(sig_bad, _trend(TrendStatus.WORSENING, days=10))
    assert health == 0
    decision = determine_verdict(
        sig_bad, _trend(TrendStatus.WORSENING, 10), faults_bad, health, Confidence.HIGH
    )
    assert decision.verdict == Verdict.STOP_NOW


def test_watch_and_healthy_verdicts() -> None:
    """Watch carries low-confidence hint when Quick Check; clean signals yield HEALTHY."""
    r_watch = Reading(
        _TS, ReadingMode.METER, 1.6, bearing_temp_c=45.0, ambient_temp_c=30.0, current_a=18.0
    )
    sig_watch = build_signals(r_watch, _MACHINE, Zone.B, 2000)
    h_watch = compute_health(sig_watch, _trend(TrendStatus.WORSENING, days=20))
    assert h_watch == 85
    dec = determine_verdict(
        sig_watch, _trend(TrendStatus.WORSENING, 20), (), h_watch, Confidence.LOW
    )
    assert dec.verdict == Verdict.WATCH
    assert dec.hint == LOW_CONFIDENCE_HINT

    r_ok = Reading(
        _TS, ReadingMode.METER, 0.8, bearing_temp_c=42.0, ambient_temp_c=30.0, current_a=15.0
    )
    sig_ok = build_signals(r_ok, _MACHINE, Zone.A, 2000)
    assert compute_health(sig_ok, _trend()) == 100
    assert determine_verdict(sig_ok, _trend(), (), 100, Confidence.HIGH).verdict == Verdict.HEALTHY
