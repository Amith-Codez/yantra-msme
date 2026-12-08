"""Greedy priority-based maintenance window scheduler."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from enum import StrEnum

from app.domain.constants import (
    DAYS_IN_WEEK,
    DEFAULT_SUNDAY_DURATION_H,
    DEFAULT_SUNDAY_HOUR,
    DEFAULT_WEDNESDAY_DURATION_H,
    DEFAULT_WEDNESDAY_HOUR,
    HOURS_ROUND_DIGITS,
    SUNDAY_WEEKDAY,
    WEDNESDAY_WEEKDAY,
)
from app.domain.models import InvalidInputError, LocalizedText, Verdict
from app.domain.risk import Assessment, sort_assessments
from app.domain.workorder import FaultSpec


class UnplacedReason(StrEnum):
    """Reason a maintenance task could not be scheduled."""

    NO_CAPACITY = "no_capacity"
    AFTER_DEADLINE = "after_deadline"


@dataclass(frozen=True)
class MaintenanceWindow:
    """Planned maintenance slot with duration in hours."""

    id: str
    label: str
    start: datetime
    hours: float


@dataclass(frozen=True)
class ScheduledTask:
    """Deduplicated maintenance task for a machine."""

    machine_id: str
    machine_name: str
    task_id: str
    title: LocalizedText
    est_hours: float
    parts: tuple[str, ...]
    verdict: Verdict


@dataclass(frozen=True)
class WindowAllocation:
    """Assigned tasks and capacity usage for a maintenance window."""

    window: MaintenanceWindow
    capacity_hours: float
    used_hours: float
    tasks: tuple[ScheduledTask, ...]


@dataclass(frozen=True)
class UnplacedTask:
    """Task that could not fit into available windows."""

    task: ScheduledTask
    reason: UnplacedReason
    extra_hours_needed: float


@dataclass(frozen=True)
class SchedulePlan:
    """Weekly maintenance schedule output."""

    immediate: tuple[ScheduledTask, ...]
    windows: tuple[WindowAllocation, ...]
    unplaced: tuple[UnplacedTask, ...]


def _next_occurrence(now: datetime, weekday: int, hour: int) -> datetime:
    """Return the next datetime at weekday and hour strictly after now."""
    days_ahead = (weekday - now.weekday()) % DAYS_IN_WEEK
    base = now.replace(hour=hour, minute=0, second=0, microsecond=0)
    candidate = base + timedelta(days=days_ahead)
    return candidate if candidate > now else candidate + timedelta(days=DAYS_IN_WEEK)


def default_windows(now: datetime) -> tuple[MaintenanceWindow, ...]:
    """Build default Sunday 08:00 (4h) and Wednesday 14:00 (2h) windows."""
    sun = _next_occurrence(now, SUNDAY_WEEKDAY, DEFAULT_SUNDAY_HOUR)
    wed = _next_occurrence(now, WEDNESDAY_WEEKDAY, DEFAULT_WEDNESDAY_HOUR)
    wins = [
        MaintenanceWindow("sun-am", "Sunday 08:00", sun, DEFAULT_SUNDAY_DURATION_H),
        MaintenanceWindow("wed-pm", "Wednesday 14:00", wed, DEFAULT_WEDNESDAY_DURATION_H),
    ]
    return tuple(sorted(wins, key=lambda w: w.start))


def _extract_tasks(
    assessment: Assessment, fault_specs: Mapping[str, FaultSpec]
) -> list[ScheduledTask]:
    """Build deduplicated tasks from an assessment's fired faults."""
    if assessment.verdict == Verdict.HEALTHY:
        return []
    seen: set[str] = set()
    tasks: list[ScheduledTask] = []
    for fired in assessment.faults:
        spec = fault_specs.get(fired.fault_id)
        if spec is None or spec.task.id in seen:
            continue
        seen.add(spec.task.id)
        t = spec.task
        tasks.append(
            ScheduledTask(
                assessment.machine.id,
                assessment.machine.name,
                t.id,
                t.title,
                t.est_hours,
                t.parts,
                assessment.verdict,
            )
        )
    return tasks


def _try_place_task(
    task: ScheduledTask,
    deadline: datetime | None,
    ordered_windows: Sequence[MaintenanceWindow],
    remaining: list[float],
    buckets: list[list[ScheduledTask]],
) -> UnplacedTask | None:
    """Place task into earliest eligible window or return UnplacedTask."""
    eligible = [
        idx for idx, win in enumerate(ordered_windows) if deadline is None or win.start <= deadline
    ]
    for idx in eligible:
        if remaining[idx] >= task.est_hours:
            remaining[idx] = round(remaining[idx] - task.est_hours, HOURS_ROUND_DIGITS)
            buckets[idx].append(task)
            return None
    if not eligible:
        return UnplacedTask(
            task, UnplacedReason.AFTER_DEADLINE, round(task.est_hours, HOURS_ROUND_DIGITS)
        )
    max_rem = max(remaining[idx] for idx in eligible)
    extra = round(max(0.0, task.est_hours - max_rem), HOURS_ROUND_DIGITS)
    return UnplacedTask(task, UnplacedReason.NO_CAPACITY, extra)


def _build_allocations(
    ordered_windows: Sequence[MaintenanceWindow],
    remaining: Sequence[float],
    buckets: Sequence[Sequence[ScheduledTask]],
    technicians: int,
) -> tuple[WindowAllocation, ...]:
    """Convert mutable tracking lists into immutable WindowAllocation objects."""
    out: list[WindowAllocation] = []
    for idx, win in enumerate(ordered_windows):
        cap = round(win.hours * technicians, HOURS_ROUND_DIGITS)
        used = round(cap - remaining[idx], HOURS_ROUND_DIGITS)
        out.append(WindowAllocation(win, cap, used, tuple(buckets[idx])))
    return tuple(out)


def schedule_maintenance(
    assessments: Sequence[Assessment],
    fault_specs: Mapping[str, FaultSpec],
    windows: Sequence[MaintenanceWindow] | None = None,
    technicians: int = 1,
    now: datetime | None = None,
) -> SchedulePlan:
    """Greedily schedule maintenance tasks across technician windows."""
    if technicians < 1:
        raise InvalidInputError(f"technicians must be >= 1, got {technicians}")
    ref_now = now or datetime.now(UTC)
    src = default_windows(ref_now) if windows is None else windows
    ordered = tuple(sorted(src, key=lambda w: w.start))
    rem = [round(w.hours * technicians, HOURS_ROUND_DIGITS) for w in ordered]
    buckets: list[list[ScheduledTask]] = [[] for _ in ordered]
    immediate: list[ScheduledTask] = []
    unplaced: list[UnplacedTask] = []
    for assessment in sort_assessments(assessments):
        tasks = _extract_tasks(assessment, fault_specs)
        if assessment.verdict == Verdict.STOP_NOW:
            immediate.extend(tasks)
        else:
            days = assessment.trend.days_to_next_zone
            deadline = ref_now + timedelta(days=days) if days is not None else None
            for task in tasks:
                if (fail := _try_place_task(task, deadline, ordered, rem, buckets)) is not None:
                    unplaced.append(fail)
    return SchedulePlan(
        tuple(immediate), _build_allocations(ordered, rem, buckets, technicians), tuple(unplaced)
    )
