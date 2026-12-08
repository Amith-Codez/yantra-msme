"""Response schemas and serializers for plan, workorder, and voice endpoints."""

from datetime import datetime

from pydantic import BaseModel

from app.api._responses import LocalizedOut
from app.domain.models import HeatLevel, Language, ShakingLevel, SoundLevel, Verdict
from app.domain.scheduler import ScheduledTask, SchedulePlan
from app.domain.workorder import StepKind
from app.services.voice_service import VoiceResult
from app.services.workorder_service import WorkOrderResult


class ScheduledTaskOut(BaseModel):
    """Task entry in immediate or window buckets."""

    machine_id: str
    machine_name: str
    task_id: str
    title: LocalizedOut
    est_hours: float
    parts: list[str]
    verdict: Verdict


class WindowAllocationOut(BaseModel):
    """Scheduled window capacity and tasks."""

    id: str
    label: str
    start: datetime
    hours: float
    capacity_hours: float
    used_hours: float
    tasks: list[ScheduledTaskOut]


class UnplacedTaskOut(BaseModel):
    """Task that could not fit into schedule windows."""

    task: ScheduledTaskOut
    reason: str
    extra_hours_needed: float


class WeeklyPlanResponse(BaseModel):
    """Response for POST /api/plan."""

    immediate: list[ScheduledTaskOut]
    windows: list[WindowAllocationOut]
    unplaced: list[UnplacedTaskOut]


class WorkOrderStepOut(BaseModel):
    """Work-order step output."""

    id: str
    kind: StepKind
    text: str
    how: list[str] = []


class WorkOrderResponse(BaseModel):
    """Response for POST /api/workorder."""

    machine_id: str
    machine_name: str
    lang: Language
    steps: list[WorkOrderStepOut]
    est_hours: float
    parts: list[str]
    source: str


class VoiceSuggestionResponse(BaseModel):
    """Response for POST /api/parse-voice."""

    machine_name: str | None
    sound: SoundLevel | None
    heat: HeatLevel | None
    shaking: ShakingLevel | None
    leak_or_smell: bool | None
    breakdown: bool | None
    vibration_rms: float | None
    bearing_temp_c: float | None
    current_a: float | None
    unparsed_text: str
    source: str


def _to_task_out(t: ScheduledTask) -> ScheduledTaskOut:
    """Serialize ScheduledTask."""
    return ScheduledTaskOut(
        machine_id=t.machine_id,
        machine_name=t.machine_name,
        task_id=t.task_id,
        title=LocalizedOut(en=t.title.en, hi=t.title.hi, mr=t.title.mr),
        est_hours=t.est_hours,
        parts=list(t.parts),
        verdict=t.verdict,
    )


def to_plan_response(plan: SchedulePlan) -> WeeklyPlanResponse:
    """Serialize domain SchedulePlan to WeeklyPlanResponse."""
    return WeeklyPlanResponse(
        immediate=[_to_task_out(t) for t in plan.immediate],
        windows=[
            WindowAllocationOut(
                id=w.window.id,
                label=w.window.label,
                start=w.window.start,
                hours=w.window.hours,
                capacity_hours=w.capacity_hours,
                used_hours=w.used_hours,
                tasks=[_to_task_out(t) for t in w.tasks],
            )
            for w in plan.windows
        ],
        unplaced=[
            UnplacedTaskOut(
                task=_to_task_out(u.task),
                reason=u.reason.value,
                extra_hours_needed=u.extra_hours_needed,
            )
            for u in plan.unplaced
        ],
    )


def to_workorder_response(result: WorkOrderResult) -> WorkOrderResponse:
    """Serialize WorkOrderResult to WorkOrderResponse."""
    d = result.draft
    return WorkOrderResponse(
        machine_id=d.machine_id,
        machine_name=d.machine_name,
        lang=d.lang,
        steps=[
            WorkOrderStepOut(id=s.id, kind=s.kind, text=s.text, how=list(s.how)) for s in d.steps
        ],
        est_hours=d.est_hours,
        parts=list(d.parts),
        source=result.source,
    )


def to_voice_response(result: VoiceResult) -> VoiceSuggestionResponse:
    """Serialize VoiceResult to VoiceSuggestionResponse."""
    s = result.suggestion
    return VoiceSuggestionResponse(
        machine_name=s.machine_name,
        sound=s.sound,
        heat=s.heat,
        shaking=s.shaking,
        leak_or_smell=s.leak_or_smell,
        breakdown=s.breakdown,
        vibration_rms=s.vibration_rms,
        bearing_temp_c=s.bearing_temp_c,
        current_a=s.current_a,
        unparsed_text=s.unparsed_text,
        source=result.source,
    )
