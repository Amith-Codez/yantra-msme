"""Deterministic machine health score calculation (0-100)."""

from app.domain.constants import (
    HEALTH_BASE,
    HEALTH_MAX,
    HEALTH_MIN,
    PENALTY_BASELINE_CHANGE,
    PENALTY_CURRENT_CRITICAL,
    PENALTY_CURRENT_WARN,
    PENALTY_SERVICE_OVERDUE,
    PENALTY_SOON_NEXT_ZONE,
    PENALTY_TEMP_CRITICAL,
    PENALTY_TEMP_WARN,
    PENALTY_ZONE_A,
    PENALTY_ZONE_B,
    PENALTY_ZONE_C,
    PENALTY_ZONE_D,
    TREND_URGENT_DAYS,
)
from app.domain.faults import Signals
from app.domain.models import SeverityFlag, Zone
from app.domain.trend import TrendResult

_ZONE_PENALTIES: dict[Zone, int] = {
    Zone.A: PENALTY_ZONE_A,
    Zone.B: PENALTY_ZONE_B,
    Zone.C: PENALTY_ZONE_C,
    Zone.D: PENALTY_ZONE_D,
}
_TEMP_PENALTIES: dict[SeverityFlag, int] = {
    SeverityFlag.NORMAL: 0,
    SeverityFlag.WARN: PENALTY_TEMP_WARN,
    SeverityFlag.CRITICAL: PENALTY_TEMP_CRITICAL,
}
_CURRENT_PENALTIES: dict[SeverityFlag, int] = {
    SeverityFlag.NORMAL: 0,
    SeverityFlag.WARN: PENALTY_CURRENT_WARN,
    SeverityFlag.CRITICAL: PENALTY_CURRENT_CRITICAL,
}


def compute_health(signals: Signals, trend: TrendResult) -> int:
    """Compute machine health score in [0, 100] from signals and trend."""
    if signals.breakdown:
        return HEALTH_MIN
    penalty = (
        _ZONE_PENALTIES[signals.zone]
        + _TEMP_PENALTIES[signals.temp_status]
        + _CURRENT_PENALTIES[signals.current_status]
    )
    if signals.service_overdue:
        penalty += PENALTY_SERVICE_OVERDUE
    if trend.days_to_next_zone is not None and trend.days_to_next_zone <= TREND_URGENT_DAYS:
        penalty += PENALTY_SOON_NEXT_ZONE
    if signals.changed_from_baseline:
        penalty += PENALTY_BASELINE_CHANGE
    return max(HEALTH_MIN, min(HEALTH_MAX, HEALTH_BASE - penalty))
