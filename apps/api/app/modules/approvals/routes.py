from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.core.outbox import outbox
from app.core.security import ActorContext, get_actor, require_role
from app.modules.approvals.service import approval_store
from app.modules.audit.service import audit_log

router = APIRouter(prefix="/v1/approvals", tags=["approvals"])
ActorDep = Annotated[ActorContext, Depends(get_actor)]


class CreateApprovalRequest(BaseModel):
    action_type: str
    target_ref: str
    reason: str = ""


class DecisionRequest(BaseModel):
    approve: bool


@router.post("")
def create_approval(body: CreateApprovalRequest, actor: ActorDep) -> dict:
    require_role(actor, {"OWNER", "ADMIN", "FINOPS", "ENGINEER"})
    req = approval_store.create(
        tenant_id=actor.tenant_id,
        action_type=body.action_type,
        target_ref=body.target_ref,
        requested_by=actor.actor_id,
        reason=body.reason,
    )
    audit_log.record(
        tenant_id=actor.tenant_id,
        actor_id=actor.actor_id,
        action="approval.request",
        target_type="approval",
        target_id=req.id,
    )
    outbox.add(
        tenant_id=actor.tenant_id,
        event_type="ApprovalRequested",
        payload={
            "approval_id": req.id,
            "action_type": req.action_type,
            "target_ref": req.target_ref,
        },
    )
    return req.__dict__


@router.get("")
def list_approvals(actor: ActorDep) -> dict:
    return {"items": [r.__dict__ for r in approval_store.list_for_tenant(actor.tenant_id)]}


@router.post("/{approval_id}/decision")
def decide_approval(approval_id: str, body: DecisionRequest, actor: ActorDep) -> dict:
    require_role(actor, {"OWNER", "ADMIN"})
    try:
        req = approval_store.decide(
            approval_id=approval_id, tenant_id=actor.tenant_id, actor_id=actor.actor_id, approve=body.approve
        )
    except KeyError:
        raise HTTPException(status_code=404, detail="approval not found") from None
    audit_log.record(
        tenant_id=actor.tenant_id,
        actor_id=actor.actor_id,
        action="approval.decide",
        target_type="approval",
        target_id=req.id,
        outcome=req.status,
    )
    outbox.add(
        tenant_id=actor.tenant_id,
        event_type="ApprovalDecided",
        payload={"approval_id": req.id, "status": req.status, "decided_by": actor.actor_id},
    )
    return req.__dict__
