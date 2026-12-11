from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol
from uuid import uuid4

from app.core.config import settings
from app.core.db import tenant_transaction


@dataclass
class Organization:
    id: str
    name: str


class OrganizationRepository(Protocol):
    def create(self, *, tenant_id: str, name: str) -> Organization: ...

    def get(self, *, tenant_id: str) -> Organization | None: ...


class OrganizationStore:
    """In-memory adapter for unit tests and local dev."""

    def __init__(self) -> None:
        self.items: dict[str, Organization] = {}

    def create(self, *, tenant_id: str, name: str) -> Organization:
        org = Organization(id=tenant_id or str(uuid4()), name=name)
        self.items[org.id] = org
        return org

    def get(self, *, tenant_id: str) -> Organization | None:
        return self.items.get(tenant_id)


class PostgresOrganizationStore:
    """Organizations keyed by tenant id.

    The table has no RLS because it is the tenant registry itself; every query is
    still bound to the caller's tenant id and there is no cross-tenant listing.
    """

    def create(self, *, tenant_id: str, name: str) -> Organization:
        with tenant_transaction(tenant_id) as cur:
            cur.execute(
                """
                INSERT INTO app.organizations (id, name) VALUES (%s, %s)
                ON CONFLICT (id) DO UPDATE SET name = EXCLUDED.name
                RETURNING id::text, name
                """,
                (tenant_id, name),
            )
            row = cur.fetchone()
        assert row is not None
        return Organization(id=row["id"], name=row["name"])

    def get(self, *, tenant_id: str) -> Organization | None:
        with tenant_transaction(tenant_id) as cur:
            cur.execute(
                "SELECT id::text, name FROM app.organizations WHERE id = %s", (tenant_id,)
            )
            row = cur.fetchone()
        return None if row is None else Organization(id=row["id"], name=row["name"])


def build_organization_store() -> OrganizationRepository:
    if settings.repository_mode == "postgres":
        return PostgresOrganizationStore()
    return OrganizationStore()


org_store: OrganizationRepository = build_organization_store()
