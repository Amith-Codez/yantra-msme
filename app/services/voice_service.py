"""Voice check-in parsing service."""

from collections.abc import Sequence
from dataclasses import dataclass

from app.domain.constants import MAX_NOTE_LENGTH
from app.domain.models import Language
from app.domain.voice_parse import VoiceSuggestion
from app.security.sanitize import sanitize_text
from app.services._protocols import VoiceParserAIProtocol


@dataclass(frozen=True)
class VoiceResult:
    """Voice parse suggestion paired with source ('gemini' or 'template')."""

    suggestion: VoiceSuggestion
    source: str


async def parse_voice_checkin(
    text: str,
    fleet_names: Sequence[str],
    lang: Language,
    parser: VoiceParserAIProtocol,
) -> VoiceResult:
    """Sanitize spoken text and run deterministic + optional AI enrichment."""
    clean_text = sanitize_text(text, max_length=MAX_NOTE_LENGTH)
    clean_fleet = [sanitize_text(name, max_length=80) for name in fleet_names if name.strip()]
    suggestion, source = await parser(clean_text, clean_fleet, lang)
    return VoiceResult(suggestion=suggestion, source=source)
