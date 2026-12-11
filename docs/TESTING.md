# Testing Strategy

## Pyramid
1. **Unit (fast, no I/O)**: domain invariants, money math, anomaly detection (z-score/moving avg/change-point/Isolation Forest), budget evaluation, plan validation, schema validators.
2. **Integration**: Postgres (RLS, outbox/inbox, migrations), Redis, queue adapter, MCP tool handlers, model adapter contract tests (mocked provider).
3. **Contract**: OpenAPI snapshots, event JSON schemas (versioned), AgentTask/AgentResult schemas, MCP input/output schemas.
4. **E2E**: auth flow, tenant isolation, ingestion->anomaly->investigation->report (happy path), approval gate blocks mutation.
5. **AI eval (offline)**: golden datasets; metrics: answer correctness, evidence relevance, retrieval precision/recall, tool-selection accuracy, root-cause accuracy, hallucination rate, cost/latency. Regression on prompt/model change.
6. **Security**: cross-tenant access attempts, authz bypass, prompt-injection cases, secret redaction, tool permission denial.

## Tooling (planned)
- TS: Vitest/Jest + Playwright (E2E) + eslint + typecheck.
- Python: pytest + pytest-asyncio + hypothesis (property tests for money/anomaly) + ruff + mypy.
- Contracts: JSON Schema/Ajv (TS) + Pydantic (Py).
- CI: run unit+integration+contract on PR; eval suite on model/prompt changes; nightly full E2E.

## Commands (implemented)
```bash
make db-up && make migrate          # Postgres on 5433 + versioned SQL
make py-test                        # API + worker tests, incl. Postgres integration
make relay-once                     # drain the outbox with the real relay
pnpm -r typecheck && pnpm -r test   # web/packages
pnpm --filter @releasecostai/web build
```
Postgres integration tests skip automatically when the DB or app role is unreachable. CI runs a `pgvector/pgvector:pg16` service, applies migrations, then runs the same suites, so RLS/relay/workflow tests are gated on PRs.
Current evidence: API 64 passed, worker 18 passed, web 5 passed, ruff/typecheck/build clean.

## Rules
- No "done" without passing test evidence.
- Deterministic fixtures for money/anomaly; no real cloud calls in tests (adapters mocked).
- Tenant-isolation tests are mandatory for every data-touching module.
