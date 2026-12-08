"""Response schemas for health, machine classes, and machine assessments."""

from datetime import datetime

from pydantic import BaseModel

from app.domain.models import Confidence, Verdict, Zone
from app.domain.risk import Assessment
from app.domain.trend import TrendStatus


class HealthResponse(BaseModel):
    """Response for GET /api/health."""

    status: str
    ai: str
    version: str


class LocalizedOut(BaseModel):
    """Localized en/hi/mr text output."""

    en: str
    hi: str
    mr: str


class MachineClassOut(BaseModel):
    """Machine class definition output."""

    id: str
    label: LocalizedOut
    source_note: str
    ab: float
    bc: float
    cd: float
    service_interval_hours: int


class TrendOut(BaseModel):
    """Trend summary output."""

    status: TrendStatus
    slope_per_day: float | None
    days_to_next_zone: int | None
    next_zone: Zone | None


class EvidenceOut(BaseModel):
    """Fault evidence trigger item."""

    field: str
    value: float | str | bool
    threshold: float | str | bool


class FiredFaultOut(BaseModel):
    """Fired fault with evidence."""

    fault_id: str
    evidence: list[EvidenceOut]


class RiskOut(BaseModel):
    """Risk scoring output."""

    likelihood: float
    consequence: int
    priority: float


class BaselineOut(BaseModel):
    """Per-machine baseline summary output."""

    baseline_vibration_rms: float | None
    baseline_temp_rise_c: float | None
    vibration_delta: float | None
    changed_from_baseline: bool
    temp_above_baseline: bool


class HeldMeasurementOut(BaseModel):
    """Recent meter reading holding a worse zone when a Quick Check cannot clear it."""

    zone: Zone
    vibration_rms: float
    measured_at: datetime
    days_ago: int


class AssessmentResponse(BaseModel):
    """Response for POST /api/assess."""

    machine_id: str
    machine_name: str
    zone: Zone
    confidence: Confidence
    trend: TrendOut
    baseline: BaselineOut
    faults: list[FiredFaultOut]
    health: int
    verdict: Verdict
    risk: RiskOut
    hint: str | None
    held_by_measurement: HeldMeasurementOut | None = None
    repair_hours: float = 0.0
    why: list[str]


def _build_why_lines(a: Assessment) -> list[str]:
    """Build human-readable explanation lines for the Why? expander."""
    lines = [f"Vibration zone {a.zone.value} (confidence: {a.confidence.value})."]
    if a.held_by_measurement is not None:
        h = a.held_by_measurement
        lines.append(
            f"Hand check cannot clear a measured problem: last meter reading {h.vibration_rms} "
            f"mm/s (zone {h.zone.value}, {h.days_ago} days ago). "
            "Re-measure with a meter to confirm the fix."
        )
    if a.trend.status == TrendStatus.WORSENING and a.trend.days_to_next_zone is not None:
        lines.append(
            f"Rising trend ({a.trend.slope_per_day} mm/s/day): "
            f"~{a.trend.days_to_next_zone} days to zone {a.trend.next_zone}."
        )
    if a.baseline.evidence_note:
        lines.append(f"Baseline shift: {a.baseline.evidence_note}.")
    for fault in a.faults:
        ev = ", ".join(f"{e.field}={e.value} (limit {e.threshold})" for e in fault.evidence)
        lines.append(f"Rule '{fault.fault_id}': {ev}.")
    return lines


def _serialize_faults(a: Assessment) -> list[FiredFaultOut]:
    """Convert fired faults and evidence into API output models."""
    return [
        FiredFaultOut(
            fault_id=f.fault_id,
            evidence=[
                EvidenceOut(field=e.field, value=e.value, threshold=e.threshold) for e in f.evidence
            ],
        )
        for f in a.faults
    ]


def _serialize_baseline(a: Assessment) -> BaselineOut:
    """Serialize baseline metrics for AssessmentResponse."""
    b = a.baseline
    return BaselineOut(
        baseline_vibration_rms=b.baseline_vibration_rms,
        baseline_temp_rise_c=b.baseline_temp_rise_c,
        vibration_delta=b.vibration_delta,
        changed_from_baseline=b.changed_from_baseline,
        temp_above_baseline=b.temp_above_baseline,
    )


def to_assessment_response(a: Assessment) -> AssessmentResponse:
    """Serialize domain Assessment to AssessmentResponse."""
    trend = TrendOut(
        status=a.trend.status,
        slope_per_day=a.trend.slope_per_day,
        days_to_next_zone=a.trend.days_to_next_zone,
        next_zone=a.trend.next_zone,
    )
    risk = RiskOut(
        likelihood=a.risk.likelihood, consequence=a.risk.consequence, priority=a.risk.priority
    )
    held = (
        HeldMeasurementOut(
            zone=a.held_by_measurement.zone,
            vibration_rms=a.held_by_measurement.vibration_rms,
            measured_at=a.held_by_measurement.measured_at,
            days_ago=a.held_by_measurement.days_ago,
        )
        if a.held_by_measurement is not None
        else None
    )
    return AssessmentResponse(
        machine_id=a.machine.id,
        machine_name=a.machine.name,
        zone=a.zone,
        confidence=a.confidence,
        trend=trend,
        baseline=_serialize_baseline(a),
        faults=_serialize_faults(a),
        health=a.health,
        verdict=a.verdict,
        risk=risk,
        hint=a.hint,
        held_by_measurement=held,
        why=_build_why_lines(a),
    )
