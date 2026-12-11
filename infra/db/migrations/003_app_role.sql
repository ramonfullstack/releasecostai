-- 003: dedicated non-superuser application role (RLS actually applies to it).
-- LOCAL DEV ONLY credentials. In production the app role is provisioned by IaC and
-- its password comes from a secret manager, never from a committed SQL file.
DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'releasecostai_app') THEN
    CREATE ROLE releasecostai_app LOGIN PASSWORD 'releasecostai_app' NOSUPERUSER NOCREATEDB NOCREATEROLE;
  END IF;
END
$$;

GRANT USAGE ON SCHEMA app TO releasecostai_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA app TO releasecostai_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA app GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO releasecostai_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA app TO releasecostai_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA app GRANT USAGE, SELECT ON SEQUENCES TO releasecostai_app;

-- The app role must not be able to tamper with migration bookkeeping.
REVOKE ALL ON app.schema_migrations FROM releasecostai_app;
