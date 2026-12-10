from fastapi.testclient import TestClient

from app.main import app


def test_cost_analysis_ranks_top_driver() -> None:
    client = TestClient(app)
    h = {"X-Tenant-Id": "t1", "X-Actor-Id": "u1", "X-Role": "FINOPS"}
    res = client.post(
        "/v1/analysis/costs",
        json={
            "signals": [
                {"service": "AmazonS3", "baseline": 100.0, "current": 110.0},
                {"service": "AmazonEC2", "baseline": 1000.0, "current": 1400.0},
            ]
        },
        headers=h,
    )
    assert res.status_code == 200
    body = res.json()
    assert body["top_driver"]["service"] == "AmazonEC2"
    assert body["top_driver"]["delta"] == 400.0


def test_recommendation_preview_is_read_only() -> None:
    client = TestClient(app)
    h = {"X-Tenant-Id": "t1", "X-Actor-Id": "u1", "X-Role": "FINOPS"}
    res = client.post("/v1/recommendations/preview", json={"service": "AmazonEC2", "monthly_spend": 1000}, headers=h)
    assert res.status_code == 200
    body = res.json()
    assert body["requires_human_approval"] is True
    assert body["mode"] == "read-only"
