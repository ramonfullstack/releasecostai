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


### Gaps / risks (honest)
- No real DB persistence/RLS runtime verification (Docker daemon not running when checked). 
- Auth is dev header mode only; no OIDC/JWT.
- No real AWS/GitHub/OTel/MCP execution, no real LLM calls, no durable workflow engine, no Vercel deploy.
- Agent results are deterministic placeholders; not autonomous investigations.
