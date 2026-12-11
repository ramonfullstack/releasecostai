from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

import psycopg
from psycopg.rows import dict_row

from app.core.config import settings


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
        return {"configured": True, "ok": False, "reason": type(e).__name__}


@contextmanager
def tenant_transaction(tenant_id: str) -> Iterator[psycopg.Cursor]:
    """Open a transaction bound to one tenant.

    `set_config(..., is_local=true)` scopes `app.tenant_id` to this transaction,
    which is what the RLS policies in infra/db/migrations read. The connection
    must be made with the non-superuser app role, otherwise RLS is bypassed.
    """
    with psycopg.connect(settings.app_database_url, row_factory=dict_row) as conn, conn.cursor() as cur:
        cur.execute("SELECT set_config('app.tenant_id', %s, true)", (tenant_id,))
        yield cur
