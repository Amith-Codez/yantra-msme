"""Machine catalog and health assessment endpoints."""

import json
from typing import Annotated

from fastapi import APIRouter, Depends

from app.adapters.data_loader import DATA_DIR, KnowledgeBase
from app.api._responses import (
    AssessmentResponse,
    LocalizedOut,
    MachineClassOut,
    to_assessment_response,
)
from app.api.deps import get_knowledge_base
from app.api.schemas import AssessRequest
from app.services.assessment_service import assess_single_machine

router = APIRouter(prefix="/api", tags=["machines"])


@router.get("/sample-fleet")
async def get_sample_fleet() -> object:
    """Return the curated 8-machine demo fleet with reading histories."""
    raw = (DATA_DIR / "sample_fleet.json").read_text(encoding="utf-8")
    return json.loads(raw)


@router.get("/machine-classes", response_model=list[MachineClassOut])
async def get_machine_classes(
    kb: Annotated[KnowledgeBase, Depends(get_knowledge_base)],
) -> list[MachineClassOut]:
    """Return ISO machine vibration classes with localized labels."""
    return [
        MachineClassOut(
            id=spec.id,
            label=LocalizedOut(en=spec.label.en, hi=spec.label.hi, mr=spec.label.mr),
            source_note=spec.source_note,
            ab=spec.boundaries.ab,
            bc=spec.boundaries.bc,
            cd=spec.boundaries.cd,
            service_interval_hours=spec.service_interval_hours,
        )
        for spec in kb.machine_classes.values()
    ]


@router.post("/assess", response_model=AssessmentResponse)
async def assess_machine_endpoint(
    payload: AssessRequest,
    kb: Annotated[KnowledgeBase, Depends(get_knowledge_base)],
) -> AssessmentResponse:
    """Assess a machine's health, zone, trend, baseline, faults, and verdict."""
    machine = payload.machine.to_domain()
    readings = [r.to_domain() for r in payload.readings]
    assessment = assess_single_machine(machine, readings, kb, now=payload.now)
    hours = sum(
        kb.faults[f.fault_id].task.est_hours for f in assessment.faults if f.fault_id in kb.faults
    )
    return to_assessment_response(assessment).model_copy(update={"repair_hours": round(hours, 1)})
