from fastapi.testclient import TestClient

from app.main import app


def test_correlation_id_header_round_trip() -> None:
    client = TestClient(app)
    res = client.get("/health", headers={"X-Correlation-Id": "cid-123"})
    assert res.status_code == 200
    assert res.headers["X-Correlation-Id"] == "cid-123"


def test_correlation_id_generated_when_missing() -> None:
    client = TestClient(app)
    res = client.get("/health")
    assert res.status_code == 200
    assert "X-Correlation-Id" in res.headers
    assert len(res.headers["X-Correlation-Id"]) > 10
