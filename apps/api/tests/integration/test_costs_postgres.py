"""Postgres cost persistence tests (real DB + RLS)."""

from __future__ import annotations

import uuid
from decimal import Decimal

import psycopg
import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app
from app.modules.costs.service import PostgresCostStore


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
            "INSERT INTO app.organizations (id, name) VALUES (%s,'cost-t1'),(%s,'cost-t2')",
            (t1, t2),
        )
    yield t1, t2
    with psycopg.connect(settings.database_url) as conn, conn.cursor() as cur:
        cur.execute("DELETE FROM app.cost_records WHERE tenant_id IN (%s,%s)", (t1, t2))
        cur.execute("DELETE FROM app.audit_log WHERE tenant_id IN (%s,%s)", (t1, t2))
        cur.execute("DELETE FROM app.outbox_events WHERE tenant_id IN (%s,%s)", (t1, t2))
        cur.execute("DELETE FROM app.organizations WHERE id IN (%s,%s)", (t1, t2))


ROWS = [
    {
        "account_id": "a1",
        "service": "AmazonEC2",
        "billing_period": "2026-10",
        "amount": "100.00",
        "currency": "USD",
    },
    {
        "account_id": "a1",
        "service": "AmazonS3",
        "billing_period": "2026-10",
        "amount": "20.00",
        "currency": "USD",
    },
]


def test_ingest_is_idempotent_and_summary_matches(tenants: tuple[str, str]) -> None:
    t1, _ = tenants
    store = PostgresCostStore()

    assert store.ingest(tenant_id=t1, rows=ROWS) == 2
    # Same rows again: natural key dedupe, nothing inserted.
    assert store.ingest(tenant_id=t1, rows=ROWS) == 0
    # Numerically equal amount with different text representation is a duplicate.
    assert store.ingest(tenant_id=t1, rows=[{**ROWS[0], "amount": "100.000000"}]) == 0

    summary = store.summary(tenant_id=t1, billing_period="2026-10")
    assert summary["total"] == "120.00"
    assert summary["by_service"] == {"AmazonEC2": "100.00", "AmazonS3": "20.00"}
    assert summary["record_count"] == 2


def test_summary_isolated_between_tenants(tenants: tuple[str, str]) -> None:
    t1, t2 = tenants
    store = PostgresCostStore()
    store.ingest(tenant_id=t1, rows=ROWS)

    assert store.summary(tenant_id=t2, billing_period="2026-10")["total"] == "0.00"
    assert store.summary(tenant_id=t2)["record_count"] == 0


def test_rls_blocks_cross_tenant_cost_insert(tenants: tuple[str, str]) -> None:
    t1, t2 = tenants
    with (
        pytest.raises(psycopg.errors.InsufficientPrivilege),
        psycopg.connect(settings.app_database_url) as conn,
        conn.cursor() as cur,
    ):
        cur.execute("SELECT set_config('app.tenant_id', %s, true)", (t1,))
        cur.execute(
            """
            INSERT INTO app.cost_records
              (tenant_id, account_id, service, billing_period, amount)
            VALUES (%s, 'a1', 'EC2', '2026-10', %s)
            """,
            (t2, Decimal("1.00")),
        )


def test_api_ingest_and_summary_use_postgres_store(
    tenants: tuple[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    t1, t2 = tenants
    monkeypatch.setattr("app.modules.costs.routes.cost_store", PostgresCostStore())
    client = TestClient(app)
    h1 = {"X-Tenant-Id": t1, "X-Actor-Id": "u1", "X-Role": "FINOPS"}
    h2 = {"X-Tenant-Id": t2, "X-Actor-Id": "u2", "X-Role": "FINOPS"}

    r1 = client.post("/v1/costs/ingest", json={"rows": ROWS}, headers=h1)
    assert r1.status_code == 200 and r1.json()["ingested"] == 2
    assert client.post("/v1/costs/ingest", json={"rows": ROWS}, headers=h1).json()["ingested"] == 0

    s1 = client.get("/v1/costs/summary", params={"billing_period": "2026-10"}, headers=h1).json()
    s2 = client.get("/v1/costs/summary", params={"billing_period": "2026-10"}, headers=h2).json()
    assert s1["total"] == "120.00"
    assert s2["total"] == "0.00"
