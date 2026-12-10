from worker.anomaly.detector import detect_zscore


def test_detects_spike() -> None:
    baseline = [100.0, 105.0, 98.0, 102.0, 101.0, 99.0]
    r = detect_zscore(baseline, current=160.0, threshold=2.0)
    assert r.is_anomaly is True
    assert r.z_score > 2.0
    assert r.confidence > 0


def test_normal_value_not_anomaly() -> None:
    baseline = [100.0, 105.0, 98.0, 102.0, 101.0, 99.0]
    r = detect_zscore(baseline, current=103.0, threshold=2.0)
    assert r.is_anomaly is False
