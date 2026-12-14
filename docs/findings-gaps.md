# Gap Register — ReleaseCost AI

**Date:** 2026-12-11 · **Branch:** `main` @ `fd36c9f`
**Method:** read the code and CI, not the docs' claims. Every item cites `file:line`.
**Legend:** FACT = observed in code · INFERENCE = deduced · Confidence High/Med/Low.

## Snapshot (FACT)

- API 64 tests, worker 18, web 5 — all pass locally; ruff/typecheck/build clean.
- Tenancy is enforced in Postgres (RLS + non-superuser app role) for: integrations,
  audit, investigations/evidence, cost records, approvals, knowledge, usage, graph,
  workflow. `infra/db/migrations/*`.
- Auth: `AUTH_MODE=header|oidc`; production refuses header mode (`apps/api/app/main.py:29-34`).
- Outbox relay, durable workflow with resume, executable MCP tools with approval gates,
  Prometheus `/metrics`, container images verified locally.

So the **foundation is real**. What is missing is mostly *outside* the persistence layer:
real external data, real model calls, real deployment, and enterprise access control.

---

## P0 — blocks a real user / real deployment

### G1. Cloud cost data is a CSV fixture, not AWS
- FACT: `apps/worker/worker/ingestion/cur_ingest.py:29` — "Real CUR is parquet in S3/Athena;
  this CSV path is a deterministic local fixture".
- FACT: the API's `POST /v1/costs/ingest` (`apps/api/app/modules/costs/routes.py:39`) takes
  client-supplied rows; nothing pulls from AWS.
- Impact: the product cannot answer "why did my AWS bill spike" with real data.
- Missing: S3 listing + Parquet read (Polars/PyArrow), Athena fallback, assume-role with
  read-only IAM, backfill + incremental ingest, currency/amortization handling, ingest jobs.
- Effort: L. Confidence: High.

### G2. No real LLM — investigations never call an agent or the workflow
- FACT: only `MockProvider` exists (`apps/worker/worker/llm/provider.py:22-30`); `ModelRouter`
  has no provider implementation behind it (`:33-44`).
- FACT: `POST /v1/investigations/{id}/run` is deterministic heuristics in the API
  (`apps/api/app/modules/investigations/routes.py:125+`); it does not enqueue the worker or
  the durable workflow (`apps/worker/worker/workflows/durable.py` is only reachable by CLI).
- Impact: "multi-agent AI investigation" is still a shape, not behavior.
- Missing: provider adapter(s) with retries/timeouts, model routing by task/cost, token+cost
  accounting, structured-output validation, prompt registry/versioning, run-from-API wiring
  (outbox → worker → persisted run), budgets and loop guards.
- Effort: L. Confidence: High.

### G3. Web auth path (CORS and OIDC code implemented; verification pending)
- FIXED 2026-12-11: `CORSMiddleware` is now configured from `CORS_ALLOW_ORIGINS`
  (`apps/api/app/main.py`, `app/core/config.py`), default `http://localhost:3000`, `*` refused
  in production, with preflight tests (`apps/api/tests/test_cors.py`).
- IMPLEMENTED (local code, not IdP-verified): web OIDC Authorization Code + PKCE login and
  server-side session proxy in `apps/web/auth.ts` and `apps/web/src/app/api/proxy/[...path]/route.ts`.
  The proxy forwards the session-held bearer token and does not forward browser tenant/role
  headers. The selected IdP must issue the API audience and configured `tenant_id`/`roles`
  claims; callback, discovery, claims, and production cookie/session behavior still require
  verification against the actual IdP and deployed domains.
- Also fixed: the Vercel `NEXT_NO_VERSION` failure came from the monorepo layout — Vercel reads
  `package.json` at the project Root Directory, which must be `apps/web` (see
  `docs/DEPLOYMENT.md` §2.1 and `apps/web/vercel.json`).
- Effort: M (web auth), S (CORS, done). Confidence: High.

### G4. Web verified; API/worker deployment remains unverified
- FACT: the web deployment is now verified on Vercel (`docs/DEPLOYMENT.md` §2.1): Root
  Directory `apps/web`, `READY`, and `/` plus `/dashboard` return HTTP 200. The web BFF
  remains disconnected: `/api/proxy/v1/status` returns 503 because production
  `API_BASE_URL` is not configured; no production environment variables are present. A
  Free Supabase validation database is provisioned and migrations/RLS metadata are applied
  (`docs/DEPLOYMENT.md` §4.1), but the API itself is not deployed and production auth remains
  unconfigured.
- FACT: the Vercel shim `api/index.py` is still not deploy-verified, and Terraform has
  queues/buckets/role but no ECS service/task definition or IAM policy attachments —
  `infra/terraform/aws-worker/main.tf:56` notes scoped read-only policies must be attached
  per environment.
- Missing: production env/secrets for the web and API, deployed API and worker runtime
  (ECS/Fly/Cloud Run), DB/Redis managed instances, migration-on-deploy, staging smoke, and
  rollback runbook.
- Effort: L. Confidence: High.

### G5. Integrations store no credentials at all
- FACT: `Integration` has only `id/tenant_id/type/name/status/read_only/created_at`
  (`apps/api/app/modules/integrations/repository.py:13-20`); no secret field or vault reference
  anywhere in `apps/api/app` (grep `secret` finds nothing).
- Impact: even after G1, there is no way to hold an AWS role ARN / GitHub token securely.
- Missing: encrypted secret store (KMS/Secrets Manager), per-tenant secret refs, rotation,
  read-only scope validation, connection test endpoint.
- Effort: M. Confidence: High.

---

## P1 — enterprise readiness

### G6. RBAC is only the token/header role, not memberships
- FACT: `ActorContext.role` comes from JWT claims / headers (`apps/api/app/core/security.py:47-77`,
  `:109+`). `app.memberships` exists (`infra/db/init/001_init.sql:18`) but is never queried
  (grep for `memberships` in `apps/` returns nothing outside tests).
- Impact: no invited users, no role changes without re-issuing tokens, no per-resource grants;
  the IdP becomes the only source of truth for authorization.
- Missing: membership CRUD + invites, role lookup/override at request time, last-owner guard,
  owner/admin separation from IdP groups.
- Effort: M. Confidence: High.

### G7. One Postgres connection per call — no pooling
- FACT: `apps/api/app/core/db.py:38` opens `psycopg.connect(...)` on every `tenant_transaction`.
- INFERENCE (High): under serverless concurrency this exhausts `max_connections`; latency also
  pays a TCP+TLS handshake per query. Needs a pool (psycopg_pool) or PgBouncer/Neon pooler, and
  `set_config` per transaction preserved.
- Effort: S–M. Confidence: High.

### G8. No rate limiting, quotas or plan enforcement
- FACT: no rate-limit/quota code in `apps/api/app`; billing records usage (`009_usage_records.sql`)
  but nothing reads it to gate requests (`apps/api/app/modules/billing/routes.py`).
- Impact: one tenant can burn LLM/ingest capacity; "subscription/entitlements" from the spec is
  not enforced.
- Missing: per-tenant/per-route limits, plan catalog, entitlement checks, 429 semantics, metering
  hooks for investigations/reports.
- Effort: M. Confidence: High.

### G9. List endpoints return everything (no pagination)
- FACT: `GET /v1/investigations`, `/v1/approvals`, `/v1/knowledge/documents`, `/v1/audit` have no
  `limit/offset/cursor` (grep of routes; only knowledge search has `limit`).
- Impact: unbounded response size and latency at scale; also a DoS lever.
- Missing: keyset pagination (`created_at, id`), max page size, next-cursor in responses.
- Effort: S. Confidence: High.

### G10. Reports and recommendations are previews, not lifecycle
- FACT: `POST /v1/reports/preview` returns markdown built from the request body
  (`apps/api/app/modules/reports/routes.py:17-30`) — nothing persisted, no artifact storage.
- FACT: recommendations are a fixed 15% heuristic (`apps/api/app/modules/recommendations/routes.py:20-31`)
  with no accept/dismiss/apply/savings tracking.
- Missing: report aggregate + versioned artifact in S3 with signed URLs; recommendation states,
  evidence links, expected-vs-realized savings, approval-gated apply.
- Effort: M. Confidence: High.

### G11. RAG is hash-embedding only; GraphRAG is not used by retrieval
- FACT: `HashingEmbedder` is explicitly "not a [semantic model]" (`apps/api/app/modules/knowledge/embeddings.py:3-4`).
- FACT: the graph module exposes add/neighbors only (`apps/api/app/modules/graph/routes.py`);
  investigation runs use cost analysis + knowledge search, never the graph
  (`apps/api/app/modules/investigations/routes.py:125+`).
- Missing: real embedding provider (with dimension migration), hybrid BM25+vector, rerank,
  chunking policies, source connectors (docs/URLs/Confluence), and graph-expanded retrieval
  (seed entities → neighbors → rerank into context).
- Effort: L. Confidence: High.

### G12. Worker only logs events; no consumers or external bus
- FACT: `default_handlers()` in `apps/worker/worker/relay.py` are "Structured-log handlers"
  ("Replace with real projections/consumers as the worker grows").
- FACT: `InMemoryEventBus` is "Not Kafka/SQS" (`apps/worker/worker/events/bus.py:14-18`);
  Terraform creates SQS but no code publishes/consumes it.
- Missing: real consumers (projections, notifications, anomaly→investigation), SQS adapter,
  DLQ replay tool, scheduled ingestion, graceful shutdown/metrics.
- Effort: M. Confidence: High.

### G13. MCP is an HTTP registry, not an MCP server
- FACT: `POST /v1/mcp/call` executes 4 tools in-process (`apps/api/app/modules/mcp/tools.py`);
  the worker has a separate in-process skeleton (`apps/worker/worker/mcp/server.py:14-18`
  "Real deployment exposes these as authenticated MCP servers").
- Missing: transport (stdio/SSE/streamable HTTP), per-tool JSON schemas, resource listing,
  worker↔API auth (mTLS/JWT), audit correlation across tiers, tool timeouts.
- Effort: M. Confidence: High.

---

## P2 — hardening and proof

- **G14 Evals:** `docs/evals/README.md` is a plan; no golden datasets or harness in CI; no
  prompt-injection cases. Effort M.
- **G15 E2E/load:** no Playwright specs (`find` empty), no load tests. Effort M.
- **G16 Supply chain:** CI has no SAST/SCA/secret scan, no container build, no Dependabot
  (`.github/workflows/ci.yml`). Effort S–M.
- **G17 Observability depth:** Prometheus counters/histogram exist, but no OTel traces, no
  SLOs/alerts/dashboards, no per-tenant metrics. Effort M.
- **G18 Privacy/lifecycle:** no account deletion/DSAR endpoint, no retention policy, and
  `app.audit_log`/`app.outbox_events` are unpartitioned (grep empty). Effort M.
- **G19 UI coverage:** only `/`, `/dashboard`, `/investigations` (static). No login, investigation
  detail/run, approvals, integrations, cost explorer. Effort L.
- **G20 Inbox scoping:** `app.inbox_events` has no `tenant_id` and no RLS
  (`infra/db/init/001_init.sql:21-26`); dedupe is global `(consumer, event_id)`. Fine while
  `event_id` is a UUID, but there is no tenant-bound safety net. Effort S.

## Intentional, not gaps
- No RLS on `app.organizations` (tenant registry, queried by id only).
- Offline deterministic embedder/anomaly detector (testability), to be replaced behind the
  same ports.
- Read-only AWS posture and approval-gated writes.

## Recommended order (smallest change that unlocks the most)
1. **G3** CORS + web auth path (dashboard becomes demoable end-to-end).
2. **G7** pooling, **G9** pagination (cheap, prevents "works in dev, dies in prod").
3. **G6** memberships as the authz source of truth.
4. **G1 + G5** real AWS read path with secret refs (the actual product).
5. **G2** provider + run-from-API wiring (the actual AI).
6. **G4** staging deploy with smoke evidence.
7. Then G8/G10/G11/G12/G13, and G14–G18 to make it auditable.

## Unknowns
- Whether a target IdP (Auth0/Entra/Keycloak) and LLM vendor are chosen — shapes G2/G6.
- Expected tenant scale (rows/month, concurrent users) — shapes G7/G9 sizing.
- Whether reports must be PDF/signed externally — shapes G10.
