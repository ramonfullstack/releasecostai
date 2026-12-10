from fastapi.testclient import TestClient

from app.main import app
from app.modules.approvals.service import approval_store


def setup_function() -> None:
    approval_store.items.clear()


def test_approval_flow_is_tenant_scoped() -> None:
    client = TestClient(app)
    h1 = {"X-Tenant-Id": "t1", "X-Actor-Id": "u1", "X-Role": "ADMIN"}
    h2 = {"X-Tenant-Id": "t2", "X-Actor-Id": "u2", "X-Role": "ADMIN"}

    created = client.post(
        "/v1/approvals",
        json={"action_type": "terraform.apply", "target_ref": "plan-1", "reason": "review"},
        headers=h1,
    )
    assert created.status_code == 200
    approval_id = created.json()["id"]

    denied = client.post(f"/v1/approvals/{approval_id}/decision", json={"approve": True}, headers=h2)
    assert denied.status_code == 404

    ok = client.post(f"/v1/approvals/{approval_id}/decision", json={"approve": True}, headers=h1)
    assert ok.status_code == 200
    assert ok.json()["status"] == "APPROVED"


def test_mcp_tools_list_read_only() -> None:
    client = TestClient(app)
    h = {"X-Tenant-Id": "t1", "X-Actor-Id": "u1", "X-Role": "VIEWER"}
    res = client.get("/v1/mcp/tools", headers=h)
    assert res.status_code == 200
    body = res.json()
    assert body["mode"] == "read-only"
    names = [t["name"] for t in body["tools"]]
    assert "get_cloud_costs" in names
    assert "create_investigation" in names
