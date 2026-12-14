from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

import psycopg
from psycopg.rows import dict_row

from app.core.config import settings


def _connection_failure_reason(exc: Exception) -> str:
    """Return a safe, useful category without exposing DSNs or credentials."""
    message = str(exc).lower()
    if "password authentication failed" in message or "28p01" in message:
        return "authentication_failed"
    if "could not translate host name" in message or "name or service not known" in message:
        return "dns_resolution_failed"
    if "timed out" in message or "timeout expired" in message:
        return "connection_timeout"
    if "connection refused" in message:
        return "connection_refused"
    if "no route to host" in message or "network is unreachable" in message:
        return "network_unreachable"
    return type(exc).__name__


def database_configured() -> bool:
    return bool(settings.app_database_url)


def check_database() -> dict[str, Any]:
    """Best-effort connectivity check against the app role. Never raises secrets."""
    if not database_configured():
        return {"configured": False, "ok": False, "reason": "APP_DATABASE_URL not set"}
    try:
        with psycopg.connect(settings.app_database_url, connect_timeout=2) as conn, conn.cursor() as cur:
            cur.execute("SELECT 1")
            cur.fetchone()
        return {"configured": True, "ok": True}
    except Exception as e:  # noqa: BLE001
        return {"configured": True, "ok": False, "reason": _connection_failure_reason(e)}


@contextmanager
def tenant_transaction(tenant_id: str) -> Iterator[psycopg.Cursor]:
    """Open a transaction bound to one tenant.

    `set_config(..., is_local=true)` scopes `app.tenant_id` to this transaction,
    which is what the RLS policies in infra/db/migrations read. The connection
    must be made with the non-superuser app role, otherwise RLS is bypassed.
    """
    with psycopg.connect(
        settings.app_database_url,
        row_factory=dict_row,
        prepare_threshold=None,
    ) as conn, conn.cursor() as cur:
        cur.execute("SELECT set_config('app.tenant_id', %s, true)", (tenant_id,))
        yield cur
