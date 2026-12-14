from fastapi.testclient import TestClient

from app.main import app
from app.core.db import _connection_failure_reason


def test_status_endpoint_reports_read_only() -> None:
    client = TestClient(app)
    res = client.get("/v1/status")
    assert res.status_code == 200
    body = res.json()
    assert body["mode"] == "read-only"
    assert "database" in body


def test_database_failure_reason_is_safe_and_actionable() -> None:
    reason = _connection_failure_reason(
        Exception("password authentication failed for user secret_user")
    )

    assert reason == "authentication_failed"
