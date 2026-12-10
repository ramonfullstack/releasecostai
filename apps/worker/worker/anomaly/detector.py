from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class AnomalyResult:
    is_anomaly: bool
    baseline_mean: float
    baseline_std: float
    z_score: float
    confidence: float


def detect_zscore(values: list[float], current: float, threshold: float = 2.0) -> AnomalyResult:
    """Simple statistical anomaly detector (deterministic, non-LLM).

    Uses mean/std over historical values. Confidence is capped and based on
    distance from threshold; it is NOT proof of causation.
    """
    if not values:
        return AnomalyResult(False, 0.0, 0.0, 0.0, 0.0)
    mean = sum(values) / len(values)
    var = sum((v - mean) ** 2 for v in values) / len(values)
    std = var ** 0.5
    if std == 0:
        is_anom = current != mean
        z = float("inf") if is_anom else 0.0
        conf = 0.5 if is_anom else 0.0
        return AnomalyResult(is_anom, mean, std, z, conf)
    z = (current - mean) / std
    is_anom = abs(z) >= threshold
    conf = min(0.99, max(0.0, abs(z) / (threshold * 2))) if is_anom else min(0.49, abs(z) / (threshold * 2))
    return AnomalyResult(is_anom, mean, std, z, round(conf, 4))
