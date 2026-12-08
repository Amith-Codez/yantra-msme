"""Health check endpoint."""

from typing import Annotated

from fastapi import APIRouter, Depends

from app.adapters.ai.client import TextModel
from app.api._responses import HealthResponse
from app.api.deps import get_app_settings, get_text_model
from app.config import Settings

router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health", response_model=HealthResponse)
async def health_check(
    settings: Annotated[Settings, Depends(get_app_settings)],
    model: Annotated[TextModel, Depends(get_text_model)],
) -> HealthResponse:
    """Return service status, active AI mode ('gemini' or 'template'), and version."""
    ai_mode = "gemini" if model.is_configured else "template"
    return HealthResponse(status="ok", ai=ai_mode, version=settings.app_version)
