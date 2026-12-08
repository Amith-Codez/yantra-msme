"""Load and validate curated JSON knowledge-base files with Pydantic v2."""

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from pydantic import ValidationError

from app.adapters._data_schemas import (
    FaultSchema,
    MachineClassSchema,
    ReadingSchema,
    SafetySchema,
    SampleMachineSchema,
)
from app.domain.models import (
    Criticality,
    DataLoadError,
    DriftProfile,
    Machine,
    MachineClassSpec,
    QuickCheckInput,
    Reading,
    ReadingMode,
    ZoneBoundaries,
)
from app.domain.workorder import FaultSpec, FaultTaskSpec, SafetyProtocol, SafetyStepSpec

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


@dataclass(frozen=True)
class SampleMachineEntry:
    """Validated sample machine paired with its historical readings."""

    machine: Machine
    readings: tuple[Reading, ...]


@dataclass(frozen=True)
class KnowledgeBase:
    """Immutable validated knowledge-base bundle."""

    machine_classes: dict[str, MachineClassSpec]
    faults: dict[str, FaultSpec]
    safety: SafetyProtocol
    sample_fleet: tuple[SampleMachineEntry, ...]


def _read_json(path: Path) -> object:
    """Read and decode JSON from disk, raising DataLoadError on failure."""
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise DataLoadError(f"Failed to read {path.name}: {exc}") from exc


def _parse_classes(data_dir: Path) -> dict[str, MachineClassSpec]:
    """Load and validate machine_classes.json."""
    raw = _read_json(data_dir / "machine_classes.json")
    if not isinstance(raw, list):
        raise DataLoadError("machine_classes.json must contain a JSON list.")
    result: dict[str, MachineClassSpec] = {}
    for item in raw:
        parsed = MachineClassSchema.model_validate(item)
        if not (parsed.ab < parsed.bc < parsed.cd):
            raise DataLoadError(f"Invalid boundary ordering in class '{parsed.id}'.")
        result[parsed.id] = MachineClassSpec(
            id=parsed.id,
            label=parsed.label.to_domain(),
            source_note=parsed.source_note,
            boundaries=ZoneBoundaries(ab=parsed.ab, bc=parsed.bc, cd=parsed.cd),
            service_interval_hours=parsed.service_interval_hours,
        )
    return result


def _parse_faults(data_dir: Path) -> dict[str, FaultSpec]:
    """Load and validate faults.json."""
    raw = _read_json(data_dir / "faults.json")
    if not isinstance(raw, list):
        raise DataLoadError("faults.json must contain a JSON list.")
    result: dict[str, FaultSpec] = {}
    for item in raw:
        parsed = FaultSchema.model_validate(item)
        result[parsed.id] = FaultSpec(
            id=parsed.id,
            cause=parsed.cause.to_domain(),
            checks=tuple(c.to_domain() for c in parsed.checks),
            task=FaultTaskSpec(
                id=parsed.task.id,
                title=parsed.task.title.to_domain(),
                est_hours=parsed.task.est_hours,
                parts=tuple(parsed.task.parts),
            ),
            when=parsed.when.to_domain(),
        )
    return result


def _parse_safety(data_dir: Path) -> SafetyProtocol:
    """Load and validate safety.json."""
    parsed = SafetySchema.model_validate(_read_json(data_dir / "safety.json"))
    return SafetyProtocol(
        safety_steps=tuple(SafetyStepSpec(s.id, s.text.to_domain()) for s in parsed.safety_steps),
        closing_steps=tuple(SafetyStepSpec(s.id, s.text.to_domain()) for s in parsed.closing_steps),
    )


def _to_reading(item: ReadingSchema) -> Reading:
    """Convert validated reading schema into domain Reading."""
    qc = QuickCheckInput() if item.mode == ReadingMode.QUICK_CHECK else None
    return Reading(
        timestamp=item.timestamp,
        mode=item.mode,
        vibration_rms=item.vibration_rms,
        bearing_temp_c=item.bearing_temp_c,
        ambient_temp_c=item.ambient_temp_c,
        current_a=item.current_a,
        hours_since_service=item.hours_since_service,
        quick_check=qc,
        breakdown=item.breakdown,
        note=item.note,
    )


def _to_machine(parsed: SampleMachineSchema) -> Machine:
    """Convert validated SampleMachineSchema into domain Machine."""
    return Machine(
        id=parsed.id,
        name=parsed.name,
        machine_class=parsed.machine_class,
        rated_current_a=parsed.rated_current_a,
        criticality=Criticality(
            bottleneck=parsed.criticality.bottleneck,
            has_standby=parsed.criticality.has_standby,
            downtime_cost_per_hour=parsed.criticality.downtime_cost_per_hour,
        ),
        drift=DriftProfile(
            vibration_per_day=parsed.drift.vibration_per_day,
            bearing_temp_per_day=parsed.drift.bearing_temp_per_day,
            current_per_day=parsed.drift.current_per_day,
            hours_per_day=parsed.drift.hours_per_day,
        ),
        custom_limits=parsed.custom_limits.to_domain() if parsed.custom_limits else None,
    )


def _parse_sample_fleet(
    data_dir: Path, valid_classes: dict[str, MachineClassSpec]
) -> tuple[SampleMachineEntry, ...]:
    """Load and validate sample_fleet.json."""
    raw = _read_json(data_dir / "sample_fleet.json")
    if not isinstance(raw, list):
        raise DataLoadError("sample_fleet.json must contain a JSON list.")
    entries: list[SampleMachineEntry] = []
    for item in raw:
        parsed = SampleMachineSchema.model_validate(item)
        if parsed.machine_class not in valid_classes:
            raise DataLoadError(f"Unknown machine_class '{parsed.machine_class}'.")
        entries.append(
            SampleMachineEntry(_to_machine(parsed), tuple(_to_reading(r) for r in parsed.readings))
        )
    return tuple(entries)


@lru_cache(maxsize=4)
def load_knowledge_base(data_dir: Path = DATA_DIR) -> KnowledgeBase:
    """Load, validate, and cache all knowledge-base JSON files."""
    try:
        classes = _parse_classes(data_dir)
        faults = _parse_faults(data_dir)
        safety = _parse_safety(data_dir)
        fleet = _parse_sample_fleet(data_dir, classes)
    except ValidationError as exc:
        raise DataLoadError(f"Knowledge-base validation failed: {exc}") from exc
    return KnowledgeBase(
        machine_classes=classes,
        faults=faults,
        safety=safety,
        sample_fleet=fleet,
    )
