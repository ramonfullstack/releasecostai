# ReleaseCost AI

Enterprise SaaS platform for evidence-based cloud cost & operational investigations.

> **Status:** architecture/design phase (greenfield). No runtime implementation yet. See `docs/`.

## What it is (planned)
ReleaseCost AI correlates AWS cost (CUR), infrastructure changes, GitHub deployments, and observability signals to explain *why* spend/risk changed. A supervisor-orchestrated multi-agent system produces evidence-backed root-cause hypotheses and recommendations (read-only by default).

## Key properties
- Modular monolith (DDD/Clean/Hexagonal), Vercel-first hybrid execution.
- Multi-tenant (Postgres RLS), RBAC/ABAC, audit trail, approval gates.
- CQRS + transactional outbox/inbox, idempotent consumers.
- Multi-agent investigations with budgets, MCP tools, RAG (pgvector) + GraphRAG-ready model.
- Statistical/ML anomaly detection (not LLM-only). LLM provider abstraction.

## Docs
- [Architecture](docs/ARCHITECTURE.md) · [System Design](docs/SYSTEM_DESIGN.md) · [Domain Model](docs/DOMAIN_MODEL.md)
- [Data](docs/DATA_ARCHITECTURE.md) · [AI](docs/AI_ARCHITECTURE.md) · [Agents](docs/AGENT_DESIGN.md)
- [Security](docs/SECURITY.md) · [Observability](docs/OBSERVABILITY.md) · [Deployment](docs/DEPLOYMENT.md)
- [Testing](docs/TESTING.md) · [Roadmap](docs/plan-implementation.md) · [ADRs](docs/adr/)

## Repo layout (planned)
```
apps/web        Next.js (Vercel)
apps/api        Python FastAPI (serverless-compatible)
apps/worker     Python worker (containers) - ingestion/agents/consumers
packages/       shared domain/contracts/ai-core/mcp/observability/config
modules/        bounded contexts (domain/application/infrastructure/interfaces)
infra/          IaC (Terraform)
docs/           architecture, ADRs, plans
```

## Development (once scaffolded)
Prereqs: Node 20+, Python 3.12+, Docker, Postgres+pgvector, Redis.
- `make dev` / `pnpm dev` (web) + `uv run` (api/worker) — TBD in foundation step.

## Safety / honesty
- No live cloud integrations claimed functional until tested.
- Read-only cloud mode; no autonomous destructive actions.

## License
TBD (confirm with owner).
