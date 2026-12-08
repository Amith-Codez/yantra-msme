"""Unit tests for application services with fake AI protocols."""

import asyncio
from collections.abc import Sequence
from datetime import UTC, datetime

import pytest
from app.adapters.data_loader import load_knowledge_base
from app.domain.models import InvalidInputError, Language, Machine, Reading, ReadingMode, Verdict
from app.domain.voice_parse import VoiceSuggestion, parse_voice
from app.domain.workorder import WorkOrderDraft
from app.services.assessment_service import assess_single_machine
from app.services.planning_service import build_weekly_plan
from app.services.voice_service import parse_voice_checkin
from app.services.workorder_service import create_workorder

_NOW = datetime(2026, 12, 7, 18, 0, tzinfo=UTC)


def test_assessment_and_planning_services() -> None:
    """Services validate machine class and build fleet weekly plans."""
    kb = load_knowledge_base()
    bad_machine = Machine("x", "Bad", "unknown_class", 10.0)
    with pytest.raises(InvalidInputError):
        assess_single_machine(bad_machine, [Reading(_NOW, ReadingMode.METER, 1.0)], kb)

    items = [(e.machine, e.readings) for e in kb.sample_fleet]
    plan = build_weekly_plan(items, kb, technicians=2, now=_NOW)
    assert [t.machine_name for t in plan.immediate] == ["CNC Lathe 1"]
    assert all(w.capacity_hours == w.window.hours * 2 for w in plan.windows)


def test_workorder_and_voice_services_with_fakes() -> None:
    """Workorder and voice services delegate to injected protocol callables."""
    kb = load_knowledge_base()
    entry = kb.sample_fleet[0]

    async def _fake_polisher(draft: WorkOrderDraft, lang: Language) -> tuple[WorkOrderDraft, str]:
        del lang
        return draft, "template"

    wo = asyncio.run(
        create_workorder(entry.machine, entry.readings, kb, Language.HI, _fake_polisher, now=_NOW)
    )
    assert wo.source == "template"
    assert wo.draft.lang == Language.HI
    assert wo.draft.machine_id == entry.machine.id

    async def _fake_voice(
        text: str, fleet_names: Sequence[str], lang: Language
    ) -> tuple[VoiceSuggestion, str]:
        del lang
        return parse_voice(text, fleet_names), "template"

    voice = asyncio.run(
        parse_voice_checkin("<b>VMC 1</b> bahut garam", ["VMC 1"], Language.EN, _fake_voice)
    )
    assert voice.source == "template"
    assert voice.suggestion.machine_name == "VMC 1"
    assessed = assess_single_machine(entry.machine, entry.readings, kb, now=_NOW)
    assert assessed.verdict == Verdict.STOP_NOW
