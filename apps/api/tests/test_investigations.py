from fastapi.testclient import TestClient

from app.core.outbox import outbox
from app.main import app
from app.modules.investigations.service import investigation_store


def setup_function() -> None:
    investigation_store.items.clear()
    outbox.items.clear()


def test_investigation_is_tenant_scoped() -> None:
    client = TestClient(app)
    h1 = {"X-Tenant-Id": "t1", "X-Actor-Id": "u1", "X-Role": "ADMIN"}
    h2 = {"X-Tenant-Id": "t2", "X-Actor-Id": "u2", "X-Role": "ADMIN"}

    created = client.post("/v1/investigations", json={"objective": "why did cost spike?", "trigger": "manual"}, headers=h1)
    assert created.status_code == 200
    inv_id = created.json()["id"]

    own = client.get(f"/v1/investigations/{inv_id}", headers=h1)
    assert own.status_code == 200

    denied = client.get(f"/v1/investigations/{inv_id}", headers=h2)
    assert denied.status_code == 404  # cross-tenant ids do not leak existence

    list2 = client.get("/v1/investigations", headers=h2)
    assert list2.status_code == 200
    assert list2.json()["items"] == []


def test_evidence_and_completion_are_tenant_scoped() -> None:
    client = TestClient(app)
    h1 = {"X-Tenant-Id": "t1", "X-Actor-Id": "u1", "X-Role": "ADMIN"}
    h2 = {"X-Tenant-Id": "t2", "X-Actor-Id": "u2", "X-Role": "ADMIN"}

    created = client.post("/v1/investigations", json={"objective": "cost spike", "trigger": "manual"}, headers=h1)
    inv_id = created.json()["id"]

    ev = client.post(f"/v1/investigations/{inv_id}/evidence", json={"source_type": "cost", "summary": "ec2 up", "confidence": 0.7}, headers=h1)
    assert ev.status_code == 200
    assert len(ev.json()["evidence"]) == 1

    denied = client.post(f"/v1/investigations/{inv_id}/evidence", json={"source_type": "cost", "summary": "x", "confidence": 0.1}, headers=h2)
    assert denied.status_code == 404

    done = client.post(f"/v1/investigations/{inv_id}/complete", json={"summary": "correlated with deploy", "confidence": 0.6}, headers=h1)
    assert done.status_code == 200
    body = done.json()
    assert body["status"] == "COMPLETED"
    assert body["conclusion"]["causal_claim"] == "correlated_or_suspected_not_proven"


def test_run_investigation_produces_evidence_and_conclusion() -> None:
    client = TestClient(app)
    h1 = {"X-Tenant-Id": "t1", "X-Actor-Id": "u1", "X-Role": "ADMIN"}

    created = client.post("/v1/investigations", json={"objective": "why spike", "trigger": "anomaly"}, headers=h1)
    inv_id = created.json()["id"]

    ran = client.post(
        f"/v1/investigations/{inv_id}/run",
        json={
            "signals": [
                {"service": "AmazonS3", "baseline": 100.0, "current": 110.0},
                {"service": "AmazonEC2", "baseline": 1000.0, "current": 1400.0},
            ],
            "deployments": [{"id": "dep-1"}],
        },
        headers=h1,
    )
    assert ran.status_code == 200
    body = ran.json()
    assert body["status"] == "COMPLETED"
    assert len(body["evidence"]) == 1
    assert body["conclusion"]["top_driver"]["service"] == "AmazonEC2"
    assert body["conclusion"]["causal_claim"] == "correlated_or_suspected_not_proven"


def test_run_emits_outbox_events() -> None:
    client = TestClient(app)
    h1 = {"X-Tenant-Id": "t1", "X-Actor-Id": "u1", "X-Role": "ADMIN"}

    created = client.post("/v1/investigations", json={"objective": "why spike", "trigger": "anomaly"}, headers=h1)
    inv_id = created.json()["id"]
    client.post(
        f"/v1/investigations/{inv_id}/run",
        json={"signals": [{"service": "AmazonEC2", "baseline": 100.0, "current": 150.0}], "deployments": []},
        headers=h1,
    )

    events = client.get("/v1/events/outbox", headers=h1)
    assert events.status_code == 200
    types = [e["event_type"] for e in events.json()["items"]]
    assert "InvestigationRequested" in types
    assert "InvestigationCompleted" in types
