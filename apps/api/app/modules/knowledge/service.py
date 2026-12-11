"""Knowledge base: chunking, embedding and tenant-scoped retrieval."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Protocol
from uuid import uuid4

from app.core.config import settings
from app.core.db import tenant_transaction
from app.modules.knowledge.embeddings import (
    EmbeddingProvider,
    build_embedder,
    cosine_similarity,
)

CHUNK_WORDS = 120
CHUNK_OVERLAP = 20


@dataclass
class Document:
    id: str
    tenant_id: str
    title: str
    source: str
    created_at: str
    chunk_count: int = 0


@dataclass
class Chunk:
    index: int
    content: str
    embedding: list[float]


@dataclass
class SearchHit:
    document_id: str
    title: str
    content: str
    score: float
    chunk_index: int


@dataclass
class InMemoryKnowledgeStore:
    documents: dict[str, Document] = field(default_factory=dict)
    chunks: dict[str, list[Chunk]] = field(default_factory=dict)

    def ingest_document(
        self, *, tenant_id: str, title: str, source: str, chunks: list[Chunk]
    ) -> Document:
        doc = Document(
            id=str(uuid4()),
            tenant_id=tenant_id,
            title=title,
            source=source,
            created_at=datetime.now(UTC).isoformat(),
            chunk_count=len(chunks),
        )
        self.documents[doc.id] = doc
        self.chunks[doc.id] = chunks
        return doc

    def list_documents(self, tenant_id: str) -> list[Document]:
        return [d for d in self.documents.values() if d.tenant_id == tenant_id]

    def search(self, *, tenant_id: str, embedding: list[float], limit: int) -> list[SearchHit]:
        hits: list[SearchHit] = []
        for doc in self.documents.values():
            if doc.tenant_id != tenant_id:
                continue
            for chunk in self.chunks.get(doc.id, []):
                hits.append(
                    SearchHit(
                        document_id=doc.id,
                        title=doc.title,
                        content=chunk.content,
                        score=cosine_similarity(embedding, chunk.embedding),
                        chunk_index=chunk.index,
                    )
                )
        hits.sort(key=lambda h: h.score, reverse=True)
        return hits[:limit]


def _vector_literal(values: list[float]) -> str:
    return "[" + ",".join(f"{v:.9f}" for v in values) + "]"


class PostgresKnowledgeStore:
    """Tenant-isolated knowledge persistence with pgvector cosine search."""

    def ingest_document(
        self, *, tenant_id: str, title: str, source: str, chunks: list[Chunk]
    ) -> Document:
        with tenant_transaction(tenant_id) as cur:
            cur.execute(
                """
                INSERT INTO app.knowledge_documents (tenant_id, title, source)
                VALUES (%s, %s, %s)
                RETURNING id::text, tenant_id::text, title, source, created_at
                """,
                (tenant_id, title, source),
            )
            row = cur.fetchone()
            assert row is not None
            doc_id = row["id"]
            cur.executemany(
                """
                INSERT INTO app.knowledge_chunks
                  (tenant_id, document_id, chunk_index, content, embedding)
                VALUES (%s, %s, %s, %s, %s::vector)
                """,
                [
                    (tenant_id, doc_id, c.index, c.content, _vector_literal(c.embedding))
                    for c in chunks
                ],
            )
        return Document(
            id=doc_id,
            tenant_id=tenant_id,
            title=row["title"],
            source=row["source"],
            created_at=row["created_at"].isoformat(),
            chunk_count=len(chunks),
        )

    def list_documents(self, tenant_id: str) -> list[Document]:
        with tenant_transaction(tenant_id) as cur:
            cur.execute(
                """
                SELECT d.id::text, d.tenant_id::text, d.title, d.source, d.created_at,
                       COUNT(c.id) AS chunk_count
                FROM app.knowledge_documents d
                LEFT JOIN app.knowledge_chunks c ON c.document_id = d.id
                GROUP BY d.id
                ORDER BY d.created_at DESC
                """
            )
            rows = cur.fetchall()
        return [
            Document(
                id=r["id"],
                tenant_id=r["tenant_id"],
                title=r["title"],
                source=r["source"],
                created_at=r["created_at"].isoformat(),
                chunk_count=r["chunk_count"],
            )
            for r in rows
        ]

    def search(self, *, tenant_id: str, embedding: list[float], limit: int) -> list[SearchHit]:
        if not embedding:
            return []
        vector = _vector_literal(embedding)
        with tenant_transaction(tenant_id) as cur:
            cur.execute(
                """
                SELECT c.document_id::text, d.title, c.content, c.chunk_index,
                       1 - (c.embedding <=> %s::vector) AS score
                FROM app.knowledge_chunks c
                JOIN app.knowledge_documents d ON d.id = c.document_id
                ORDER BY c.embedding <=> %s::vector
                LIMIT %s
                """,
                (vector, vector, limit),
            )
            rows = cur.fetchall()
        return [
            SearchHit(
                document_id=r["document_id"],
                title=r["title"],
                content=r["content"],
                score=float(r["score"]),
                chunk_index=r["chunk_index"],
            )
            for r in rows
        ]


class KnowledgeStore(Protocol):
    def ingest_document(
        self, *, tenant_id: str, title: str, source: str, chunks: list[Chunk]
    ) -> Document: ...

    def list_documents(self, tenant_id: str) -> list[Document]: ...

    def search(self, *, tenant_id: str, embedding: list[float], limit: int) -> list[SearchHit]: ...


def chunk_text(
    content: str, *, chunk_words: int = CHUNK_WORDS, overlap: int = CHUNK_OVERLAP
) -> list[str]:
    words = content.split()
    if not words:
        return []
    if len(words) <= chunk_words:
        return [" ".join(words)]
    step = max(1, chunk_words - overlap)
    chunks: list[str] = []
    for start in range(0, len(words), step):
        window = words[start : start + chunk_words]
        if not window:
            break
        chunks.append(" ".join(window))
        if start + chunk_words >= len(words):
            break
    return chunks


class KnowledgeService:
    def __init__(self, store: KnowledgeStore, embedder: EmbeddingProvider) -> None:
        self.store = store
        self.embedder = embedder

    def ingest(
        self, *, tenant_id: str, title: str, source: str, content: str
    ) -> Document:
        texts = chunk_text(content)
        if not texts:
            raise ValueError("content is empty")
        chunks = [
            Chunk(index=i, content=text, embedding=self.embedder.embed(text))
            for i, text in enumerate(texts)
        ]
        return self.store.ingest_document(
            tenant_id=tenant_id, title=title, source=source, chunks=chunks
        )

    def search(self, *, tenant_id: str, query: str, limit: int = 5) -> list[SearchHit]:
        embedding = self.embedder.embed(query)
        return self.store.search(tenant_id=tenant_id, embedding=embedding, limit=limit)

    def list_documents(self, tenant_id: str) -> list[Document]:
        return self.store.list_documents(tenant_id)


def build_knowledge_store() -> KnowledgeStore:
    if settings.repository_mode == "postgres":
        return PostgresKnowledgeStore()
    return InMemoryKnowledgeStore()


knowledge_service = KnowledgeService(build_knowledge_store(), build_embedder())
