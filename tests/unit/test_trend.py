"""Unit tests for least-squares vibration trend analysis."""

from datetime import UTC, datetime, timedelta

from app.domain.models import QuickCheckInput, Reading, ReadingMode, Zone, ZoneBoundaries
from app.domain.trend import TrendStatus, compute_trend

_BOUNDARIES = ZoneBoundaries(ab=1.4, bc=2.8, cd=4.5)
_BASE = datetime(2026, 12, 1, 9, 0, tzinfo=UTC)


def _meter(day: int, vib: float) -> Reading:
    """Create a meter reading at _BASE + day days."""
    return Reading(timestamp=_BASE + timedelta(days=day), mode=ReadingMode.METER, vibration_rms=vib)


def test_insufficient_data_cases() -> None:
    """Need >= 3 meter readings spanning >= 2 days."""
    assert compute_trend([], _BOUNDARIES).status == TrendStatus.INSUFFICIENT_DATA
    assert (
        compute_trend([_meter(0, 1.0), _meter(3, 1.2)], _BOUNDARIES).status
        == TrendStatus.INSUFFICIENT_DATA
    )
    same_day = [
        Reading(_BASE, ReadingMode.METER, vibration_rms=1.0),
        Reading(_BASE + timedelta(hours=12), ReadingMode.METER, vibration_rms=1.2),
        Reading(_BASE + timedelta(hours=24), ReadingMode.METER, vibration_rms=1.4),
    ]
    assert compute_trend(same_day, _BOUNDARIES).status == TrendStatus.INSUFFICIENT_DATA


def test_stable_trend_flat_and_slow() -> None:
    """Slope <= 0.01 mm/s per day is classified as stable."""
    readings = [_meter(0, 1.0), _meter(5, 1.02), _meter(10, 1.04)]
    res = compute_trend(readings, _BOUNDARIES)
    assert res.status == TrendStatus.STABLE
    assert res.days_to_next_zone is None
    assert res.next_zone is None


def test_worsening_countdown_and_ignores_quick_checks() -> None:
    """Linear rise computes exact floored days_to_next_zone and ignores non-meter points."""
    readings = [
        _meter(0, 1.8),
        Reading(_BASE + timedelta(days=2), ReadingMode.QUICK_CHECK, quick_check=QuickCheckInput()),
        _meter(4, 2.2),
        _meter(8, 2.6),
    ]
    res = compute_trend(readings, _BOUNDARIES)
    assert res.status == TrendStatus.WORSENING
    assert res.slope_per_day == 0.1
    assert res.next_zone == Zone.C
    assert res.days_to_next_zone == 2


def test_beyond_horizon_and_zone_d() -> None:
    """Over 365 days returns beyond_horizon; zone D returns worsening with None countdown."""
    slow_rise = [_meter(0, 0.2), _meter(10, 0.35), _meter(20, 0.50)]
    res_horizon = compute_trend(slow_rise, ZoneBoundaries(10.0, 20.0, 30.0))
    assert res_horizon.status == TrendStatus.BEYOND_HORIZON
    assert res_horizon.days_to_next_zone is None
    assert res_horizon.next_zone == Zone.B

    zone_d = [_meter(0, 4.6), _meter(2, 5.0), _meter(4, 5.4)]
    res_d = compute_trend(zone_d, _BOUNDARIES)
    assert res_d.status == TrendStatus.WORSENING
    assert res_d.days_to_next_zone is None
    assert res_d.next_zone is None


def test_window_filters_old_readings_and_caps_at_ten() -> None:
    """Readings older than 60 days are excluded and only last 10 within window are fit."""
    old = [_meter(-70, 0.1), _meter(-65, 0.1)]
    recent = [_meter(d, 1.0) for d in range(0, 24, 2)]
    res = compute_trend([*old, *recent], _BOUNDARIES, now=_BASE + timedelta(days=22))
    assert res.status == TrendStatus.STABLE
    assert res.slope_per_day == 0.0
