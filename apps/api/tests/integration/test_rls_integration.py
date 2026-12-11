"""Integration tests against a real PostgreSQL instance.

These are the only tests allowed to claim RLS behaviour: they connect as the
non-superuser `releasecostai_app` role, so Postgres row-level security actually
applies. They skip automatically when the local database is unavailable.
"""

from __future__ import annotations

import uuid

import psycopg
import pytest
from psycopg.rows import dict_row

from app.core.config import settings
from app.modules.audit.service import PostgresAuditRepository
from app.modules.integrations.repository import PostgresIntegrationRepository


def _connect(url: str) -> psycopg.Connection:
    return psycopg.connect(url, connect_timeout=2, row_factory=dict_row)


@pytest.fixture()
def tenants() -> tuple[str, str]:
    try:
        conn = _connect(settings.database_url)
    except Exception:
        pytest.skip("postgres not available")
        raise
    t1, t2 = str(uuid.uuid4()), str(uuid.uuid4())
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO app.organizations (id, name) VALUES (%s,'t1'),(%s,'t2')",
            (t1, t2),
        )
    conn.commit()
    conn.close()
    yield t1, t2
    with _connect(settings.database_url) as cleanup, cleanup.cursor() as cur:
        cur.execute("DELETE FROM app.integrations WHERE tenant_id IN (%s,%s)", (t1, t2))
        cur.execute("DELETE FROM app.audit_log WHERE tenant_id IN (%s,%s)", (t1, t2))
        cur.execute("DELETE FROM app.organizations WHERE id IN (%s,%s)", (t1, t2))


@pytest.fixture()
def app_role_available() -> None:
    try:
        conn = _connect(settings.app_database_url)
    except Exception:
        pytest.skip("app role connection not available")
        raise
    conn.close()


@pytest.mark.usefixtures("app_role_available")
def test_integration_repository_isolates_tenants(tenants: tuple[str, str]) -> None:
    t1, t2 = tenants
    repo = PostgresIntegrationRepository()

    a = repo.create(tenant_id=t1, type="aws", name="a-aws")
    repo.create(tenant_id=t2, type="github", name="b-gh")

    t1_items = repo.list_for_tenant(t1)
    t2_items = repo.list_for_tenant(t2)

    assert [i.id for i in t1_items] == [a.id]
    assert all(i.tenant_id == t1 for i in t1_items)
    assert all(i.tenant_id == t2 for i in t2_items)


@pytest.mark.usefixtures("app_role_available")
def test_rls_blocks_cross_tenant_insert(tenants: tuple[str, str]) -> None:
    t1, t2 = tenants
    with (
        pytest.raises(psycopg.errors.InsufficientPrivilege),
        _connect(settings.app_database_url) as conn,
        conn.cursor() as cur,
    ):
        cur.execute("SELECT set_config('app.tenant_id', %s, true)", (t1,))
        cur.execute(
            "INSERT INTO app.integrations (tenant_id, type, name) VALUES (%s,'aws','sneaky')",
            (t2,),
        )


@pytest.mark.usefixtures("app_role_available")
def test_rls_invisible_rows_across_tenants(tenants: tuple[str, str]) -> None:
    t1, t2 = tenants
    repo = PostgresIntegrationRepository()
    repo.create(tenant_id=t2, type="aws", name="b-only")

    with _connect(settings.app_database_url) as conn, conn.cursor() as cur:
        cur.execute("SELECT set_config('app.tenant_id', %s, true)", (t1,))
        cur.execute("SELECT count(*) AS n FROM app.integrations")
        assert cur.fetchone()["n"] == 0


@pytest.mark.usefixtures("app_role_available")
def test_audit_repository_is_tenant_scoped(tenants: tuple[str, str]) -> None:
    t1, t2 = tenants
    repo = PostgresAuditRepository()

    repo.record(tenant_id=t1, actor_id="u1", action="test.t1", target_type="x", target_id="1")
    repo.record(tenant_id=t2, actor_id="u2", action="test.t2", target_type="x", target_id="2")

    assert [e.action for e in repo.list_for_tenant(t1)] == ["test.t1"]
    assert [e.action for e in repo.list_for_tenant(t2)] == ["test.t2"]
