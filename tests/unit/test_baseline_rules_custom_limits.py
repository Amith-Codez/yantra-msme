"""Unit tests for personal baseline, rule engine operators, custom limits, and schema errors."""

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from app.adapters.data_loader import load_knowledge_base
from app.domain.baseline import compute_baseline
from app.domain.faults import Signals, detect_faults
from app.domain.models import (
    DataLoadError,
    InvalidInputError,
    Machine,
    Reading,
    ReadingMode,
    SeverityFlag,
    Verdict,
    Zone,
    ZoneBoundaries,
)
from app.domain.risk import assess_machine
from app.domain.rules_engine import OPERATORS, RuleCondition, RuleGroup, evaluate_rules
from app.domain.zones import resolve_boundaries, validate_boundaries

_BASE = datetime(2026, 12, 1, 9, 0, tzinfo=UTC)
_BC = ZoneBoundaries(ab=1.4, bc=2.8, cd=4.5)


def test_baseline_auto_service_reset_and_explicit_override() -> None:
    """Baseline uses median of first 3 post-service meter readings or explicit override."""
    machine = Machine("m1", "Lathe", "medium_rigid", 20.0)
    readings = [
        Reading(_BASE, ReadingMode.METER, 2.0, 60.0, 30.0, hours_since_service=1900),
        Reading(
            _BASE + timedelta(days=1), ReadingMode.METER, 0.8, 42.0, 30.0, hours_since_service=10
        ),
        Reading(
            _BASE + timedelta(days=2), ReadingMode.METER, 1.0, 44.0, 30.0, hours_since_service=24
        ),
        Reading(
            _BASE + timedelta(days=3), ReadingMode.METER, 0.9, 43.0, 30.0, hours_since_service=38
        ),
        Reading(
            _BASE + timedelta(days=4), ReadingMode.METER, 1.7, 60.0, 30.0, hours_since_service=52
        ),
    ]
    res = compute_baseline(readings, machine, _BC)
    assert res.baseline_vibration_rms == 0.9
    assert res.changed_from_baseline is True
    assert res.temp_above_baseline is True
    assert res.evidence_note == "up 0.8 mm/s from this machine's normal"

    explicit = Machine("m1", "Lathe", "medium_rigid", 20.0, baseline_vibration_rms=1.5)
    assert compute_baseline(readings, explicit, _BC).changed_from_baseline is False


def test_baseline_feeds_health_and_verdict_watch() -> None:
    """Significant change from baseline inside Zone B deducts 10 health and triggers WATCH."""
    kb = load_knowledge_base()
    machine = Machine("m1", "Lathe", "medium_rigid", 20.0)
    readings = [
        Reading(_BASE, ReadingMode.METER, 0.8, 42.0, 30.0, current_a=15.0, hours_since_service=10),
        Reading(_BASE + timedelta(days=2), ReadingMode.METER, 0.8, 42.0, 30.0, current_a=15.0),
        Reading(_BASE + timedelta(days=4), ReadingMode.METER, 0.8, 42.0, 30.0, current_a=15.0),
        Reading(_BASE + timedelta(days=6), ReadingMode.METER, 1.55, 42.0, 30.0, current_a=15.0),
    ]
    assessed = assess_machine(
        machine,
        readings,
        kb.machine_classes["medium_rigid"],
        kb.faults,
        now=_BASE + timedelta(days=6),
    )
    assert assessed.signals.changed_from_baseline is True
    assert assessed.verdict == Verdict.WATCH
    assert assessed.health == 65  # Zone B (15) + days<=14 (10) + baseline change (10)


def test_custom_limits_override_and_validation() -> None:
    """Valid custom_limits override class boundaries; invalid limits raise InvalidInputError."""
    kb = load_knowledge_base()
    cls = kb.machine_classes["medium_rigid"]
    custom = Machine(
        "m1", "Lathe", "medium_rigid", 20.0, custom_limits=ZoneBoundaries(0.5, 1.0, 2.0)
    )
    assert resolve_boundaries(custom, cls) == ZoneBoundaries(0.5, 1.0, 2.0)
    assessed = assess_machine(
        custom, [Reading(_BASE, ReadingMode.METER, vibration_rms=2.1)], cls, kb.faults, now=_BASE
    )
    assert assessed.zone == Zone.D

    with pytest.raises(InvalidInputError):
        validate_boundaries(ZoneBoundaries(2.0, 1.5, 4.0))
    with pytest.raises(InvalidInputError):
        validate_boundaries(ZoneBoundaries(1.0, 2.0, 55.0))


def test_rule_engine_all_operators() -> None:
    """Every rule engine operator evaluates deterministically."""
    assert OPERATORS["eq"](2, 2) is True
    assert OPERATORS["ne"]("a", "b") is True
    assert OPERATORS["gt"](3, 2) is True
    assert OPERATORS["gt"](True, 0) is False
    assert OPERATORS["gte"](2, 2) is True
    assert OPERATORS["lt"](1, 2) is True
    assert OPERATORS["lte"](2, 2) is True
    assert OPERATORS["in"]("warn", ("warn", "critical")) is True
    assert OPERATORS["in"]("normal", ("warn", "critical")) is False

    node = RuleGroup(
        "all", (RuleCondition("zone_rank", "gte", 2), RuleCondition("breakdown", "eq", False))
    )
    assert node.combinator == "all"
    sig = Signals(zone=Zone.C, temp_status=SeverityFlag.NORMAL, current_status=SeverityFlag.NORMAL)
    hits = detect_faults(sig, load_knowledge_base().faults.values())
    assert [h.fault_id for h in hits] == ["mechanical_looseness_misalignment_imbalance"]
    assert evaluate_rules({"zone_rank": 0}, ()) == ()


def test_invalid_rule_signal_or_operator_rejected(tmp_path: Path) -> None:
    """Unknown signal or op in faults.json raises DataLoadError at load time."""
    data_dir = Path(__file__).resolve().parents[2] / "app" / "data"
    for fname in ("machine_classes.json", "safety.json", "sample_fleet.json"):
        src = (data_dir / fname).read_text(encoding="utf-8")
        (tmp_path / fname).write_text(src, encoding="utf-8")

    faults = json.loads((data_dir / "faults.json").read_text(encoding="utf-8"))
    faults[0]["when"] = {"all": [{"signal": "unknown_sig", "op": "eq", "value": 1}]}
    (tmp_path / "faults.json").write_text(json.dumps(faults), encoding="utf-8")
    with pytest.raises(DataLoadError):
        load_knowledge_base(tmp_path)

    faults[0]["when"] = {"all": [{"signal": "zone_rank", "op": "regex", "value": "1"}]}
    (tmp_path / "faults.json").write_text(json.dumps(faults), encoding="utf-8")
    with pytest.raises(DataLoadError):
        load_knowledge_base(tmp_path)
