from __future__ import annotations

import csv
import hashlib
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path


@dataclass(frozen=True)
class CostRecord:
    tenant_id: str
    account_id: str
    service: str
    billing_period: str
    amount: Decimal
    currency: str
    line_hash: str


def _line_hash(row: dict[str, str]) -> str:
    material = "|".join([row.get("tenant_id",""), row.get("account_id",""), row.get("service",""), row.get("billing_period",""), row.get("amount",""), row.get("currency","")])
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


def ingest_cur_csv(path: str | Path, tenant_id: str) -> list[CostRecord]:
    """Idempotent, streaming CSV ingest (no full-dataset in-memory requirement beyond rows).

    Real CUR is parquet in S3/Athena; this CSV path is a deterministic local fixture
    used for tests and dev until S3/Athena adapter is wired.
    """
    seen: set[str] = set()
    records: list[CostRecord] = []
    with Path(path).open(newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            if row.get("tenant_id") != tenant_id:
                # tenant isolation: ignore rows not belonging to requested tenant
                continue
            lh = _line_hash(row)
            if lh in seen:
                continue
            seen.add(lh)
            records.append(
                CostRecord(
                    tenant_id=tenant_id,
                    account_id=row["account_id"],
                    service=row["service"],
                    billing_period=row["billing_period"],
                    amount=Decimal(row["amount"]),
                    currency=row["currency"],
                    line_hash=lh,
                )
            )
    return records


def aggregate_by_service(records: list[CostRecord]) -> dict[str, Decimal]:
    out: dict[str, Decimal] = {}
    for r in records:
        out[r.service] = out.get(r.service, Decimal(0)) + r.amount
    return out
