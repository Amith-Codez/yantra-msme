"""Plain-language AI explanation of a machine's verdict."""

from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.adapters.data_loader import KnowledgeBase
from app.api.deps import get_explainer, get_knowledge_base
from app.api.schemas import WorkOrderRequest
from app.services._protocols import ExplainerProtocol
from app.services.explain_service import explain_machine

router = APIRouter(prefix="/api", tags=["explain"])


class ExplainResponse(BaseModel):
    """AI explanation, or nulls with source 'template' when no AI answered."""

    summary: str | None
    reasons: list[str]
    first_action: str | None
    source: str


@router.post("/explain", response_model=ExplainResponse)
async def explain_endpoint(
    payload: WorkOrderRequest,
    kb: Annotated[KnowledgeBase, Depends(get_knowledge_base)],
    explainer: Annotated[ExplainerProtocol, Depends(get_explainer)],
) -> ExplainResponse:
    """Explain the rules-engine verdict in the requested language."""
    insight, source = await explain_machine(
        payload.machine.to_domain(),
        [r.to_domain() for r in payload.readings],
        kb,
        payload.lang,
        explainer,
        now=payload.now,
    )
    if insight is None:
        return ExplainResponse(summary=None, reasons=[], first_action=None, source=source)
    return ExplainResponse(
        summary=insight.summary,
        reasons=list(insight.reasons),
        first_action=insight.first_action,
        source=source,
    )
