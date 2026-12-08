"""AI adapter facade functions with safety validation, caching, and template fallback."""

import logging
from collections.abc import Sequence

from app.adapters.ai.cache import TTLLRUCache, make_cache_key
from app.adapters.ai.client import TextModel
from app.adapters.ai.parser import (
    PolishedWorkOrderSchema,
    VoiceEnrichmentSchema,
    validate_polished_workorder,
    validate_voice_enrichment,
)
from app.adapters.ai.prompts import (
    VOICE_SYSTEM_PROMPT,
    WORKORDER_SYSTEM_PROMPT,
    build_voice_prompt,
    build_workorder_prompt,
)
from app.domain.models import Language
from app.domain.voice_parse import VoiceSuggestion, parse_voice
from app.domain.workorder import WorkOrderDraft, WorkOrderStep

logger = logging.getLogger(__name__)


def provider_of(model: TextModel) -> str:
    """Name of the provider that answered last (FallbackModel), else 'gemini'."""
    return str(getattr(model, "last_provider", "gemini"))


async def polish_workorder(
    draft: WorkOrderDraft,
    lang: Language,
    model: TextModel,
    cache: TTLLRUCache[tuple[WorkOrderStep, ...]],
) -> tuple[WorkOrderDraft, str]:
    """Optionally polish work-order step phrasing; fall back safely to template draft."""
    if not model.is_configured:
        return draft, "template"

    key = make_cache_key("workorder", lang.value, [(s.id, s.text) for s in draft.steps])
    if (cached := cache.get(key)) is not None:
        return _with_steps(draft, cached), provider_of(model)

    prompt = build_workorder_prompt(draft, lang)
    try:
        raw = await model.generate_json(WORKORDER_SYSTEM_PROMPT, prompt, PolishedWorkOrderSchema)
    except Exception as exc:
        logger.warning("AI workorder polish fallback: %s", type(exc).__name__)
        return draft, "template"

    validated = validate_polished_workorder(raw, draft)
    if validated is None:
        logger.warning("AI workorder polish rejected by safety-step validator.")
        return draft, "template"

    cache.set(key, validated)
    return _with_steps(draft, validated), provider_of(model)


def _with_steps(draft: WorkOrderDraft, steps: tuple[WorkOrderStep, ...]) -> WorkOrderDraft:
    """Clone WorkOrderDraft with polished step text."""
    return WorkOrderDraft(
        machine_id=draft.machine_id,
        machine_name=draft.machine_name,
        lang=draft.lang,
        steps=steps,
        est_hours=draft.est_hours,
        parts=draft.parts,
    )


def _merge_voice(
    det: VoiceSuggestion, enriched: VoiceEnrichmentSchema, fleet_names: Sequence[str]
) -> VoiceSuggestion:
    """Fill only fields that the deterministic parser left empty."""
    matched_name = det.machine_name
    if matched_name is None and enriched.machine_name is not None:
        for name in fleet_names:
            if name.lower() == enriched.machine_name.strip().lower():
                matched_name = name
                break
    return VoiceSuggestion(
        machine_name=matched_name,
        sound=det.sound if det.sound is not None else enriched.sound,
        heat=det.heat if det.heat is not None else enriched.heat,
        shaking=det.shaking if det.shaking is not None else enriched.shaking,
        leak_or_smell=det.leak_or_smell
        if det.leak_or_smell is not None
        else enriched.leak_or_smell,
        breakdown=det.breakdown if det.breakdown is not None else enriched.breakdown,
        vibration_rms=det.vibration_rms
        if det.vibration_rms is not None
        else enriched.vibration_rms,
        bearing_temp_c=(
            det.bearing_temp_c if det.bearing_temp_c is not None else enriched.bearing_temp_c
        ),
        current_a=det.current_a if det.current_a is not None else enriched.current_a,
        unparsed_text=det.unparsed_text,
    )


async def parse_voice_ai(
    text: str,
    fleet_names: Sequence[str],
    lang: Language,
    model: TextModel,
    cache: TTLLRUCache[VoiceEnrichmentSchema],
) -> tuple[VoiceSuggestion, str]:
    """Run deterministic voice parser then optionally enrich empty fields via the AI chain."""
    det = parse_voice(text, fleet_names)
    if not model.is_configured or not text.strip():
        return det, "template"

    key = make_cache_key("voice", lang.value, text, list(fleet_names))
    if (cached := cache.get(key)) is not None:
        return _merge_voice(det, cached, fleet_names), provider_of(model)

    prompt = build_voice_prompt(text, fleet_names, lang)
    try:
        raw = await model.generate_json(VOICE_SYSTEM_PROMPT, prompt, VoiceEnrichmentSchema)
    except Exception as exc:
        logger.warning("AI voice enrichment fallback: %s", type(exc).__name__)
        return det, "template"

    validated = validate_voice_enrichment(raw)
    if validated is None:
        logger.warning("AI voice enrichment rejected by schema validator.")
        return det, "template"

    cache.set(key, validated)
    return _merge_voice(det, validated, fleet_names), provider_of(model)
