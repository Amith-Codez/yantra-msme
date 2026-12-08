"""Weekly maintenance planning endpoint."""

from typing import Annotated

from fastapi import APIRouter, Depends

from app.adapters.data_loader import KnowledgeBase
from app.api._responses_plan import WeeklyPlanResponse, to_plan_response
from app.api.deps import get_knowledge_base
from app.api.schemas import PlanRequest
from app.services.planning_service import build_weekly_plan

router = APIRouter(prefix="/api", tags=["plan"])


@router.post("/plan", response_model=WeeklyPlanResponse)
async def plan_maintenance_endpoint(
    payload: PlanRequest,
    kb: Annotated[KnowledgeBase, Depends(get_knowledge_base)],
) -> WeeklyPlanResponse:
    """Build prioritized weekly maintenance plan across technician windows."""
    items = [
        (entry.machine.to_domain(), [r.to_domain() for r in entry.readings])
        for entry in payload.machines
    ]
    windows = [w.to_domain() for w in payload.windows] if payload.windows is not None else None
    plan = build_weekly_plan(
        items, kb, windows=windows, technicians=payload.technicians, now=payload.now
    )
    return to_plan_response(plan)
