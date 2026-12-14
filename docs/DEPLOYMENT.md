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
- Env vars (examples): `NEXT_PUBLIC_API_BASE_URL=https://<api-host>`, `DATABASE_URL`,
  `REDIS_URL`, `AUTH_*`, `AI_GATEWAY_*`, `QUEUE_*`, `OTEL_*`, `APP_ENV`.

If you prefer a single project at the repo root, the alternative is moving the Next.js app
to the root — not done here because the monorepo keeps web/api/worker separate.

### 2.2 Optional second project: FastAPI on Vercel
- Root Directory `.`, Framework preset **Other**. The root `vercel.json` disables Next
  detection (`"framework": null`), mounts `api/index.py` (max 30s) and rewrites all paths to
  it; `requirements.txt` pins the Python runtime deps.
- Env: `APP_ENV`, `DATABASE_URL`, `APP_DATABASE_URL`, `REPOSITORY_MODE=postgres`,
  `AUTH_MODE=oidc`, `OIDC_*`, and `CORS_ALLOW_ORIGINS=https://<web-domain>` (the web app runs
  on a different origin, so the browser needs CORS; `*` is refused when `APP_ENV=production`).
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
