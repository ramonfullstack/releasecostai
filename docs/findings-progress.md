# Findings — Progress (incremental)

## 2026-12-10
### FACTS (evidence)
- Repo initialized and pushed to `https://github.com/ramonfullstack/releasecostai` (main).
- Foundation scaffold committed (`39351ac`): Next.js web, FastAPI API, Python worker, shared TS contracts/domain, docker-compose (pgvector+redis), CI, docs/ADRs.
- Phase 1 API skeleton committed (`571fde2`): org/integration/audit routes, role checks, tenant isolation tests, RLS migration draft.
- Ingestion/anomaly skeleton committed (`4f59eb3`): CUR CSV ingest (tenant filter + idempotent hash), z-score detector, tests.
- Investigations API committed (`ed24e9a`, `b257bf8`): create/list/get + evidence + complete; tenant-scoped.
- Analysis/recommendation/report previews committed (`1a6b407`): deterministic/read-only.
- Agent/workflow skeletons committed (`16367f5`, `08994a7`): supervisor+FinOps+RCA, mock/fallback LLM provider, stepwise workflow.
- Approvals/MCP registry committed (`3122250`): approval request/decision + audit; MCP tool list endpoint (read-only mode).
- Investigation run/outbox/graph/agent-roster commits (`b316a55`,`c4c61fb`,`b37054f`,`9ab19c0`,`4a379bb`): deterministic run endpoint emits outbox events; in-process MCP tool server with write gate; tenant-scoped graph API; expanded specialist agent roster.
- Event/observability commits (`92321c8`,`19f6dd8`): in-memory idempotent event bus + DLQ behavior; API correlation-id middleware/tests.
- Cost/billing/status/evals commits (`5977074`,`ac1b116`,`e4e4eb2`,`ee52292`,`2aabcfe`,`64db82f`): cost ingest+summary+anomaly endpoints (tenant-scoped, outbox events), billing usage metering skeleton, /v1/status DB probe, investigations web page, golden eval scenarios, Terraform AWS worker skeleton.

### Verification (latest local)
- API: `uv run --extra dev pytest -q` => 20 passed, 1 warning (StarletteDeprecationWarning).
- Worker: `uv run --extra dev pytest -q` => 13 passed.
- Ruff: pass (api, worker).
- Web: typecheck/test/build pass (`next build` ok; includes `/investigations`).

### Local infra note (FACT)
- `docker compose up -d postgres redis`: redis started healthy; postgres failed to bind `5432` because host port 5432 is already in use. DB connectivity probe endpoint exists but local postgres container was not started by this compose run.


## 2026-12-11
### FACTS (evidence)
- Postgres (pgvector/pg16) and Redis are running via docker compose; host port changed `5432 -> 5433` (`docker-compose.yml`) because host 5432 was occupied.
- Added `scripts/migrate.py`: forward-only runner that applies `infra/db/init/*.sql` then `infra/db/migrations/*.sql`, recording each file once in `app.schema_migrations`. Verified: migrations `001_init.sql`, `002_core_tables.sql`, `003_app_role.sql` applied; rerun prints `no pending migrations`.
- Added `infra/db/migrations/003_app_role.sql`: non-superuser `releasecostai_app` role with DML grants. This is what makes RLS actually apply (superusers bypass RLS).
- Added tenant-isolated Postgres adapters behind ports: `apps/api/app/modules/integrations/repository.py` (`PostgresIntegrationRepository`) and `apps/api/app/modules/audit/service.py` (`PostgresAuditRepository`), selected by `REPOSITORY_MODE=postgres`; in-memory adapters remain the default for unit tests.
- `apps/api/app/core/db.py`: `tenant_transaction()` sets `app.tenant_id` with `set_config(..., is_local=true)` per transaction, using `APP_DATABASE_URL` (the non-superuser app role).
- RLS integration tests against the real DB (`apps/api/tests/integration/`): repository isolation, cross-tenant INSERT rejected with `InsufficientPrivilege`, cross-tenant rows invisible, audit log tenant-scoped, and full HTTP flow with Postgres adapters wired in.
- `Makefile`: added `db-up` and `migrate` targets.

### Auth + durable outbox (same day)
- `AUTH_MODE=oidc`: RS256/ES256/ES384 JWT verification via cached JWKS; issuer/audience/exp checks; tenant and role mapped from configurable claims. Header mode stays for local dev; startup refuses header mode in production or oidc mode without a JWKS URL. Tests use a local RSA keypair and stub JWKS (no network).
- Outbox is now a port with a Postgres adapter (`PostgresOutboxStore`) writing to `app.outbox_events` under RLS.
- Worker relay (`apps/worker/worker/relay.py`, `python -m worker.relay`): enumerates tenants, claims rows `FOR UPDATE SKIP LOCKED` per tenant transaction, dedupes via `app.inbox_events`, retries failed handlers, and dead-letters poison messages after `max_attempts` (migration `004_outbox_relay.sql`).
- `make relay-once` drains the outbox locally.

### Domain persistence (same day)
- Investigations + evidence persisted in Postgres (`005_investigations.sql`) with RLS; in-memory adapter kept for unit tests. Cross-tenant ids now return 404 instead of 403 so existence is not leaked.
- Cost records persisted in Postgres (`006_cost_records.sql`): idempotent ingest via a natural-key unique constraint and set-based `unnest` insert; summary aggregates `SUM` per service under RLS.
- Integration tests cover store isolation, evidence/completion, idempotent re-ingest, cross-tenant INSERT rejection, and full HTTP flows with Postgres adapters.
- Approval gates persisted in Postgres (`007_approvals.sql`), first-decision-wins semantics, tenant-scoped decisions, and `ApprovalRequested`/`ApprovalDecided` outbox events.
- RAG MVP (`008_knowledge.sql`): tenant-scoped knowledge documents + 384-dim pgvector chunks, HNSW cosine index, offline deterministic `HashingEmbedder`, `POST /v1/knowledge/documents` and `GET /v1/knowledge/search`, and opt-in `use_knowledge` citations in investigation runs.
- Executable MCP tools (`POST /v1/mcp/call`): read-only tools query real tenant data (cost summary, anomaly detection, investigation retrieval); the write tool `create_investigation` requires an approved approval gate matching `mcp.create_investigation`; every call is audited (ok/denied/invalid).
- Deployment artifacts: multi-stage-less `apps/api/Dockerfile` and `apps/worker/Dockerfile` built and run locally; API container returned `/health` and `/v1/status` with `database.ok=true`; worker container ran the relay. Added `api/index.py` + root `requirements.txt` for Vercel (unverified without credentials).
- Web dashboard (`/dashboard`): client page loads cost summary, investigations and knowledge documents from the API using dev-auth headers, with a configurable API base. Web tests/typecheck/build pass (`/dashboard` is a static route).
- Security fix: `GET /v1/organizations` no longer lists every tenant. It returns only the caller's organization, and `GET /v1/organizations/{id}` returns 404 for other tenants. Added a Postgres organization adapter (upsert by tenant id) and integration tests.
- Billing usage metering persisted in Postgres (`009_usage_records.sql`) with RLS; per-meter `SUM` summaries are tenant-scoped.
- GraphRAG persistence (`010_graph.sql`): tenant-scoped graph nodes/edges, idempotent upserts, recursive-CTE traversal bounded by depth, RLS on both tables.
- Observability: `/metrics` exposes Prometheus counters + a duration histogram per route template (no raw-id cardinality). The HTTP middleware records every request and keeps the correlation-id header.
- CORS: the API now answers browser preflight from `CORS_ALLOW_ORIGINS` (default `http://localhost:3000`), exposes `X-Correlation-Id`, and refuses `*` when `APP_ENV=production`. Without this the dashboard could never call the API from a browser.
- Vercel deploy fix: the `NEXT_NO_VERSION` failure is a monorepo Root Directory issue (Vercel reads the root `package.json`); documented the required setting (`apps/web`) and added `apps/web/vercel.json`. The repo root stays the API project.
- Durable investigation workflow (`011_workflow.sql`): `worker.workflows.durable` persists run + per-step state in Postgres under RLS, resumes already-succeeded steps, returns stored results for completed runs, and marks failures. Covered against real Postgres.

### Verification (latest local)
- API: `uv run --extra dev pytest -q` => **68 passed**, 1 warning (StarletteDeprecationWarning).
- Worker: `uv run --extra dev pytest -q` => **18 passed** (includes real-Postgres relay + durable-workflow tests).
- Ruff (api, worker): pass.
- Web: `vitest` 5 passed; `tsc --noEmit` pass; `next build` pass (`/`, `/dashboard`, `/investigations`, `/api/health`).

### Gaps / risks (honest)
- Integration tests skip automatically when Postgres/app role unreachable; CI has no service container yet, so DB-RLS is not gated in CI.
- RLS policies exist for `integrations`, `audit_log`, `outbox_events`; other modules still use in-memory stores.
- Auth is dev header mode only; no OIDC/JWT.
- No real AWS/GitHub/OTel/MCP execution, no real LLM calls, no durable workflow engine, no Vercel deploy.
- Agent results are deterministic placeholders; not autonomous investigations.
