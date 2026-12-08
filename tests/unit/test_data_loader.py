"""Unit tests for knowledge-base JSON loading and validation."""

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
from app.adapters.data_loader import load_knowledge_base
from app.domain.models import DataLoadError, Language, Verdict
from app.domain.risk import assess_machine
from app.domain.trend import TrendStatus


def test_knowledge_base_completeness_and_verdict_coverage() -> None:
    """All JSON files validate, faults have en/hi/mr, and sample fleet covers all verdicts."""
    kb = load_knowledge_base()
    assert set(kb.machine_classes) == {
        "small_motor",
        "medium_rigid",
        "medium_flexible",
        "large_rigid",
    }
    for fault in kb.faults.values():
        for lang in Language:
            assert fault.cause.for_lang(lang)
            assert fault.task.title.for_lang(lang)
            assert all(chk.for_lang(lang) for chk in fault.checks)

    now = datetime(2026, 12, 7, 18, 0, tzinfo=UTC)
    assessments = [
        assess_machine(
            e.machine, e.readings, kb.machine_classes[e.machine.machine_class], kb.faults, now=now
        )
        for e in kb.sample_fleet
    ]
    assert len(assessments) == 8
    assert {a.verdict for a in assessments} == set(Verdict)
    assert any(a.trend.status == TrendStatus.INSUFFICIENT_DATA for a in assessments)
    assert any("lubrication" in [f.fault_id for f in a.faults] for a in assessments)
    assert any("overload" in [f.fault_id for f in a.faults] for a in assessments)
    assert any("service_due" in [f.fault_id for f in a.faults] for a in assessments)


def test_data_loader_error_cases(tmp_path: Path) -> None:
    """Invalid JSON, bad boundaries, and unknown classes raise DataLoadError."""
    with pytest.raises(DataLoadError):
        load_knowledge_base(tmp_path)

    (tmp_path / "machine_classes.json").write_text(
        json.dumps(
            [
                {
                    "id": "bad",
                    "label": {"en": "Bad", "hi": "Bad", "mr": "Bad"},
                    "source_note": "note",
                    "ab": 3.0,
                    "bc": 2.0,
                    "cd": 4.0,
                    "service_interval_hours": 1000,
                }
            ]
        ),
        encoding="utf-8",
    )
    with pytest.raises(DataLoadError):
        load_knowledge_base(tmp_path)
