-- 005: investigations and evidence (core domain) with tenant isolation.
CREATE TABLE IF NOT EXISTS app.investigations (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id UUID NOT NULL REFERENCES app.organizations(id),
  objective TEXT NOT NULL,
  trigger TEXT NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('REQUESTED','RUNNING','COMPLETED','FAILED','CANCELLED')),
  conclusion JSONB NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS app.investigation_evidence (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  investigation_id UUID NOT NULL REFERENCES app.investigations(id) ON DELETE CASCADE,
  tenant_id UUID NOT NULL REFERENCES app.organizations(id),
  source_type TEXT NOT NULL,
  summary TEXT NOT NULL,
  confidence DOUBLE PRECISION NOT NULL CHECK (confidence >= 0 AND confidence <= 1),
  details JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS investigations_tenant_created_idx
  ON app.investigations (tenant_id, created_at DESC);
CREATE INDEX IF NOT EXISTS investigation_evidence_investigation_idx
  ON app.investigation_evidence (investigation_id, created_at);

ALTER TABLE app.investigations ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.investigations FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_isolation_investigations ON app.investigations;
CREATE POLICY tenant_isolation_investigations ON app.investigations
  USING (tenant_id = current_setting('app.tenant_id', true)::uuid)
  WITH CHECK (tenant_id = current_setting('app.tenant_id', true)::uuid);

ALTER TABLE app.investigation_evidence ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.investigation_evidence FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_isolation_investigation_evidence ON app.investigation_evidence;
CREATE POLICY tenant_isolation_investigation_evidence ON app.investigation_evidence
  USING (tenant_id = current_setting('app.tenant_id', true)::uuid)
  WITH CHECK (tenant_id = current_setting('app.tenant_id', true)::uuid);
