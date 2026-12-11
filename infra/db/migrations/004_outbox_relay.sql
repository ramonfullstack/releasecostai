-- 004: outbox relay bookkeeping (attempts, poison-message dead-lettering).
ALTER TABLE app.outbox_events ADD COLUMN IF NOT EXISTS attempts INT NOT NULL DEFAULT 0;
ALTER TABLE app.outbox_events ADD COLUMN IF NOT EXISTS last_error TEXT NULL;
ALTER TABLE app.outbox_events ADD COLUMN IF NOT EXISTS dead_lettered_at TIMESTAMPTZ NULL;

CREATE INDEX IF NOT EXISTS outbox_events_pending_idx
  ON app.outbox_events (tenant_id, occurred_at)
  WHERE published_at IS NULL AND dead_lettered_at IS NULL;
