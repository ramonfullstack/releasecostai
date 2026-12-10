import pytest

from worker.mcp.tools import build_default_server


def test_read_only_tool_runs() -> None:
    server = build_default_server()
    res = server.call("analyze_cost_anomalies", {"baseline": [10, 11, 9, 10], "current": 20})
    assert res["is_anomaly"] is True


def test_write_tool_blocked_without_approval() -> None:
    server = build_default_server()
    with pytest.raises(PermissionError):
        server.call("create_investigation", {"investigation_id": "i1"})

    ok = server.call("create_investigation", {"investigation_id": "i1"}, allow_write=True)
    assert ok["status"] == "REQUESTED"
