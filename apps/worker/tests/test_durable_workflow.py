"""Durable workflow tests against real PostgreSQL (RLS + resume)."""

from __future__ import annotations

import os
import uuid

import psycopg
import pytest
from psycopg.rows import dict_row

from worker.workflows.durable import run_durable

ADMIN_URL = os.environ.get(
    "DATABASE_URL", "postgresql://releasecostai:releasecostai@localhost:5433/releasecostai"
)
APP_URL = os.environ.get(
    "APP_DATABASE_URL",
    "postgresql://releasecostai_app:releasecostai_app@localhost:5433/releasecostai",
)


def _db_available() -> bool:
    try:
        with psycopg.connect(ADMIN_URL, connect_timeout=2), psycopg.connect(
            APP_URL, connect_timeout=2
        ):
            return True
    except Exception:  # noqa: BLE001 - availability probe
        return False


pytestmark = pytest.mark.skipif(not _db_available(), reason="postgres not available")


@pytest.fixture()
def seeded() -> tuple[str, str]:
    tenant_id, investigation_id = str(uuid.uuid4()), str(uuid.uuid4())
    with psycopg.connect(ADMIN_URL, row_factory=dict_row) as conn, conn.cursor() as cur:
        cur.execute(
            "INSERT INTO app.organizations (id, name) VALUES (%s,'wf')", (tenant_id,)
        )
        cur.execute(
            """
            INSERT INTO app.investigations (id, tenant_id, objective, trigger, status)
            VALUES (%s, %s, 'why did EC2 cost spike', 'manual', 'REQUESTED')
            """,
            (investigation_id, tenant_id),
        )
    yield tenant_id, investigation_id
    with psycopg.connect(ADMIN_URL) as conn, conn.cursor() as cur:
        cur.execute("DELETE FROM app.workflow_runs WHERE tenant_id = %s", (tenant_id,))
        cur.execute("DELETE FROM app.investigations WHERE tenant_id = %s", (tenant_id,))
        cur.execute("DELETE FROM app.organizations WHERE id = %s", (tenant_id,))


def test_run_persists_steps_and_resumes(seeded: tuple[str, str]) -> None:
    tenant_id, investigation_id = seeded
    context = {"cost_signals": [{"service": "EC2", "baseline": [10, 11, 9], "current": 30}]}

    first = run_durable(
        database_url=APP_URL,
        tenant_id=tenant_id,
        investigation_id=investigation_id,
        context=context,
    )
    assert first.status == "COMPLETED"
    assert first.executed_steps == ["validate_input", "run_agents", "generate_summary"]
    assert first.resumed_steps == []

    with psycopg.connect(ADMIN_URL, row_factory=dict_row) as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT status, count(*) AS n FROM app.workflow_steps WHERE run_id = %s "
            "GROUP BY status",
            (first.run_id,),
        )
        assert cur.fetchone() == {"status": "SUCCEEDED", "n": 3}
        cur.execute(
            "SELECT status, result FROM app.workflow_runs WHERE id = %s", (first.run_id,)
        )
        run = cur.fetchone()
        assert run["status"] == "COMPLETED"
        assert run["result"]["safety"]["mode"] == "read-only"

    second = run_durable(
        database_url=APP_URL,
        tenant_id=tenant_id,
        investigation_id=investigation_id,
        context=context,
    )
    assert second.status == "COMPLETED"
    assert second.executed_steps == []
    assert sorted(second.resumed_steps) == ["generate_summary", "run_agents", "validate_input"]

    with psycopg.connect(ADMIN_URL, row_factory=dict_row) as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT count(*) AS n FROM app.workflow_steps WHERE run_id = %s", (first.run_id,)
        )
        assert cur.fetchone()["n"] == 3  # no duplicated step rows


def test_rls_blocks_other_tenant(seeded: tuple[str, str]) -> None:
    _, investigation_id = seeded
    other_tenant = str(uuid.uuid4())

    with pytest.raises(KeyError):
        run_durable(
            database_url=APP_URL,
            tenant_id=other_tenant,
            investigation_id=investigation_id,
            context={},
        )

    with psycopg.connect(ADMIN_URL, row_factory=dict_row) as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT count(*) AS n FROM app.workflow_runs WHERE investigation_id = %s",
            (investigation_id,),
        )
        assert cur.fetchone()["n"] == 0
