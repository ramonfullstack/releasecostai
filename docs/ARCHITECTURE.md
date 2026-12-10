# ReleaseCost AI — Architecture

> Status: **Proposed / foundation** (greenfield). Confidence: Med-High (design based on spec; no runtime validation yet).
> Principles: DDD, Clean/Hexagonal, SOLID, CQRS, event-driven, modular, API-first, contract-driven, IaC, Zero Trust, observability-by-design.

## 1. System Purpose
ReleaseCost AI is a SaaS platform that explains *why* cloud/software cost and operational risk change, by correlating cloud billing, infrastructure changes, deployments, and observability signals through a supervised multi-agent investigation engine — producing evidence-based, auditable recommendations (read-only by default).

## 2. Architectural Style
- **Modular monolith** (ADR-0001) with strict bounded contexts and ports/adapters. Extractable later.
- **Vercel-first hybrid execution** (ADR-0002): web/BFF + lightweight API on Vercel; durable workflows for investigations; external worker tier for heavy/continuous/data jobs.
- **CQRS** for read-heavy analytics vs command workflows; outbox/inbox for reliable integration (ADR-0003).
- **Event-driven** domain events are the integration backbone; all important business events are traceable (correlation/causation IDs).

## 3. Bounded Contexts (modules)
| # | Context | Responsibility |
|---|---------|----------------|
| 1 | Identity & Access (IAM) | AuthN (OIDC/OAuth2), sessions, users, MFA hooks |
| 2 | Organization Management | Tenants/orgs, projects, memberships, roles |
| 3 | Cloud Cost Management | CUR ingestion, cost facts, allocation, trends |
| 4 | Financial Intelligence | Forecasts, budgets, waste, savings estimates |
| 5 | Infrastructure Intelligence | IaC/Terraform plan ingest, resource inventory, drift/config risk |
| 6 | Engineering Intelligence | GitHub commits/PRs/deployments, release correlation |
| 7 | Observability | Metrics/incidents/perf signals, baselines |
| 8 | AI Investigation | Investigation aggregate, plans, evidence, conclusions |
| 9 | AI Agent Management | Agent registry, tasks, runs, limits, policies, tool permissions |
| 10 | Recommendations | Optimization/security/action recommendations, impact/risk scoring |
| 11 | Reporting | Technical/executive reports, timelines, exports |
| 12 | Billing & Subscription | Plans, entitlements, usage metering, Stripe integration |
| 13 | Integration Management | Connectors (AWS/GitHub/Otel), credentials, sync state, health |
| 14 | Audit & Compliance | Immutable audit log, approvals, data retention, compliance events |

## 4. Module Layout (hexagonal)
```
apps/
  web/                 # Next.js (Vercel) - UI + BFF route handlers
  api/                 # Python FastAPI app (serverless-compatible) - typed API
  worker/              # Python worker (container) - ingestion, consumers, agents
packages/
  domain/              # shared domain primitives (value objects, events, errors)
  contracts/           # event schemas, API DTOs, agent/MCP schemas (versioned)
  ai-core/             # model abstraction, routing, prompts, eval interfaces
  mcp-tools/           # MCP server tool definitions/handlers (shared)
  observability/       # otel/logging/metrics helpers
  config/              # typed config/env loading
modules/<context>/
  domain/              # aggregates, entities, VOs, domain services, events, invariants
  application/         # commands/queries, handlers, ports, sagas
  infrastructure/      # repositories, adapters, mappers, outbox/inbox
  interfaces/          # http controllers, mcp tools, consumers, mappers
```
Dependency rule: `interfaces -> application -> domain`; `infrastructure -> application/domain ports`. Domain has no framework imports.

## 5. Communication
- **Sync (in-process):** application service calls via ports within a request/command.
- **Async (cross-module):** domain events via transactional outbox -> bus (SQS default; Kafka adapter optional) -> idempotent consumers (inbox). (ADR-0003)
- **External:** connectors through ACL adapters; MCP for controlled agent tool access.

## 6. CQRS
- Commands: validate -> domain aggregate -> persist + outbox in one transaction.
- Queries: read models / materialized views / analytical tables; no domain mutation.
- Examples: `RequestInvestigation` (cmd) -> `InvestigationRequested` event -> workflow; cost dashboards read from curated aggregates.

## 7. Key Cross-Cutting Patterns
- Transactional Outbox + relay; Inbox idempotent consumers; Saga for multi-step workflows (investigation).
- Retry w/ exponential backoff + jitter; circuit breaker; bulkhead isolation; DLQ; rate limiting; backpressure (queue depth).
- Optimistic concurrency (aggregate version). Event versioning + replay.
- Distributed tracing/correlation IDs across HTTP->event->agent->tool->DB.

## 8. Security (Zero Trust)
- OIDC/OAuth2; tenant isolation via Postgres RLS + tenant_id scoping in every query; RBAC (+ABAC for resource/action).
- Secrets in managed secret store; encryption at rest (DB/S3) and TLS in transit.
- Tool calls are security boundaries: authn/authz, schema validation, allowlist, audit log, timeout. Read-only AWS by default.
- Untrusted inputs (docs/repo/retrieval) never override system/policy instructions.

## 9. Observability
- OpenTelemetry traces/metrics/logs; Prometheus/Grafana; structured JSON logs with correlation/investigation/tenant IDs. No secrets/PII/token contents logged.

## 10. Vercel Deployment Mapping
- `apps/web` -> Vercel project (Next.js). Env-scoped (dev/preview/staging/prod).
- `apps/api` Python serverless functions for lightweight endpoints; heavy work deferred to workflows/workers.
- Durable investigation workflows: Vercel Workflow/Queues-compatible orchestrator (state persisted in Postgres) for stepwise agent runs; worker tier executes long/data-heavy steps.
- Workers/IaC deployed separately (AWS ECS Fargate scheduled/batch + SQS). See DEPLOYMENT.md.

## 11. Trade-offs / Non-goals (initial)
- No microservices, no dedicated graph DB, no Kafka required for MVP. (INFERENCE: keeps scope deliverable.)
- No autonomous destructive cloud actions. Human approval required.
