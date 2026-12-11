from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from app.core.config import settings
from app.core.db import tenant_transaction


@dataclass
class Integration:
    id: str
    tenant_id: str
    type: str
    name: str
    status: str
    read_only: bool
    created_at: str


class IntegrationRepository(Protocol):
    def create(self, *, tenant_id: str, type: str, name: str) -> Integration: ...

    def list_for_tenant(self, tenant_id: str) -> list[Integration]: ...


ALLOWED_TYPES = {"aws", "github", "otel"}


def _validate(integration_type: str) -> None:
    if integration_type not in ALLOWED_TYPES:
        raise ValueError("unsupported integration type")


class InMemoryIntegrationRepository:
    def __init__(self) -> None:
        self.items: dict[str, Integration] = {}

    def create(self, *, tenant_id: str, type: str, name: str) -> Integration:
        from uuid import uuid4

        _validate(type)
        integration = Integration(
            id=str(uuid4()),
            tenant_id=tenant_id,
            type=type,
            name=name,
            status="connected",
            read_only=True,
            created_at=datetime.now().isoformat(),
        )
        self.items[integration.id] = integration
        return integration

    def list_for_tenant(self, tenant_id: str) -> list[Integration]:
        return [i for i in self.items.values() if i.tenant_id == tenant_id]


class PostgresIntegrationRepository:
    """Tenant-isolated repository. Requires the non-superuser app role + RLS."""

    def create(self, *, tenant_id: str, type: str, name: str) -> Integration:
        _validate(type)
        with tenant_transaction(tenant_id) as cur:
            cur.execute(
                """
                INSERT INTO app.integrations (tenant_id, type, name)
                VALUES (%s, %s, %s)
                RETURNING id::text, tenant_id::text, type, name, status, read_only, created_at
                """,
                (tenant_id, type, name),
            )
            row = cur.fetchone()
        assert row is not None
        return Integration(
            id=row["id"],
            tenant_id=row["tenant_id"],
            type=row["type"],
            name=row["name"],
            status=row["status"],
            read_only=row["read_only"],
            created_at=row["created_at"].isoformat(),
        )

    def list_for_tenant(self, tenant_id: str) -> list[Integration]:
        with tenant_transaction(tenant_id) as cur:
            cur.execute(
                """
                SELECT id::text, tenant_id::text, type, name, status, read_only, created_at
                FROM app.integrations
                ORDER BY created_at DESC
                """
            )
            rows = cur.fetchall()
        return [
            Integration(
                id=r["id"],
                tenant_id=r["tenant_id"],
                type=r["type"],
                name=r["name"],
                status=r["status"],
                read_only=r["read_only"],
                created_at=r["created_at"].isoformat(),
            )
            for r in rows
        ]


def build_integration_repository() -> IntegrationRepository:
    if settings.repository_mode == "postgres":
        return PostgresIntegrationRepository()
    return InMemoryIntegrationRepository()
