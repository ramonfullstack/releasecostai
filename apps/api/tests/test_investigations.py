from fastapi.testclient import TestClient

from app.main import app
from app.modules.investigations.service import investigation_store


def setup_function() -> None:
    investigation_store.items.clear()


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
    assert denied.status_code == 403

    list2 = client.get("/v1/investigations", headers=h2)
    assert list2.status_code == 200
    assert list2.json()["items"] == []
