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
- Required production env vars: `NEXT_PUBLIC_AUTH_MODE=oidc`, `AUTH_SECRET` (random secret),
  `AUTH_OIDC_ISSUER`, `AUTH_OIDC_ID`, `AUTH_OIDC_SECRET`, `AUTH_OIDC_SCOPE` (including the
  API scope required by the selected IdP), and `API_BASE_URL=https://<api-host>`. Set
  `AUTH_OIDC_AUDIENCE` when the IdP requires an explicit audience parameter.
  Keep the API URL server-side; browser API calls go through the web BFF.
- Configure the OIDC client callback URL as `https://<web-domain>/api/auth/callback/oidc`.
  The provider must support Authorization Code + PKCE and issue an API access token whose
  `aud` is `releasecostai-api` and whose `tenant_id` and `roles` claims match the API's
  `OIDC_TENANT_CLAIM` and `OIDC_ROLES_CLAIM`. Configure the same issuer, audience, and claim
  names on the API (`AUTH_MODE=oidc`, `OIDC_ISSUER`, `OIDC_AUDIENCE`, `OIDC_JWKS_URL`).
  No specific IdP is assumed; discovery, callback, claims, and token audience still require
  verification against the chosen IdP before production use.
- Deployment evidence (2026-12-14): Vercel project `releasecostai` is configured with Root
  Directory `apps/web` and Output Directory `.next`. Production deployment
  `dpl_3fgfTyYqtZhD5bK87Xg5uZxzhZfx` reached `READY` and is aliased to
  `https://releasecostai.vercel.app`. Its build used the app-level Next.js config and
  `pnpm --filter @releasecostai/web build`; `/` and `/dashboard` both returned HTTP 200.
  The earlier Git deployment at commit `cbd1353` failed because it ran the root API-only
  `vercel.json`; after setting Root Directory to `apps/web`, subsequent builds reached READY.
  This verifies the web build and routes only: no production environment variables were
  configured, and `/api/proxy/v1/status` returned HTTP 503 because `API_BASE_URL` is missing.
  OIDC login, API, database, and real dashboard data are not yet production-verified.

If you prefer a single project at the repo root, the alternative is moving the Next.js app
to the root — not done here because the monorepo keeps web/api/worker separate.

### 2.2 Optional second project: FastAPI on Vercel
- Root Directory `.`, Framework preset **Other**. The root `vercel.json` disables Next
  detection (`"framework": null`), mounts `api/index.py` (max 30s) and rewrites all paths to
  it; `requirements.txt` pins the Python runtime deps.
- Env: `APP_ENV`, `DATABASE_URL`, `APP_DATABASE_URL`, `REPOSITORY_MODE=postgres`,
  `AUTH_MODE=oidc`, `OIDC_*`, and `CORS_ALLOW_ORIGINS=https://<web-domain>` (the web app runs
  on a different origin, so the browser needs CORS; `*` is refused when `APP_ENV=production`).
- Web production auth uses the OIDC Authorization Code + PKCE flow and a server-side BFF
  proxy. The BFF forwards only the access token as `Authorization: Bearer`; it does not trust
  browser-supplied tenant or role headers. Set `AUTH_SECRET` and the `AUTH_OIDC_*` variables
  in the Vercel project. Never set `NEXT_PUBLIC_AUTH_MODE=oidc` without configuring these.
- Status: **not deploy-verified** (no credentials). The container image in
  `apps/api/Dockerfile` is the tested path; DB-heavy and long-running work belongs in the
  worker tier. For a quick demo you can run `REPOSITORY_MODE=memory`, but state is per
  instance and is lost between invocations — do not use it for real tenants.

### 2.3 Platform notes
- Vercel AI SDK + AI Gateway for app-facing AI.
- Durable workflow: investigation orchestration uses a durable workflow abstraction; state is
  persisted in Postgres; long steps are delegated to the worker tier via the queue.

## 3. Worker Tier (external, independently deployable)
- Container image from `apps/worker` (Python). Runs: outbox relay, queue consumers, ingestion jobs, agent execution, MCP tool servers (internal).
- Built and verified locally: `docker build -f apps/worker/Dockerfile -t releasecostai-worker:local .` then `python -m worker.relay --once` (image runs the durable relay by default).
- Durable investigation workflow: `python -m worker.workflows.durable --tenant-id <uuid> --investigation-id <uuid> --context '<json>'`. State lives in `app.workflow_runs`/`app.workflow_steps`; re-runs resume completed steps and a completed run returns its stored result.
- API image: `docker build -f apps/api/Dockerfile -t releasecostai-api:local .`; verified serving `/health` and `/v1/status` with `database.ok=true` against Postgres. This container is the tested deployment path today.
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
  existing migration runner applied all 11 SQL files successfully; `vector` and `pgcrypto`
  are installed. Read-only catalog checks found 19 tables in `app`, 14 tables with forced RLS,
  and 14 policies. `releasecostai_app` is not superuser, does not have `BYPASSRLS`, and cannot
  create databases or roles.
- A local API smoke test connected with `APP_DATABASE_URL` as `releasecostai_app`; `/health`
  and `/v1/status` returned HTTP 200 and `database.ok=true`. No cross-tenant write test was run
  against the hosted database. PostgreSQL 17 compatibility beyond migrations and this smoke
  test is not yet fully verified.
- Generated database credentials are stored only in the ignored local file
  `.env.supabase.local` (permissions `0600`); it is not committed. Vercel still has no API
  endpoint or production environment variables configured.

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
