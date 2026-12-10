from __future__ import annotations

from dataclasses import dataclass, field
from uuid import uuid4


@dataclass
class Organization:
    id: str
    name: str


@dataclass
class OrganizationStore:
    items: dict[str, Organization] = field(default_factory=dict)

    def create(self, name: str, org_id: str | None = None) -> Organization:
        org = Organization(id=org_id or str(uuid4()), name=name)
        self.items[org.id] = org
        return org

    def get(self, org_id: str) -> Organization | None:
        return self.items.get(org_id)

    def list(self) -> list[Organization]:
        return list(self.items.values())


org_store = OrganizationStore()
