"""Property-based safety test for measured evidence hold across Quick Checks."""

from datetime import UTC, datetime, timedelta

from app.adapters.data_loader import load_knowledge_base
from app.domain.constants import MEASURED_EVIDENCE_HOLD_DAYS
from app.domain.models import (
    HeatLevel,
    Machine,
    QuickCheckInput,
    Reading,
    ReadingMode,
    ShakingLevel,
    SoundLevel,
    Verdict,
)
from app.domain.risk import assess_machine
from hypothesis import given, settings
from hypothesis import strategies as st

_ORDER: dict[Verdict, int] = {
    Verdict.HEALTHY: 0,
    Verdict.WATCH: 1,
    Verdict.FIX_THIS_WEEK: 2,
    Verdict.STOP_NOW: 3,
}


@settings(max_examples=60)
@given(
    vib=st.floats(min_value=2.8, max_value=20.0, allow_nan=False, allow_infinity=False),
    bearing=st.floats(min_value=30.0, max_value=120.0, allow_nan=False, allow_infinity=False),
    qc_input=st.builds(
        QuickCheckInput,
        sound=st.sampled_from(list(SoundLevel)),
        heat=st.sampled_from(list(HeatLevel)),
        shaking=st.sampled_from(list(ShakingLevel)),
        leak_or_smell=st.booleans(),
    ),
    gap_days=st.integers(min_value=0, max_value=MEASURED_EVIDENCE_HOLD_DAYS - 1),
)
def test_quick_check_never_weakens_recent_zone_cd_meter(
    vib: float,
    bearing: float,
    qc_input: QuickCheckInput,
    gap_days: int,
) -> None:
    """Any Quick Check following a zone C/D meter reading in-window cannot soften its verdict."""
    kb = load_knowledge_base()
    cls = kb.machine_classes["medium_rigid"]
    machine = Machine("m1", "CNC 1", "medium_rigid", 20.0)
    t0 = datetime(2026, 12, 1, 9, 0, tzinfo=UTC)
    meter = Reading(
        t0, ReadingMode.METER, vibration_rms=vib, bearing_temp_c=bearing, ambient_temp_c=30.0
    )
    qc = Reading(
        t0 + timedelta(days=gap_days, hours=1),
        ReadingMode.QUICK_CHECK,
        quick_check=qc_input,
    )
    meter_only = assess_machine(machine, [meter], cls, kb.faults)
    combined = assess_machine(machine, [meter, qc], cls, kb.faults)
    assert _ORDER[combined.verdict] >= _ORDER[meter_only.verdict]
