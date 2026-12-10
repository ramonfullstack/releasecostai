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

### Verification (latest local)
- API: `uv run --extra dev pytest -q` => 11 passed, 1 warning (StarletteDeprecationWarning).
- Worker: `uv run --extra dev pytest -q` => 7 passed.
- Ruff: pass (api, worker).
- Web: typecheck/test/build pass (`next build` ok).

### Gaps / risks (honest)
- No real DB persistence/RLS runtime verification (Docker daemon not running when checked). 
- Auth is dev header mode only; no OIDC/JWT.
- No real AWS/GitHub/OTel/MCP execution, no real LLM calls, no durable workflow engine, no Vercel deploy.
- Agent results are deterministic placeholders; not autonomous investigations.
