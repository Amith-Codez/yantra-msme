"""Unit tests for localized work-order builder and multilingual voice parser."""

import pytest
from app.adapters.data_loader import load_knowledge_base
from app.domain.faults import FaultEvidence, FiredFault
from app.domain.models import HeatLevel, Language, Machine, ShakingLevel, SoundLevel
from app.domain.voice_parse import parse_voice
from app.domain.workorder import StepKind, build_workorder


def test_workorder_order_deduplication_and_languages() -> None:
    """Work order starts with S1-S4, deduplicates checks/tasks/parts, ends with C1-C2."""
    kb = load_knowledge_base()
    machine = Machine("m1", "CNC Lathe 1", "medium_rigid", 20.0)
    faults = (
        FiredFault("lubrication", (FaultEvidence("zone", "C", "C"),)),
        FiredFault("lubrication", (FaultEvidence("zone", "C", "C"),)),
        FiredFault("service_due", (FaultEvidence("hours_since_service", 2100, 2000),)),
    )
    for lang in (Language.EN, Language.HI, Language.MR):
        wo = build_workorder(machine, faults, kb.faults, kb.safety, lang=lang)
        assert [s.id for s in wo.steps[:4]] == ["S1", "S2", "S3", "S4"]
        assert all(s.kind == StepKind.SAFETY for s in wo.steps[:4])
        assert [s.id for s in wo.steps[-2:]] == ["C1", "C2"]
        assert all(s.kind == StepKind.CLOSING for s in wo.steps[-2:])
        assert wo.est_hours == 3.0
        assert len([s for s in wo.steps if s.kind == StepKind.TASK]) == 2


@pytest.mark.parametrize(
    (
        "utterance",
        "expected_heat",
        "expected_sound",
        "expected_vib",
        "expected_temp",
        "expected_amp",
    ),
    [
        (
            "CNC Lathe 1 bahut garam hai 2.8 mm 65 degree 18 amp",
            HeatLevel.TOO_HOT,
            None,
            2.8,
            65.0,
            18.0,
        ),
        ("VMC 1 घरघर आवाज येतोय", None, SoundLevel.GRINDING, None, None, None),
        ("Grinding Machine गरम आणि आवाज", HeatLevel.WARM, SoundLevel.UNUSUAL, None, None, None),
    ],
)
def test_voice_parse_multilingual_phrases_and_numbers(
    utterance: str,
    expected_heat: HeatLevel | None,
    expected_sound: SoundLevel | None,
    expected_vib: float | None,
    expected_temp: float | None,
    expected_amp: float | None,
) -> None:
    """Voice parser extracts EN/HI/MR keywords, numeric measurements, and machine names."""
    fleet = ["CNC Lathe 1", "VMC 1", "Grinding Machine"]
    res = parse_voice(utterance, fleet)
    assert res.machine_name is not None
    assert res.heat == expected_heat
    assert res.sound == expected_sound
    assert res.vibration_rms == expected_vib
    assert res.bearing_temp_c == expected_temp
    assert res.current_a == expected_amp


def test_voice_parse_shaking_leak_breakdown_fuzzy_and_garbage() -> None:
    """Voice parser handles shaking, leak, breakdown, fuzzy names, and garbage."""
    fleet = ["Hydraulic Press", "Coolant Pump"]
    res_mr = parse_voice("Hydralic Pres बंद पडली खूप कंपन गळती", fleet)
    assert res_mr.machine_name == "Hydraulic Press"
    assert res_mr.breakdown is True
    assert res_mr.shaking == ShakingLevel.SEVERE
    assert res_mr.leak_or_smell is True

    res_bad = parse_voice("999 mm/s xyzzy unknown blabla", fleet)
    assert res_bad.vibration_rms is None
    assert res_bad.machine_name is None
    assert "xyzzy" in res_bad.unparsed_text
