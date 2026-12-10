from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.core.security import ActorContext, get_actor, require_role
from app.modules.audit.service import audit_log
from app.modules.integrations.service import integration_store

router = APIRouter(prefix="/v1/integrations", tags=["integrations"])
ActorDep = Annotated[ActorContext, Depends(get_actor)]


class CreateIntegrationRequest(BaseModel):
    type: str
    name: str


@router.post("")
def create_integration(body: CreateIntegrationRequest, actor: ActorDep) -> dict:
    require_role(actor, {"OWNER", "ADMIN", "ENGINEER"})
    integration = integration_store.create(tenant_id=actor.tenant_id, type=body.type, name=body.name)
    audit_log.record(
        tenant_id=actor.tenant_id,
        actor_id=actor.actor_id,
        action="integration.create",
        target_type="integration",
        target_id=integration.id,
    )
    return integration.__dict__


@router.get("")
def list_integrations(actor: ActorDep) -> dict:
    items = [i.__dict__ for i in integration_store.list_for_tenant(actor.tenant_id)]
    return {"items": items}
