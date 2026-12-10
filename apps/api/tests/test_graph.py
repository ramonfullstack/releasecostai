from fastapi.testclient import TestClient

from app.main import app
from app.modules.graph.service import graph_store


def setup_function() -> None:
    graph_store.nodes.clear()
    graph_store.edges.clear()


def test_graph_is_tenant_scoped() -> None:
    client = TestClient(app)
    h1 = {"X-Tenant-Id": "t1", "X-Actor-Id": "u1", "X-Role": "ADMIN"}
    h2 = {"X-Tenant-Id": "t2", "X-Actor-Id": "u2", "X-Role": "ADMIN"}

    a = client.post("/v1/graph/nodes", json={"node_type": "service", "ref": "svc-a", "label": "A"}, headers=h1).json()
    b = client.post("/v1/graph/nodes", json={"node_type": "resource", "ref": "r-1", "label": "R1"}, headers=h1).json()
    client.post("/v1/graph/edges", json={"from_node": a["id"], "to_node": b["id"], "edge_type": "DEPENDS_ON"}, headers=h1)

    ok = client.get(f"/v1/graph/neighbors/{a['id']}", headers=h1)
    assert ok.status_code == 200
    assert len(ok.json()["nodes"]) == 2

    denied = client.get(f"/v1/graph/neighbors/{a['id']}", headers=h2)
    assert denied.status_code == 404
