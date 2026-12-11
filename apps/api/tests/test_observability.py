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


def test_metrics_endpoint_reports_request_counters_and_histogram() -> None:
    from app.core.observability import reset_metrics

    reset_metrics()
    client = TestClient(app)
    client.get("/health")
    client.get("/health")

    res = client.get("/metrics")
    assert res.status_code == 200
    body = res.text
    assert 'http_requests_total{method="GET",path="/health",status="200"} 2' in body
    assert 'http_request_duration_seconds_bucket{method="GET",path="/health",le="+Inf"} 2' in body
    assert "# TYPE http_request_duration_seconds histogram" in body
