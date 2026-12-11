from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Protocol
from uuid import uuid4

from psycopg.types.json import Jsonb

from app.core.config import settings
from app.core.db import tenant_transaction


@dataclass
class OutboxEvent:
    id: str
    tenant_id: str
    event_type: str
    event_version: int
    payload: dict
    occurred_at: str
    published_at: str | None = None


class OutboxStore(Protocol):
    def add(
        self, *, tenant_id: str, event_type: str, payload: dict, event_version: int = 1
    ) -> OutboxEvent: ...

    def list_for_tenant(self, tenant_id: str) -> list[OutboxEvent]: ...


class InMemoryOutboxStore:
    def __init__(self) -> None:
        self.items: list[OutboxEvent] = []

    def add(
        self, *, tenant_id: str, event_type: str, payload: dict, event_version: int = 1
    ) -> OutboxEvent:
        evt = OutboxEvent(
            id=str(uuid4()),
            tenant_id=tenant_id,
            event_type=event_type,
            event_version=event_version,
            payload=payload,
            occurred_at=datetime.now(UTC).isoformat(),
        )
        self.items.append(evt)
        return evt

    def list_for_tenant(self, tenant_id: str) -> list[OutboxEvent]:
        return [e for e in self.items if e.tenant_id == tenant_id]


class PostgresOutboxStore:
    """Transactional outbox persisted in `app.outbox_events` behind RLS."""

    def add(
        self, *, tenant_id: str, event_type: str, payload: dict, event_version: int = 1
    ) -> OutboxEvent:
        with tenant_transaction(tenant_id) as cur:
            cur.execute(
                """
                INSERT INTO app.outbox_events (tenant_id, event_type, event_version, payload)
                VALUES (%s, %s, %s, %s)
                RETURNING id::text, tenant_id::text, event_type, event_version, payload, occurred_at, published_at
                """,
                (tenant_id, event_type, event_version, Jsonb(payload)),
            )
            row = cur.fetchone()
        assert row is not None
        return OutboxEvent(
            id=row["id"],
            tenant_id=row["tenant_id"],
            event_type=row["event_type"],
            event_version=row["event_version"],
            payload=row["payload"],
            occurred_at=row["occurred_at"].isoformat(),
            published_at=row["published_at"].isoformat() if row["published_at"] else None,
        )

    def list_for_tenant(self, tenant_id: str) -> list[OutboxEvent]:
        with tenant_transaction(tenant_id) as cur:
            cur.execute(
                """
                SELECT id::text, tenant_id::text, event_type, event_version, payload, occurred_at, published_at
                FROM app.outbox_events
                ORDER BY occurred_at DESC
                LIMIT 500
                """
            )
            rows = cur.fetchall()
        return [
            OutboxEvent(
                id=r["id"],
                tenant_id=r["tenant_id"],
                event_type=r["event_type"],
                event_version=r["event_version"],
                payload=r["payload"],
                occurred_at=r["occurred_at"].isoformat(),
                published_at=r["published_at"].isoformat() if r["published_at"] else None,
            )
            for r in rows
        ]


def build_outbox_store() -> OutboxStore:
    if settings.repository_mode == "postgres":
        return PostgresOutboxStore()
    return InMemoryOutboxStore()


outbox: OutboxStore = build_outbox_store()
