-- 011: durable investigation workflow state (run + step log).
CREATE TABLE IF NOT EXISTS app.workflow_runs (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id UUID NOT NULL REFERENCES app.organizations(id),
  investigation_id UUID NOT NULL REFERENCES app.investigations(id) ON DELETE CASCADE,
  status TEXT NOT NULL CHECK (status IN ('PENDING','RUNNING','COMPLETED','FAILED')),
  context JSONB NOT NULL DEFAULT '{}'::jsonb,
  result JSONB NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, investigation_id)
);

CREATE TABLE IF NOT EXISTS app.workflow_steps (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  run_id UUID NOT NULL REFERENCES app.workflow_runs(id) ON DELETE CASCADE,
  tenant_id UUID NOT NULL REFERENCES app.organizations(id),
  step_name TEXT NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('RUNNING','SUCCEEDED','FAILED')),
  detail JSONB NOT NULL DEFAULT '{}'::jsonb,
  started_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  finished_at TIMESTAMPTZ NULL,
  UNIQUE (run_id, step_name)
);

CREATE INDEX IF NOT EXISTS workflow_runs_tenant_status_idx
  ON app.workflow_runs (tenant_id, status, updated_at DESC);

ALTER TABLE app.workflow_runs ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.workflow_runs FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_isolation_workflow_runs ON app.workflow_runs;
CREATE POLICY tenant_isolation_workflow_runs ON app.workflow_runs
  USING (tenant_id = current_setting('app.tenant_id', true)::uuid)
  WITH CHECK (tenant_id = current_setting('app.tenant_id', true)::uuid);

ALTER TABLE app.workflow_steps ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.workflow_steps FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_isolation_workflow_steps ON app.workflow_steps;
CREATE POLICY tenant_isolation_workflow_steps ON app.workflow_steps
  USING (tenant_id = current_setting('app.tenant_id', true)::uuid)
  WITH CHECK (tenant_id = current_setting('app.tenant_id', true)::uuid);
