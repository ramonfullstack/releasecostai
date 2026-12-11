"""Retrieval tests (offline embedder, in-memory store)."""

from __future__ import annotations

from typing import cast

from fastapi.testclient import TestClient

from app.main import app
from app.modules.knowledge.embeddings import HashingEmbedder, cosine_similarity
from app.modules.knowledge.service import (
    InMemoryKnowledgeStore,
    chunk_text,
    knowledge_service,
)


def setup_function() -> None:
    cast(InMemoryKnowledgeStore, knowledge_service.store).documents.clear()
    cast(InMemoryKnowledgeStore, knowledge_service.store).chunks.clear()


def test_embedder_is_deterministic_and_ranks_related_text_higher() -> None:
    embedder = HashingEmbedder()
    query = embedder.embed("why did EC2 cost increase")
    related = embedder.embed("EC2 cost increased after the deployment")
    unrelated = embedder.embed("S3 lifecycle archive storage rules")

    assert query == embedder.embed("why did EC2 cost increase")
    assert cosine_similarity(query, related) > cosine_similarity(query, unrelated)


def test_chunk_text_splits_with_overlap() -> None:
    content = " ".join(f"w{i}" for i in range(250))
    chunks = chunk_text(content, chunk_words=120, overlap=20)
    assert len(chunks) == 3
    assert chunks[0].split()[0] == "w0"
    # 20-word overlap: chunk 2 starts at word 100.
    assert chunks[1].split()[0] == "w100"
    assert chunks[1].split()[0] in chunks[0]


def test_search_returns_best_tenant_document_first() -> None:
    client = TestClient(app)
    h1 = {"X-Tenant-Id": "t1", "X-Actor-Id": "u1", "X-Role": "ADMIN"}
    h2 = {"X-Tenant-Id": "t2", "X-Actor-Id": "u2", "X-Role": "ADMIN"}

    d1 = client.post(
        "/v1/knowledge/documents",
        json={
            "title": "EC2 incident",
            "content": "Amazon EC2 cost increased after the deployment. EC2 instance count doubled.",
        },
        headers=h1,
    )
    assert d1.status_code == 200
    client.post(
        "/v1/knowledge/documents",
        json={"title": "S3 notes", "content": "S3 lifecycle archive storage rules reduce costs."},
        headers=h1,
    )

    res = client.get("/v1/knowledge/search", params={"q": "EC2 cost increase"}, headers=h1)
    assert res.status_code == 200
    items = res.json()["items"]
    assert items and items[0]["title"] == "EC2 incident"
    assert items[0]["score"] > items[1]["score"]

    # Tenant isolation: t2 sees nothing.
    assert client.get("/v1/knowledge/search", params={"q": "EC2"}, headers=h2).json()["items"] == []
    assert client.get("/v1/knowledge/documents", headers=h2).json()["items"] == []


def test_empty_document_is_rejected() -> None:
    client = TestClient(app)
    h = {"X-Tenant-Id": "t1", "X-Actor-Id": "u1", "X-Role": "ADMIN"}
    res = client.post("/v1/knowledge/documents", json={"title": "x", "content": "   "}, headers=h)
    assert res.status_code == 400


def test_investigation_run_can_cite_knowledge_base() -> None:
    client = TestClient(app)
    headers = {"X-Tenant-Id": "tk", "X-Actor-Id": "u1", "X-Role": "ADMIN"}
    client.post(
        "/v1/knowledge/documents",
        json={"title": "EC2 playbook", "content": "EC2 cost spikes often follow autoscaling changes."},
        headers=headers,
    )
    created = client.post(
        "/v1/investigations",
        json={"objective": "why did EC2 cost spike", "trigger": "manual"},
        headers=headers,
    )
    inv_id = created.json()["id"]

    run = client.post(
        f"/v1/investigations/{inv_id}/run",
        json={
            "signals": [{"service": "EC2", "baseline": 10, "current": 25}],
            "use_knowledge": True,
            "knowledge_query": "EC2 cost spike",
        },
        headers=headers,
    )
    assert run.status_code == 200
    sources = [e["source_type"] for e in run.json()["evidence"]]
    assert "knowledge_base" in sources
