"""Postgres investigation persistence tests (real DB + RLS)."""

from __future__ import annotations

import uuid

import psycopg
import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app
from app.modules.investigations.repository import PostgresInvestigationStore


def _db_available() -> bool:
    try:
        with psycopg.connect(settings.database_url, connect_timeout=2), psycopg.connect(
            settings.app_database_url, connect_timeout=2
        ):
            return True
    except Exception:  # noqa: BLE001 - availability probe
        return False


pytestmark = pytest.mark.skipif(not _db_available(), reason="postgres not available")


@pytest.fixture()
def tenants() -> tuple[str, str]:
    t1, t2 = str(uuid.uuid4()), str(uuid.uuid4())
    with psycopg.connect(settings.database_url) as conn, conn.cursor() as cur:
        cur.execute(
            "INSERT INTO app.organizations (id, name) VALUES (%s,'inv-t1'),(%s,'inv-t2')",
            (t1, t2),
        )
    yield t1, t2
    with psycopg.connect(settings.database_url) as conn, conn.cursor() as cur:
        cur.execute(
            "DELETE FROM app.investigation_evidence WHERE tenant_id IN (%s,%s)", (t1, t2)
        )
        cur.execute("DELETE FROM app.investigations WHERE tenant_id IN (%s,%s)", (t1, t2))
        cur.execute("DELETE FROM app.audit_log WHERE tenant_id IN (%s,%s)", (t1, t2))
        cur.execute("DELETE FROM app.outbox_events WHERE tenant_id IN (%s,%s)", (t1, t2))
        cur.execute("DELETE FROM app.organizations WHERE id IN (%s,%s)", (t1, t2))


def test_store_isolates_tenants(tenants: tuple[str, str]) -> None:
    t1, t2 = tenants
    store = PostgresInvestigationStore()

    a = store.create(tenant_id=t1, objective="why ec2", trigger="manual")
    store.create(tenant_id=t2, objective="why s3", trigger="manual")

    assert [i.id for i in store.list_for_tenant(t1)] == [a.id]
    assert all(i.tenant_id == t2 for i in store.list_for_tenant(t2))
    assert store.get(a.id, tenant_id=t2) is None


def test_store_persists_evidence_and_completion(tenants: tuple[str, str]) -> None:
    t1, _ = tenants
    store = PostgresInvestigationStore()
    inv = store.create(tenant_id=t1, objective="spike", trigger="anomaly")

    updated = store.add_evidence(
        inv_id=inv.id,
        tenant_id=t1,
        evidence={"source_type": "cost", "summary": "ec2 up", "confidence": 0.7, "details": {"x": 1}},
    )
    assert len(updated.evidence) == 1
    assert updated.evidence[0]["details"] == {"x": 1}
    assert updated.status == "REQUESTED"

    done = store.complete(
        inv_id=inv.id,
        tenant_id=t1,
        conclusion={"summary": "correlated", "confidence": 0.5},
    )
    assert done.status == "COMPLETED"
    assert done.conclusion is not None and done.conclusion["summary"] == "correlated"
    assert len(done.evidence) == 1


def test_store_cannot_mutate_other_tenant(
    tenants: tuple[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    t1, t2 = tenants
    store = PostgresInvestigationStore()
    inv = store.create(tenant_id=t1, objective="x", trigger="manual")

    with pytest.raises(KeyError):
        store.add_evidence(
            inv_id=inv.id,
            tenant_id=t2,
            evidence={"source_type": "cost", "summary": "sneaky", "confidence": 0.1},
        )
    with pytest.raises(KeyError):
        store.complete(inv_id=inv.id, tenant_id=t2, conclusion={"summary": "sneaky"})


def test_api_uses_postgres_store_end_to_end(
    tenants: tuple[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    t1, t2 = tenants
    monkeypatch.setattr(
        "app.modules.investigations.routes.investigation_store",
        PostgresInvestigationStore(),
    )
    client = TestClient(app)
    h1 = {"X-Tenant-Id": t1, "X-Actor-Id": "u1", "X-Role": "ADMIN"}
    h2 = {"X-Tenant-Id": t2, "X-Actor-Id": "u2", "X-Role": "ADMIN"}

    created = client.post(
        "/v1/investigations", json={"objective": "why spike", "trigger": "manual"}, headers=h1
    )
    assert created.status_code == 200
    inv_id = created.json()["id"]

    assert client.get(f"/v1/investigations/{inv_id}", headers=h1).status_code == 200
    assert client.get(f"/v1/investigations/{inv_id}", headers=h2).status_code == 404
    assert client.get("/v1/investigations", headers=h2).json()["items"] == []

    run = client.post(
        f"/v1/investigations/{inv_id}/run",
        json={"signals": [{"service": "EC2", "baseline": 10, "current": 20}], "deployments": [{}]},
        headers=h1,
    )
    assert run.status_code == 200
    body = run.json()
    assert body["status"] == "COMPLETED"
    assert len(body["evidence"]) == 1
