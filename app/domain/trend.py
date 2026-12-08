"""Least-squares vibration trend analysis over recent meter readings."""

import math
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum

from app.domain.constants import (
    SECONDS_PER_DAY,
    TREND_FLOAT_ROUND_DIGITS,
    TREND_MAX_HORIZON_DAYS,
    TREND_MAX_READINGS,
    TREND_MIN_READINGS,
    TREND_MIN_SPAN_DAYS,
    TREND_SLOPE_DECIMALS,
    TREND_STABLE_SLOPE,
    TREND_WINDOW_DAYS,
)
from app.domain.models import Reading, ReadingMode, Zone, ZoneBoundaries
from app.domain.zones import classify_vibration, next_zone_boundary


class TrendStatus(StrEnum):
    """Vibration trend regression classification."""

    INSUFFICIENT_DATA = "insufficient_data"
    STABLE = "stable"
    WORSENING = "worsening"
    BEYOND_HORIZON = "beyond_horizon"


@dataclass(frozen=True)
class TrendResult:
    """Output of vibration trend regression."""

    status: TrendStatus
    slope_per_day: float | None
    days_to_next_zone: int | None
    next_zone: Zone | None


def _select_meter_window(readings: Sequence[Reading], now: datetime | None) -> list[Reading]:
    """Return up to TREND_MAX_READINGS sorted meter readings within TREND_WINDOW_DAYS."""
    meter = [r for r in readings if r.mode == ReadingMode.METER and r.vibration_rms is not None]
    meter.sort(key=lambda r: r.timestamp)
    if not meter:
        return []
    anchor = now if now is not None else meter[-1].timestamp
    cutoff = anchor - timedelta(days=TREND_WINDOW_DAYS)
    in_window = [r for r in meter if cutoff <= r.timestamp <= anchor]
    return in_window[-TREND_MAX_READINGS:]


def _least_squares_slope(points: Sequence[tuple[float, float]]) -> float:
    """Compute ordinary least-squares slope dy/dx for (x, y) pairs."""
    n = len(points)
    mean_x = sum(x for x, _ in points) / n
    mean_y = sum(y for _, y in points) / n
    denom = sum((x - mean_x) ** 2 for x, _ in points)
    if denom == 0.0:
        return 0.0
    numer = sum((x - mean_x) * (y - mean_y) for x, y in points)
    return numer / denom


def compute_trend(
    readings: Sequence[Reading], boundaries: ZoneBoundaries, now: datetime | None = None
) -> TrendResult:
    """Compute vibration slope (mm/s per day) and days until the next zone boundary."""
    window = _select_meter_window(readings, now)
    if len(window) < TREND_MIN_READINGS:
        return TrendResult(TrendStatus.INSUFFICIENT_DATA, None, None, None)
    t0 = window[0].timestamp
    if (window[-1].timestamp - t0).total_seconds() / SECONDS_PER_DAY < TREND_MIN_SPAN_DAYS:
        return TrendResult(TrendStatus.INSUFFICIENT_DATA, None, None, None)
    points = [
        ((r.timestamp - t0).total_seconds() / SECONDS_PER_DAY, float(r.vibration_rms or 0.0))
        for r in window
    ]
    slope = _least_squares_slope(points)
    rounded = round(slope, TREND_SLOPE_DECIMALS)
    if slope <= TREND_STABLE_SLOPE:
        return TrendResult(TrendStatus.STABLE, rounded, None, None)
    latest = points[-1][1]
    next_zone, next_boundary = next_zone_boundary(
        classify_vibration(latest, boundaries), boundaries
    )
    if next_boundary is None:
        return TrendResult(TrendStatus.WORSENING, rounded, None, None)
    days = max(0, math.floor(round((next_boundary - latest) / slope, TREND_FLOAT_ROUND_DIGITS)))
    if days > TREND_MAX_HORIZON_DAYS:
        return TrendResult(TrendStatus.BEYOND_HORIZON, rounded, None, next_zone)
    return TrendResult(TrendStatus.WORSENING, rounded, days, next_zone)
