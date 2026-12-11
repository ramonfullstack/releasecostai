"""API-level evidence that tenant isolation holds with the Postgres adapters.

The in-memory unit tests prove application logic; these tests prove the same
guarantees through HTTP with real Postgres RLS behind the repositories.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app
from app.modules.audit.routes import audit_log as audit_log_route_target
from app.modules.audit.service import PostgresAuditRepository
from app.modules.integrations.repository import PostgresIntegrationRepository
from app.modules.integrations.routes import integration_store as integration_route_target


def _db_available() -> bool:
    import psycopg

    try:
        with psycopg.connect(settings.database_url, connect_timeout=2), psycopg.connect(
            settings.app_database_url, connect_timeout=2
        ):
            return True
    except Exception:  # noqa: BLE001
        return False


pytestmark = pytest.mark.skipif(not _db_available(), reason="postgres not available")


@pytest.fixture()
def postgres_stores(monkeypatch: pytest.MonkeyPatch) -> None:
    import app.modules.audit.routes as audit_routes
    import app.modules.integrations.routes as integration_routes

    postgres_audit = PostgresAuditRepository()
    monkeypatch.setattr(integration_routes, "integration_store", PostgresIntegrationRepository())
    # Routes import the audit service symbol eagerly, so both module namespaces
    # must point at the Postgres adapter for this test.
    monkeypatch.setattr(integration_routes, "audit_log", postgres_audit)
    monkeypatch.setattr(audit_routes, "audit_log", postgres_audit)


def _tenants() -> tuple[str, str]:
    import uuid

    import psycopg

    t1, t2 = str(uuid.uuid4()), str(uuid.uuid4())
    with psycopg.connect(settings.database_url) as conn, conn.cursor() as cur:
        cur.execute(
            "INSERT INTO app.organizations (id, name) VALUES (%s,'api-t1'),(%s,'api-t2')",
            (t1, t2),
        )
    return t1, t2


def _cleanup(t1: str, t2: str) -> None:
    import psycopg

    with psycopg.connect(settings.database_url) as conn, conn.cursor() as cur:
        cur.execute("DELETE FROM app.integrations WHERE tenant_id IN (%s,%s)", (t1, t2))
        cur.execute("DELETE FROM app.audit_log WHERE tenant_id IN (%s,%s)", (t1, t2))
        cur.execute("DELETE FROM app.organizations WHERE id IN (%s,%s)", (t1, t2))


@pytest.mark.usefixtures("postgres_stores")
def test_api_integrations_and_audit_are_tenant_isolated_with_rls() -> None:
    t1, t2 = _tenants()
    try:
        client = TestClient(app)
        h1 = {"X-Tenant-Id": t1, "X-Actor-Id": "u1", "X-Role": "ADMIN"}
        h2 = {"X-Tenant-Id": t2, "X-Actor-Id": "u2", "X-Role": "ADMIN"}

        created = client.post("/v1/integrations", json={"type": "aws", "name": "a-aws"}, headers=h1)
        assert created.status_code == 200

        list1 = client.get("/v1/integrations", headers=h1).json()["items"]
        list2 = client.get("/v1/integrations", headers=h2).json()["items"]
        assert len(list1) == 1 and list1[0]["tenant_id"] == t1
        assert list2 == []

        audit1 = client.get("/v1/audit", headers=h1).json()["items"]
        audit2 = client.get("/v1/audit", headers=h2).json()["items"]
        assert any(e["action"] == "integration.create" for e in audit1)
        assert all(e["tenant_id"] == t1 for e in audit1)
        assert audit2 == []
    finally:
        _cleanup(t1, t2)


def test_unused_targets_are_importable() -> None:
    # Guards against the monkeypatch targets silently drifting.
    assert integration_route_target is not None
    assert audit_log_route_target is not None


def test_postgres_outbox_receives_ingested_cost_events(monkeypatch: pytest.MonkeyPatch) -> None:
    import psycopg
    from psycopg.rows import dict_row

    from app.core.outbox import PostgresOutboxStore

    t1, t2 = _tenants()
    try:
        monkeypatch.setattr(
            "app.modules.costs.routes.outbox", PostgresOutboxStore()
        )
        client = TestClient(app)
        headers = {"X-Tenant-Id": t1, "X-Actor-Id": "u1", "X-Role": "FINOPS"}
        resp = client.post(
            "/v1/costs/ingest",
            json={
                "rows": [
                    {
                        "account_id": "a-1",
                        "service": "EC2",
                        "billing_period": "2026-01",
                        "amount": "10.00",
                    }
                ]
            },
            headers=headers,
        )
        assert resp.status_code == 200

        with (
            psycopg.connect(settings.database_url, row_factory=dict_row) as conn,
            conn.cursor() as cur,
        ):
            cur.execute(
                """
                SELECT event_type, payload FROM app.outbox_events
                WHERE tenant_id = %s ORDER BY occurred_at DESC LIMIT 1
                """,
                (t1,),
            )
            row = cur.fetchone()
        assert row is not None
        assert row["event_type"] == "CloudCostIngested"
        assert row["payload"]["record_count"] == 1
    finally:
        with psycopg.connect(settings.database_url) as conn, conn.cursor() as cur:
            cur.execute("DELETE FROM app.outbox_events WHERE tenant_id IN (%s,%s)", (t1, t2))
        _cleanup(t1, t2)
