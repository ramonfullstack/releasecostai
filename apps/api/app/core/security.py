from dataclasses import dataclass
from typing import Annotated

from fastapi import Header, HTTPException


@dataclass(frozen=True)
class ActorContext:
    actor_id: str
    tenant_id: str
    role: str


def get_actor(
    x_actor_id: Annotated[str | None, Header(alias="X-Actor-Id")] = "dev-user",
    x_tenant_id: Annotated[str | None, Header(alias="X-Tenant-Id")] = None,
    x_role: Annotated[str | None, Header(alias="X-Role")] = "ADMIN",
) -> ActorContext:
    # Dev/auth-header mode. Production uses OIDC JWT validation (see ADR/security docs).
    if not x_tenant_id:
        raise HTTPException(status_code=400, detail="X-Tenant-Id header required")
    role = (x_role or "VIEWER").upper()
    allowed = {"OWNER", "ADMIN", "FINOPS", "ENGINEER", "VIEWER", "AUDITOR"}
    if role not in allowed:
        raise HTTPException(status_code=403, detail="invalid role")
    return ActorContext(actor_id=x_actor_id or "unknown", tenant_id=x_tenant_id, role=role)


def require_role(actor: ActorContext, roles: set[str]) -> None:
    if actor.role not in roles:
        raise HTTPException(status_code=403, detail="insufficient role")
