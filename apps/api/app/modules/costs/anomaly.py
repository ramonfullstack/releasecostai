from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class AnomalyResult:
    service: str
    is_anomaly: bool
    baseline_mean: float
    baseline_std: float
    z_score: float
    confidence: float


def detect_zscore(values: list[float], current: float, threshold: float = 2.0) -> tuple[bool, float, float, float, float]:
    if not values:
        return (False, 0.0, 0.0, 0.0, 0.0)
    mean = sum(values) / len(values)
    var = sum((v - mean) ** 2 for v in values) / len(values)
    std = var ** 0.5
    if std == 0:
        is_anom = current != mean
        z = 999.0 if is_anom else 0.0
        conf = 0.5 if is_anom else 0.0
        return (is_anom, mean, std, z, conf)
    z = (current - mean) / std
    is_anom = abs(z) >= threshold
    conf = min(0.99, max(0.0, abs(z) / (threshold * 2))) if is_anom else min(0.49, abs(z) / (threshold * 2))
    return (is_anom, mean, std, z, round(conf, 4))


def detect_cost_anomalies(signals: list[dict], threshold: float = 2.0) -> list[AnomalyResult]:
    results: list[AnomalyResult] = []
    for s in signals:
        values = [float(v) for v in s.get("baseline", [])]
        current = float(s.get("current", 0))
        is_anom, mean, std, z, conf = detect_zscore(values, current, threshold)
        results.append(
            AnomalyResult(
                service=s.get("service", "unknown"),
                is_anomaly=is_anom,
                baseline_mean=round(mean, 4),
                baseline_std=round(std, 4),
                z_score=round(z, 4),
                confidence=conf,
            )
        )
    return results
