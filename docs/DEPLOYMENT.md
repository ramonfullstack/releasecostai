# Deployment (Vercel-first)

## 1. Environments
- **development:** local (Next.js dev + local Postgres/Redis + worker) / Vercel dev.
- **preview:** Vercel preview per PR; isolated DB schema/branch (Neon/preview DB) or shared staging with tenant test data; workers use staging.
- **staging:** Vercel staging project + staging worker + staging DB/Redis/S3.
- **production:** Vercel prod + prod worker + prod data plane.

## 2. Vercel (web tier)
- Project: `apps/web` (Next.js, App Router, TS). 
- Serverless Python functions: `api/index.py` shim mounts the FastAPI app for Vercel (`requirements.txt` pins runtime deps). **Not deploy-verified yet** (no Vercel credentials); the container image is the tested path. Long/DB-heavy work belongs in the worker. 
- Vercel AI SDK + AI Gateway for app-facing AI.
- Durable workflow: investigation orchestration uses durable workflow abstraction; state persisted in Postgres; long steps delegated to worker tier via queue.
- Env vars (examples): `DATABASE_URL`, `REDIS_URL`, `AUTH_*`, `AI_GATEWAY_*`, `QUEUE_*`, `OTEL_*`, `APP_ENV`.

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
