"""Per-machine personal baseline calculation and ISO change detection."""

from collections.abc import Sequence
from dataclasses import dataclass
from statistics import median

from app.domain.constants import (
    BASELINE_CHANGE_BC_RATIO,
    BASELINE_SAMPLE_COUNT,
    BASELINE_TEMP_DELTA_C,
)
from app.domain.models import Machine, Reading, ReadingMode, ZoneBoundaries


@dataclass(frozen=True)
class BaselineResult:
    """Machine-specific baseline and change-detection flags."""

    baseline_vibration_rms: float | None = None
    baseline_temp_rise_c: float | None = None
    vibration_delta: float | None = None
    vibration_threshold: float | None = None
    temp_rise_delta: float | None = None
    changed_from_baseline: bool = False
    temp_above_baseline: bool = False
    evidence_note: str | None = None


def _post_service_segment(ordered: Sequence[Reading]) -> Sequence[Reading]:
    """Return readings from after the latest service reset."""
    start_idx = 0
    prev_hours: float | None = None
    for idx, reading in enumerate(ordered):
        hrs = reading.hours_since_service
        if hrs is not None and prev_hours is not None and hrs < prev_hours:
            start_idx = idx
        if hrs is not None:
            prev_hours = hrs
    return ordered[start_idx:]


def _median_first_n(values: Sequence[float]) -> float | None:
    """Return median of first BASELINE_SAMPLE_COUNT values if enough exist."""
    if len(values) < BASELINE_SAMPLE_COUNT:
        return None
    return float(median(values[:BASELINE_SAMPLE_COUNT]))


def _eval_vib_delta(
    latest: Reading | None, base_vib: float | None, threshold: float
) -> tuple[float | None, bool, str | None]:
    """Compare latest vibration reading against personal baseline."""
    if latest is None or latest.vibration_rms is None or base_vib is None:
        return None, False, None
    delta = round(latest.vibration_rms - base_vib, 4)
    changed = delta >= threshold
    note = f"up {delta:.1f} mm/s from this machine's normal" if changed else None
    return delta, changed, note


def _eval_temp_delta(latest: Reading | None, base_temp: float | None) -> tuple[float | None, bool]:
    """Compare latest temperature rise against personal baseline."""
    if (
        latest is None
        or latest.bearing_temp_c is None
        or latest.ambient_temp_c is None
        or base_temp is None
    ):
        return None, False
    delta = round((latest.bearing_temp_c - latest.ambient_temp_c) - base_temp, 2)
    return delta, delta >= BASELINE_TEMP_DELTA_C


def _resolve_bases(
    ordered: Sequence[Reading], machine: Machine
) -> tuple[float | None, float | None]:
    """Compute or return explicit baseline vibration and temperature rise."""
    meter = [r for r in _post_service_segment(ordered) if r.mode == ReadingMode.METER]
    vibs = [r.vibration_rms for r in meter if r.vibration_rms is not None]
    rises = [
        r.bearing_temp_c - r.ambient_temp_c
        for r in meter
        if r.bearing_temp_c is not None and r.ambient_temp_c is not None
    ]
    base_vib = (
        machine.baseline_vibration_rms
        if machine.baseline_vibration_rms is not None
        else _median_first_n(vibs)
    )
    base_temp = (
        machine.baseline_temp_rise_c
        if machine.baseline_temp_rise_c is not None
        else _median_first_n(rises)
    )
    return base_vib, base_temp


def compute_baseline(
    readings: Sequence[Reading],
    machine: Machine,
    boundaries: ZoneBoundaries,
) -> BaselineResult:
    """Compute personal baseline and significant-change flags for a machine."""
    ordered = sorted(readings, key=lambda r: r.timestamp)
    base_vib, base_temp = _resolve_bases(ordered, machine)
    latest = ordered[-1] if ordered else None
    threshold = round(BASELINE_CHANGE_BC_RATIO * boundaries.bc, 4)
    vib_delta, changed, note = _eval_vib_delta(latest, base_vib, threshold)
    temp_delta, temp_above = _eval_temp_delta(latest, base_temp)
    return BaselineResult(
        baseline_vibration_rms=round(base_vib, 4) if base_vib is not None else None,
        baseline_temp_rise_c=round(base_temp, 2) if base_temp is not None else None,
        vibration_delta=vib_delta,
        vibration_threshold=threshold,
        temp_rise_delta=temp_delta,
        changed_from_baseline=changed,
        temp_above_baseline=temp_above,
        evidence_note=note,
    )
