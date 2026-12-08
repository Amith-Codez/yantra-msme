"""Pydantic v2 validation schemas for knowledge-base JSON files."""

from datetime import datetime
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.adapters._rule_schemas import RuleGroupSchema
from app.domain.constants import MAX_VIBRATION_LIMIT
from app.domain.models import LocalizedText, ReadingMode, ZoneBoundaries


class LocalizedSchema(BaseModel):
    """Localized en/hi/mr text schema."""

    model_config = ConfigDict(extra="forbid")
    en: str = Field(min_length=1)
    hi: str = Field(min_length=1)
    mr: str = Field(min_length=1)

    def to_domain(self) -> LocalizedText:
        """Convert to immutable domain LocalizedText."""
        return LocalizedText(en=self.en, hi=self.hi, mr=self.mr)


class MachineClassSchema(BaseModel):
    """Machine class JSON schema."""

    model_config = ConfigDict(extra="forbid")
    id: str = Field(min_length=1)
    label: LocalizedSchema
    source_note: str = Field(min_length=1)
    ab: float = Field(gt=0)
    bc: float = Field(gt=0)
    cd: float = Field(gt=0)
    service_interval_hours: int = Field(gt=0)


class FaultTaskSchema(BaseModel):
    """Fault remediation task JSON schema."""

    model_config = ConfigDict(extra="forbid")
    id: str = Field(min_length=1)
    title: LocalizedSchema
    est_hours: float = Field(gt=0)
    parts: list[str]


class FaultSchema(BaseModel):
    """Fault definition JSON schema."""

    model_config = ConfigDict(extra="forbid")
    id: str = Field(min_length=1)
    cause: LocalizedSchema
    checks: list[LocalizedSchema] = Field(min_length=1)
    task: FaultTaskSchema
    when: RuleGroupSchema


class SafetyStepSchema(BaseModel):
    """Safety or closing step JSON schema."""

    model_config = ConfigDict(extra="forbid")
    id: str = Field(min_length=1)
    text: LocalizedSchema


class SafetySchema(BaseModel):
    """Safety protocol JSON schema."""

    model_config = ConfigDict(extra="forbid")
    safety_steps: list[SafetyStepSchema] = Field(min_length=4, max_length=4)
    closing_steps: list[SafetyStepSchema] = Field(min_length=2, max_length=2)


class CriticalitySchema(BaseModel):
    """Machine criticality JSON schema."""

    model_config = ConfigDict(extra="forbid")
    bottleneck: bool = False
    has_standby: bool = True
    downtime_cost_per_hour: float = Field(ge=0)


class DriftSchema(BaseModel):
    """Simulation drift JSON schema."""

    model_config = ConfigDict(extra="forbid")
    vibration_per_day: float = 0.0
    bearing_temp_per_day: float = 0.0
    current_per_day: float = 0.0
    hours_per_day: float = 0.0


class CustomLimitsSchema(BaseModel):
    """Custom vibration zone overrides validated 0 < ab < bc < cd <= 50."""

    model_config = ConfigDict(extra="forbid")
    ab: float = Field(gt=0, le=MAX_VIBRATION_LIMIT)
    bc: float = Field(gt=0, le=MAX_VIBRATION_LIMIT)
    cd: float = Field(gt=0, le=MAX_VIBRATION_LIMIT)

    @model_validator(mode="after")
    def check_order(self) -> Self:
        """Ensure strictly increasing limits."""
        if not (0 < self.ab < self.bc < self.cd <= MAX_VIBRATION_LIMIT):
            raise ValueError("custom_limits must satisfy 0 < ab < bc < cd <= 50.")
        return self

    def to_domain(self) -> ZoneBoundaries:
        """Convert to domain ZoneBoundaries."""
        return ZoneBoundaries(ab=self.ab, bc=self.bc, cd=self.cd)


class ReadingSchema(BaseModel):
    """Sample reading JSON schema."""

    model_config = ConfigDict(extra="forbid")
    timestamp: datetime
    mode: ReadingMode
    vibration_rms: float | None = Field(default=None, ge=0, le=50)
    bearing_temp_c: float | None = Field(default=None, ge=-10, le=150)
    ambient_temp_c: float | None = Field(default=None, ge=-10, le=60)
    current_a: float | None = Field(default=None, ge=0, le=2000)
    hours_since_service: float | None = Field(default=None, ge=0, le=100000)
    breakdown: bool = False
    note: str = Field(default="", max_length=300)


class SampleMachineSchema(BaseModel):
    """Sample machine JSON schema."""

    model_config = ConfigDict(extra="forbid")
    id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    machine_class: str = Field(min_length=1)
    rated_current_a: float = Field(gt=0)
    criticality: CriticalitySchema
    drift: DriftSchema
    custom_limits: CustomLimitsSchema | None = None
    readings: list[ReadingSchema] = Field(min_length=1)
