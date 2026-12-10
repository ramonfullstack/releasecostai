from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from uuid import uuid4


@dataclass
class Integration:
    id: str
    tenant_id: str
    type: str
    name: str
    status: str
    read_only: bool
    created_at: str


@dataclass
class IntegrationStore:
    items: dict[str, Integration] = field(default_factory=dict)

    def create(self, *, tenant_id: str, type: str, name: str) -> Integration:
        allowed = {"aws", "github", "otel"}
        if type not in allowed:
            raise ValueError("unsupported integration type")
        integration = Integration(
            id=str(uuid4()),
            tenant_id=tenant_id,
            type=type,
            name=name,
            status="connected",
            read_only=True,
            created_at=datetime.now(UTC).isoformat(),
        )
        self.items[integration.id] = integration
        return integration

    def list_for_tenant(self, tenant_id: str) -> list[Integration]:
        # Tenant filter prevents cross-tenant reads in app layer; DB RLS required in prod.
        return [i for i in self.items.values() if i.tenant_id == tenant_id]


integration_store = IntegrationStore()
