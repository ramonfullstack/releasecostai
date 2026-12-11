from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Protocol
from uuid import uuid4

from app.core.config import settings
from app.core.db import tenant_transaction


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


class AuditRepository(Protocol):
    def record(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        action: str,
        target_type: str,
        target_id: str,
        outcome: str = "ok",
    ) -> AuditEntry: ...

    def list_for_tenant(self, tenant_id: str) -> list[AuditEntry]: ...


class InMemoryAuditRepository:
    def __init__(self) -> None:
        self.entries: list[AuditEntry] = []

    def record(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        action: str,
        target_type: str,
        target_id: str,
        outcome: str = "ok",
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
        # Tenant filtering is defense in depth; DB RLS is the authoritative boundary.
        return [e for e in self.entries if e.tenant_id == tenant_id]


class PostgresAuditRepository:
    """Append-only audit log behind RLS. Requires the non-superuser app role."""

    def record(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        action: str,
        target_type: str,
        target_id: str,
        outcome: str = "ok",
    ) -> AuditEntry:
        with tenant_transaction(tenant_id) as cur:
            cur.execute(
                """
                INSERT INTO app.audit_log
                  (tenant_id, actor_type, actor_id, action, target_type, target_id, outcome)
                VALUES (%s, 'user', %s, %s, %s, %s, %s)
                RETURNING id::text, tenant_id::text, actor_id, action, target_type, target_id, outcome, occurred_at
                """,
                (tenant_id, actor_id, action, target_type, target_id, outcome),
            )
            row = cur.fetchone()
        assert row is not None
        return AuditEntry(
            id=row["id"],
            tenant_id=row["tenant_id"],
            actor_id=row["actor_id"] or "",
            action=row["action"],
            target_type=row["target_type"],
            target_id=row["target_id"] or "",
            outcome=row["outcome"],
            occurred_at=row["occurred_at"].isoformat(),
        )

    def list_for_tenant(self, tenant_id: str) -> list[AuditEntry]:
        with tenant_transaction(tenant_id) as cur:
            cur.execute(
                """
                SELECT id::text, tenant_id::text, actor_id, action, target_type, target_id, outcome, occurred_at
                FROM app.audit_log
                ORDER BY occurred_at DESC
                LIMIT 500
                """
            )
            rows = cur.fetchall()
        return [
            AuditEntry(
                id=r["id"],
                tenant_id=r["tenant_id"],
                actor_id=r["actor_id"] or "",
                action=r["action"],
                target_type=r["target_type"],
                target_id=r["target_id"] or "",
                outcome=r["outcome"],
                occurred_at=r["occurred_at"].isoformat(),
            )
            for r in rows
        ]


def build_audit_repository() -> AuditRepository:
    if settings.repository_mode == "postgres":
        return PostgresAuditRepository()
    return InMemoryAuditRepository()


audit_log: AuditRepository = build_audit_repository()
