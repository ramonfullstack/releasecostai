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
    org = org_store.create(tenant_id=actor.tenant_id, name=body.name)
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
    # A caller can only ever see their own organization; there is no global list.
    org = org_store.get(tenant_id=actor.tenant_id)
    return {"items": [] if org is None else [{"id": org.id, "name": org.name}]}


@router.get("/{org_id}")
def get_org(org_id: str, actor: ActorDep) -> dict:
    if org_id != actor.tenant_id:
        raise HTTPException(status_code=404, detail="organization not found")
    org = org_store.get(tenant_id=actor.tenant_id)
    if org is None:
        raise HTTPException(status_code=404, detail="organization not found")
    return {"id": org.id, "name": org.name}
