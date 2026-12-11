from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Protocol

from app.core.config import settings
from app.core.db import tenant_transaction


@dataclass
class UsageRecord:
    id: str
    tenant_id: str
    meter: str
    quantity: int
    period: str
    created_at: str


class BillingRepository(Protocol):
    def record(self, *, tenant_id: str, meter: str, quantity: int, period: str) -> UsageRecord: ...

    def summary(self, *, tenant_id: str, period: str | None = None) -> dict: ...


class BillingStore:
    """In-memory adapter for unit tests and local dev."""

    def __init__(self) -> None:
        self.records: list[UsageRecord] = []
        self._next = 0

    def record(self, *, tenant_id: str, meter: str, quantity: int, period: str) -> UsageRecord:
        self._next += 1
        rec = UsageRecord(
            id=str(self._next),
            tenant_id=tenant_id,
            meter=meter,
            quantity=quantity,
            period=period,
            created_at=datetime.now(UTC).isoformat(),
        )
        self.records.append(rec)
        return rec

    def summary(self, *, tenant_id: str, period: str | None = None) -> dict:
        rows = [r for r in self.records if r.tenant_id == tenant_id]
        if period:
            rows = [r for r in rows if r.period == period]
        totals: dict[str, int] = {}
        for r in rows:
            totals[r.meter] = totals.get(r.meter, 0) + r.quantity
        return {
            "tenant_id": tenant_id,
            "period": period,
            "totals": totals,
            "record_count": len(rows),
        }


class PostgresBillingStore:
    def record(self, *, tenant_id: str, meter: str, quantity: int, period: str) -> UsageRecord:
        with tenant_transaction(tenant_id) as cur:
            cur.execute(
                """
                INSERT INTO app.usage_records (tenant_id, meter, quantity, period)
                VALUES (%s, %s, %s, %s)
                RETURNING id::text, tenant_id::text, meter, quantity, period, created_at
                """,
                (tenant_id, meter, quantity, period),
            )
            row = cur.fetchone()
        assert row is not None
        return UsageRecord(
            id=row["id"],
            tenant_id=row["tenant_id"],
            meter=row["meter"],
            quantity=row["quantity"],
            period=row["period"],
            created_at=row["created_at"].isoformat(),
        )

    def summary(self, *, tenant_id: str, period: str | None = None) -> dict:
        with tenant_transaction(tenant_id) as cur:
            cur.execute(
                """
                SELECT meter, SUM(quantity)::int AS quantity, COUNT(*)::int AS records
                FROM app.usage_records
                WHERE (%s::text IS NULL OR period = %s)
                GROUP BY meter
                ORDER BY meter
                """,
                (period, period),
            )
            rows = cur.fetchall()
        return {
            "tenant_id": tenant_id,
            "period": period,
            "totals": {r["meter"]: r["quantity"] for r in rows},
            "record_count": sum(r["records"] for r in rows),
        }


def build_billing_store() -> BillingRepository:
    if settings.repository_mode == "postgres":
        return PostgresBillingStore()
    return BillingStore()


billing_store: BillingRepository = build_billing_store()
