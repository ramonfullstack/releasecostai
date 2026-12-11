"""Postgres billing usage metering tests (real DB + RLS)."""

from __future__ import annotations

import uuid

import psycopg
import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app
from app.modules.billing.service import PostgresBillingStore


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
            "INSERT INTO app.organizations (id, name) VALUES (%s,'bill-t1'),(%s,'bill-t2')",
            (t1, t2),
        )
    yield t1, t2
    with psycopg.connect(settings.database_url) as conn, conn.cursor() as cur:
        cur.execute("DELETE FROM app.usage_records WHERE tenant_id IN (%s,%s)", (t1, t2))
        cur.execute("DELETE FROM app.organizations WHERE id IN (%s,%s)", (t1, t2))


def test_usage_summary_is_tenant_scoped(tenants: tuple[str, str]) -> None:
    t1, t2 = tenants
    store = PostgresBillingStore()

    store.record(tenant_id=t1, meter="investigations", quantity=2, period="2026-12")
    store.record(tenant_id=t1, meter="investigations", quantity=3, period="2026-12")
    store.record(tenant_id=t1, meter="reports", quantity=1, period="2026-12")
    store.record(tenant_id=t2, meter="investigations", quantity=9, period="2026-12")

    s1 = store.summary(tenant_id=t1, period="2026-12")
    assert s1["totals"] == {"investigations": 5, "reports": 1}
    assert s1["record_count"] == 3
    assert store.summary(tenant_id=t2, period="2026-12")["totals"] == {"investigations": 9}
    assert store.summary(tenant_id=t2, period="2026-11")["record_count"] == 0


def test_api_usage_uses_postgres_store(
    tenants: tuple[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    t1, t2 = tenants
    monkeypatch.setattr("app.modules.billing.routes.billing_store", PostgresBillingStore())
    client = TestClient(app)
    h1 = {"X-Tenant-Id": t1, "X-Actor-Id": "u1", "X-Role": "FINOPS"}
    h2 = {"X-Tenant-Id": t2, "X-Actor-Id": "u2", "X-Role": "FINOPS"}

    assert (
        client.post(
            "/v1/billing/usage",
            json={"meter": "investigations", "quantity": 4, "period": "2026-12"},
            headers=h1,
        ).status_code
        == 200
    )
    s1 = client.get("/v1/billing/usage/summary", params={"period": "2026-12"}, headers=h1)
    s2 = client.get("/v1/billing/usage/summary", params={"period": "2026-12"}, headers=h2)
    assert s1.json()["totals"] == {"investigations": 4}
    assert s2.json()["totals"] == {}
