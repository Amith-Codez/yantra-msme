"""Voice check-in parsing endpoint."""

from typing import Annotated

from fastapi import APIRouter, Depends

from app.api._responses_plan import VoiceSuggestionResponse, to_voice_response
from app.api.deps import get_voice_parser
from app.api.schemas import ParseVoiceRequest
from app.services._protocols import VoiceParserAIProtocol
from app.services.voice_service import parse_voice_checkin

router = APIRouter(prefix="/api", tags=["voice"])


@router.post("/parse-voice", response_model=VoiceSuggestionResponse)
async def parse_voice_endpoint(
    payload: ParseVoiceRequest,
    parser: Annotated[VoiceParserAIProtocol, Depends(get_voice_parser)],
) -> VoiceSuggestionResponse:
    """Parse spoken EN/HI/MR text into form-field suggestions."""
    result = await parse_voice_checkin(
        payload.text, payload.fleet_names, lang=payload.lang, parser=parser
    )
    return to_voice_response(result)
