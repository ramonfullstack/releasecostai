from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from uuid import uuid4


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


@dataclass
class ApprovalStore:
    items: dict[str, ApprovalRequest] = field(default_factory=dict)

    def create(self, *, tenant_id: str, action_type: str, target_ref: str, requested_by: str, reason: str) -> ApprovalRequest:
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

    def decide(self, *, approval_id: str, tenant_id: str, actor_id: str, approve: bool) -> ApprovalRequest:
        req = self.items.get(approval_id)
        if not req or req.tenant_id != tenant_id:
            raise KeyError("approval not found")
        if req.status != "PENDING":
            return req
        req.status = "APPROVED" if approve else "REJECTED"
        req.decided_by = actor_id
        req.decided_at = datetime.now(UTC).isoformat()
        return req


approval_store = ApprovalStore()
