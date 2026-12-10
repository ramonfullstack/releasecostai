from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.core.outbox import outbox
from app.core.security import ActorContext, get_actor, require_role
from app.modules.audit.service import audit_log
from app.modules.costs.service import cost_store

router = APIRouter(prefix="/v1/costs", tags=["costs"])
ActorDep = Annotated[ActorContext, Depends(get_actor)]


class CostRow(BaseModel):
    account_id: str
    service: str
    billing_period: str
    amount: str
    currency: str = "USD"


class IngestCostsRequest(BaseModel):
    rows: list[CostRow]


@router.post("/ingest")
def ingest_costs(body: IngestCostsRequest, actor: ActorDep) -> dict:
    require_role(actor, {"OWNER", "ADMIN", "FINOPS", "ENGINEER"})
    added = cost_store.ingest(tenant_id=actor.tenant_id, rows=[r.model_dump() for r in body.rows])
    audit_log.record(
        tenant_id=actor.tenant_id,
        actor_id=actor.actor_id,
        action="cost.ingest",
        target_type="cost_record",
        target_id=body.rows[0].billing_period if body.rows else "empty",
        outcome="ok",
    )
    outbox.add(
        tenant_id=actor.tenant_id,
        event_type="CloudCostIngested",
        payload={"record_count": added, "billing_period": body.rows[0].billing_period if body.rows else None},
    )
    return {"tenant_id": actor.tenant_id, "ingested": added, "mode": "read-only-source"}


@router.get("/summary")
def get_summary(actor: ActorDep, billing_period: str | None = None) -> dict:
    require_role(actor, {"OWNER", "ADMIN", "FINOPS", "ENGINEER", "VIEWER", "AUDITOR"})
    return cost_store.summary(tenant_id=actor.tenant_id, billing_period=billing_period)
