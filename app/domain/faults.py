"""Signal extraction and declarative fault detection."""

from collections.abc import Iterable
from dataclasses import dataclass

from app.domain.baseline import BaselineResult
from app.domain.constants import (
    BEARING_TEMP_CRITICAL_C,
    CURRENT_RATIO_CRITICAL,
    CURRENT_RATIO_UNDERLOAD,
    CURRENT_RATIO_WARN,
    TEMP_RISE_CRITICAL_C,
    TEMP_RISE_WARN_C,
)
from app.domain.models import (
    Machine,
    QuickCheckInput,
    Reading,
    ReadingMode,
    SeverityFlag,
    Zone,
)
from app.domain.rules_engine import RuleSpec, ScalarValue, evaluate_rules
from app.domain.zones import zone_rank


@dataclass(frozen=True)
class FaultEvidence:
    """Single rule trigger evidence item for the 'Why?' view."""

    field: str
    value: float | str | bool
    threshold: float | str | bool


@dataclass(frozen=True)
class FiredFault:
    """Fault id paired with the evidence that triggered it."""

    fault_id: str
    evidence: tuple[FaultEvidence, ...]


@dataclass(frozen=True)
class Signals:
    """Normalized signal flags derived from a reading, baseline, and machine spec."""

    zone: Zone
    temp_rise: float | None = None
    bearing_temp_c: float | None = None
    temp_status: SeverityFlag = SeverityFlag.NORMAL
    current_ratio: float | None = None
    current_status: SeverityFlag = SeverityFlag.NORMAL
    underload: bool = False
    service_overdue: bool = False
    hours_since_service: float | None = None
    service_interval_hours: int = 0
    quick_check: QuickCheckInput | None = None
    breakdown: bool = False
    changed_from_baseline: bool = False
    temp_above_baseline: bool = False
    baseline_vib_delta: float | None = None
    baseline_temp_delta: float | None = None


def _eval_temp(bearing: float | None, ambient: float | None) -> tuple[float | None, SeverityFlag]:
    """Compute temperature rise and severity flag."""
    rise = (bearing - ambient) if (bearing is not None and ambient is not None) else None
    is_critical = (rise is not None and rise > TEMP_RISE_CRITICAL_C) or (
        bearing is not None and bearing >= BEARING_TEMP_CRITICAL_C
    )
    if is_critical:
        return rise, SeverityFlag.CRITICAL
    if rise is not None and rise > TEMP_RISE_WARN_C:
        return rise, SeverityFlag.WARN
    return rise, SeverityFlag.NORMAL


def _eval_current(
    current_a: float | None, rated_current_a: float, breakdown: bool
) -> tuple[float | None, SeverityFlag, bool]:
    """Compute motor current ratio, overload severity, and underload flag."""
    if current_a is None or rated_current_a <= 0:
        return None, SeverityFlag.NORMAL, False
    ratio = current_a / rated_current_a
    if ratio > CURRENT_RATIO_CRITICAL:
        return ratio, SeverityFlag.CRITICAL, False
    if ratio > CURRENT_RATIO_WARN:
        return ratio, SeverityFlag.WARN, False
    return ratio, SeverityFlag.NORMAL, (not breakdown) and (ratio < CURRENT_RATIO_UNDERLOAD)


def _prepare_metrics(
    reading: Reading, machine: Machine, default_service_interval_hours: int
) -> tuple[float | None, SeverityFlag, float | None, SeverityFlag, bool, bool, int, bool]:
    """Compute temperature, current, and service status metrics."""
    temp_rise, temp_status = _eval_temp(reading.bearing_temp_c, reading.ambient_temp_c)
    breakdown = reading.breakdown or reading.mode == ReadingMode.BREAKDOWN
    ratio, curr_status, underload = _eval_current(
        reading.current_a, machine.rated_current_a, breakdown
    )
    interval = machine.service_interval_hours or default_service_interval_hours
    hours = reading.hours_since_service
    overdue = hours is not None and hours >= interval
    rise_r = round(temp_rise, 2) if temp_rise is not None else None
    ratio_r = round(ratio, 3) if ratio is not None else None
    return rise_r, temp_status, ratio_r, curr_status, underload, overdue, interval, breakdown


def build_signals(
    reading: Reading,
    machine: Machine,
    zone: Zone,
    default_service_interval_hours: int,
    baseline: BaselineResult | None = None,
) -> Signals:
    """Build normalized Signals value object from latest reading, machine, and baseline."""
    rise_r, temp_st, ratio_r, curr_st, under, overdue, interval, brk = _prepare_metrics(
        reading, machine, default_service_interval_hours
    )
    b = baseline or BaselineResult()
    return Signals(
        zone,
        rise_r,
        reading.bearing_temp_c,
        temp_st,
        ratio_r,
        curr_st,
        under,
        overdue,
        reading.hours_since_service,
        interval,
        reading.quick_check,
        brk,
        b.changed_from_baseline,
        b.temp_above_baseline,
        b.vibration_delta,
        b.temp_rise_delta,
    )


def signals_to_dict(signals: Signals) -> dict[str, ScalarValue]:
    """Convert Signals into the typed dictionary consumed by the rule engine."""
    qc = signals.quick_check
    return {
        "zone_rank": zone_rank(signals.zone),
        "temp_level": signals.temp_status.value,
        "current_level": signals.current_status.value,
        "underload": signals.underload,
        "service_overdue": signals.service_overdue,
        "changed_from_baseline": signals.changed_from_baseline,
        "temp_above_baseline": signals.temp_above_baseline,
        "breakdown": signals.breakdown,
        "quick.sound": qc.sound.value if qc is not None else None,
        "quick.heat": qc.heat.value if qc is not None else None,
        "quick.shaking": qc.shaking.value if qc is not None else None,
        "quick.leak_or_smell": qc.leak_or_smell if qc is not None else None,
    }


def detect_faults(signals: Signals, rules: Iterable[RuleSpec]) -> tuple[FiredFault, ...]:
    """Evaluate declarative fault rules from faults.json against Signals."""
    hits = evaluate_rules(signals_to_dict(signals), rules)
    return tuple(
        FiredFault(
            fault_id=fault_id,
            evidence=tuple(FaultEvidence(field, val, thresh) for field, val, thresh in ev_items),
        )
        for fault_id, ev_items in hits
    )
