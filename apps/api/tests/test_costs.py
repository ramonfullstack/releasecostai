from fastapi.testclient import TestClient

from app.core.outbox import outbox
from app.main import app
from app.modules.costs.service import cost_store


def setup_function() -> None:
    cost_store.items.clear()
    outbox.items.clear()


def test_cost_ingest_and_summary_are_tenant_scoped() -> None:
    client = TestClient(app)
    h1 = {"X-Tenant-Id": "t1", "X-Actor-Id": "u1", "X-Role": "ADMIN"}
    h2 = {"X-Tenant-Id": "t2", "X-Actor-Id": "u2", "X-Role": "ADMIN"}

    rows = [
        {"account_id": "a1", "service": "AmazonEC2", "billing_period": "2026-10", "amount": "100.00", "currency": "USD"},
        {"account_id": "a1", "service": "AmazonS3", "billing_period": "2026-10", "amount": "20.00", "currency": "USD"},
    ]
    r1 = client.post("/v1/costs/ingest", json={"rows": rows}, headers=h1)
    assert r1.status_code == 200
    assert r1.json()["ingested"] == 2

    # idempotent
    r1b = client.post("/v1/costs/ingest", json={"rows": rows}, headers=h1)
    assert r1b.json()["ingested"] == 0

    client.post("/v1/costs/ingest", json={"rows": [rows[0]]}, headers=h2)

    s1 = client.get("/v1/costs/summary", params={"billing_period": "2026-10"}, headers=h1)
    s2 = client.get("/v1/costs/summary", params={"billing_period": "2026-10"}, headers=h2)
    assert s1.json()["total"] == "120.00"
    assert s2.json()["total"] == "100.00"

    events = client.get("/v1/events/outbox", headers=h1).json()["items"]
    assert any(e["event_type"] == "CloudCostIngested" for e in events)


def test_anomaly_detection_emits_events() -> None:
    client = TestClient(app)
    h1 = {"X-Tenant-Id": "t1", "X-Actor-Id": "u1", "X-Role": "FINOPS"}
    res = client.post(
        "/v1/costs/anomalies/detect",
        json={"signals": [{"service": "AmazonEC2", "baseline": [10,11,9,10,10,11], "current": 30}]},
        headers=h1,
    )
    assert res.status_code == 200
    body = res.json()
    assert body["anomaly_count"] == 1
    assert body["items"][0]["is_anomaly"] is True

    events = client.get("/v1/events/outbox", headers={"X-Tenant-Id": "t1", "X-Actor-Id": "u1", "X-Role": "ADMIN"}).json()["items"]
    assert any(e["event_type"] == "CostAnomalyDetected" for e in events)
