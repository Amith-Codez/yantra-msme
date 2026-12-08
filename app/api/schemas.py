"""Pydantic v2 endpoint request schemas with extra='forbid'."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.api._schemas_inputs import MachineIn, ReadingIn, WindowIn
from app.domain.constants import MAX_NOTE_LENGTH
from app.domain.models import Language


class AssessRequest(BaseModel):
    """Request body for POST /api/assess."""

    model_config = ConfigDict(extra="forbid")
    machine: MachineIn
    readings: list[ReadingIn] = Field(min_length=1, max_length=200)
    now: datetime | None = None


class MachineWithReadingsIn(BaseModel):
    """Machine paired with readings for weekly planning."""

    model_config = ConfigDict(extra="forbid")
    machine: MachineIn
    readings: list[ReadingIn] = Field(min_length=1, max_length=200)


class PlanRequest(BaseModel):
    """Request body for POST /api/plan."""

    model_config = ConfigDict(extra="forbid")
    machines: list[MachineWithReadingsIn] = Field(min_length=1, max_length=50)
    windows: list[WindowIn] | None = Field(default=None, max_length=14)
    technicians: int = Field(default=1, ge=1, le=20)
    now: datetime | None = None


class WorkOrderRequest(BaseModel):
    """Request body for POST /api/workorder."""

    model_config = ConfigDict(extra="forbid")
    machine: MachineIn
    readings: list[ReadingIn] = Field(min_length=1, max_length=200)
    lang: Language = Language.EN
    now: datetime | None = None


class ParseVoiceRequest(BaseModel):
    """Request body for POST /api/parse-voice."""

    model_config = ConfigDict(extra="forbid")
    text: str = Field(min_length=1, max_length=MAX_NOTE_LENGTH)
    lang: Language = Language.EN
    fleet_names: list[str] = Field(default_factory=list, max_length=50)
