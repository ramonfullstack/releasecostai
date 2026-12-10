from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class CostSignal:
    service: str
    baseline: float
    current: float

    @property
    def delta(self) -> float:
        return round(self.current - self.baseline, 2)

    @property
    def delta_pct(self) -> float:
        if self.baseline == 0:
            return 100.0 if self.current > 0 else 0.0
        return round(((self.current - self.baseline) / self.baseline) * 100, 2)


def summarize_cost_signals(signals: list[CostSignal]) -> dict:
    ranked = sorted(signals, key=lambda s: s.delta, reverse=True)
    top = ranked[0] if ranked else None
    return {
        "top_driver": (
            {
                "service": top.service,
                "delta": top.delta,
                "delta_pct": top.delta_pct,
                "confidence_note": "Correlation signal only; not proven causation.",
            }
            if top
            else None
        ),
        "items": [
            {
                "service": s.service,
                "baseline": s.baseline,
                "current": s.current,
                "delta": s.delta,
                "delta_pct": s.delta_pct,
            }
            for s in ranked
        ],
    }
