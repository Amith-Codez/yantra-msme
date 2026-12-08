"""Facts handed to the AI explainer, and the explanation it returns. Pure, no I/O."""

from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass

from app.domain.models import Reading
from app.domain.risk import Assessment
from app.domain.workorder import FaultSpec


@dataclass(frozen=True)
class Insight:
    """Plain-language explanation of a verdict the rules engine already decided."""

    summary: str
    reasons: tuple[str, ...]
    first_action: str


def _vib(r: Reading | None) -> float | None:
    """Latest vibration value, if the reading has one."""
    return r.vibration_rms if r is not None else None


def build_facts(
    assessment: Assessment,
    readings: Sequence[Reading],
    faults: Mapping[str, FaultSpec],
    zone_limits_mm_s: Mapping[str, float],
) -> dict[str, object]:
    """Clearly labelled facts from the rules engine; the AI may use only these."""
    latest = max(readings, key=lambda r: r.timestamp) if readings else None
    a, b, t = assessment, assessment.baseline, assessment.trend
    return {
        "verdict": a.verdict.value,
        "health_0_to_100": a.health,
        "iso_zone": a.zone.value,
        "zone_limits_mm_s": dict(zone_limits_mm_s),
        "confidence": a.confidence.value,
        "vibration_now_mm_s": _vib(latest),
        "bearing_temp_now_c": latest.bearing_temp_c if latest else None,
        "ambient_temp_now_c": latest.ambient_temp_c if latest else None,
        "motor_current_now_a": latest.current_a if latest else None,
        "rated_motor_current_a": a.machine.rated_current_a,
        "trend": t.status.value,
        "vibration_change_per_day_mm_s": t.slope_per_day,
        "days_until_next_zone": t.days_to_next_zone,
        "next_zone": t.next_zone.value if t.next_zone else None,
        "this_machine_normal_vibration_mm_s": b.baseline_vibration_rms,
        "rise_above_its_normal_mm_s": b.vibration_delta,
        "bearing_hotter_than_its_normal": b.temp_above_baseline,
        "likely_faults": [faults[f.fault_id].cause.en for f in a.faults if f.fault_id in faults],
        "readings_count": len(readings),
        "hand_check_held_by_recent_meter_reading": asdict(a.held_by_measurement)
        if a.held_by_measurement
        else None,
    }
