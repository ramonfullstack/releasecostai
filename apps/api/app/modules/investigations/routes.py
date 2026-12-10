from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.core.security import ActorContext, get_actor, require_role
from app.modules.audit.service import audit_log
from app.modules.investigations.service import investigation_store

router = APIRouter(prefix="/v1/investigations", tags=["investigations"])
ActorDep = Annotated[ActorContext, Depends(get_actor)]


class CreateInvestigationRequest(BaseModel):
    objective: str
    trigger: str = "manual"


class EvidenceRequest(BaseModel):
    source_type: str
    summary: str
    confidence: float = 0.5


class CompleteRequest(BaseModel):
    summary: str
    confidence: float = 0.5


@router.post("")
def create_investigation(body: CreateInvestigationRequest, actor: ActorDep) -> dict:
    require_role(actor, {"OWNER", "ADMIN", "FINOPS", "ENGINEER"})
    inv = investigation_store.create(tenant_id=actor.tenant_id, objective=body.objective, trigger=body.trigger)
    audit_log.record(
        tenant_id=actor.tenant_id,
        actor_id=actor.actor_id,
        action="investigation.create",
        target_type="investigation",
        target_id=inv.id,
    )
    return inv.__dict__


@router.get("")
def list_investigations(actor: ActorDep) -> dict:
    return {"items": [i.__dict__ for i in investigation_store.list_for_tenant(actor.tenant_id)]}


@router.get("/{investigation_id}")
def get_investigation(investigation_id: str, actor: ActorDep) -> dict:
    inv = investigation_store.get(investigation_id)
    if not inv:
        raise HTTPException(status_code=404, detail="investigation not found")
    if inv.tenant_id != actor.tenant_id:
        raise HTTPException(status_code=403, detail="cross-tenant access denied")
    return inv.__dict__


@router.post("/{investigation_id}/evidence")
def add_evidence(investigation_id: str, body: EvidenceRequest, actor: ActorDep) -> dict:
    require_role(actor, {"OWNER", "ADMIN", "FINOPS", "ENGINEER"})
    try:
        inv = investigation_store.add_evidence(
            inv_id=investigation_id,
            tenant_id=actor.tenant_id,
            evidence={"source_type": body.source_type, "summary": body.summary, "confidence": body.confidence},
        )
    except KeyError:
        raise HTTPException(status_code=404, detail="investigation not found") from None
    audit_log.record(
        tenant_id=actor.tenant_id,
        actor_id=actor.actor_id,
        action="investigation.evidence.add",
        target_type="investigation",
        target_id=inv.id,
    )
    return inv.__dict__


@router.post("/{investigation_id}/complete")
def complete_investigation(investigation_id: str, body: CompleteRequest, actor: ActorDep) -> dict:
    require_role(actor, {"OWNER", "ADMIN", "FINOPS", "ENGINEER"})
    conclusion = {
        "summary": body.summary,
        "confidence": body.confidence,
        "causal_claim": "correlated_or_suspected_not_proven",
    }
    try:
        inv = investigation_store.complete(inv_id=investigation_id, tenant_id=actor.tenant_id, conclusion=conclusion)
    except KeyError:
        raise HTTPException(status_code=404, detail="investigation not found") from None
    audit_log.record(
        tenant_id=actor.tenant_id,
        actor_id=actor.actor_id,
        action="investigation.complete",
        target_type="investigation",
        target_id=inv.id,
    )
    return inv.__dict__
