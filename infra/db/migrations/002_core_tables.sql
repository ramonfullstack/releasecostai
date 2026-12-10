-- Phase 1 core tables (versioned migration draft). Apply with migration tool in CI/CD.
BEGIN;

CREATE TABLE IF NOT EXISTS app.organizations (
  id UUID PRIMARY KEY,
  name TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'active',
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS app.users (
  id UUID PRIMARY KEY,
  email TEXT NOT NULL UNIQUE,
  name TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'active',
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS app.memberships (
  tenant_id UUID NOT NULL REFERENCES app.organizations(id),
  user_id UUID NOT NULL REFERENCES app.users(id),
  role TEXT NOT NULL CHECK (role IN ('OWNER','ADMIN','FINOPS','ENGINEER','VIEWER','AUDITOR')),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (tenant_id, user_id)
);

CREATE TABLE IF NOT EXISTS app.integrations (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id UUID NOT NULL REFERENCES app.organizations(id),
  type TEXT NOT NULL CHECK (type IN ('aws','github','otel')),
  name TEXT NOT NULL,
  config JSONB NOT NULL DEFAULT '{}'::jsonb,
  secret_ref TEXT NULL,
  read_only BOOLEAN NOT NULL DEFAULT true,
  status TEXT NOT NULL DEFAULT 'connected',
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

ALTER TABLE app.integrations ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.integrations FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_isolation_integrations ON app.integrations;
CREATE POLICY tenant_isolation_integrations ON app.integrations
  USING (tenant_id = current_setting('app.tenant_id', true)::uuid)
  WITH CHECK (tenant_id = current_setting('app.tenant_id', true)::uuid);

ALTER TABLE app.audit_log ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.audit_log FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_isolation_audit ON app.audit_log;
CREATE POLICY tenant_isolation_audit ON app.audit_log
  USING (tenant_id = current_setting('app.tenant_id', true)::uuid)
  WITH CHECK (tenant_id = current_setting('app.tenant_id', true)::uuid);

ALTER TABLE app.outbox_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.outbox_events FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_isolation_outbox ON app.outbox_events;
CREATE POLICY tenant_isolation_outbox ON app.outbox_events
  USING (tenant_id = current_setting('app.tenant_id', true)::uuid)
  WITH CHECK (tenant_id = current_setting('app.tenant_id', true)::uuid);

COMMIT;
