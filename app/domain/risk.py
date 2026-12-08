"""Risk scoring, full machine assessment, and fleet priority sorting."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime

from app.domain.baseline import BaselineResult, compute_baseline
from app.domain.constants import (
    CONSEQUENCE_BASE,
    CONSEQUENCE_BOTTLENECK,
    CONSEQUENCE_HIGH_COST,
    CONSEQUENCE_MAX,
    CONSEQUENCE_MIN,
    CONSEQUENCE_NO_STANDBY,
    HEALTH_BASE,
    HIGH_COST_PER_HOUR,
    PERCENT_SCALE,
)
from app.domain.faults import FiredFault, Signals, build_signals, detect_faults
from app.domain.health import compute_health
from app.domain.models import (
    Confidence,
    Criticality,
    InvalidInputError,
    Machine,
    MachineClassSpec,
    Reading,
    Verdict,
    Zone,
)
from app.domain.quick_check import EffectiveZoneResult, HeldMeasurement, effective_zone
from app.domain.rules_engine import RuleSpec
from app.domain.trend import TrendResult, compute_trend
from app.domain.verdict import VerdictDecision, determine_verdict
from app.domain.zones import resolve_boundaries


@dataclass(frozen=True)
class RiskScore:
    """Likelihood, consequence, and priority score for a machine."""

    likelihood: float
    consequence: int
    priority: float


@dataclass(frozen=True)
class Assessment:
    """Complete deterministic assessment output for a single machine."""

    machine: Machine
    zone: Zone
    confidence: Confidence
    trend: TrendResult
    signals: Signals
    faults: tuple[FiredFault, ...]
    health: int
    verdict: Verdict
    risk: RiskScore
    baseline: BaselineResult = field(default_factory=BaselineResult)
    hint: str | None = None
    held_by_measurement: HeldMeasurement | None = None


def compute_risk(health: int, criticality: Criticality) -> RiskScore:
    """Compute likelihood, consequence (1-5), and priority = likelihood * consequence."""
    likelihood = (HEALTH_BASE - health) / PERCENT_SCALE
    raw_consequence = (
        CONSEQUENCE_BASE
        + (CONSEQUENCE_BOTTLENECK if criticality.bottleneck else 0)
        + (CONSEQUENCE_NO_STANDBY if not criticality.has_standby else 0)
        + (CONSEQUENCE_HIGH_COST if criticality.downtime_cost_per_hour >= HIGH_COST_PER_HOUR else 0)
    )
    consequence = max(CONSEQUENCE_MIN, min(CONSEQUENCE_MAX, raw_consequence))
    priority = round(likelihood * consequence, 4)
    return RiskScore(likelihood=round(likelihood, 4), consequence=consequence, priority=priority)


_VERDICT_ORDER: dict[Verdict, int] = {
    Verdict.HEALTHY: 0,
    Verdict.WATCH: 1,
    Verdict.FIX_THIS_WEEK: 2,
    Verdict.STOP_NOW: 3,
}


def _merge_faults(
    primary: tuple[FiredFault, ...], extra: tuple[FiredFault, ...]
) -> tuple[FiredFault, ...]:
    """Combine two fault tuples, preserving order and deduplicating by fault_id."""
    seen = {f.fault_id for f in primary}
    return (*primary, *(f for f in extra if f.fault_id not in seen))


def _prepare_context(
    machine: Machine,
    readings: Sequence[Reading],
    class_spec: MachineClassSpec,
    now: datetime | None,
) -> tuple[EffectiveZoneResult, Signals | None, TrendResult, BaselineResult, Signals]:
    """Compute effective zone, confidence, trend, baseline, and signals."""
    ordered = sorted(readings, key=lambda r: r.timestamp)
    latest = ordered[-1]
    boundaries = resolve_boundaries(machine, class_spec)
    zone_res = effective_zone(ordered, boundaries, now)
    trend = compute_trend(ordered, boundaries, now=now)
    baseline = compute_baseline(ordered, machine, boundaries)
    interval = class_spec.service_interval_hours
    meter = zone_res.source_meter
    use_meter = zone_res.held_by is not None and meter is not None
    primary_r = meter if (zone_res.held_by is not None and meter is not None) else latest
    signals = build_signals(primary_r, machine, zone_res.zone, interval, baseline)
    extra_r = (latest if use_meter else meter) if meter is not None else None
    extra_sig = (
        build_signals(extra_r, machine, zone_res.zone, interval, baseline)
        if extra_r is not None
        else None
    )
    return zone_res, extra_sig, trend, baseline, signals


def _apply_evidence(
    zone_res: EffectiveZoneResult,
    extra_sig: Signals | None,
    trend: TrendResult,
    sig: Signals,
    rules: Sequence[RuleSpec],
) -> tuple[tuple[FiredFault, ...], int, VerdictDecision]:
    """Evaluate faults, health, and verdict, retaining prior meter fault evidence if present."""
    faults = detect_faults(sig, rules)
    health = compute_health(sig, trend)
    dec = determine_verdict(sig, trend, faults, health, zone_res.confidence)
    if extra_sig is None:
        return faults, health, dec
    faults = _merge_faults(faults, detect_faults(extra_sig, rules))
    if zone_res.held_by is None:
        health = min(health, compute_health(extra_sig, trend))
        m_dec = determine_verdict(extra_sig, trend, faults, health, Confidence.HIGH)
        if _VERDICT_ORDER[m_dec.verdict] > _VERDICT_ORDER[dec.verdict]:
            dec = VerdictDecision(m_dec.verdict, dec.hint)
    return faults, health, dec


def assess_machine(
    machine: Machine,
    readings: Sequence[Reading],
    class_spec: MachineClassSpec,
    fault_specs: Sequence[RuleSpec] | Mapping[str, RuleSpec] = (),
    now: datetime | None = None,
) -> Assessment:
    """Run the full deterministic assessment pipeline for a machine."""
    if not readings:
        raise InvalidInputError(f"Machine '{machine.name}' has no readings to assess.")
    zone_res, extra_sig, trend, base, sig = _prepare_context(machine, readings, class_spec, now)
    rules = tuple(fault_specs.values()) if isinstance(fault_specs, Mapping) else tuple(fault_specs)
    faults, health, dec = _apply_evidence(zone_res, extra_sig, trend, sig, rules)
    risk = compute_risk(health, machine.criticality)
    return Assessment(
        machine,
        zone_res.zone,
        zone_res.confidence,
        trend,
        sig,
        faults,
        health,
        dec.verdict,
        risk,
        base,
        dec.hint,
        zone_res.held_by,
    )


def sort_assessments(assessments: Sequence[Assessment]) -> tuple[Assessment, ...]:
    """Sort assessments by priority desc, days_to_next asc (None last), then name."""
    return tuple(
        sorted(
            assessments,
            key=lambda a: (
                -a.risk.priority,
                a.trend.days_to_next_zone is None,
                a.trend.days_to_next_zone if a.trend.days_to_next_zone is not None else 0,
                a.machine.name.lower(),
            ),
        )
    )
