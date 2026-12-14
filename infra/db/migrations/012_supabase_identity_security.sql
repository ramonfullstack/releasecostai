-- Private app-schema access and first-login workspace provisioning for Supabase Auth.
-- Requests use the non-superuser releasecostai_app role with transaction-local
-- app.actor_id / app.tenant_id settings. Supabase client roles get no direct app access.

DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon') THEN
    EXECUTE 'REVOKE ALL ON SCHEMA app FROM anon';
    EXECUTE 'REVOKE ALL ON ALL TABLES IN SCHEMA app FROM anon';
    EXECUTE 'REVOKE ALL ON ALL SEQUENCES IN SCHEMA app FROM anon';
  END IF;
  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'authenticated') THEN
    EXECUTE 'REVOKE ALL ON SCHEMA app FROM authenticated';
    EXECUTE 'REVOKE ALL ON ALL TABLES IN SCHEMA app FROM authenticated';
    EXECUTE 'REVOKE ALL ON ALL SEQUENCES IN SCHEMA app FROM authenticated';
  END IF;
END
$$;

ALTER TABLE app.schema_migrations ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.inbox_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.organizations ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.users ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.memberships ENABLE ROW LEVEL SECURITY;

GRANT USAGE ON SCHEMA app TO releasecostai_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON app.inbox_events, app.organizations, app.users, app.memberships
  TO releasecostai_app;

DROP POLICY IF EXISTS app_worker_inbox ON app.inbox_events;
CREATE POLICY app_worker_inbox ON app.inbox_events
  FOR ALL TO releasecostai_app
  USING (true)
  WITH CHECK (true);

DROP POLICY IF EXISTS app_tenant_organization ON app.organizations;
CREATE POLICY app_tenant_organization ON app.organizations
  FOR ALL TO releasecostai_app
  USING (id = NULLIF(current_setting('app.tenant_id', true), '')::uuid)
  WITH CHECK (id = NULLIF(current_setting('app.tenant_id', true), '')::uuid);

DROP POLICY IF EXISTS app_self_user ON app.users;
CREATE POLICY app_self_user ON app.users
  FOR ALL TO releasecostai_app
  USING (id = NULLIF(current_setting('app.actor_id', true), '')::uuid)
  WITH CHECK (id = NULLIF(current_setting('app.actor_id', true), '')::uuid);

DROP POLICY IF EXISTS app_self_membership_read ON app.memberships;
CREATE POLICY app_self_membership_read ON app.memberships
  FOR SELECT TO releasecostai_app
  USING (user_id = NULLIF(current_setting('app.actor_id', true), '')::uuid);

DROP POLICY IF EXISTS app_self_membership_write ON app.memberships;
CREATE POLICY app_self_membership_write ON app.memberships
  FOR INSERT TO releasecostai_app
  WITH CHECK (
    user_id = NULLIF(current_setting('app.actor_id', true), '')::uuid
    AND tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
  );
