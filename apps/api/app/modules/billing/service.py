from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class UsageRecord:
    tenant_id: str
    meter: str
    quantity: int
    period: str


@dataclass
class BillingStore:
    records: list[UsageRecord] = field(default_factory=list)

    def record(self, *, tenant_id: str, meter: str, quantity: int, period: str) -> UsageRecord:
        rec = UsageRecord(tenant_id=tenant_id, meter=meter, quantity=quantity, period=period)
        self.records.append(rec)
        return rec

    def summary(self, *, tenant_id: str, period: str | None = None) -> dict:
        rows = [r for r in self.records if r.tenant_id == tenant_id]
        if period:
            rows = [r for r in rows if r.period == period]
        totals: dict[str, int] = {}
        for r in rows:
            totals[r.meter] = totals.get(r.meter, 0) + r.quantity
        return {"tenant_id": tenant_id, "period": period, "totals": totals, "record_count": len(rows)}


billing_store = BillingStore()
