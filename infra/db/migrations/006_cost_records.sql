-- 006: persisted cloud cost records with tenant isolation and idempotent ingest.
CREATE TABLE IF NOT EXISTS app.cost_records (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id UUID NOT NULL REFERENCES app.organizations(id),
  account_id TEXT NOT NULL,
  service TEXT NOT NULL,
  billing_period TEXT NOT NULL,
  amount NUMERIC(18, 6) NOT NULL,
  currency TEXT NOT NULL DEFAULT 'USD',
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  CONSTRAINT cost_records_idempotency_key
    UNIQUE (tenant_id, account_id, service, billing_period, amount, currency)
);

CREATE INDEX IF NOT EXISTS cost_records_tenant_period_idx
  ON app.cost_records (tenant_id, billing_period, service);

ALTER TABLE app.cost_records ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.cost_records FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_isolation_cost_records ON app.cost_records;
CREATE POLICY tenant_isolation_cost_records ON app.cost_records
  USING (tenant_id = current_setting('app.tenant_id', true)::uuid)
  WITH CHECK (tenant_id = current_setting('app.tenant_id', true)::uuid);
