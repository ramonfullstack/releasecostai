-- Foundation bootstrap (dev only). Production uses versioned migrations.
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS pgcrypto;

CREATE SCHEMA IF NOT EXISTS app;

-- Outbox for reliable event publishing (transactional outbox pattern)
CREATE TABLE IF NOT EXISTS app.outbox_events (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id UUID NOT NULL,
  event_type TEXT NOT NULL,
  event_version INT NOT NULL DEFAULT 1,
  payload JSONB NOT NULL,
  correlation_id UUID NULL,
  causation_id UUID NULL,
  occurred_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  published_at TIMESTAMPTZ NULL
);

-- Inbox for idempotent consumers
CREATE TABLE IF NOT EXISTS app.inbox_events (
  consumer_name TEXT NOT NULL,
  event_id UUID NOT NULL,
  processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (consumer_name, event_id)
);

-- Append-only audit log (minimal foundation)
CREATE TABLE IF NOT EXISTS app.audit_log (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id UUID NOT NULL,
  actor_type TEXT NOT NULL,
  actor_id TEXT NULL,
  action TEXT NOT NULL,
  target_type TEXT NOT NULL,
  target_id TEXT NULL,
  outcome TEXT NOT NULL,
  correlation_id UUID NULL,
  metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
  occurred_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- RLS template example (applied per-tenant table in migrations)
-- ALTER TABLE app.audit_log ENABLE ROW LEVEL SECURITY;
-- CREATE POLICY tenant_isolation ON app.audit_log
--   USING (tenant_id = current_setting('app.tenant_id', true)::uuid);
