from worker.main import health


def test_health() -> None:
    result = health()
    assert result["status"] == "ok"
    assert result["service"] == "releasecostai-worker"
