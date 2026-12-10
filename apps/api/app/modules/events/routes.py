from typing import Annotated

from fastapi import APIRouter, Depends

from app.core.outbox import outbox
from app.core.security import ActorContext, get_actor, require_role

router = APIRouter(prefix="/v1/events", tags=["events"])
ActorDep = Annotated[ActorContext, Depends(get_actor)]


@router.get("/outbox")
def list_outbox(actor: ActorDep) -> dict:
    require_role(actor, {"OWNER", "ADMIN", "AUDITOR"})
    items = [e.__dict__ for e in outbox.list_for_tenant(actor.tenant_id)]
    return {"items": items}
