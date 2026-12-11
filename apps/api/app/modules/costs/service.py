from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Protocol

from app.core.config import settings
from app.core.db import tenant_transaction


@dataclass
class CostRecord:
    tenant_id: str
    account_id: str
    service: str
    billing_period: str
    amount: Decimal
    currency: str


class CostRepository(Protocol):
    def ingest(self, *, tenant_id: str, rows: list[dict]) -> int: ...

    def summary(self, *, tenant_id: str, billing_period: str | None = None) -> dict: ...


class CostStore:
    """In-memory adapter for unit tests and local dev."""

    def __init__(self) -> None:
        self.items: list[CostRecord] = []

    def ingest(self, *, tenant_id: str, rows: list[dict]) -> int:
        # Idempotency key mirrors the Postgres unique constraint.
        existing = {
            (r.tenant_id, r.account_id, r.service, r.billing_period, r.amount, r.currency)
            for r in self.items
        }
        added = 0
        for row in rows:
            record = CostRecord(
                tenant_id=tenant_id,
                account_id=row["account_id"],
                service=row["service"],
                billing_period=row["billing_period"],
                amount=Decimal(str(row["amount"])),
                currency=row.get("currency", "USD"),
            )
            key = (
                record.tenant_id,
                record.account_id,
                record.service,
                record.billing_period,
                record.amount,
                record.currency,
            )
            if key in existing:
                continue
            existing.add(key)
            self.items.append(record)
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
            "total": f"{total:.2f}",
            "currency": "USD",
            "by_service": {k: f"{v:.2f}" for k, v in sorted(by_service.items())},
            "record_count": len(rows),
        }


def _money(value: Decimal) -> str:
    return str(value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


class PostgresCostStore:
    """Tenant-isolated cost persistence. Ingest is idempotent by natural key."""

    def ingest(self, *, tenant_id: str, rows: list[dict]) -> int:
        if not rows:
            return 0
        accounts = [r["account_id"] for r in rows]
        services = [r["service"] for r in rows]
        periods = [r["billing_period"] for r in rows]
        amounts = [Decimal(str(r["amount"])) for r in rows]
        currencies = [r.get("currency", "USD") for r in rows]

        with tenant_transaction(tenant_id) as cur:
            cur.execute(
                """
                INSERT INTO app.cost_records
                  (tenant_id, account_id, service, billing_period, amount, currency)
                SELECT %s, a, s, p, amt, c
                FROM unnest(%s::text[], %s::text[], %s::text[], %s::numeric[], %s::text[])
                     AS t(a, s, p, amt, c)
                ON CONFLICT ON CONSTRAINT cost_records_idempotency_key DO NOTHING
                RETURNING 1
                """,
                (tenant_id, accounts, services, periods, amounts, currencies),
            )
            return len(cur.fetchall())

    def summary(self, *, tenant_id: str, billing_period: str | None = None) -> dict:
        with tenant_transaction(tenant_id) as cur:
            cur.execute(
                """
                SELECT service, SUM(amount) AS total, COUNT(*) AS records
                FROM app.cost_records
                WHERE (%s::text IS NULL OR billing_period = %s)
                GROUP BY service
                ORDER BY service
                """,
                (billing_period, billing_period),
            )
            rows = cur.fetchall()

        by_service = {r["service"]: r["total"] for r in rows}
        total = sum(by_service.values(), Decimal(0))
        return {
            "tenant_id": tenant_id,
            "billing_period": billing_period,
            "total": _money(total),
            "currency": "USD",
            "by_service": {k: _money(v) for k, v in by_service.items()},
            "record_count": sum(r["records"] for r in rows),
        }


def build_cost_store() -> CostRepository:
    if settings.repository_mode == "postgres":
        return PostgresCostStore()
    return CostStore()


cost_store: CostRepository = build_cost_store()
