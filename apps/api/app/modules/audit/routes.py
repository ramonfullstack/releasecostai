from typing import Annotated

from fastapi import APIRouter, Depends

from app.core.security import ActorContext, get_actor, require_role
from app.modules.audit.service import audit_log

router = APIRouter(prefix="/v1/audit", tags=["audit"])
ActorDep = Annotated[ActorContext, Depends(get_actor)]


@router.get("")
def list_audit(actor: ActorDep) -> dict:
    require_role(actor, {"OWNER", "ADMIN", "AUDITOR"})
    items = [e.__dict__ for e in audit_log.list_for_tenant(actor.tenant_id)]
    return {"items": items}
