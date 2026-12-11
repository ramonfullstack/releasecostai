"""Durable investigation workflow with Postgres step state.

Each step is persisted as RUNNING, then SUCCEEDED (or FAILED). Re-running the
same (tenant, investigation) resumes: steps already SUCCEEDED are reused instead
of recomputed, and a COMPLETED run returns its stored result. All queries run as
the non-superuser application role with `app.tenant_id` set, so RLS applies.

Usage:
    python -m worker.workflows.durable \
      --tenant-id <uuid> --investigation-id <uuid> --context '{"cost_signals":[...]}'
"""

from __future__ import annotations

import argparse
import json
import os
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from worker.agents.supervisor import SupervisorAgent
from worker.llm.provider import MockProvider


@dataclass
class DurableRun:
    run_id: str
    status: str
    executed_steps: list[str]
    resumed_steps: list[str]
    result: dict[str, Any]


StepFn = Callable[[], dict[str, Any]]


def _connect(database_url: str) -> psycopg.Connection:
    return psycopg.connect(database_url, autocommit=True, row_factory=dict_row)


def _ensure_run(
    conn: psycopg.Connection, tenant_id: str, investigation_id: str, context: dict[str, Any]
) -> tuple[str, str, dict[str, Any] | None]:
    with conn.transaction(), conn.cursor() as cur:
        cur.execute("SELECT set_config('app.tenant_id', %s, true)", (tenant_id,))
        cur.execute(
            """
            INSERT INTO app.workflow_runs (tenant_id, investigation_id, status, context)
            VALUES (%s, %s, 'RUNNING', %s)
            ON CONFLICT (tenant_id, investigation_id)
            DO UPDATE SET context = EXCLUDED.context, updated_at = now()
            RETURNING id::text, status, result
            """,
            (tenant_id, investigation_id, Jsonb(context)),
        )
        row = cur.fetchone()
        assert row is not None
        return row["id"], row["status"], row["result"]


def _load_investigation(conn: psycopg.Connection, tenant_id: str, investigation_id: str) -> dict:
    with conn.transaction(), conn.cursor() as cur:
        cur.execute("SELECT set_config('app.tenant_id', %s, true)", (tenant_id,))
        cur.execute(
            "SELECT id::text, objective, trigger, status FROM app.investigations WHERE id = %s",
            (investigation_id,),
        )
        row = cur.fetchone()
    if row is None:
        raise KeyError("investigation not found")
    return row


def _resume_steps(conn: psycopg.Connection, tenant_id: str, run_id: str) -> dict[str, dict]:
    with conn.transaction(), conn.cursor() as cur:
        cur.execute("SELECT set_config('app.tenant_id', %s, true)", (tenant_id,))
        cur.execute(
            """
            SELECT step_name, detail FROM app.workflow_steps
            WHERE run_id = %s AND status = 'SUCCEEDED'
            """,
            (run_id,),
        )
        return {r["step_name"]: r["detail"] for r in cur.fetchall()}


def _mark_step(
    conn: psycopg.Connection,
    tenant_id: str,
    run_id: str,
    step_name: str,
    status: str,
    detail: dict[str, Any] | None = None,
) -> None:
    with conn.transaction(), conn.cursor() as cur:
        cur.execute("SELECT set_config('app.tenant_id', %s, true)", (tenant_id,))
        cur.execute(
            """
            INSERT INTO app.workflow_steps
              (run_id, tenant_id, step_name, status, detail, finished_at)
            VALUES (%s, %s, %s, %s, %s,
                    CASE WHEN %s = 'RUNNING' THEN NULL ELSE now() END)
            ON CONFLICT (run_id, step_name)
            DO UPDATE SET status = EXCLUDED.status,
                          detail = EXCLUDED.detail,
                          finished_at = EXCLUDED.finished_at
            """,
            (run_id, tenant_id, step_name, status, Jsonb(detail or {}), status),
        )


def _finish_run(
    conn: psycopg.Connection, tenant_id: str, run_id: str, status: str, result: dict | None
) -> None:
    with conn.transaction(), conn.cursor() as cur:
        cur.execute("SELECT set_config('app.tenant_id', %s, true)", (tenant_id,))
        cur.execute(
            """
            UPDATE app.workflow_runs
            SET status = %s, result = %s, updated_at = now()
            WHERE id = %s
            """,
            (status, Jsonb(result) if result is not None else None, run_id),
        )


def run_durable(
    *,
    database_url: str,
    tenant_id: str,
    investigation_id: str,
    context: dict[str, Any] | None = None,
) -> DurableRun:
    context = context or {}
    supervisor = SupervisorAgent()
    llm = MockProvider()

    with _connect(database_url) as conn:
        inv = _load_investigation(conn, tenant_id, investigation_id)
        run_id, status, stored_result = _ensure_run(conn, tenant_id, investigation_id, context)
        if status == "COMPLETED" and stored_result is not None:
            return DurableRun(
                run_id=run_id,
                status="COMPLETED",
                executed_steps=[],
                resumed_steps=["validate_input", "run_agents", "generate_summary"],
                result=stored_result,
            )

        done = _resume_steps(conn, tenant_id, run_id)
        executed: list[str] = []
        resumed: list[str] = []
        state: dict[str, Any] = {}

        def step(name: str, fn: StepFn) -> dict[str, Any]:
            if name in done:
                resumed.append(name)
                state[name] = done[name]
                return done[name]
            _mark_step(conn, tenant_id, run_id, name, "RUNNING")
            try:
                detail = fn()
            except Exception as exc:
                _mark_step(conn, tenant_id, run_id, name, "FAILED", {"error": str(exc)[:500]})
                _finish_run(conn, tenant_id, run_id, "FAILED", None)
                raise
            _mark_step(conn, tenant_id, run_id, name, "SUCCEEDED", detail)
            state[name] = detail
            executed.append(name)
            return detail

        step(
            "validate_input",
            lambda: {
                "tenant_id": tenant_id,
                "investigation_id": investigation_id,
                "objective": inv["objective"],
                "trigger": inv["trigger"],
            },
        )

        agent_detail = step(
            "run_agents",
            lambda: supervisor.run(
                investigation_id=investigation_id, tenant_id=tenant_id, context=context
            ),
        )

        def summary_step() -> dict[str, Any]:
            prompt = (
                f"Summarize investigation {investigation_id}: "
                f"{agent_detail['final_conclusion']}"
            )
            response = llm.generate(prompt)
            return {
                "provider": response.provider,
                "model": response.model,
                "summary": response.content,
            }

        summary_detail = step("generate_summary", summary_step)

        result = {
            "investigation_id": investigation_id,
            "tenant_id": tenant_id,
            "status": "COMPLETED",
            "steps": ["validate_input", "run_agents", "generate_summary"],
            "agent_result": agent_detail,
            "summary": summary_detail["summary"],
            "safety": {
                "mode": "read-only",
                "causal_claim": "correlated_or_suspected_not_proven",
                "requires_human_approval_for_mutations": True,
            },
        }
        _finish_run(conn, tenant_id, run_id, "COMPLETED", result)
        return DurableRun(
            run_id=run_id,
            status="COMPLETED",
            executed_steps=executed,
            resumed_steps=resumed,
            result=result,
        )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run a durable investigation workflow")
    parser.add_argument("--tenant-id", required=True)
    parser.add_argument("--investigation-id", required=True)
    parser.add_argument("--context", default="{}", help="JSON context (signals, deployments)")
    parser.add_argument(
        "--database-url",
        default=os.environ.get("APP_DATABASE_URL") or os.environ.get("DATABASE_URL", ""),
    )
    args = parser.parse_args(argv)

    if not args.database_url:
        parser.error("APP_DATABASE_URL or DATABASE_URL is required")
    outcome = run_durable(
        database_url=args.database_url,
        tenant_id=args.tenant_id,
        investigation_id=args.investigation_id,
        context=json.loads(args.context),
    )
    print(
        json.dumps(
            {
                "run_id": outcome.run_id,
                "status": outcome.status,
                "executed_steps": outcome.executed_steps,
                "resumed_steps": outcome.resumed_steps,
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
