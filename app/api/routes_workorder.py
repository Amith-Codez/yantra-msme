"""Localized work-order generation endpoint."""

from typing import Annotated

from fastapi import APIRouter, Depends

from app.adapters.data_loader import KnowledgeBase
from app.api._responses_plan import WorkOrderResponse, to_workorder_response
from app.api.deps import get_knowledge_base, get_workorder_polisher
from app.api.schemas import WorkOrderRequest
from app.services._protocols import WorkOrderPolisherProtocol
from app.services.workorder_service import create_workorder

router = APIRouter(prefix="/api", tags=["workorder"])


@router.post("/workorder", response_model=WorkOrderResponse)
async def generate_workorder_endpoint(
    payload: WorkOrderRequest,
    kb: Annotated[KnowledgeBase, Depends(get_knowledge_base)],
    polisher: Annotated[WorkOrderPolisherProtocol, Depends(get_workorder_polisher)],
) -> WorkOrderResponse:
    """Generate a safety-first localized work order with optional Gemini polish."""
    machine = payload.machine.to_domain()
    readings = [r.to_domain() for r in payload.readings]
    result = await create_workorder(
        machine, readings, kb, lang=payload.lang, polisher=polisher, now=payload.now
    )
    return to_workorder_response(result)
