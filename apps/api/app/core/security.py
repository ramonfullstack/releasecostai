from __future__ import annotations

from dataclasses import dataclass
from typing import Annotated, Any

import jwt
from fastapi import Header, HTTPException, Request

from app.core.config import settings

ALLOWED_ROLES = {"OWNER", "ADMIN", "FINOPS", "ENGINEER", "VIEWER", "AUDITOR"}
ALLOWED_ALGORITHMS = {"RS256", "RS384", "RS512", "ES256", "ES384"}


@dataclass(frozen=True)
class ActorContext:
    actor_id: str
    tenant_id: str
    role: str
    email: str | None = None


_oidc_jwks_client: Any | None = None


class _SigningKey:
    def __init__(self, key: Any) -> None:
        self.key = key


def _build_jwks_client() -> Any:
    """Lazily build a cached JWKS client for the configured issuer.

    Kept behind a function so tests can inject a local key set without network
    access, and so header-mode deployments never touch OIDC configuration.
    """
    global _oidc_jwks_client
    if _oidc_jwks_client is None:
        from jwt import PyJWKClient

        if not settings.oidc_jwks_url:
            raise HTTPException(status_code=500, detail="OIDC JWKS URL not configured")
        _oidc_jwks_client = PyJWKClient(settings.oidc_jwks_url, cache_keys=True)
    return _oidc_jwks_client


def _extract_roles(claims: dict[str, Any]) -> list[str]:
    raw = claims.get(settings.oidc_roles_claim, [])
    if isinstance(raw, str):
        raw = [p for p in raw.replace(",", " ").split() if p]
    if not isinstance(raw, list):
        return []
    return [str(r).upper() for r in raw]


def _actor_from_claims(claims: dict[str, Any]) -> ActorContext:
    tenant_id = claims.get(settings.oidc_tenant_claim)
    if not tenant_id:
        raise HTTPException(status_code=401, detail="token missing tenant claim")

    roles = _extract_roles(claims)
    # Highest-privilege role wins; unknown roles fall back to least privilege.
    for candidate in ("OWNER", "ADMIN", "FINOPS", "ENGINEER", "AUDITOR", "VIEWER"):
        if candidate in roles:
            role = candidate
            break
    else:
        role = "VIEWER"

    actor_id = str(claims.get("sub") or "unknown")
    email = claims.get("email")
    return ActorContext(
        actor_id=actor_id,
        tenant_id=str(tenant_id),
        role=role,
        email=str(email) if email else None,
    )


def _verify_bearer_claims(request: Request) -> dict[str, Any]:
    authorization = request.headers.get("Authorization", "")
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise HTTPException(status_code=401, detail="bearer token required")

    try:
        header = jwt.get_unverified_header(token)
        algorithm = header.get("alg")
        if algorithm not in ALLOWED_ALGORITHMS:
            raise HTTPException(status_code=401, detail="unsupported token algorithm")

        signing_key = _build_jwks_client().get_signing_key_from_jwt(token).key
        claims = jwt.decode(
            token,
            signing_key,
            algorithms=list(ALLOWED_ALGORITHMS),
            audience=settings.oidc_audience or None,
            issuer=settings.oidc_issuer or None,
            options={"require": ["exp", "sub"]},
        )
    except HTTPException:
        raise
    except jwt.PyJWTError as exc:  # invalid/expired/unsigned tokens are all 401
        raise HTTPException(status_code=401, detail="invalid token") from exc

    return claims


def get_actor(
    request: Request,
    x_actor_id: Annotated[str | None, Header(alias="X-Actor-Id")] = "dev-user",
    x_tenant_id: Annotated[str | None, Header(alias="X-Tenant-Id")] = None,
    x_role: Annotated[str | None, Header(alias="X-Role")] = "ADMIN",
) -> ActorContext:
    if settings.auth_mode == "oidc":
        return _actor_from_claims(_verify_bearer_claims(request))
    if settings.auth_mode == "supabase":
        from app.modules.identity.supabase_membership import resolve_supabase_actor

        return resolve_supabase_actor(_verify_bearer_claims(request))

    # Dev/auth-header mode. Production must run with auth_mode=oidc.
    if not x_tenant_id:
        raise HTTPException(status_code=400, detail="X-Tenant-Id header required")
    role = (x_role or "VIEWER").upper()
    if role not in ALLOWED_ROLES:
        raise HTTPException(status_code=403, detail="invalid role")
    return ActorContext(actor_id=x_actor_id or "unknown", tenant_id=x_tenant_id, role=role)


def require_role(actor: ActorContext, roles: set[str]) -> None:
    if actor.role not in roles:
        raise HTTPException(status_code=403, detail="insufficient role")
