"""Strict Pydantic v2 validators for Gemini structured JSON outputs."""

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.domain.models import HeatLevel, ShakingLevel, SoundLevel
from app.domain.workorder import StepKind, WorkOrderDraft, WorkOrderStep
from app.security.sanitize import sanitize_text


class PolishedStepSchema(BaseModel):
    """Single polished work-order step returned by Gemini."""

    model_config = ConfigDict(extra="forbid")
    id: str = Field(min_length=1, max_length=16)
    text: str = Field(min_length=1, max_length=300)
    how: list[str]


class PolishedWorkOrderSchema(BaseModel):
    """Structured response schema for polished work orders."""

    model_config = ConfigDict(extra="forbid")
    steps: list[PolishedStepSchema] = Field(min_length=6)


class VoiceEnrichmentSchema(BaseModel):
    """Structured response schema for optional AI voice enrichment."""

    model_config = ConfigDict(extra="forbid")
    machine_name: str | None = Field(default=None, max_length=80)
    sound: SoundLevel | None = None
    heat: HeatLevel | None = None
    shaking: ShakingLevel | None = None
    leak_or_smell: bool | None = None
    breakdown: bool | None = None
    vibration_rms: float | None = Field(default=None, ge=0, le=50)
    bearing_temp_c: float | None = Field(default=None, ge=-10, le=150)
    current_a: float | None = Field(default=None, ge=0, le=2000)


_LOCKED_KINDS = frozenset({StepKind.SAFETY, StepKind.CLOSING})


def validate_polished_workorder(
    raw_json: str, draft: WorkOrderDraft
) -> tuple[WorkOrderStep, ...] | None:
    """Validate polished steps; reject unless all IDs (including S1-S4, C1-C2) match in order."""
    try:
        parsed = PolishedWorkOrderSchema.model_validate_json(raw_json)
    except ValidationError:
        return None
    expected_ids = [step.id for step in draft.steps]
    actual_ids = [step.id for step in parsed.steps]
    if actual_ids != expected_ids:
        return None
    polished: list[WorkOrderStep] = []
    for orig, item in zip(draft.steps, parsed.steps, strict=True):
        clean_text = sanitize_text(item.text, max_length=300)
        if not clean_text:
            return None
        how = tuple(h for h in (sanitize_text(x, max_length=200) for x in item.how[:5]) if h)
        # Safety (S1-S4) and closing (C1-C2) wording is locked; the AI only adds directions.
        text = orig.text if orig.kind in _LOCKED_KINDS else clean_text
        polished.append(WorkOrderStep(id=orig.id, kind=orig.kind, text=text, how=how))
    return tuple(polished)


def validate_voice_enrichment(raw_json: str) -> VoiceEnrichmentSchema | None:
    """Validate optional AI voice enrichment JSON against domain field ranges."""
    try:
        return VoiceEnrichmentSchema.model_validate_json(raw_json)
    except ValidationError:
        return None
