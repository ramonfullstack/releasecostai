from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Protocol
from uuid import uuid4

from app.core.config import settings
from app.core.db import tenant_transaction


@dataclass
class ApprovalRequest:
    id: str
    tenant_id: str
    action_type: str
    target_ref: str
    status: str
    requested_by: str
    reason: str
    created_at: str
    decided_by: str | None = None
    decided_at: str | None = None


class ApprovalRepository(Protocol):
    def create(
        self,
        *,
        tenant_id: str,
        action_type: str,
        target_ref: str,
        requested_by: str,
        reason: str,
    ) -> ApprovalRequest: ...

    def list_for_tenant(self, tenant_id: str) -> list[ApprovalRequest]: ...

    def get(self, approval_id: str, *, tenant_id: str) -> ApprovalRequest | None: ...

    def decide(
        self, *, approval_id: str, tenant_id: str, actor_id: str, approve: bool
    ) -> ApprovalRequest: ...


class ApprovalStore:
    """In-memory adapter for unit tests and local dev."""

    def __init__(self) -> None:
        self.items: dict[str, ApprovalRequest] = {}

    def create(
        self,
        *,
        tenant_id: str,
        action_type: str,
        target_ref: str,
        requested_by: str,
        reason: str,
    ) -> ApprovalRequest:
        req = ApprovalRequest(
            id=str(uuid4()),
            tenant_id=tenant_id,
            action_type=action_type,
            target_ref=target_ref,
            status="PENDING",
            requested_by=requested_by,
            reason=reason,
            created_at=datetime.now(UTC).isoformat(),
        )
        self.items[req.id] = req
        return req

    def list_for_tenant(self, tenant_id: str) -> list[ApprovalRequest]:
        return [i for i in self.items.values() if i.tenant_id == tenant_id]

    def get(self, approval_id: str, *, tenant_id: str) -> ApprovalRequest | None:
        req = self.items.get(approval_id)
        if req is None or req.tenant_id != tenant_id:
            return None
        return req

    def decide(
        self, *, approval_id: str, tenant_id: str, actor_id: str, approve: bool
    ) -> ApprovalRequest:
        req = self.items.get(approval_id)
        if not req or req.tenant_id != tenant_id:
            raise KeyError("approval not found")
        if req.status != "PENDING":
            return req
        req.status = "APPROVED" if approve else "REJECTED"
        req.decided_by = actor_id
        req.decided_at = datetime.now(UTC).isoformat()
        return req


def _to_approval(row: dict) -> ApprovalRequest:
    return ApprovalRequest(
        id=row["id"],
        tenant_id=row["tenant_id"],
        action_type=row["action_type"],
        target_ref=row["target_ref"],
        status=row["status"],
        requested_by=row["requested_by"],
        reason=row["reason"],
        created_at=row["created_at"].isoformat(),
        decided_by=row["decided_by"],
        decided_at=row["decided_at"].isoformat() if row["decided_at"] else None,
    )


_SELECT = """
SELECT id::text, tenant_id::text, action_type, target_ref, status, requested_by,
       reason, created_at, decided_by, decided_at
FROM app.approval_requests
"""


class PostgresApprovalStore:
    """Tenant-isolated approval gates behind RLS.

    Decisions are first-write-wins: an already-decided request is returned
    unchanged, which makes repeated approvals idempotent for retries.
    """

    def create(
        self,
        *,
        tenant_id: str,
        action_type: str,
        target_ref: str,
        requested_by: str,
        reason: str,
    ) -> ApprovalRequest:
        with tenant_transaction(tenant_id) as cur:
            cur.execute(
                """
                INSERT INTO app.approval_requests
                  (tenant_id, action_type, target_ref, status, requested_by, reason)
                VALUES (%s, %s, %s, 'PENDING', %s, %s)
                RETURNING id::text, tenant_id::text, action_type, target_ref, status,
                          requested_by, reason, created_at, decided_by, decided_at
                """,
                (tenant_id, action_type, target_ref, requested_by, reason),
            )
            row = cur.fetchone()
        assert row is not None
        return _to_approval(row)

    def list_for_tenant(self, tenant_id: str) -> list[ApprovalRequest]:
        with tenant_transaction(tenant_id) as cur:
            cur.execute(f"{_SELECT} ORDER BY created_at DESC")
            rows = cur.fetchall()
        return [_to_approval(r) for r in rows]

    def get(self, approval_id: str, *, tenant_id: str) -> ApprovalRequest | None:
        with tenant_transaction(tenant_id) as cur:
            cur.execute(f"{_SELECT} WHERE id = %s", (approval_id,))
            row = cur.fetchone()
        return None if row is None else _to_approval(row)

    def decide(
        self, *, approval_id: str, tenant_id: str, actor_id: str, approve: bool
    ) -> ApprovalRequest:
        status = "APPROVED" if approve else "REJECTED"
        with tenant_transaction(tenant_id) as cur:
            cur.execute(
                """
                UPDATE app.approval_requests
                SET status = %s, decided_by = %s, decided_at = now()
                WHERE id = %s AND status = 'PENDING'
                RETURNING id::text, tenant_id::text, action_type, target_ref, status,
                          requested_by, reason, created_at, decided_by, decided_at
                """,
                (status, actor_id, approval_id),
            )
            row = cur.fetchone()
            if row is None:
                cur.execute(f"{_SELECT} WHERE id = %s", (approval_id,))
                row = cur.fetchone()
        if row is None:
            raise KeyError("approval not found")
        return _to_approval(row)


def build_approval_store() -> ApprovalRepository:
    if settings.repository_mode == "postgres":
        return PostgresApprovalStore()
    return ApprovalStore()


approval_store: ApprovalRepository = build_approval_store()
