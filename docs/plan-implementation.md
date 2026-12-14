# Implementation Roadmap (ReleaseCost AI)

**Status:** proposed. Updated 2026-12-09. Confidence: Med (scope is large; sequencing de-risks).  
**Rule:** incremental phases, evidence (tests/build) per phase, stop for confirmation at design->implementation boundary.

## Phase 0 — Foundation (STEP 6) [needs confirmation before starting]
- Repo scaffold: monorepo (pnpm workspaces + python packages/uv), lint/typecheck/format, CI skeleton.
- `apps/web` Next.js (App Router, TS, strict) + health route; Vercel config.
- `apps/api` FastAPI skeleton (health, OpenAPI) serverless-compatible.
- `apps/worker` Python worker skeleton.
- `packages/` contracts (event/agent schemas), domain primitives, observability, config.
- Postgres + pgvector + Redis docker-compose; migration framework (Alembic) + base schema (tenant, outbox, inbox, audit).
- OTel baseline + structured logging.
- **Exit evidence:** build/lint/typecheck pass; health endpoints run; migration applies; RLS smoke test.

## Phase 1 — Identity/Org/Integrations (STEP 7a)
- IAM (OIDC auth), Organization/Project/Membership, RBAC, tenant RLS enforcement.
- Integration registry (AWS/GitHub/OTel) with secret refs, read-only.
- Audit log + approval request primitives.
- **Evidence:** auth + tenant-isolation integration tests.

## Phase 2 — Cloud Cost Ingestion & FinOps (STEP 7b)
- CUR S3/Athena ingestion job (Polars/PyArrow), idempotent, partitioned.
- Cost facts/aggregates, budgets, forecast baseline, anomaly detector (statistical).
- Events: CloudCostIngested, CostAnomalyDetected. Dashboard read models.
- **Evidence:** fixture-based ingestion tests, anomaly unit tests, no-full-memory-load check.

## Phase 3 — Infra/GitHub/Observability Intelligence (STEP 7c)
- Terraform plan ingestion + resource inventory/graph edges.
- GitHub commits/PR/deployments ingestion.
- Metrics/incident signal ingestion (normalized).
- Correlation graph (relational) + timeline queries.

## Phase 4 — AI Core & RAG (STEP 8)
- Model abstraction + provider adapters + routing/fallback + cost tracking.
- RAG: ingestion/chunk/embed/hybrid retrieve/rerank/citations; pgvector tenant-filtered.
- Prompt templates versioned; structured output validation.
- **Evidence:** retrieval eval (precision/recall) on fixtures; prompt-injection tests.

## Phase 5 — Investigation & Agents (STEP 8/9)
- Investigation aggregate + durable workflow orchestrator + supervisor.
- MCP tool servers (Cloud Cost/Infra/GitHub/Observability/Investigation) with authz/schemas/audit.
- Specialized agents (FinOps, Infra, GitHub, Observability, Anomaly, RCA, Optimization, Security, Reporting).
- Approval gates, budgets, cancellation, resume.
- **Evidence:** deterministic scenario E2E (mocked providers/tools), budget/loop guard tests.

## Phase 6 — Recommendations, Reporting, Billing (STEP 7d/9)
- Recommendation lifecycle, report generation (md/html/pdf artifacts to S3).
- Subscription/entitlements/usage metering.

## Phase 7 — Hardening & Production (STEP 10-12)
- Observability dashboards/alerts, SLOs.
- Security hardening, SCA/SAST/secret scan, pen-test checklist.
- AI eval regression suite in CI; load tests for ingestion/queries.
- Vercel staging+prod deploy verified; worker IaC deployed; runbooks.
- **Evidence:** passing CI, staging smoke, deployment verification notes.

## Cross-cutting (every phase)
- Tests + lint + typecheck + migration checks.
- Docs/ADR updates. 
- Tenant isolation test for new data. 
- No fake integrations.

## Risks / sequencing notes
- Vercel function limits -> keep heavy work in worker tier.
- Two runtimes (TS/Python) -> shared contracts, contract tests.
- LLM nondeterminism -> structured outputs + evals + deterministic numerics.
- Scope risk -> deliver vertical slices (ingest -> detect -> investigate -> report) early.

## Progress log (incremental commits)
- `39351ac` scaffold foundation (web/api/worker/contracts/domain/docs/CI/docker).
- `571fde2` Phase 1 skeleton: org/integration/audit endpoints, role checks, tenant-isolation tests, RLS migration draft.
- `4f59eb3` Phase 2 skeleton: deterministic CUR CSV ingestion (tenant-scoped, idempotent) + z-score anomaly detector + tests.
- `ed24e9a` Investigation API skeleton (tenant-scoped) + tests.
- `1a6b407` Analysis/recommendation/report preview endpoints (read-only) + tests.
- `16367f5` Supervisor/FinOps/RCA agent skeletons (deterministic) + tests.
- `2026-12-11` Postgres persistence milestone: migration runner (`scripts/migrate.py`), non-superuser app role (`003_app_role.sql`), tenant-isolated Postgres adapters for integrations + audit, RLS integration tests against real DB (API 26 passed).
- `2026-12-11` OIDC/JWT auth (JWKS, claim mapping, fail-fast guards) + Postgres outbox adapter + durable worker relay with inbox dedupe, retries and dead-lettering (API 34 / worker 16 passed).
- `2026-12-11` Investigations/evidence and cost records persisted in Postgres with RLS; idempotent set-based cost ingest (API 42 passed).
- `2026-12-11` Approval gates persisted with first-decision-wins semantics + approval events (API 44 passed).
- `2026-12-11` RAG MVP: pgvector knowledge store, offline embedder, tenant-scoped search, opt-in investigation citations (API 53 passed).
- `2026-12-11` Executable MCP tool registry with read-only tools, approval-gated writes and audit on every call (API 58 passed).
- `2026-12-11` Security fix: no cross-tenant organization listing; Postgres org adapter (API 59 passed).
- `2026-12-11` Billing usage metering persisted with RLS (API 61 passed).
- `2026-12-11` GraphRAG nodes/edges persisted with recursive traversal; Prometheus /metrics (API 64 passed).
- `2026-12-11` Durable investigation workflow with persisted run/step state and resume (worker 18 passed).
- `2026-12-11` CORS for the browser dashboard + Vercel monorepo Root Directory fix (API 68 passed).

## Evidence (latest local run)
- API: `pytest` 8 passed (1 warning: Starlette TestClient deprecation) — 2026-12-10.
- Worker: `pytest` 5 passed — 2026-12-10.
- Ruff: pass (api, worker).
- Web: `pnpm typecheck` pass; `pnpm test` pass (1); `pnpm build` pass.

## Next (not yet implemented)
See `docs/findings-gaps.md` for the evidence-backed gap register (P0–P2) and ordering.
- Real OIDC/JWT auth + persisted RBAC membership checks.
- CI service container for Postgres so RLS integration tests gate merges.
- Migrate remaining modules (investigations, costs, billing, approvals) to Postgres adapters.
- Outbox relay/consumer runtime; SQS adapter; DLQ handling.
- Real CUR S3/Athena/Polars pipeline and dashboard read models.
- MCP tool servers with schema/authz/audit; durable workflow orchestration.
- RAG ingestion/retrieval (pgvector) + eval harness.
- Vercel/worker deployment wiring and smoke verification.
