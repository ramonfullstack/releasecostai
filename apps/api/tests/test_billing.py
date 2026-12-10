from fastapi.testclient import TestClient

from app.main import app
from app.modules.billing.service import billing_store


def setup_function() -> None:
    billing_store.records.clear()


def test_usage_summary_is_tenant_scoped() -> None:
    client = TestClient(app)
    h1 = {"X-Tenant-Id": "t1", "X-Actor-Id": "u1", "X-Role": "ADMIN"}
    h2 = {"X-Tenant-Id": "t2", "X-Actor-Id": "u2", "X-Role": "ADMIN"}

    client.post("/v1/billing/usage", json={"meter": "investigations", "quantity": 2, "period": "2026-12"}, headers=h1)
    client.post("/v1/billing/usage", json={"meter": "investigations", "quantity": 5, "period": "2026-12"}, headers=h2)

    s1 = client.get("/v1/billing/usage/summary", params={"period": "2026-12"}, headers=h1)
    assert s1.status_code == 200
    assert s1.json()["totals"]["investigations"] == 2
