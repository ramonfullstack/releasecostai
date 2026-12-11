"""Executable MCP tool tests (in-memory adapters)."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.core.outbox import outbox
from app.main import app
from app.modules.approvals.service import approval_store
from app.modules.audit.service import audit_log
from app.modules.costs.service import cost_store
from app.modules.investigations.service import investigation_store


def setup_function() -> None:
    approval_store.items.clear()
    cost_store.items.clear()
    investigation_store.items.clear()
    outbox.items.clear()
    audit_log.entries.clear()


def _h(role: str = "ADMIN") -> dict[str, str]:
    return {"X-Tenant-Id": "t1", "X-Actor-Id": "u1", "X-Role": role}


def _client() -> TestClient:
    return TestClient(app)


def test_get_cloud_costs_reads_real_tenant_data() -> None:
    client = _client()
    client.post(
        "/v1/costs/ingest",
        json={
            "rows": [
                {
                    "account_id": "a1",
                    "service": "EC2",
                    "billing_period": "2026-10",
                    "amount": "10.00",
                }
            ]
        },
        headers=_h(),
    )

    res = client.post(
        "/v1/mcp/call",
        json={"tool": "get_cloud_costs", "arguments": {"billing_period": "2026-10"}},
        headers=_h("VIEWER"),
    )
    assert res.status_code == 200
    body = res.json()["result"]
    assert body["total"] == "10.00"
    assert body["by_service"] == {"EC2": "10.00"}


def test_unknown_tool_and_bad_input_are_rejected() -> None:
    client = _client()
    assert (
        client.post("/v1/mcp/call", json={"tool": "rm_rf"}, headers=_h()).status_code == 404
    )
    assert (
        client.post(
            "/v1/mcp/call", json={"tool": "analyze_cost_anomalies", "arguments": {}}, headers=_h()
        ).status_code
        == 400
    )


def test_write_tool_requires_approved_gate() -> None:
    client = _client()
    write = {"tool": "create_investigation", "arguments": {"objective": "why spike"}}

    # No approval at all.
    assert client.post("/v1/mcp/call", json=write, headers=_h()).status_code == 403

    # Pending approval is not enough.
    created = client.post(
        "/v1/approvals",
        json={"action_type": "mcp", "target_ref": "mcp.create_investigation"},
        headers=_h(),
    )
    approval_id = created.json()["id"]
    denied = client.post(
        "/v1/mcp/call",
        json={**write, "arguments": {"objective": "why spike", "approval_id": approval_id}},
        headers=_h(),
    )
    assert denied.status_code == 403

    # After a human decision, the tool runs and creates a real investigation.
    client.post(
        f"/v1/approvals/{approval_id}/decision", json={"approve": True}, headers=_h()
    )
    allowed = client.post(
        "/v1/mcp/call",
        json={**write, "arguments": {"objective": "why spike", "approval_id": approval_id}},
        headers=_h(),
    )
    assert allowed.status_code == 200
    inv_id = allowed.json()["result"]["id"]
    assert client.get(f"/v1/investigations/{inv_id}", headers=_h()).status_code == 200


def test_approval_must_match_tool_target() -> None:
    client = _client()
    created = client.post(
        "/v1/approvals",
        json={"action_type": "terraform.apply", "target_ref": "plan-1"},
        headers=_h(),
    )
    approval_id = created.json()["id"]
    client.post(
        f"/v1/approvals/{approval_id}/decision", json={"approve": True}, headers=_h()
    )

    res = client.post(
        "/v1/mcp/call",
        json={
            "tool": "create_investigation",
            "arguments": {"objective": "x", "approval_id": approval_id},
        },
        headers=_h(),
    )
    assert res.status_code == 403


def test_tool_calls_are_audited() -> None:
    client = _client()
    client.post(
        "/v1/mcp/call",
        json={"tool": "get_cloud_costs", "arguments": {}},
        headers=_h(),
    )
    actions = [(e.action, e.outcome) for e in audit_log.list_for_tenant("t1")]
    assert ("mcp.tool.call", "ok") in actions
