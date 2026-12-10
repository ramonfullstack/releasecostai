from __future__ import annotations

from typing import Any

from app.core.config import settings


def database_configured() -> bool:
    return bool(settings.database_url)


def check_database() -> dict[str, Any]:
    """Best-effort connectivity check. Returns status dict; never raises secrets."""
    if not database_configured():
        return {"configured": False, "ok": False, "reason": "DATABASE_URL not set"}
    try:
        import psycopg

        with psycopg.connect(settings.database_url, connect_timeout=2) as conn, conn.cursor() as cur:
            cur.execute("SELECT 1")
            cur.fetchone()
        return {"configured": True, "ok": True}
    except Exception as e:  # noqa: BLE001
        return {"configured": True, "ok": False, "reason": type(e).__name__}
