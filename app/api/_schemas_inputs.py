"""Input value-object schemas for machine, reading, and window payloads."""

from datetime import UTC, datetime, timedelta
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.domain.constants import MAX_NOTE_LENGTH, MAX_VIBRATION_LIMIT
from app.domain.models import (
    Criticality,
    HeatLevel,
    Machine,
    QuickCheckInput,
    Reading,
    ReadingMode,
    ShakingLevel,
    SoundLevel,
    ZoneBoundaries,
)
from app.domain.scheduler import MaintenanceWindow
from app.security.sanitize import sanitize_text

_MAX_FUTURE_SKEW = timedelta(days=1)


class CustomLimitsIn(BaseModel):
    """Per-machine custom vibration boundaries."""

    model_config = ConfigDict(extra="forbid")
    ab: float = Field(gt=0, le=MAX_VIBRATION_LIMIT)
    bc: float = Field(gt=0, le=MAX_VIBRATION_LIMIT)
    cd: float = Field(gt=0, le=MAX_VIBRATION_LIMIT)

    @model_validator(mode="after")
    def check_order(self) -> Self:
        """Validate 0 < ab < bc < cd <= 50."""
        if not (0 < self.ab < self.bc < self.cd <= MAX_VIBRATION_LIMIT):
            raise ValueError("custom_limits must satisfy 0 < ab < bc < cd <= 50.")
        return self

    def to_domain(self) -> ZoneBoundaries:
        """Convert to domain ZoneBoundaries."""
        return ZoneBoundaries(ab=self.ab, bc=self.bc, cd=self.cd)


class CriticalityIn(BaseModel):
    """Machine criticality request model."""

    model_config = ConfigDict(extra="forbid")
    bottleneck: bool = False
    has_standby: bool = True
    downtime_cost_per_hour: float = Field(default=0.0, ge=0, le=1_000_000)


class QuickCheckIn(BaseModel):
    """Tool-free Quick Check sensory answers."""

    model_config = ConfigDict(extra="forbid")
    sound: SoundLevel = SoundLevel.NORMAL
    heat: HeatLevel = HeatLevel.COOL
    shaking: ShakingLevel = ShakingLevel.NORMAL
    leak_or_smell: bool = False


class ReadingIn(BaseModel):
    """Single machine reading input with strict physical bounds."""

    model_config = ConfigDict(extra="forbid")
    timestamp: datetime
    mode: ReadingMode
    vibration_rms: float | None = Field(default=None, ge=0, le=MAX_VIBRATION_LIMIT)
    bearing_temp_c: float | None = Field(default=None, ge=-10, le=150)
    ambient_temp_c: float | None = Field(default=None, ge=-10, le=60)
    current_a: float | None = Field(default=None, ge=0, le=2000)
    hours_since_service: float | None = Field(default=None, ge=0, le=100000)
    quick_check: QuickCheckIn | None = None
    breakdown: bool = False
    note: str = Field(default="", max_length=MAX_NOTE_LENGTH)

    @field_validator("timestamp")
    @classmethod
    def check_not_future(cls, val: datetime) -> datetime:
        """Reject timestamps more than 1 day in the future."""
        ts = val if val.tzinfo is not None else val.replace(tzinfo=UTC)
        if ts > datetime.now(UTC) + _MAX_FUTURE_SKEW:
            raise ValueError("timestamp cannot be more than 1 day in the future.")
        return ts

    @field_validator("note")
    @classmethod
    def clean_note(cls, val: str) -> str:
        """Strip HTML/control characters from optional note."""
        return sanitize_text(val, max_length=MAX_NOTE_LENGTH)

    def to_domain(self) -> Reading:
        """Convert to immutable domain Reading."""
        qc = (
            QuickCheckInput(
                self.quick_check.sound,
                self.quick_check.heat,
                self.quick_check.shaking,
                self.quick_check.leak_or_smell,
            )
            if self.quick_check is not None
            else None
        )
        return Reading(
            self.timestamp,
            self.mode,
            self.vibration_rms,
            self.bearing_temp_c,
            self.ambient_temp_c,
            self.current_a,
            self.hours_since_service,
            qc,
            self.breakdown,
            self.note,
        )


class MachineIn(BaseModel):
    """Machine metadata input."""

    model_config = ConfigDict(extra="forbid")
    id: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=80)
    machine_class: str = Field(min_length=1, max_length=40)
    rated_current_a: float = Field(gt=0, le=2000)
    criticality: CriticalityIn = Field(default_factory=CriticalityIn)
    service_interval_hours: int | None = Field(default=None, gt=0, le=100000)
    custom_limits: CustomLimitsIn | None = None
    baseline_vibration_rms: float | None = Field(default=None, ge=0, le=MAX_VIBRATION_LIMIT)
    baseline_temp_rise_c: float | None = Field(default=None, ge=-50, le=150)

    def to_domain(self) -> Machine:
        """Convert to immutable domain Machine."""
        crit = Criticality(
            self.criticality.bottleneck,
            self.criticality.has_standby,
            self.criticality.downtime_cost_per_hour,
        )
        limits = self.custom_limits.to_domain() if self.custom_limits else None
        return Machine(
            self.id,
            sanitize_text(self.name, 80),
            self.machine_class,
            self.rated_current_a,
            crit,
            self.service_interval_hours,
            None,
            limits,
            self.baseline_vibration_rms,
            self.baseline_temp_rise_c,
        )


class WindowIn(BaseModel):
    """Maintenance window input."""

    model_config = ConfigDict(extra="forbid")
    id: str = Field(min_length=1, max_length=40)
    label: str = Field(min_length=1, max_length=80)
    start: datetime
    hours: float = Field(gt=0, le=24)

    def to_domain(self) -> MaintenanceWindow:
        """Convert to domain MaintenanceWindow."""
        ts = self.start if self.start.tzinfo is not None else self.start.replace(tzinfo=UTC)
        return MaintenanceWindow(self.id, sanitize_text(self.label, 80), ts, self.hours)
