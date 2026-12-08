"""Deterministic multilingual keyword, measurement, and machine-name parser."""

import re
from collections.abc import Sequence
from dataclasses import dataclass
from difflib import SequenceMatcher

from app.domain.constants import (
    BREAKDOWN_TERMS,
    HEAT_HIGH_TERMS,
    HEAT_WARM_TERMS,
    LEAK_SMELL_TERMS,
    SHAKING_MORE_TERMS,
    SHAKING_SEVERE_TERMS,
    SOUND_GRINDING_TERMS,
    SOUND_UNUSUAL_TERMS,
    VOICE_CURRENT_MAX,
    VOICE_CURRENT_MIN,
    VOICE_FUZZY_CUTOFF,
    VOICE_TEMP_MAX,
    VOICE_TEMP_MIN,
    VOICE_VIBRATION_MAX,
    VOICE_VIBRATION_MIN,
)
from app.domain.models import HeatLevel, ShakingLevel, SoundLevel

_VIB_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(?:mm/s|mmps|mm)\b", re.IGNORECASE)
_TEMP_RE = re.compile(r"(-?\d+(?:\.\d+)?)\s*(?:°\s*c|deg(?:ree)?s?|c\b)", re.IGNORECASE)
_AMP_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(?:amperes?|amps?|a\b)", re.IGNORECASE)


@dataclass(frozen=True)
class VoiceSuggestion:
    """Structured check-in suggestions extracted from spoken text."""

    machine_name: str | None = None
    sound: SoundLevel | None = None
    heat: HeatLevel | None = None
    shaking: ShakingLevel | None = None
    leak_or_smell: bool | None = None
    breakdown: bool | None = None
    vibration_rms: float | None = None
    bearing_temp_c: float | None = None
    current_a: float | None = None
    unparsed_text: str = ""


def _strip_phrase(text: str, phrase: str) -> str:
    """Remove matched phrase cleanly and collapse whitespace."""
    pattern = re.compile(re.escape(phrase), re.IGNORECASE)
    return re.sub(r"\s+", " ", pattern.sub(" ", text)).strip()


def _match_terms(text: str, terms: tuple[str, ...]) -> tuple[bool, str]:
    """Check whether any term matches in text and return cleaned remainder."""
    lowered = text.lower()
    for term in terms:
        if term.lower() in lowered:
            return True, _strip_phrase(text, term)
    return False, text


def _match_level[T](text: str, pairs: Sequence[tuple[tuple[str, ...], T]]) -> tuple[T | None, str]:
    """Match first level from ordered (terms, enum_value) pairs."""
    for terms, value in pairs:
        found, remainder = _match_terms(text, terms)
        if found:
            return value, remainder
    return None, text


def _extract_number(
    text: str, pattern: re.Pattern[str], low: float, high: float
) -> tuple[float | None, str]:
    """Extract first numeric unit match within [low, high] and strip span."""
    match = pattern.search(text)
    if match is None:
        return None, text
    value = float(match.group(1))
    if not (low <= value <= high):
        return None, text
    cleaned = re.sub(r"\s+", " ", f"{text[: match.start()]} {text[match.end() :]}").strip()
    return value, cleaned


def _match_machine(text: str, fleet_names: Sequence[str]) -> tuple[str | None, str]:
    """Match a machine name by exact substring (case-insensitive) or fuzzy ratio."""
    lowered = text.lower()
    for name in sorted(fleet_names, key=len, reverse=True):
        if name.lower() in lowered:
            return name, _strip_phrase(text, name)

    words = text.split()
    best_name: str | None = None
    best_score = 0.0
    best_span = ""
    for name in fleet_names:
        n_words = max(1, len(name.split()))
        for idx in range(max(1, len(words) - n_words + 1)):
            chunk = " ".join(words[idx : idx + n_words])
            score = SequenceMatcher(None, name.lower(), chunk.lower()).ratio()
            if score >= VOICE_FUZZY_CUTOFF and score > best_score:
                best_score, best_name, best_span = score, name, chunk
    if best_name is not None:
        return best_name, _strip_phrase(text, best_span)
    return None, text


def _extract_sensory(
    rem: str,
) -> tuple[SoundLevel | None, HeatLevel | None, ShakingLevel | None, bool | None, bool | None, str]:
    """Extract quick-check sensory flags from normalized text."""
    sound, rem = _match_level(
        rem,
        ((SOUND_GRINDING_TERMS, SoundLevel.GRINDING), (SOUND_UNUSUAL_TERMS, SoundLevel.UNUSUAL)),
    )
    heat, rem = _match_level(
        rem, ((HEAT_HIGH_TERMS, HeatLevel.TOO_HOT), (HEAT_WARM_TERMS, HeatLevel.WARM))
    )
    shaking, rem = _match_level(
        rem, ((SHAKING_SEVERE_TERMS, ShakingLevel.SEVERE), (SHAKING_MORE_TERMS, ShakingLevel.MORE))
    )
    leak, rem = _match_terms(rem, LEAK_SMELL_TERMS)
    breakdown, rem = _match_terms(rem, BREAKDOWN_TERMS)
    return sound, heat, shaking, True if leak else None, True if breakdown else None, rem


def parse_voice(text: str, fleet_names: Sequence[str] = ()) -> VoiceSuggestion:
    """Parse spoken EN/HI/MR text into machine check-in suggestions."""
    rem = re.sub(r"\s+", " ", text).strip()
    machine_name, rem = _match_machine(rem, fleet_names)
    vib, rem = _extract_number(rem, _VIB_RE, VOICE_VIBRATION_MIN, VOICE_VIBRATION_MAX)
    temp, rem = _extract_number(rem, _TEMP_RE, VOICE_TEMP_MIN, VOICE_TEMP_MAX)
    amp, rem = _extract_number(rem, _AMP_RE, VOICE_CURRENT_MIN, VOICE_CURRENT_MAX)
    sound, heat, shaking, leak, breakdown, rem = _extract_sensory(rem)
    return VoiceSuggestion(
        machine_name=machine_name,
        sound=sound,
        heat=heat,
        shaking=shaking,
        leak_or_smell=leak,
        breakdown=breakdown,
        vibration_rms=vib,
        bearing_temp_c=temp,
        current_a=amp,
        unparsed_text=rem.strip(" ,.;:-"),
    )
