"""Postgres graph persistence and traversal tests (real DB + RLS)."""

from __future__ import annotations

import uuid

import psycopg
import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app
from app.modules.graph.service import PostgresGraphStore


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
            "INSERT INTO app.organizations (id, name) VALUES (%s,'graph-t1'),(%s,'graph-t2')",
            (t1, t2),
        )
    yield t1, t2
    with psycopg.connect(settings.database_url) as conn, conn.cursor() as cur:
        cur.execute("DELETE FROM app.graph_edges WHERE tenant_id IN (%s,%s)", (t1, t2))
        cur.execute("DELETE FROM app.graph_nodes WHERE tenant_id IN (%s,%s)", (t1, t2))
        cur.execute("DELETE FROM app.organizations WHERE id IN (%s,%s)", (t1, t2))


def test_traversal_and_idempotent_upserts(tenants: tuple[str, str]) -> None:
    t1, t2 = tenants
    store = PostgresGraphStore()

    a = store.add_node(tenant_id=t1, node_type="service", ref="svc-a", label="A")
    a2 = store.add_node(tenant_id=t1, node_type="service", ref="svc-a", label="A renamed")
    assert a.id == a2.id and a2.label == "A renamed"

    b = store.add_node(tenant_id=t1, node_type="resource", ref="r-1", label="R1")
    c = store.add_node(tenant_id=t1, node_type="deployment", ref="d-1", label="D1")
    store.add_edge(tenant_id=t1, from_node=a.id, to_node=b.id, edge_type="DEPENDS_ON")
    edge = store.add_edge(tenant_id=t1, from_node=b.id, to_node=c.id, edge_type="CHANGED_BY")
    again = store.add_edge(tenant_id=t1, from_node=b.id, to_node=c.id, edge_type="CHANGED_BY")
    assert edge.id == again.id

    depth1 = store.neighbors(tenant_id=t1, node_id=a.id, max_depth=1)
    assert {n["id"] for n in depth1["nodes"]} == {a.id, b.id}
    depth2 = store.neighbors(tenant_id=t1, node_id=a.id, max_depth=2)
    assert {n["id"] for n in depth2["nodes"]} == {a.id, b.id, c.id}
    assert len(depth2["edges"]) == 2

    with pytest.raises(KeyError):
        store.neighbors(tenant_id=t2, node_id=a.id)
    with pytest.raises(KeyError):
        store.add_edge(tenant_id=t2, from_node=a.id, to_node=b.id, edge_type="X")


def test_api_graph_uses_postgres_store(
    tenants: tuple[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    t1, t2 = tenants
    monkeypatch.setattr("app.modules.graph.routes.graph_store", PostgresGraphStore())
    client = TestClient(app)
    h1 = {"X-Tenant-Id": t1, "X-Actor-Id": "u1", "X-Role": "ADMIN"}
    h2 = {"X-Tenant-Id": t2, "X-Actor-Id": "u2", "X-Role": "ADMIN"}

    a = client.post(
        "/v1/graph/nodes", json={"node_type": "service", "ref": "a", "label": "A"}, headers=h1
    ).json()
    b = client.post(
        "/v1/graph/nodes", json={"node_type": "resource", "ref": "b", "label": "B"}, headers=h1
    ).json()
    client.post(
        "/v1/graph/edges",
        json={"from_node": a["id"], "to_node": b["id"], "edge_type": "DEPENDS_ON"},
        headers=h1,
    )

    assert client.get(f"/v1/graph/neighbors/{a['id']}", headers=h1).status_code == 200
    assert client.get(f"/v1/graph/neighbors/{a['id']}", headers=h2).status_code == 404
