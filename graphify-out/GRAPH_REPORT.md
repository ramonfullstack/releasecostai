# Graph Report - Release Cost AI  (2026-12-11)

## Corpus Check
- 174 files · ~32,063 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 10 file(s) not represented in the graph (top: (none) 5, .lock 2, .example 1)

## Summary
- 1173 nodes · 2129 edges · 99 communities (62 shown, 37 thin omitted)
- Extraction: 95% EXTRACTED · 5% INFERRED · 0% AMBIGUOUS · INFERRED: 109 edges (avg confidence: 0.91)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `4cfce9be`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- test_api_postgres.py
- knowledge/service.py
- AgentTask
- build_default_server
- ReleaseCost AI — Architecture
- fastapi_testclient
- test_graph_postgres.py
- ApprovalRequest
- dataclasses
- billing/service.py
- tenant_transaction
- test_organizations_postgres.py
- app/main.py
- test_auth_oidc.py
- tenant_transaction
- costs/service.py
- test_billing_postgres.py
- call_tool_endpoint
- investigations/routes.py
- Domain Model (DDD)
- contracts/package.json
- domain/package.json
- typing
- dashboard/page.tsx
- psycopg
- _actor_from_claims
- compilerOptions
- test_costs_postgres.py
- web/package.json
- Testing Strategy
- Implementation Roadmap (ReleaseCost AI)
- observability.py
- require_role
- preview_report
- metrics
- AI Architecture
- scripts
- graph/routes.py
- layout.tsx
- web/tsconfig.json
- Security
- compilerOptions
- knowledge/routes.py
- organizations/routes.py
- devDependencies
- Deployment (Vercel-first)
- compilerOptions
- vercel.json
- billing/routes.py
- integrations/routes.py
- eslint.config.mjs
- Observability
- ReleaseCost AI
- pydantic
- scripts
- dependencies
- ADR-0001: Modular Monolith with Domain Modules (Service-Extraction Ready)
- Findings — Initial Repository Inspection (STEP 1)
- domain/src/index.ts
- ADR-0002: Vercel-First Hybrid Execution Model
- ADR-0003: Data, Messaging, and Event Reliability
- ADR-0004: AI Orchestration, Model Abstraction, and Safety
- Contributing
- AI Evaluation (foundation)
- app/page.tsx
- releasecostai-api
- releasecostai-worker

## God Nodes (most connected - your core abstractions)
1. `tenant_transaction()` - 42 edges
2. `require_role()` - 41 edges
3. `ActorContext` - 26 edges
4. `AgentTask` - 24 edges
5. `SupervisorAgent` - 24 edges
6. `AgentResult` - 21 edges
7. `get_actor()` - 20 edges
8. `Investigation` - 19 edges
9. `run_durable()` - 17 edges
10. `Domain Model (DDD)` - 17 edges

## Surprising Connections (you probably didn't know these)
- `Auth + durable outbox (same day)` --references--> `PostgresOutboxStore`  [INFERRED]
  docs/findings-progress.md → apps/api/app/core/outbox.py
- `8. Human-in-the-Loop` --references--> `ApprovalRequest`  [INFERRED]
  docs/AGENT_DESIGN.md → apps/api/app/modules/approvals/service.py
- `FACTS (evidence)` --references--> `tenant_transaction()`  [INFERRED]
  docs/findings-progress.md → apps/api/app/core/db.py
- `FACTS (evidence)` --references--> `PostgresAuditRepository`  [INFERRED]
  docs/findings-progress.md → apps/api/app/modules/audit/service.py
- `6. Graph (GraphRAG-ready, relational-first)` --references--> `GraphStore`  [INFERRED]
  docs/DATA_ARCHITECTURE.md → apps/api/app/modules/graph/service.py

## Import Cycles
- None detected.

## Communities (99 total, 37 thin omitted)

### Community 0 - "test_api_postgres.py"
Cohesion: 0.05
Nodes (27): AuditEntry, AuditRepository, build_audit_repository(), InMemoryAuditRepository, PostgresAuditRepository, build_integration_repository(), InMemoryIntegrationRepository, Integration (+19 more)

### Community 1 - "knowledge/service.py"
Cohesion: 0.07
Nodes (24): build_embedder(), cosine_similarity(), EmbeddingProvider, HashingEmbedder, build_knowledge_store(), Chunk, chunk_text(), Document (+16 more)

### Community 2 - "AgentTask"
Cohesion: 0.10
Nodes (25): test_supervisor_runs_deterministic_plan(), test_golden_cost_spike_with_deploy(), test_golden_cost_spike_without_evidence(), test_router_falls_back(), test_workflow_runs_end_to_end_deterministic(), Agent, AgentResult, AgentTask (+17 more)

### Community 3 - "build_default_server"
Cohesion: 0.05
Nodes (37): test_read_only_tool_runs(), test_write_tool_blocked_without_approval(), test_detects_spike(), test_normal_value_not_anomaly(), AnomalyResult, detect_zscore(), MCPToolServer, Tool (+29 more)

### Community 4 - "ReleaseCost AI — Architecture"
Cohesion: 0.05
Nodes (41): 10. Vercel Deployment Mapping, 11. Trade-offs / Non-goals (initial), 1. System Purpose, 2. Architectural Style, 3. Bounded Contexts (modules), 4. Module Layout (hexagonal), 5. Communication, 6. CQRS (+33 more)

### Community 5 - "fastapi_testclient"
Cohesion: 0.05
Nodes (12): build_outbox_store(), InMemoryOutboxStore, OutboxEvent, OutboxStore, PostgresOutboxStore, _client(), _h(), test_approval_must_match_tool_target() (+4 more)

### Community 6 - "test_graph_postgres.py"
Cohesion: 0.07
Nodes (21): build_graph_store(), _edge(), GraphEdge, GraphNode, GraphRepository, GraphStore, _node(), PostgresGraphStore (+13 more)

### Community 7 - "ApprovalRequest"
Cohesion: 0.12
Nodes (9): ApprovalRepository, ApprovalRequest, ApprovalStore, build_approval_store(), PostgresApprovalStore, _to_approval(), tenants(), test_api_approval_flow_uses_postgres_store() (+1 more)

### Community 8 - "dataclasses"
Cohesion: 0.09
Nodes (19): AnomalyResult, detect_cost_anomalies(), detect_zscore(), _analyze_cost_anomalies(), ApprovalRequired, _create_investigation(), _get_cloud_costs(), _retrieve_investigation() (+11 more)

### Community 9 - "billing/service.py"
Cohesion: 0.16
Nodes (4): BillingRepository, BillingStore, build_billing_store(), UsageRecord

### Community 10 - "tenant_transaction"
Cohesion: 0.21
Nodes (4): Settings, check_database(), database_configured(), status()

### Community 11 - "test_organizations_postgres.py"
Cohesion: 0.10
Nodes (7): build_organization_store(), Organization, OrganizationRepository, OrganizationStore, PostgresOrganizationStore, tenants(), test_organization_is_created_and_visible_only_to_its_tenant()

### Community 12 - "app/main.py"
Cohesion: 0.35
Nodes (3): ActorContext, get_actor(), _verify_bearer_token()

### Community 13 - "test_auth_oidc.py"
Cohesion: 0.16
Nodes (10): _client(), oidc_mode(), test_expired_token_is_rejected(), test_missing_bearer_is_rejected(), test_token_missing_tenant_claim_is_rejected(), test_unauthenticated_request_in_header_mode_still_requires_tenant(), test_valid_token_is_accepted(), test_viewer_role_cannot_create_integration() (+2 more)

### Community 14 - "tenant_transaction"
Cohesion: 0.11
Nodes (12): tenant_transaction(), build_investigation_store(), Investigation, InvestigationRepository, InvestigationStore, PostgresInvestigationStore, _to_investigation(), tenants() (+4 more)

### Community 15 - "costs/service.py"
Cohesion: 0.19
Nodes (5): build_cost_store(), CostRecord, CostRepository, CostStore, _money()

### Community 16 - "test_billing_postgres.py"
Cohesion: 0.25
Nodes (4): PostgresBillingStore, tenants(), test_api_usage_uses_postgres_store(), test_usage_summary_is_tenant_scoped()

### Community 17 - "call_tool_endpoint"
Cohesion: 0.20
Nodes (5): call_tool_endpoint(), CallToolRequest, list_tools(), call_tool(), list_tool_specs()

### Community 18 - "investigations/routes.py"
Cohesion: 0.14
Nodes (16): analyze_costs(), AnalyzeCostsRequest, SignalIn, CostSignal, summarize_cost_signals(), add_evidence(), complete_investigation(), CompleteRequest (+8 more)

### Community 19 - "Domain Model (DDD)"
Cohesion: 0.12
Nodes (17): 10. Recommendations, 11. Reporting, 12. Billing & Subscription, 13. Integration Management, 14. Audit & Compliance, 1. Identity & Access Management, 2. Organization Management, 3. Cloud Cost Management (+9 more)

### Community 20 - "contracts/package.json"
Cohesion: 0.12
Nodes (16): devDependencies, typescript, vitest, typescript, vitest, main, name, private (+8 more)

### Community 21 - "domain/package.json"
Cohesion: 0.12
Nodes (16): devDependencies, typescript, vitest, typescript, vitest, main, name, private (+8 more)

### Community 22 - "typing"
Cohesion: 0.28
Nodes (5): create_approval(), CreateApprovalRequest, decide_approval(), DecisionRequest, list_approvals()

### Community 23 - "dashboard/page.tsx"
Cohesion: 0.21
Nodes (8): DashboardPage(), ROLES, ApiContext, apiFetch(), CostSummary, InvestigationSummary, KnowledgeDocument, resolveBaseUrl()

### Community 24 - "psycopg"
Cohesion: 0.07
Nodes (31): _db_available(), seeded(), test_rls_blocks_other_tenant(), test_run_persists_steps_and_resumes(), _add_event(), _db_available(), _fetch(), tenant() (+23 more)

### Community 25 - "_actor_from_claims"
Cohesion: 0.33
Nodes (4): _actor_from_claims(), _build_jwks_client(), _extract_roles(), _SigningKey

### Community 26 - "compilerOptions"
Cohesion: 0.12
Nodes (15): compilerOptions, baseUrl, esModuleInterop, isolatedModules, lib, module, moduleResolution, noEmit (+7 more)

### Community 27 - "test_costs_postgres.py"
Cohesion: 0.20
Nodes (5): PostgresCostStore, tenants(), test_api_ingest_and_summary_use_postgres_store(), test_ingest_is_idempotent_and_summary_matches(), test_summary_isolated_between_tenants()

### Community 28 - "web/package.json"
Cohesion: 0.13
Nodes (14): typescript, vitest, name, private, version, eslint, eslint-config-next, react (+6 more)

### Community 29 - "Testing Strategy"
Cohesion: 0.33
Nodes (5): Commands (implemented), Pyramid, Rules, Testing Strategy, Tooling (planned)

### Community 30 - "Implementation Roadmap (ReleaseCost AI)"
Cohesion: 0.14
Nodes (14): Cross-cutting (every phase), Evidence (latest local run), Implementation Roadmap (ReleaseCost AI), Next (not yet implemented), Phase 0 — Foundation (STEP 6) [needs confirmation before starting], Phase 1 — Identity/Org/Integrations (STEP 7a), Phase 2 — Cloud Cost Ingestion & FinOps (STEP 7b), Phase 3 — Infra/GitHub/Observability Intelligence (STEP 7c) (+6 more)

### Community 31 - "observability.py"
Cohesion: 0.14
Nodes (8): _escape(), observe_request(), render_metrics(), reset_metrics(), set_correlation_id(), timer(), correlation_middleware(), test_metrics_endpoint_reports_request_counters_and_histogram()

### Community 32 - "require_role"
Cohesion: 0.17
Nodes (10): require_role(), list_audit(), CostRow, CostSignal, detect_anomalies(), DetectAnomaliesRequest, get_summary(), ingest_costs() (+2 more)

### Community 34 - "metrics"
Cohesion: 0.50
Nodes (3): health(), meta(), metrics()

### Community 36 - "AI Architecture"
Cohesion: 0.18
Nodes (10): 1. Goals, 2. Model Abstraction, 4. GraphRAG, 5. Agent Orchestration, 6. Prompt & Output Governance, 7. Safety Controls, 8. Evaluation (see TESTING.md), 9. Cost/Token Tracking (+2 more)

### Community 37 - "scripts"
Cohesion: 0.18
Nodes (10): name, packageManager, private, scripts, build, dev, lint, test (+2 more)

### Community 39 - "graph/routes.py"
Cohesion: 0.28
Nodes (5): create_edge(), create_node(), EdgeIn, neighbors(), NodeIn

### Community 40 - "layout.tsx"
Cohesion: 0.20
Nodes (4): nextConfig, runtime, metadata, next

### Community 41 - "web/tsconfig.json"
Cohesion: 0.20
Nodes (9): compilerOptions, allowJs, incremental, jsx, plugins, exclude, extends, include (+1 more)

### Community 42 - "Security"
Cohesion: 0.20
Nodes (10): 1. Principles, 2. Identity & Auth, 3. Multi-Tenancy & Authorization, 4. Data Protection, 5. API & Tool Security, 6. AI-Specific Controls, 7. Supply Chain & SDLC, 8. Audit & Compliance (+2 more)

### Community 43 - "compilerOptions"
Cohesion: 0.20
Nodes (9): compilerOptions, declaration, emitDeclarationOnly, noEmit, outDir, rootDir, extends, include (+1 more)

### Community 44 - "knowledge/routes.py"
Cohesion: 0.29
Nodes (4): ingest_document(), IngestDocumentRequest, list_documents(), search()

### Community 45 - "organizations/routes.py"
Cohesion: 0.29
Nodes (4): create_org(), CreateOrgRequest, get_org(), list_orgs()

### Community 46 - "devDependencies"
Cohesion: 0.22
Nodes (9): devDependencies, eslint, eslint-config-next, @eslint/eslintrc, @types/node, @types/react, @types/react-dom, typescript (+1 more)

### Community 47 - "Deployment (Vercel-first)"
Cohesion: 0.22
Nodes (8): 1. Environments, 2. Vercel (web tier), 3. Worker Tier (external, independently deployable), 4. Data/Infra, 5. IaC, 6. CI/CD, 7. Vercel Constraints (respected), Deployment (Vercel-first)

### Community 48 - "compilerOptions"
Cohesion: 0.22
Nodes (8): compilerOptions, declaration, noEmit, outDir, rootDir, extends, include, ../../tsconfig.base.json

### Community 49 - "vercel.json"
Cohesion: 0.22
Nodes (8): maxDuration, buildCommand, framework, functions, api/index.py, installCommand, outputDirectory, $schema

### Community 50 - "billing/routes.py"
Cohesion: 0.29
Nodes (3): record_usage(), usage_summary(), UsageIn

### Community 51 - "integrations/routes.py"
Cohesion: 0.29
Nodes (3): create_integration(), CreateIntegrationRequest, list_integrations()

### Community 52 - "eslint.config.mjs"
Cohesion: 0.25
Nodes (5): compat, config, __dirname, __filename, @eslint/eslintrc

### Community 53 - "Observability"
Cohesion: 0.25
Nodes (7): 1. Stack, 2. Correlation, 3. Tracing (required spans), 4. Metrics (examples), 5. Logging, 6. Alerts (initial), Observability

### Community 54 - "ReleaseCost AI"
Cohesion: 0.25
Nodes (8): Development, Docs, Key properties, License, ReleaseCost AI, Repo layout (planned), Safety / honesty, What it is (planned)

### Community 56 - "scripts"
Cohesion: 0.29
Nodes (7): scripts, build, dev, lint, start, test, typecheck

### Community 57 - "dependencies"
Cohesion: 0.33
Nodes (6): dependencies, next, react, react-dom, @releasecostai/contracts, @releasecostai/domain

### Community 59 - "ADR-0001: Modular Monolith with Domain Modules (Service-Extraction Ready)"
Cohesion: 0.33
Nodes (5): ADR-0001: Modular Monolith with Domain Modules (Service-Extraction Ready), Consequences, Context, Decision, Notes

### Community 60 - "Findings — Initial Repository Inspection (STEP 1)"
Cohesion: 0.33
Nodes (5): Decision, FACTS, Findings — Initial Repository Inspection (STEP 1), INFERENCES, Risks / Unknowns

### Community 61 - "domain/src/index.ts"
Cohesion: 0.47
Nodes (4): Currency, DomainError, ensureTenantId(), money

### Community 63 - "ADR-0002: Vercel-First Hybrid Execution Model"
Cohesion: 0.40
Nodes (4): ADR-0002: Vercel-First Hybrid Execution Model, Consequences, Context, Decision

### Community 64 - "ADR-0003: Data, Messaging, and Event Reliability"
Cohesion: 0.40
Nodes (4): ADR-0003: Data, Messaging, and Event Reliability, Consequences, Context, Decision

### Community 65 - "ADR-0004: AI Orchestration, Model Abstraction, and Safety"
Cohesion: 0.40
Nodes (4): ADR-0004: AI Orchestration, Model Abstraction, and Safety, Consequences, Context, Decision

### Community 66 - "Contributing"
Cohesion: 0.40
Nodes (4): Commit/PR, Contributing, Conventions, Workflow

### Community 67 - "AI Evaluation (foundation)"
Cohesion: 0.40
Nodes (4): AI Evaluation (foundation), Current (Phase 0/1), Planned, Rule

## Knowledge Gaps
- **19 isolated node(s):** `releasecostai-api`, `@releasecostai/contracts`, `@releasecostai/domain`, `react-dom`, `@types/node` (+14 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 531 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **37 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `tenant_transaction()` connect `tenant_transaction` to `test_api_postgres.py`, `knowledge/service.py`, `build_default_server`, `fastapi_testclient`, `test_graph_postgres.py`, `ApprovalRequest`, `billing/service.py`, `tenant_transaction`, `test_organizations_postgres.py`, `app/main.py`, `costs/service.py`, `test_billing_postgres.py`, `psycopg`, `test_costs_postgres.py`?**
  _High betweenness centrality (0.064) - this node is a cross-community bridge._
- **Are the 6 inferred relationships involving `ActorContext` (e.g. with `_analyze_cost_anomalies()` and `call_tool()`) actually correct?**
  _`ActorContext` has 6 INFERRED edges - model-reasoned connections that need verification._
- **What connects `releasecostai-api`, `@releasecostai/contracts`, `@releasecostai/domain` to the rest of the system?**
  _19 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `test_api_postgres.py` be split into smaller, more focused modules?**
  _Cohesion score 0.053830227743271224 - nodes in this community are weakly interconnected._
- **Why does `Investigation` connect `tenant_transaction` to `ReleaseCost AI — Architecture`?**
  _High betweenness centrality (0.056) - this node is a cross-community bridge._
- **Should `knowledge/service.py` be split into smaller, more focused modules?**
  _Cohesion score 0.06715063520871144 - nodes in this community are weakly interconnected._
- **Why does `AI Architecture` connect `AI Architecture` to `knowledge/service.py`?**
  _High betweenness centrality (0.052) - this node is a cross-community bridge._