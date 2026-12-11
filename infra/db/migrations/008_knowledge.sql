-- 008: knowledge base for retrieval-augmented investigations (pgvector).
CREATE TABLE IF NOT EXISTS app.knowledge_documents (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id UUID NOT NULL REFERENCES app.organizations(id),
  title TEXT NOT NULL,
  source TEXT NOT NULL DEFAULT 'manual',
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS app.knowledge_chunks (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id UUID NOT NULL REFERENCES app.organizations(id),
  document_id UUID NOT NULL REFERENCES app.knowledge_documents(id) ON DELETE CASCADE,
  chunk_index INT NOT NULL,
  content TEXT NOT NULL,
  embedding vector(384) NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (document_id, chunk_index)
);

CREATE INDEX IF NOT EXISTS knowledge_documents_tenant_idx
  ON app.knowledge_documents (tenant_id, created_at DESC);
CREATE INDEX IF NOT EXISTS knowledge_chunks_document_idx
  ON app.knowledge_chunks (document_id, chunk_index);
-- HNSW accelerates cosine search; per-tenant filtering still applies via RLS.
CREATE INDEX IF NOT EXISTS knowledge_chunks_embedding_idx
  ON app.knowledge_chunks USING hnsw (embedding vector_cosine_ops);

ALTER TABLE app.knowledge_documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.knowledge_documents FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_isolation_knowledge_documents ON app.knowledge_documents;
CREATE POLICY tenant_isolation_knowledge_documents ON app.knowledge_documents
  USING (tenant_id = current_setting('app.tenant_id', true)::uuid)
  WITH CHECK (tenant_id = current_setting('app.tenant_id', true)::uuid);

ALTER TABLE app.knowledge_chunks ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.knowledge_chunks FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_isolation_knowledge_chunks ON app.knowledge_chunks;
CREATE POLICY tenant_isolation_knowledge_chunks ON app.knowledge_chunks
  USING (tenant_id = current_setting('app.tenant_id', true)::uuid)
  WITH CHECK (tenant_id = current_setting('app.tenant_id', true)::uuid);
