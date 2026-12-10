from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.core.security import ActorContext, get_actor, require_role
from app.modules.audit.service import audit_log
from app.modules.organizations.service import org_store

router = APIRouter(prefix="/v1/organizations", tags=["organizations"])
ActorDep = Annotated[ActorContext, Depends(get_actor)]


class CreateOrgRequest(BaseModel):
    name: str


@router.post("")
def create_org(body: CreateOrgRequest, actor: ActorDep) -> dict:
    require_role(actor, {"OWNER", "ADMIN"})
    org = org_store.create(name=body.name, org_id=actor.tenant_id)
    audit_log.record(
        tenant_id=actor.tenant_id,
        actor_id=actor.actor_id,
        action="organization.create",
        target_type="organization",
        target_id=org.id,
    )
    return {"id": org.id, "name": org.name}


@router.get("")
def list_orgs(actor: ActorDep) -> dict:
    _ = actor
    return {"items": [{"id": o.id, "name": o.name} for o in org_store.list()]}


@router.get("/{org_id}")
def get_org(org_id: str, actor: ActorDep) -> dict:
    if org_id != actor.tenant_id and actor.role not in {"OWNER", "ADMIN"}:
        raise HTTPException(status_code=403, detail="cross-tenant access denied")
    org = org_store.get(org_id)
    if not org:
        raise HTTPException(status_code=404, detail="organization not found")
    return {"id": org.id, "name": org.name}
