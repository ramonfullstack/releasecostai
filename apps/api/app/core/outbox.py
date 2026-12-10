from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from uuid import uuid4


@dataclass
class OutboxEvent:
    id: str
    tenant_id: str
    event_type: str
    event_version: int
    payload: dict
    occurred_at: str
    published_at: str | None = None


@dataclass
class OutboxStore:
    items: list[OutboxEvent] = field(default_factory=list)

    def add(self, *, tenant_id: str, event_type: str, payload: dict, event_version: int = 1) -> OutboxEvent:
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


outbox = OutboxStore()
