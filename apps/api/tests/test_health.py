from fastapi.testclient import TestClient

from app.main import app


def test_health() -> None:
    client = TestClient(app)
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"


def test_meta_lists_modules() -> None:
    client = TestClient(app)
    res = client.get("/v1/meta")
    assert res.status_code == 200
    body = res.json()
    assert body["mode"] == "read-only"
    assert "ai-investigation" in body["modules"]
