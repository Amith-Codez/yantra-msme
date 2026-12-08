"""Plain-language machine verdict classification."""

from collections.abc import Sequence
from dataclasses import dataclass

from app.domain.constants import HEALTH_STOP_THRESHOLD, TREND_FIX_DAYS
from app.domain.faults import FiredFault, Signals
from app.domain.models import Confidence, SeverityFlag, Verdict, Zone
from app.domain.trend import TrendResult, TrendStatus

LOW_CONFIDENCE_HINT = "Quick Check estimate — verify with a vibration or temperature meter."


@dataclass(frozen=True)
class VerdictDecision:
    """Action verdict with optional confidence hint."""

    verdict: Verdict
    hint: str | None = None


def determine_verdict(
    signals: Signals,
    trend: TrendResult,
    faults: Sequence[FiredFault],
    health: int,
    confidence: Confidence,
) -> VerdictDecision:
    """Classify overall machine verdict from signals, trend, faults, and health."""
    hint = LOW_CONFIDENCE_HINT if confidence == Confidence.LOW else None
    has_bearing = any(f.fault_id == "bearing_failure" for f in faults)
    if signals.breakdown or signals.zone == Zone.D or health < HEALTH_STOP_THRESHOLD or has_bearing:
        return VerdictDecision(verdict=Verdict.STOP_NOW, hint=hint)

    days = trend.days_to_next_zone
    has_critical = SeverityFlag.CRITICAL in (signals.temp_status, signals.current_status)
    if signals.zone == Zone.C or (days is not None and days <= TREND_FIX_DAYS) or has_critical:
        return VerdictDecision(verdict=Verdict.FIX_THIS_WEEK, hint=hint)

    has_warn = SeverityFlag.WARN in (signals.temp_status, signals.current_status)
    if (
        (signals.zone == Zone.B and trend.status == TrendStatus.WORSENING)
        or has_warn
        or len(faults) > 0
        or signals.changed_from_baseline
        or signals.temp_above_baseline
    ):
        return VerdictDecision(verdict=Verdict.WATCH, hint=hint)

    return VerdictDecision(verdict=Verdict.HEALTHY, hint=hint)
