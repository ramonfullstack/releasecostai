# Deployment (Vercel-first)

## 1. Environments
- **development:** local (Next.js dev + local Postgres/Redis + worker) / Vercel dev.
- **preview:** Vercel preview per PR; isolated DB schema/branch (Neon/preview DB) or shared staging with tenant test data; workers use staging.
- **staging:** Vercel staging project + staging worker + staging DB/Redis/S3.
- **production:** Vercel prod + prod worker + prod data plane.

## 2. Vercel (web tier)

### 2.1 Fix `NEXT_NO_VERSION` in this monorepo (required)
Vercel reads the `package.json` **at the project Root Directory** to find `next`. In this
repo that file is `apps/web/package.json`; the repo root has no `next` dependency, which is
why the build failed with `No Next.js version detected`.

In the Vercel dashboard: **Project → Settings → General → Root Directory** set to `apps/web`
and save, then redeploy. `vercel.json` cannot set the root directory — it is a project
setting. `apps/web/vercel.json` already pins the framework, install and build commands:

- Framework preset: Next.js
- Install: `cd ../.. && corepack enable && pnpm install` (pnpm workspace root)
- Build: `pnpm --filter @releasecostai/web build` (outputs `apps/web/.next`)
- Required production env vars: `NEXT_PUBLIC_AUTH_MODE=supabase`,
  `NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY`, and
  `API_BASE_URL=https://<api-host>`. The publishable key is safe for browser use; keep the
  database URL only in the API project. Browser API calls go through the web BFF.
- Add `https://<web-domain>/auth/callback` to Supabase Auth's allowed redirect URLs. The app
  uses Supabase Auth email/password sign-in and confirmation links.
- Deployment evidence (2026-12-14): Vercel project `releasecostai` is configured with Root
  Directory `apps/web` and Output Directory `.next`. Production deployment
  `dpl_3fgfTyYqtZhD5bK87Xg5uZxzhZfx` reached `READY` and is aliased to
  `https://releasecostai.vercel.app`. Its build used the app-level Next.js config and
  `pnpm --filter @releasecostai/web build`; `/` and `/dashboard` both returned HTTP 200.
  The earlier Git deployment at commit `cbd1353` failed because it ran the root API-only
  `vercel.json`; after setting Root Directory to `apps/web`, subsequent builds reached READY.
  This verifies the web build and routes only. At that time no production environment
  variables were configured and `/api/proxy/v1/status` returned HTTP 503 because
  `API_BASE_URL` was missing. Supabase Auth and the separate API are being wired now.

The web and API use separate Vercel projects because they have different runtimes and roots.

### 2.2 FastAPI project on Vercel
- Create a separate Vercel project linked to `ramonfullstack/releasecostai`, with repository
  root `.` and Framework preset **Other**. The root `vercel.json` mounts `api/index.py` as a
  Python Function (30-second limit) and routes requests to FastAPI. FastAPI runs on Vercel's
  Python runtime; a persistent container is not needed for this request-driven API.
- Set function region `gru1` near the Supabase database in São Paulo.
- Production env: `APP_ENV=production`, `REPOSITORY_MODE=postgres`, `AUTH_MODE=supabase`,
  `APP_DATABASE_URL` using the non-superuser `releasecostai_app` role, `OIDC_JWKS_URL`,
  `OIDC_ISSUER`, `OIDC_AUDIENCE=authenticated`, and `CORS_ALLOW_ORIGINS=https://<web-domain>`.
- The API verifies Supabase JWT signatures, resolves tenant and role from `app.memberships`,
  and creates a private workspace for a new authenticated account. The web BFF forwards the
  access token as `Authorization: Bearer`; the API ignores browser-supplied tenant and role
  headers. Never expose `APP_DATABASE_URL` to the browser.
- Vercel Authentication must not protect the API's production URL: API endpoints enforce
  Supabase authentication, and the server-side web proxy calls the API URL.
- Status: **being deployed** as a Vercel Python Function. Long-running and DB-heavy
  asynchronous work remains in the worker tier; local Docker stays available for it.
  instance and is lost between invocations — do not use it for real tenants.

### 2.3 Platform notes
- Vercel AI SDK + AI Gateway for app-facing AI.
- Durable workflow: investigation orchestration uses a durable workflow abstraction; state is
  persisted in Postgres; long steps are delegated to the worker tier via the queue.

## 3. Worker Tier (external, independently deployable)
- Container image from `apps/worker` (Python). Runs: outbox relay, queue consumers, ingestion jobs, agent execution, MCP tool servers (internal).
- Built and verified locally: `docker build -f apps/worker/Dockerfile -t releasecostai-worker:local .` then `python -m worker.relay --once` (image runs the durable relay by default).
- Durable investigation workflow: `python -m worker.workflows.durable --tenant-id <uuid> --investigation-id <uuid> --context '<json>'`. State lives in `app.workflow_runs`/`app.workflow_steps`; re-runs resume completed steps and a completed run returns its stored result.
- API image: `docker build -f apps/api/Dockerfile -t releasecostai-api:local .`; the same FastAPI app runs on Vercel Python Functions for request-driven HTTP routes.
- Default: AWS ECS Fargate services (consumers) + scheduled tasks (ingestion) near S3/Athena; SQS + DLQ.
- Alternatives: Cloud Run / Kubernetes / plain Docker. Same image, config-driven adapters.
- **Not on Vercel:** Kafka brokers, Ollama, heavy Polars jobs, always-on consumers.

## 4. Data/Infra
- Postgres: Neon/Supabase/RDS (pgvector, RLS). Migrations in CI/CD.
- Redis: Upstash.
- S3: CUR bucket + artifacts bucket (per env). Athena workgroup.
- Secrets: Vercel env + AWS Secrets Manager.

### 4.1 Supabase validation project
- User-authorized Free project `releasecostai-prod`, reference `arawzlrxczkcqkeznszx`, in
  South America (São Paulo, `sa-east-1`). The existing `project_ramon` project was left intact.
- Supabase provisioned PostgreSQL 17.12 (the local/CI test service is PostgreSQL 16). The
  existing migration runner applied all 12 SQL files successfully; `vector` and `pgcrypto`
  are installed. Read-only catalog checks found 19 tables in `app`, 14 tables with forced RLS,
  and 14 policies. `releasecostai_app` is not superuser, does not have `BYPASSRLS`, and cannot
  create databases or roles.
- A local API smoke test connected with `APP_DATABASE_URL` as `releasecostai_app`; `/health`
  and `/v1/status` returned HTTP 200 and `database.ok=true`. No cross-tenant write test was run
  against the hosted database. PostgreSQL 17 compatibility beyond migrations and this smoke
  test is not yet fully verified.
- The `releasecostai_app` database password is rotated and will be stored as a
  sensitive production environment variable in the API project; it is never committed.
## 5. IaC
- `infra/terraform/` (or equivalent) for AWS worker/data resources (S3, SQS, IAM roles read-only, ECS, Athena, secrets).
- Vercel project config via `vercel.json` + env management.

## 6. CI/CD
- PR: lint, typecheck, unit/integration/contract tests, security scans, preview deploy.
- Main: staging deploy + migration + smoke/eval.
- Prod: manual promotion / approved release; migration gate; rollback plan.

## 7. Vercel Constraints (respected)
- Stateless functions; no local durable state. 
- Heavy/long work -> queue + worker / durable workflow steps.
- Bundle size kept small (no PyArrow/Polars in Vercel functions).
- Cron only for light triggers; real schedules on worker tier.
