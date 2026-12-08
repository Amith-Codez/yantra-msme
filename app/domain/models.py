"""Core immutable domain models, shared enums, and exception types."""

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum


class DomainError(Exception):
    """Base exception for all Yantra domain and validation errors."""

    def __init__(self, code: str, message: str) -> None:
        """Initialize a DomainError with machine-readable code and message."""
        super().__init__(message)
        self.code = code
        self.message = message


class InvalidInputError(DomainError):
    """Raised when domain inputs violate invariants or required fields."""

    def __init__(self, message: str) -> None:
        """Initialize an InvalidInputError."""
        super().__init__(code="invalid_input", message=message)


class DataLoadError(DomainError):
    """Raised when knowledge-base JSON files fail to load or validate."""

    def __init__(self, message: str) -> None:
        """Initialize a DataLoadError."""
        super().__init__(code="data_load_error", message=message)


class Zone(StrEnum):
    """ISO 10816 / 20816 vibration severity zone."""

    A = "A"
    B = "B"
    C = "C"
    D = "D"


class Verdict(StrEnum):
    """Plain-language machine action verdict."""

    HEALTHY = "HEALTHY"
    WATCH = "WATCH"
    FIX_THIS_WEEK = "FIX_THIS_WEEK"
    STOP_NOW = "STOP_NOW"


class Confidence(StrEnum):
    """Assessment confidence based on input modality."""

    HIGH = "high"
    LOW = "low"


class Language(StrEnum):
    """Supported UI and work-order languages."""

    EN = "en"
    HI = "hi"
    MR = "mr"


class ReadingMode(StrEnum):
    """Check-in mode for a machine reading."""

    QUICK_CHECK = "quick_check"
    METER = "meter"
    BREAKDOWN = "breakdown"


class SoundLevel(StrEnum):
    """Quick Check sound observation."""

    NORMAL = "normal"
    UNUSUAL = "unusual"
    GRINDING = "grinding"


class HeatLevel(StrEnum):
    """Quick Check hand-heat observation."""

    COOL = "cool"
    WARM = "warm"
    TOO_HOT = "too_hot"


class ShakingLevel(StrEnum):
    """Quick Check vibration-by-hand observation."""

    NORMAL = "normal"
    MORE = "more"
    SEVERE = "severe"


class SeverityFlag(StrEnum):
    """Threshold severity level for temperature and current signals."""

    NORMAL = "normal"
    WARN = "warn"
    CRITICAL = "critical"


@dataclass(frozen=True)
class LocalizedText:
    """Text localized into English, Hindi, and Marathi."""

    en: str
    hi: str
    mr: str

    def for_lang(self, lang: Language) -> str:
        """Return text in the requested language."""
        mapping = {Language.EN: self.en, Language.HI: self.hi, Language.MR: self.mr}
        return mapping[lang]


@dataclass(frozen=True)
class ZoneBoundaries:
    """ISO vibration RMS boundaries (mm/s) between zones A/B, B/C, and C/D."""

    ab: float
    bc: float
    cd: float


@dataclass(frozen=True)
class MachineClassSpec:
    """Standard machine class specification from knowledge base."""

    id: str
    label: LocalizedText
    source_note: str
    boundaries: ZoneBoundaries
    service_interval_hours: int


@dataclass(frozen=True)
class Criticality:
    """Business criticality attributes for risk scoring."""

    bottleneck: bool = False
    has_standby: bool = True
    downtime_cost_per_hour: float = 0.0


@dataclass(frozen=True)
class DriftProfile:
    """Daily drift rates used by the demo +7-day simulator."""

    vibration_per_day: float = 0.0
    bearing_temp_per_day: float = 0.0
    current_per_day: float = 0.0
    hours_per_day: float = 0.0


@dataclass(frozen=True)
class QuickCheckInput:
    """Sensory answers from a tool-free Quick Check."""

    sound: SoundLevel = SoundLevel.NORMAL
    heat: HeatLevel = HeatLevel.COOL
    shaking: ShakingLevel = ShakingLevel.NORMAL
    leak_or_smell: bool = False


@dataclass(frozen=True)
class Reading:
    """Single dated observation for a machine."""

    timestamp: datetime
    mode: ReadingMode
    vibration_rms: float | None = None
    bearing_temp_c: float | None = None
    ambient_temp_c: float | None = None
    current_a: float | None = None
    hours_since_service: float | None = None
    quick_check: QuickCheckInput | None = None
    breakdown: bool = False
    note: str = ""


@dataclass(frozen=True)
class Machine:
    """Machine configuration and criticality metadata."""

    id: str
    name: str
    machine_class: str
    rated_current_a: float
    criticality: Criticality = field(default_factory=Criticality)
    service_interval_hours: int | None = None
    drift: DriftProfile | None = None
    custom_limits: ZoneBoundaries | None = None
    baseline_vibration_rms: float | None = None
    baseline_temp_rise_c: float | None = None
