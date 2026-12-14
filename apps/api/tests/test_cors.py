"""CORS behavior for the browser dashboard (different origin from the API)."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import app


def test_cors_origins_are_parsed_and_trimmed() -> None:
    settings = Settings(cors_allow_origins=" https://app.example.com , http://localhost:3000 ,")
    assert settings.cors_origins() == ["https://app.example.com", "http://localhost:3000"]


def test_preflight_from_configured_origin_is_allowed() -> None:
    client = TestClient(app)
    res = client.options(
        "/v1/costs/summary",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "x-tenant-id,x-role",
        },
    )
    assert res.status_code == 200
    assert res.headers["access-control-allow-origin"] == "http://localhost:3000"
    assert "GET" in res.headers["access-control-allow-methods"]


def test_unknown_origin_gets_no_cors_grant() -> None:
    client = TestClient(app)
    res = client.options(
        "/v1/costs/summary",
        headers={
            "Origin": "https://evil.example",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert "access-control-allow-origin" not in res.headers


def test_simple_request_exposes_correlation_id() -> None:
    client = TestClient(app)
    res = client.get("/health", headers={"Origin": "http://localhost:3000"})
    assert res.status_code == 200
    assert res.headers["access-control-allow-origin"] == "http://localhost:3000"
    assert "X-Correlation-Id" in res.headers["access-control-expose-headers"]
