"""Postgres organization registry tests: no cross-tenant listing or access."""

from __future__ import annotations

import uuid

import psycopg
import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app
from app.modules.organizations.service import PostgresOrganizationStore


def _db_available() -> bool:
    try:
        with psycopg.connect(settings.database_url, connect_timeout=2):
            return True
    except Exception:  # noqa: BLE001 - availability probe
        return False


pytestmark = pytest.mark.skipif(not _db_available(), reason="postgres not available")


@pytest.fixture()
def tenants() -> tuple[str, str]:
    t1, t2 = str(uuid.uuid4()), str(uuid.uuid4())
    yield t1, t2
    with psycopg.connect(settings.database_url) as conn, conn.cursor() as cur:
        cur.execute("DELETE FROM app.audit_log WHERE tenant_id IN (%s,%s)", (t1, t2))
        cur.execute("DELETE FROM app.organizations WHERE id IN (%s,%s)", (t1, t2))


def test_organization_is_created_and_visible_only_to_its_tenant(
    tenants: tuple[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    t1, t2 = tenants
    monkeypatch.setattr(
        "app.modules.organizations.routes.org_store", PostgresOrganizationStore()
    )
    client = TestClient(app)
    h1 = {"X-Tenant-Id": t1, "X-Actor-Id": "u1", "X-Role": "ADMIN"}
    h2 = {"X-Tenant-Id": t2, "X-Actor-Id": "u2", "X-Role": "ADMIN"}

    created = client.post("/v1/organizations", json={"name": "Acme"}, headers=h1)
    assert created.status_code == 200
    assert created.json() == {"id": t1, "name": "Acme"}

    assert client.get("/v1/organizations", headers=h1).json()["items"] == [
        {"id": t1, "name": "Acme"}
    ]
    assert client.get("/v1/organizations", headers=h2).json()["items"] == []
    assert client.get(f"/v1/organizations/{t1}", headers=h1).status_code == 200
    assert client.get(f"/v1/organizations/{t1}", headers=h2).status_code == 404

    # Creating again is an upsert, not a duplicate or an error.
    again = client.post("/v1/organizations", json={"name": "Acme 2"}, headers=h1)
    assert again.status_code == 200 and again.json()["name"] == "Acme 2"
    assert len(client.get("/v1/organizations", headers=h1).json()["items"]) == 1
