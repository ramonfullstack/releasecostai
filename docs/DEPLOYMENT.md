# Deployment (Vercel-first)

## 1. Environments
- **development:** local (Next.js dev + local Postgres/Redis + worker) / Vercel dev.
- **preview:** Vercel preview per PR; isolated DB schema/branch (Neon/preview DB) or shared staging with tenant test data; workers use staging.
- **staging:** Vercel staging project + staging worker + staging DB/Redis/S3.
- **production:** Vercel prod + prod worker + prod data plane.

## 2. Vercel (web tier)
- Project: `apps/web` (Next.js, App Router, TS). 
- Serverless Python functions: `apps/api` endpoints (lightweight only, stateless, time-bounded).
- Vercel AI SDK + AI Gateway for app-facing AI.
- Durable workflow: investigation orchestration uses durable workflow abstraction; state persisted in Postgres; long steps delegated to worker tier via queue.
- Env vars (examples): `DATABASE_URL`, `REDIS_URL`, `AUTH_*`, `AI_GATEWAY_*`, `QUEUE_*`, `OTEL_*`, `APP_ENV`.

## 3. Worker Tier (external, independently deployable)
- Container image from `apps/worker` (Python). Runs: outbox relay, queue consumers, ingestion jobs, agent execution, MCP tool servers (internal).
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
