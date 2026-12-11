"""Durable outbox relay tests against real PostgreSQL.

Seeding uses the admin connection (bypasses RLS); the relay itself runs as the
non-superuser app role, exactly like production. Tests skip when Postgres is
unavailable so unit-only environments still pass.
"""

from __future__ import annotations

import os
import uuid
from typing import Any

import psycopg
import pytest
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from worker.relay import relay_once

ADMIN_URL = os.environ.get(
    "DATABASE_URL", "postgresql://releasecostai:releasecostai@localhost:5433/releasecostai"
)
APP_URL = os.environ.get(
    "APP_DATABASE_URL",
    "postgresql://releasecostai_app:releasecostai_app@localhost:5433/releasecostai",
)


def _db_available() -> bool:
    try:
        with psycopg.connect(ADMIN_URL, connect_timeout=2), psycopg.connect(
            APP_URL, connect_timeout=2
        ):
            return True
    except Exception:  # noqa: BLE001 - availability probe
        return False


pytestmark = pytest.mark.skipif(not _db_available(), reason="postgres not available")


@pytest.fixture()
def tenant() -> str:
    tenant_id = str(uuid.uuid4())
    with psycopg.connect(ADMIN_URL, row_factory=dict_row) as conn, conn.cursor() as cur:
        cur.execute(
            "INSERT INTO app.organizations (id, name) VALUES (%s, 'relay-test')",
            (tenant_id,),
        )
    yield tenant_id
    with psycopg.connect(ADMIN_URL) as conn, conn.cursor() as cur:
        cur.execute(
            """
            DELETE FROM app.inbox_events
            WHERE event_id IN (SELECT id FROM app.outbox_events WHERE tenant_id = %s)
            """,
            (tenant_id,),
        )
        cur.execute("DELETE FROM app.outbox_events WHERE tenant_id = %s", (tenant_id,))
        cur.execute("DELETE FROM app.organizations WHERE id = %s", (tenant_id,))


def _add_event(tenant_id: str, event_type: str, payload: dict[str, Any] | None = None) -> str:
    with psycopg.connect(ADMIN_URL, row_factory=dict_row) as conn, conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO app.outbox_events (tenant_id, event_type, payload)
            VALUES (%s, %s, %s) RETURNING id::text AS id
            """,
            (tenant_id, event_type, Jsonb(payload or {})),
        )
        row = cur.fetchone()
    assert row is not None
    return row["id"]


def _fetch(event_id: str) -> dict[str, Any]:
    with psycopg.connect(ADMIN_URL, row_factory=dict_row) as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT published_at, attempts, dead_lettered_at, last_error
            FROM app.outbox_events WHERE id = %s
            """,
            (event_id,),
        )
        row = cur.fetchone()
    assert row is not None
    return row


def _unpublish(event_id: str) -> None:
    with psycopg.connect(ADMIN_URL) as conn, conn.cursor() as cur:
        cur.execute(
            "UPDATE app.outbox_events SET published_at = NULL WHERE id = %s", (event_id,)
        )


def test_relay_publishes_and_inbox_deduplicates_same_consumer(tenant: str) -> None:
    event_id = _add_event(tenant, "CloudCostIngested", {"record_count": 3})
    consumer = f"test-{uuid.uuid4()}"
    received: list[str] = []

    relay_once(
        database_url=APP_URL,
        handlers={"CloudCostIngested": lambda e: received.append(e["id"])},
        consumer=consumer,
    )
    assert event_id in received
    assert _fetch(event_id)["published_at"] is not None

    # Simulate a crash after the inbox write but before the publish commit: the
    # event is unpublished again while the inbox marker remains.
    _unpublish(event_id)
    received.clear()
    relay_once(
        database_url=APP_URL,
        handlers={"CloudCostIngested": lambda e: received.append(e["id"])},
        consumer=consumer,
    )
    assert event_id not in received
    assert _fetch(event_id)["published_at"] is not None


def test_relay_dead_letters_poison_messages(tenant: str) -> None:
    event_id = _add_event(tenant, "UnhandledEventType")

    stats = relay_once(
        database_url=APP_URL,
        handlers={},
        consumer=f"test-{uuid.uuid4()}",
        max_attempts=1,
    )

    row = _fetch(event_id)
    assert row["published_at"] is None
    assert row["dead_lettered_at"] is not None
    assert "UnhandledEventType" in (row["last_error"] or "")
    assert stats.dead_lettered >= 1


def test_relay_retries_failed_handler_then_succeeds(tenant: str) -> None:
    event_id = _add_event(tenant, "CloudCostIngested")
    consumer = f"test-{uuid.uuid4()}"
    attempts: list[int] = []

    def flaky(event: dict[str, Any]) -> None:
        attempts.append(1)
        if len(attempts) == 1:
            raise RuntimeError("transient")

    relay_once(
        database_url=APP_URL,
        handlers={"CloudCostIngested": flaky},
        consumer=consumer,
        max_attempts=5,
    )
    assert _fetch(event_id)["published_at"] is None
    assert _fetch(event_id)["attempts"] == 1

    relay_once(
        database_url=APP_URL,
        handlers={"CloudCostIngested": flaky},
        consumer=consumer,
        max_attempts=5,
    )
    assert _fetch(event_id)["published_at"] is not None
