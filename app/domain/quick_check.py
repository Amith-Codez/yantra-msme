"""Tool-free Quick Check sensory mapping, latest-reading zone resolution, and meter hold."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta

from app.domain.constants import (
    MEASURED_EVIDENCE_HOLD_DAYS,
    QC_SEVERITY_A,
    QC_SEVERITY_B,
    QC_SEVERITY_C,
    QC_SEVERITY_D,
    SECONDS_PER_DAY,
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
    Zone,
    ZoneBoundaries,
)
from app.domain.zones import classify_vibration, zone_rank


@dataclass(frozen=True)
class QuickCheckResult:
    """Mapped severity and low-confidence zone equivalent from a Quick Check."""

    severity: int
    zone: Zone
    confidence: Confidence = Confidence.LOW


@dataclass(frozen=True)
class HeldMeasurement:
    """Recent meter measurement holding a worse zone when a Quick Check cannot clear it."""

    zone: Zone
    vibration_rms: float
    measured_at: datetime
    days_ago: int


@dataclass(frozen=True)
class EffectiveZoneResult:
    """Resolved effective zone, confidence, and optional prior meter hold metadata."""

    zone: Zone
    confidence: Confidence
    held_by: HeldMeasurement | None = None
    source_meter: Reading | None = None


def assess_quick_check(qc: QuickCheckInput) -> QuickCheckResult:
    """Map sensory Quick Check answers to severity 0-3 and zone A-D."""
    is_d = (qc.sound == SoundLevel.GRINDING and qc.heat == HeatLevel.TOO_HOT) or (
        qc.shaking == ShakingLevel.SEVERE
    )
    if is_d:
        return QuickCheckResult(severity=QC_SEVERITY_D, zone=Zone.D)

    is_c = (
        qc.sound == SoundLevel.GRINDING
        or qc.heat == HeatLevel.TOO_HOT
        or qc.shaking == ShakingLevel.MORE
        or qc.leak_or_smell
    )
    if is_c:
        return QuickCheckResult(severity=QC_SEVERITY_C, zone=Zone.C)

    is_b = qc.sound == SoundLevel.UNUSUAL or qc.heat == HeatLevel.WARM
    if is_b:
        return QuickCheckResult(severity=QC_SEVERITY_B, zone=Zone.B)

    return QuickCheckResult(severity=QC_SEVERITY_A, zone=Zone.A)


def resolve_latest_zone(latest: Reading, boundaries: ZoneBoundaries) -> tuple[Zone, Confidence]:
    """Determine current zone and confidence from the latest reading."""
    if latest.breakdown or latest.mode == ReadingMode.BREAKDOWN:
        confidence = Confidence.LOW if latest.mode == ReadingMode.QUICK_CHECK else Confidence.HIGH
        return Zone.D, confidence
    if latest.mode == ReadingMode.METER:
        if latest.vibration_rms is None:
            raise InvalidInputError("Meter reading requires vibration_rms.")
        return classify_vibration(latest.vibration_rms, boundaries), Confidence.HIGH
    if latest.quick_check is None:
        raise InvalidInputError("Quick Check reading requires quick_check inputs.")
    result = assess_quick_check(latest.quick_check)
    return result.zone, result.confidence


def effective_zone(
    readings: Sequence[Reading],
    boundaries: ZoneBoundaries,
    now: datetime | None = None,
) -> EffectiveZoneResult:
    """Resolve effective zone, holding worse prior meter evidence against Quick Checks.

    A low-confidence Quick Check can escalate severity, but cannot clear a worse
    meter measurement recorded within MEASURED_EVIDENCE_HOLD_DAYS before it.
    """
    ordered = sorted(readings, key=lambda r: r.timestamp)
    latest = ordered[-1]
    qc_zone, qc_conf = resolve_latest_zone(latest, boundaries)
    if latest.mode != ReadingMode.QUICK_CHECK or latest.breakdown:
        return EffectiveZoneResult(qc_zone, qc_conf)
    anchor = now if now is not None else latest.timestamp
    cutoff = anchor - timedelta(days=MEASURED_EVIDENCE_HOLD_DAYS)
    meters = [
        r
        for r in ordered[:-1]
        if r.mode == ReadingMode.METER
        and r.vibration_rms is not None
        and cutoff <= r.timestamp <= anchor
    ]
    if not meters:
        return EffectiveZoneResult(qc_zone, qc_conf)
    ref = meters[-1]
    meter_zone, _ = resolve_latest_zone(ref, boundaries)
    m_rank, q_rank = zone_rank(meter_zone), zone_rank(qc_zone)
    if m_rank > q_rank:
        days = max(0, int((anchor - ref.timestamp).total_seconds() // SECONDS_PER_DAY))
        vib = round(float(ref.vibration_rms or 0.0), 2)
        held = HeldMeasurement(meter_zone, vib, ref.timestamp, days)
        return EffectiveZoneResult(meter_zone, Confidence.HIGH, held, ref)
    tie_meter = ref if m_rank == q_rank and m_rank > 0 else None
    return EffectiveZoneResult(qc_zone, qc_conf, None, tie_meter)
