from fastapi.testclient import TestClient

from app.main import app
from app.modules.audit.service import audit_log
from app.modules.integrations.service import integration_store
from app.modules.organizations.service import org_store


def setup_function() -> None:
    # reset in-memory stores for deterministic tests
    org_store.items.clear()
    integration_store.items.clear()
    audit_log.entries.clear()


def test_integration_list_is_tenant_scoped() -> None:
    client = TestClient(app)
    h1 = {"X-Tenant-Id": "t1", "X-Actor-Id": "u1", "X-Role": "ADMIN"}
    h2 = {"X-Tenant-Id": "t2", "X-Actor-Id": "u2", "X-Role": "ADMIN"}

    r1 = client.post("/v1/integrations", json={"type": "aws", "name": "prod-aws"}, headers=h1)
    assert r1.status_code == 200
    r2 = client.post("/v1/integrations", json={"type": "github", "name": "gh"}, headers=h2)
    assert r2.status_code == 200

    list1 = client.get("/v1/integrations", headers=h1)
    list2 = client.get("/v1/integrations", headers=h2)
    assert list1.status_code == 200
    assert list2.status_code == 200

    items1 = list1.json()["items"]
    items2 = list2.json()["items"]
    assert len(items1) == 1
    assert items1[0]["tenant_id"] == "t1"
    assert len(items2) == 1
    assert items2[0]["tenant_id"] == "t2"


def test_audit_is_tenant_scoped_and_requires_role() -> None:
    client = TestClient(app)
    h1 = {"X-Tenant-Id": "t1", "X-Actor-Id": "u1", "X-Role": "ADMIN"}
    h2 = {"X-Tenant-Id": "t2", "X-Actor-Id": "u2", "X-Role": "ADMIN"}
    viewer = {"X-Tenant-Id": "t1", "X-Actor-Id": "u3", "X-Role": "VIEWER"}

    client.post("/v1/integrations", json={"type": "aws", "name": "prod-aws"}, headers=h1)
    client.post("/v1/integrations", json={"type": "aws", "name": "prod-aws-2"}, headers=h2)

    forbidden = client.get("/v1/audit", headers=viewer)
    assert forbidden.status_code == 403

    a1 = client.get("/v1/audit", headers=h1)
    a2 = client.get("/v1/audit", headers=h2)
    assert a1.status_code == 200
    assert a2.status_code == 200
    assert all(e["tenant_id"] == "t1" for e in a1.json()["items"])
    assert all(e["tenant_id"] == "t2" for e in a2.json()["items"])


def test_cross_tenant_org_get_denied() -> None:
    client = TestClient(app)
    h1 = {"X-Tenant-Id": "t1", "X-Actor-Id": "u1", "X-Role": "ADMIN"}
    h2 = {"X-Tenant-Id": "t2", "X-Actor-Id": "u2", "X-Role": "VIEWER"}

    created = client.post("/v1/organizations", json={"name": "Acme"}, headers=h1)
    assert created.status_code == 200

    denied = client.get("/v1/organizations/t1", headers=h2)
    assert denied.status_code == 404  # cross-tenant ids do not leak existence

    # A tenant only ever sees its own organization in the list.
    assert client.get("/v1/organizations", headers=h1).json()["items"] == [
        {"id": "t1", "name": "Acme"}
    ]
    assert client.get("/v1/organizations", headers=h2).json()["items"] == []
