from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from uuid import uuid4


@dataclass
class AuditEntry:
    id: str
    tenant_id: str
    actor_id: str
    action: str
    target_type: str
    target_id: str
    outcome: str
    occurred_at: str


@dataclass
class AuditLog:
    entries: list[AuditEntry] = field(default_factory=list)

    def record(
        self, *, tenant_id: str, actor_id: str, action: str, target_type: str, target_id: str, outcome: str = "ok"
    ) -> AuditEntry:
        entry = AuditEntry(
            id=str(uuid4()),
            tenant_id=tenant_id,
            actor_id=actor_id,
            action=action,
            target_type=target_type,
            target_id=target_id,
            outcome=outcome,
            occurred_at=datetime.now(UTC).isoformat(),
        )
        self.entries.append(entry)
        return entry

    def list_for_tenant(self, tenant_id: str) -> list[AuditEntry]:
        # Tenant-scoped read; enforces isolation at service layer (DB RLS enforced in Postgres layer).
        return [e for e in self.entries if e.tenant_id == tenant_id]


audit_log = AuditLog()
