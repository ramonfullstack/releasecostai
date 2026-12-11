"""Postgres approval-gate tests (real DB + RLS)."""

from __future__ import annotations

import uuid

import psycopg
import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app
from app.modules.approvals.service import PostgresApprovalStore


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
            "INSERT INTO app.organizations (id, name) VALUES (%s,'apr-t1'),(%s,'apr-t2')",
            (t1, t2),
        )
    yield t1, t2
    with psycopg.connect(settings.database_url) as conn, conn.cursor() as cur:
        cur.execute("DELETE FROM app.approval_requests WHERE tenant_id IN (%s,%s)", (t1, t2))
        cur.execute("DELETE FROM app.audit_log WHERE tenant_id IN (%s,%s)", (t1, t2))
        cur.execute("DELETE FROM app.outbox_events WHERE tenant_id IN (%s,%s)", (t1, t2))
        cur.execute("DELETE FROM app.organizations WHERE id IN (%s,%s)", (t1, t2))


def test_store_is_tenant_scoped_and_first_decision_wins(tenants: tuple[str, str]) -> None:
    t1, t2 = tenants
    store = PostgresApprovalStore()

    req = store.create(
        tenant_id=t1, action_type="terraform.apply", target_ref="plan-1", requested_by="u1", reason="x"
    )
    assert [r.id for r in store.list_for_tenant(t1)] == [req.id]
    assert store.list_for_tenant(t2) == []

    with pytest.raises(KeyError):
        store.decide(approval_id=req.id, tenant_id=t2, actor_id="u2", approve=True)

    approved = store.decide(approval_id=req.id, tenant_id=t1, actor_id="u1", approve=True)
    assert approved.status == "APPROVED"
    assert approved.decided_by == "u1"

    # Second decision is a no-op: retries cannot flip an approved gate.
    again = store.decide(approval_id=req.id, tenant_id=t1, actor_id="u2", approve=False)
    assert again.status == "APPROVED"
    assert again.decided_by == "u1"


def test_api_approval_flow_uses_postgres_store(
    tenants: tuple[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    t1, t2 = tenants
    monkeypatch.setattr(
        "app.modules.approvals.routes.approval_store", PostgresApprovalStore()
    )
    client = TestClient(app)
    h1 = {"X-Tenant-Id": t1, "X-Actor-Id": "u1", "X-Role": "ADMIN"}
    h2 = {"X-Tenant-Id": t2, "X-Actor-Id": "u2", "X-Role": "ADMIN"}

    created = client.post(
        "/v1/approvals",
        json={"action_type": "terraform.apply", "target_ref": "plan-1", "reason": "review"},
        headers=h1,
    )
    assert created.status_code == 200
    approval_id = created.json()["id"]

    assert client.get("/v1/approvals", headers=h2).json()["items"] == []
    assert (
        client.post(
            f"/v1/approvals/{approval_id}/decision", json={"approve": True}, headers=h2
        ).status_code
        == 404
    )

    ok = client.post(
        f"/v1/approvals/{approval_id}/decision", json={"approve": True}, headers=h1
    )
    assert ok.status_code == 200 and ok.json()["status"] == "APPROVED"
