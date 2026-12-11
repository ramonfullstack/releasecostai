from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Protocol, cast
from uuid import uuid4

from psycopg.types.json import Jsonb

from app.core.config import settings
from app.core.db import tenant_transaction


@dataclass
class Investigation:
    id: str
    tenant_id: str
    objective: str
    trigger: str
    status: str
    created_at: str
    evidence: list[dict] = field(default_factory=list)
    conclusion: dict | None = None


class InvestigationRepository(Protocol):
    def create(self, *, tenant_id: str, objective: str, trigger: str) -> Investigation: ...

    def list_for_tenant(self, tenant_id: str) -> list[Investigation]: ...

    def get(self, inv_id: str, *, tenant_id: str | None = None) -> Investigation | None: ...

    def add_evidence(
        self, *, inv_id: str, tenant_id: str, evidence: dict
    ) -> Investigation: ...

    def complete(self, *, inv_id: str, tenant_id: str, conclusion: dict) -> Investigation: ...


class InvestigationStore:
    """In-memory adapter for unit tests and local dev."""

    def __init__(self) -> None:
        self.items: dict[str, Investigation] = {}

    def create(self, *, tenant_id: str, objective: str, trigger: str) -> Investigation:
        inv = Investigation(
            id=str(uuid4()),
            tenant_id=tenant_id,
            objective=objective,
            trigger=trigger,
            status="REQUESTED",
            created_at=datetime.now(UTC).isoformat(),
        )
        self.items[inv.id] = inv
        return inv

    def list_for_tenant(self, tenant_id: str) -> list[Investigation]:
        return [i for i in self.items.values() if i.tenant_id == tenant_id]

    def get(self, inv_id: str, *, tenant_id: str | None = None) -> Investigation | None:
        inv = self.items.get(inv_id)
        if inv is None:
            return None
        if tenant_id is not None and inv.tenant_id != tenant_id:
            return None
        return inv

    def add_evidence(self, *, inv_id: str, tenant_id: str, evidence: dict) -> Investigation:
        inv = self.get(inv_id, tenant_id=tenant_id)
        if inv is None:
            raise KeyError("investigation not found")
        inv.evidence.append(evidence)
        return inv

    def complete(self, *, inv_id: str, tenant_id: str, conclusion: dict) -> Investigation:
        inv = self.get(inv_id, tenant_id=tenant_id)
        if inv is None:
            raise KeyError("investigation not found")
        inv.status = "COMPLETED"
        inv.conclusion = conclusion
        return inv


_EVIDENCE_AGG = """
  COALESCE(
    json_agg(
      json_build_object(
        'source_type', e.source_type,
        'summary', e.summary,
        'confidence', e.confidence,
        'details', e.details
      ) ORDER BY e.created_at
    ) FILTER (WHERE e.id IS NOT NULL),
    '[]'::json
  ) AS evidence
"""


def _to_investigation(row: dict) -> Investigation:
    evidence = row.get("evidence") or []
    return Investigation(
        id=row["id"],
        tenant_id=row["tenant_id"],
        objective=row["objective"],
        trigger=row["trigger"],
        status=row["status"],
        created_at=row["created_at"].isoformat(),
        evidence=cast(list[dict], evidence),
        conclusion=row.get("conclusion"),
    )


class PostgresInvestigationStore:
    """Tenant-isolated investigation persistence behind RLS."""

    def create(self, *, tenant_id: str, objective: str, trigger: str) -> Investigation:
        with tenant_transaction(tenant_id) as cur:
            cur.execute(
                """
                INSERT INTO app.investigations (tenant_id, objective, trigger, status)
                VALUES (%s, %s, %s, 'REQUESTED')
                RETURNING id::text, tenant_id::text, objective, trigger, status, created_at
                """,
                (tenant_id, objective, trigger),
            )
            row = cur.fetchone()
        assert row is not None
        return _to_investigation({**row, "evidence": [], "conclusion": None})

    def list_for_tenant(self, tenant_id: str) -> list[Investigation]:
        with tenant_transaction(tenant_id) as cur:
            cur.execute(
                f"""
                SELECT i.id::text, i.tenant_id::text, i.objective, i.trigger, i.status,
                       i.created_at, i.conclusion, {_EVIDENCE_AGG}
                FROM app.investigations i
                LEFT JOIN app.investigation_evidence e ON e.investigation_id = i.id
                GROUP BY i.id
                ORDER BY i.created_at DESC
                """
            )
            rows = cur.fetchall()
        return [_to_investigation(r) for r in rows]

    def get(self, inv_id: str, *, tenant_id: str | None = None) -> Investigation | None:
        if tenant_id is None:
            raise ValueError("tenant_id is required for Postgres reads")
        with tenant_transaction(tenant_id) as cur:
            cur.execute(
                f"""
                SELECT i.id::text, i.tenant_id::text, i.objective, i.trigger, i.status,
                       i.created_at, i.conclusion, {_EVIDENCE_AGG}
                FROM app.investigations i
                LEFT JOIN app.investigation_evidence e ON e.investigation_id = i.id
                WHERE i.id = %s
                GROUP BY i.id
                """,
                (inv_id,),
            )
            row = cur.fetchone()
        return None if row is None else _to_investigation(row)

    def add_evidence(self, *, inv_id: str, tenant_id: str, evidence: dict) -> Investigation:
        with tenant_transaction(tenant_id) as cur:
            cur.execute(
                "SELECT id FROM app.investigations WHERE id = %s",
                (inv_id,),
            )
            if cur.fetchone() is None:
                raise KeyError("investigation not found")
            cur.execute(
                """
                INSERT INTO app.investigation_evidence
                  (investigation_id, tenant_id, source_type, summary, confidence, details)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (
                    inv_id,
                    tenant_id,
                    evidence["source_type"],
                    evidence["summary"],
                    evidence["confidence"],
                    Jsonb(evidence.get("details") or {}),
                ),
            )
            cur.execute(
                "UPDATE app.investigations SET updated_at = now() WHERE id = %s",
                (inv_id,),
            )
        inv = self.get(inv_id, tenant_id=tenant_id)
        assert inv is not None
        return inv

    def complete(self, *, inv_id: str, tenant_id: str, conclusion: dict) -> Investigation:
        with tenant_transaction(tenant_id) as cur:
            cur.execute(
                """
                UPDATE app.investigations
                SET status = 'COMPLETED', conclusion = %s, updated_at = now()
                WHERE id = %s
                RETURNING id
                """,
                (Jsonb(conclusion), inv_id),
            )
            if cur.fetchone() is None:
                raise KeyError("investigation not found")
        inv = self.get(inv_id, tenant_id=tenant_id)
        assert inv is not None
        return inv


def build_investigation_store() -> InvestigationRepository:
    if settings.repository_mode == "postgres":
        return PostgresInvestigationStore()
    return InvestigationStore()


investigation_store: InvestigationRepository = build_investigation_store()
