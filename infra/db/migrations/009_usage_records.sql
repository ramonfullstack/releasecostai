-- 009: billing usage metering with tenant isolation.
CREATE TABLE IF NOT EXISTS app.usage_records (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id UUID NOT NULL REFERENCES app.organizations(id),
  meter TEXT NOT NULL,
  quantity INT NOT NULL CHECK (quantity >= 0),
  period TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS usage_records_tenant_period_idx
  ON app.usage_records (tenant_id, period, meter);

ALTER TABLE app.usage_records ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.usage_records FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_isolation_usage_records ON app.usage_records;
CREATE POLICY tenant_isolation_usage_records ON app.usage_records
  USING (tenant_id = current_setting('app.tenant_id', true)::uuid)
  WITH CHECK (tenant_id = current_setting('app.tenant_id', true)::uuid);
