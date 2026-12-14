from __future__ import annotations

from typing import Any
from uuid import UUID, uuid4

import psycopg
from fastapi import HTTPException

from app.core.config import settings
from app.core.security import ActorContext


def resolve_supabase_actor(claims: dict[str, Any]) -> ActorContext:
    """Resolve tenant access from trusted database membership, never user metadata."""
    try:
        actor_id = str(UUID(str(claims.get("sub", ""))))
    except ValueError as exc:
        raise HTTPException(status_code=401, detail="invalid Supabase user id") from exc

    email = claims.get("email")
    if not isinstance(email, str) or not email.strip():
        raise HTTPException(status_code=401, detail="token missing email claim")

    try:
        with psycopg.connect(
            settings.app_database_url,
            connect_timeout=3,
            prepare_threshold=None,
        ) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT set_config('app.actor_id', %s, true)", (actor_id,))
                cur.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", (actor_id,))
                cur.execute(
                    """
                    SELECT tenant_id::text, role
                    FROM app.memberships
                    WHERE user_id = %s
                    ORDER BY created_at, tenant_id
                    LIMIT 1
                    """,
                    (actor_id,),
                )
                membership = cur.fetchone()
                if membership is None:
                    tenant_id = str(uuid4())
                    display_name = str(claims.get("name") or email.split("@", 1)[0])[:160]
                    org_name = f"{display_name}'s workspace"[:200]
                    cur.execute("SELECT set_config('app.tenant_id', %s, true)", (tenant_id,))
                    cur.execute(
                        "INSERT INTO app.organizations (id, name) VALUES (%s, %s)",
                        (tenant_id, org_name),
                    )
                    cur.execute(
                        """
                        INSERT INTO app.users (id, email, name)
                        VALUES (%s, %s, %s)
                        ON CONFLICT (id) DO UPDATE
                        SET email = EXCLUDED.email, name = EXCLUDED.name
                        """,
                        (actor_id, email.strip().lower(), display_name),
                    )
                    cur.execute(
                        """
                        INSERT INTO app.memberships (tenant_id, user_id, role)
                        VALUES (%s, %s, 'OWNER')
                        """,
                        (tenant_id, actor_id),
                    )
                    membership = (tenant_id, "OWNER")
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=503, detail="tenant identity service unavailable") from exc

    tenant_id, role = membership
    return ActorContext(
        actor_id=actor_id,
        tenant_id=str(tenant_id),
        role=str(role).upper(),
        email=email,
    )
