from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal


@dataclass
class CostRecord:
    tenant_id: str
    account_id: str
    service: str
    billing_period: str
    amount: Decimal
    currency: str


@dataclass
class CostStore:
    items: list[CostRecord] = field(default_factory=list)

    def ingest(self, *, tenant_id: str, rows: list[dict]) -> int:
        # Idempotency key is (tenant, account, service, period, amount, currency) for this skeleton.
        existing = {
            (r.tenant_id, r.account_id, r.service, r.billing_period, str(r.amount), r.currency)
            for r in self.items
        }
        added = 0
        for row in rows:
            key = (
                tenant_id,
                row["account_id"],
                row["service"],
                row["billing_period"],
                str(row["amount"]),
                row.get("currency", "USD"),
            )
            if key in existing:
                continue
            existing.add(key)
            self.items.append(
                CostRecord(
                    tenant_id=tenant_id,
                    account_id=row["account_id"],
                    service=row["service"],
                    billing_period=row["billing_period"],
                    amount=Decimal(str(row["amount"])),
                    currency=row.get("currency", "USD"),
                )
            )
            added += 1
        return added

    def summary(self, *, tenant_id: str, billing_period: str | None = None) -> dict:
        rows = [r for r in self.items if r.tenant_id == tenant_id]
        if billing_period:
            rows = [r for r in rows if r.billing_period == billing_period]
        by_service: dict[str, Decimal] = {}
        total = Decimal(0)
        for r in rows:
            by_service[r.service] = by_service.get(r.service, Decimal(0)) + r.amount
            total += r.amount
        return {
            "tenant_id": tenant_id,
            "billing_period": billing_period,
            "total": str(total),
            "currency": "USD",
            "by_service": {k: str(v) for k, v in sorted(by_service.items())},
            "record_count": len(rows),
        }


cost_store = CostStore()
