from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.core.security import ActorContext, get_actor, require_role
from app.modules.billing.service import billing_store

router = APIRouter(prefix="/v1/billing", tags=["billing"])
ActorDep = Annotated[ActorContext, Depends(get_actor)]


class UsageIn(BaseModel):
    meter: str
    quantity: int
    period: str


@router.post("/usage")
def record_usage(body: UsageIn, actor: ActorDep) -> dict:
    require_role(actor, {"OWNER", "ADMIN", "FINOPS"})
    rec = billing_store.record(tenant_id=actor.tenant_id, meter=body.meter, quantity=body.quantity, period=body.period)
    return rec.__dict__


@router.get("/usage/summary")
def usage_summary(actor: ActorDep, period: str | None = None) -> dict:
    require_role(actor, {"OWNER", "ADMIN", "FINOPS", "AUDITOR"})
    return billing_store.summary(tenant_id=actor.tenant_id, period=period)
