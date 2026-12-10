from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from uuid import uuid4


@dataclass
class Investigation:
    id: str
    tenant_id: str
    objective: str
    trigger: str
    status: str
    created_at: str
    evidence: list[dict] = field(default_factory=list)
    conclusion: dict | None = None


@dataclass
class InvestigationStore:
    items: dict[str, Investigation] = field(default_factory=dict)

    def create(self, *, tenant_id: str, objective: str, trigger: str) -> Investigation:
        inv = Investigation(
            id=str(uuid4()),
            tenant_id=tenant_id,
            objective=objective,
            trigger=trigger,
            status="REQUESTED",
            created_at=datetime.now(UTC).isoformat(),
        )
        self.items[inv.id] = inv
        return inv

    def list_for_tenant(self, tenant_id: str) -> list[Investigation]:
        return [i for i in self.items.values() if i.tenant_id == tenant_id]

    def get(self, inv_id: str) -> Investigation | None:
        return self.items.get(inv_id)

    def add_evidence(self, *, inv_id: str, tenant_id: str, evidence: dict) -> Investigation:
        inv = self.get(inv_id)
        if not inv or inv.tenant_id != tenant_id:
            raise KeyError("investigation not found")
        inv.evidence.append(evidence)
        return inv

    def complete(self, *, inv_id: str, tenant_id: str, conclusion: dict) -> Investigation:
        inv = self.get(inv_id)
        if not inv or inv.tenant_id != tenant_id:
            raise KeyError("investigation not found")
        inv.status = "COMPLETED"
        inv.conclusion = conclusion
        return inv


investigation_store = InvestigationStore()
