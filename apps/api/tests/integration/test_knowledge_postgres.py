"""Postgres + pgvector knowledge retrieval tests (real DB + RLS)."""

from __future__ import annotations

import uuid

import psycopg
import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app
from app.modules.knowledge.embeddings import HashingEmbedder
from app.modules.knowledge.service import KnowledgeService, PostgresKnowledgeStore


def _db_available() -> bool:
    try:
        with psycopg.connect(settings.database_url, connect_timeout=2), psycopg.connect(
            settings.app_database_url, connect_timeout=2
        ):
            return True
    except Exception:  # noqa: BLE001 - availability probe
        return False


pytestmark = pytest.mark.skipif(not _db_available(), reason="postgres not available")


@pytest.fixture()
def tenants() -> tuple[str, str]:
    t1, t2 = str(uuid.uuid4()), str(uuid.uuid4())
    with psycopg.connect(settings.database_url) as conn, conn.cursor() as cur:
        cur.execute(
            "INSERT INTO app.organizations (id, name) VALUES (%s,'kb-t1'),(%s,'kb-t2')",
            (t1, t2),
        )
    yield t1, t2
    with psycopg.connect(settings.database_url) as conn, conn.cursor() as cur:
        cur.execute("DELETE FROM app.knowledge_chunks WHERE tenant_id IN (%s,%s)", (t1, t2))
        cur.execute("DELETE FROM app.knowledge_documents WHERE tenant_id IN (%s,%s)", (t1, t2))
        cur.execute("DELETE FROM app.audit_log WHERE tenant_id IN (%s,%s)", (t1, t2))
        cur.execute("DELETE FROM app.organizations WHERE id IN (%s,%s)", (t1, t2))


def _service() -> KnowledgeService:
    return KnowledgeService(PostgresKnowledgeStore(), HashingEmbedder())


def test_pgvector_search_ranks_related_chunk_first(tenants: tuple[str, str]) -> None:
    t1, _ = tenants
    svc = _service()

    svc.ingest(
        tenant_id=t1,
        title="EC2 incident",
        source="postmortem",
        content="Amazon EC2 cost increased after the deployment. EC2 instance count doubled.",
    )
    svc.ingest(
        tenant_id=t1,
        title="S3 notes",
        source="wiki",
        content="S3 lifecycle archive storage rules reduce costs.",
    )

    hits = svc.search(tenant_id=t1, query="EC2 cost increase", limit=5)
    assert hits
    assert hits[0].title == "EC2 incident"
    assert 0.0 < hits[0].score <= 1.0
    assert hits[0].score >= hits[-1].score


def test_documents_are_tenant_scoped(tenants: tuple[str, str]) -> None:
    t1, t2 = tenants
    svc = _service()
    svc.ingest(tenant_id=t1, title="a", source="x", content="ec2 cost spike explained")
    svc.ingest(tenant_id=t2, title="b", source="x", content="ec2 cost spike explained too")

    ids1 = [d.title for d in svc.list_documents(t1)]
    ids2 = [d.title for d in svc.list_documents(t2)]
    assert ids1 == ["a"]
    assert ids2 == ["b"]

    hits2 = svc.search(tenant_id=t2, query="ec2 cost spike", limit=5)
    assert all(h.title == "b" for h in hits2)


def test_rls_blocks_cross_tenant_chunk_insert(tenants: tuple[str, str]) -> None:
    t1, t2 = tenants
    svc = _service()
    doc = svc.ingest(tenant_id=t1, title="a", source="x", content="ec2 cost spike")
    vector = "[" + ",".join("0.0" for _ in range(384)) + "]"

    with (
        pytest.raises(psycopg.errors.InsufficientPrivilege),
        psycopg.connect(settings.app_database_url) as conn,
        conn.cursor() as cur,
    ):
        cur.execute("SELECT set_config('app.tenant_id', %s, true)", (t1,))
        cur.execute(
            """
            INSERT INTO app.knowledge_chunks
              (tenant_id, document_id, chunk_index, content, embedding)
            VALUES (%s, %s, 999, 'sneaky', %s::vector)
            """,
            (t2, doc.id, vector),
        )


def test_api_uses_postgres_knowledge_service(
    tenants: tuple[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    t1, t2 = tenants
    monkeypatch.setattr("app.modules.knowledge.routes.knowledge_service", _service())
    client = TestClient(app)
    h1 = {"X-Tenant-Id": t1, "X-Actor-Id": "u1", "X-Role": "ADMIN"}
    h2 = {"X-Tenant-Id": t2, "X-Actor-Id": "u2", "X-Role": "ADMIN"}

    created = client.post(
        "/v1/knowledge/documents",
        json={"title": "EC2", "content": "EC2 cost increased after deploy"},
        headers=h1,
    )
    assert created.status_code == 200

    found = client.get("/v1/knowledge/search", params={"q": "EC2 cost"}, headers=h1).json()
    assert found["items"] and found["items"][0]["title"] == "EC2"
    assert client.get("/v1/knowledge/search", params={"q": "EC2"}, headers=h2).json()["items"] == []
