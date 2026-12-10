# Observability

## 1. Stack
- OpenTelemetry (traces, metrics, logs) SDKs in TS and Python.
- Prometheus metrics; Grafana dashboards.
- Structured JSON logs (stdout -> platform collector).

## 2. Correlation
- IDs propagated: `request_id`, `correlation_id`, `causation_id`, `tenant_id`, `investigation_id`, `task_id`.
- W3C traceparent for distributed traces across web -> api -> bus -> worker -> agent -> MCP -> provider.

## 3. Tracing (required spans)
`http.request` -> `command.handle`/`query.handle` -> `db.tx` -> `outbox.publish` -> `event.consume` -> `investigation.step` -> `agent.run` -> `mcp.tool.call` -> `llm.call` -> `report.generate`.
Attributes: tenant, module, outcome, retry_count (no secrets/prompts).

## 4. Metrics (examples)
- API: request count/latency/error rate.
- Events: outbox lag, publish/consume count, DLQ depth, consumer latency.
- Agents: investigations running/completed/failed, step latency, tool errors, budget breaches.
- AI: model calls, tokens in/out, cost estimate, fallback rate, structured-output failures.
- Data: ingestion rows, dq failures, job duration.

## 5. Logging
- JSON fields: timestamp, level, service, module, message, correlation_id, tenant_id, trace_id, span_id.
- Redact: secrets, tokens, auth headers, PII, raw prompt/response bodies (store refs/hashes only).

## 6. Alerts (initial)
- DLQ > 0; outbox lag > threshold; investigation failure spike; provider error rate/circuit open; ingestion failure; RLS/policy errors.
