from fastapi.testclient import TestClient

from app.main import app


def test_status_endpoint_reports_read_only() -> None:
    client = TestClient(app)
    res = client.get("/v1/status")
    assert res.status_code == 200
    body = res.json()
    assert body["mode"] == "read-only"
    assert "database" in body
