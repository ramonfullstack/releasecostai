# System Design

## 1. High-Level Components

```mermaid
flowchart LR
  subgraph Vercel[Vercel (web tier)]
    UI[Next.js Web/App Router]
    BFF[BFF Route Handlers]
    AIF[AI SDK - app-facing]
    API[Serverless Python API]
  end

  subgraph WorkerTier[Worker Tier (containers/AWS)]
    ORCH[Investigation Orchestrator / Durable Workflow Worker]
    AGENTS[Specialized Agents]
    MCP[MCP Tool Servers]
    ING[Ingestion & Analytics Jobs\nPolars/PyArrow]
    RELAY[Outbox Relay / Consumers]
  end

  subgraph Data[Data Plane]
    PG[(PostgreSQL + pgvector\nRLS)]
    REDIS[(Redis)]
    S3[(S3 CUR/Artifacts)]
    ATHENA[Athena]
    BUS[(SQS + DLQ / Kafka adapter)]
  end

  subgraph External[External Systems]
    AWS[AWS Cost/Config ReadOnly]
    GH[GitHub]
    OTEL[Metrics/Incidents Sources]
    LLM[Model Providers / AI Gateway / Ollama*]
  end

  UI-->BFF-->PG
  BFF-->API
  BFF-->AIF-->LLM
  API-->PG
  API-->BUS
  RELAY-->BUS
  RELAY-->PG
  ORCH-->PG
  ORCH-->AGENTS-->MCP
  MCP-->PG
  MCP-->AWS
  MCP-->GH
  MCP-->OTEL
  AGENTS-->LLM
  ING-->S3
  ING-->ATHENA
  ING-->PG
  BUS-->RELAY
  BFF-->REDIS
  ORCH-->REDIS
```
*Ollama only on worker tier/self-hosted, never Vercel Functions.*

## 2. Core Runtime Flows

### 2.1 Cost Ingestion (async, batch)
1. CUR 2.0 lands in S3 (AWS-managed). 
2. Scheduled worker triggers ingestion job (idempotent by billing period + manifest).
3. Worker queries Athena / reads parquet via PyArrow/Polars (columnar, partitioned) -> validates, dedupes, normalizes.
4. Writes curated cost facts/aggregates to Postgres (analytical tables) + emits `CloudCostIngested`.
5. Anomaly detector (statistical) evaluates baselines -> emits `CostAnomalyDetected`.

### 2.2 Investigation (durable workflow / saga)
1. User or anomaly creates `InvestigationRequested` (command -> Investigation aggregate + outbox).
2. Orchestrator loads plan template, persists `Investigation` (status=PLANNED).
3. Supervisor agent builds execution plan (typed) selecting agents/tools within budgets.
4. Tasks dispatched (persisted AgentTask). Workers execute agents -> MCP tools -> collect evidence.
5. Results persisted (AgentResult) with evidence refs + confidence + limitations.
6. Supervisor evaluates sufficiency/conflicts; may request follow-up tasks (bounded depth).
7. Root cause + recommendations synthesized; `InvestigationCompleted` emitted; report generated.
8. Human approval required before any mutating action (none in read-only mode).

State machine: `REQUESTED -> PLANNING -> RUNNING -> AWAITING_APPROVAL? -> COMPLETED | FAILED | CANCELLED`.

### 2.3 Request/Read Path (sync)
Next.js RSC/route handler -> application query service -> read model (Postgres/Redis cache) -> response. Tenant resolved from auth token; RLS enforced.

## 3. CQRS Model
- **Command side:** aggregates enforce invariants; single-transaction write + outbox row.
- **Query side:** denormalized views (`cost_daily_agg`, `investigation_summary_view`, `resource_graph_view`). Refreshed by consumers/projectors.
- **Consistency:** strong within aggregate; eventual across modules via events.

## 4. Event Reliability
- Outbox row written in same DB tx as state change. Relay polls/NOTIFY -> publishes to bus -> marks published.
- Consumer writes inbox (event_id + consumer) for idempotency; processes; acks. On failure: retry w/ exponential backoff + jitter; after N attempts -> DLQ with alert.
- Event schema versioned; upcasters for replay. Replay supported from outbox/event store.

## 5. Distributed Systems Controls
| Concern | Control |
|---|---|
| Delivery | At-least-once; idempotent consumers (inbox) |
| Retries | Exponential backoff + jitter, max attempts |
| Failure isolation | Circuit breaker per provider/tool; bulkheads per agent/tool pool |
| Overload | Rate limits (API/tenant/tool), queue backpressure, concurrency caps |
| Concurrency | Optimistic concurrency (version) on aggregates |
| Long-running | Durable workflow state persisted per step |
| Time/Cost | Token/tool/time budgets per investigation |
| Governance | Human approval gates; audit log |

## 6. Multi-Tenancy
- Tenant = Organization. Every row carries `tenant_id`. Postgres RLS policies enforce isolation.
- Tenant context propagated: auth claim -> request context -> DB session var -> event metadata -> agent task -> tool call.
- Vector retrieval filtered by `tenant_id`. No cross-tenant joins.

## 7. API Surface (initial)
- REST/JSON (OpenAPI) for app + integrations: `/v1/organizations`, `/v1/integrations`, `/v1/costs`, `/v1/investigations`, `/v1/recommendations`, `/v1/reports`, `/v1/approvals`, `/v1/audit`.
- MCP servers expose tool groups (Cloud Cost, Infra, GitHub, Observability, Investigation) with authz + schemas.
- Webhooks (signed): ingestion triggers, GitHub events (future).

## 8. Storage
- Postgres: operational + curated analytical aggregates + pgvector embeddings + graph-edge tables.
- S3: raw CUR parquet, report artifacts, evidence snapshots.
- Redis: sessions/cache/rate-limit/short-lived locks.
- (Optional later) dedicated graph DB if traversal complexity justifies.

## 9. Failure Modes (key)
- Provider/LLM outage -> circuit breaker + fallback model/provider; investigation step marked retryable/failed with evidence.
- Bus unavailable -> outbox accumulates; relay retries.
- Worker crash mid-investigation -> durable state resumes from last persisted step (idempotent).
- Duplicate event -> inbox rejects.

## 10. Capacity/Scale Notes (INFERENCE)
- Cost data volume drives batch design (partitioned parquet, Athena/Polars, never full in-memory). 
- Agent concurrency capped per tenant; queue-based smoothing.
- Read models/cache for dashboards; pagination everywhere.
