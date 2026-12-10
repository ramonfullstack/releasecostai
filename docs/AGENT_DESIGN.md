# Agent Design

## 1. Principles
- Supervisor-orchestrated, not free-form swarm.
- Evidence over speculation; correlation != causation.
- Deterministic numerics outside LLM; LLM reasons over structured evidence.
- Bounded execution: budgets, depth, timeouts, cancellation.
- Read-only by default; human approval for sensitive actions.

## 2. Agent Roster

| Agent | Core responsibility | Primary tools |
|---|---|---|
| Supervisor | plan, delegate, validate, resolve conflicts, conclude | investigation/task tools |
| FinOps | cost trends, allocation, forecast, waste, savings | Cloud Cost MCP |
| Infrastructure | terraform/config changes, dependencies, risk, cost impact | Infra MCP |
| GitHub | commits/PRs/releases correlated to change windows | GitHub MCP |
| Observability | metrics/incidents/perf degradation | Observability MCP |
| Anomaly Detection | statistical/ML anomaly scoring (non-LLM core) | cost/metrics data tools |
| Root Cause Analysis | correlate anomalies+changes+deploys+incidents; hypotheses | graph/retrieval + evidence |
| Optimization | recommendations w/ impact/effort/risk | cost+infra evidence |
| Security | exposure/IAM/misconfig/sensitive changes | Infra MCP + policies |
| Reporting | technical/executive/timeline/financial reports | investigation retrieval |

## 3. Contracts

### AgentTask
```json
{
  "task_id": "uuid",
  "investigation_id": "uuid",
  "tenant_id": "uuid",
  "agent_type": "FINOPS|...",
  "objective": "string",
  "input_context": {"refs": [], "time_window": {}, "constraints": {}},
  "status": "PENDING|RUNNING|SUCCEEDED|FAILED|CANCELLED|TIMED_OUT",
  "priority": "low|normal|high",
  "attempt": 1,
  "max_attempts": 3,
  "budget": {"max_tokens": 0, "max_tool_calls": 0, "max_seconds": 0},
  "created_at": "iso8601",
  "completed_at": "iso8601|null"
}
```

### AgentResult
```json
{
  "task_id": "uuid",
  "agent_type": "FINOPS",
  "findings": [{"summary": "...", "details": {}}],
  "evidence_references": [{"source_type": "cost_record", "source_id": "...", "hash": "..."}],
  "confidence": 0.0,
  "limitations": ["..."],
  "recommendations": [{"action": "...", "impact": {}, "risk": "low"}],
  "execution_metadata": {"model": "...", "tokens": 0, "tool_calls": 0, "duration_ms": 0}
}
```

### Investigation
```json
{
  "investigation_id": "uuid",
  "organization_id": "uuid",
  "trigger_event": {"type": "CostAnomalyDetected", "ref": "..."},
  "execution_plan": {"steps": [], "budget": {}},
  "agent_tasks": ["task_id"],
  "collected_evidence": ["evidence_id"],
  "hypotheses": [],
  "final_conclusion": {"summary": "...", "confidence": 0.0, "causal_claim": "correlated|suspected|inconclusive"},
  "status": "..."
}
```

## 4. Supervisor State Machine
```mermaid
stateDiagram-v2
  [*] --> REQUESTED
  REQUESTED --> PLANNING
  PLANNING --> RUNNING
  RUNNING --> RUNNING: dispatch/follow-up (bounded)
  RUNNING --> AWAITING_APPROVAL: sensitive action proposed
  AWAITING_APPROVAL --> RUNNING: approved
  AWAITING_APPROVAL --> COMPLETED: rejected/recorded
  RUNNING --> COMPLETED: sufficient evidence
  RUNNING --> FAILED: budget/timeout/unrecoverable
  RUNNING --> CANCELLED: user cancel
  PLANNING --> FAILED
```

## 5. Planning & Delegation
- Supervisor receives trigger + objective + context window.
- Produces typed plan (list of tasks with dependencies). Max depth = 2 (supervisor -> specialist; specialist may request one follow-up via supervisor only).
- Parallel dispatch for independent tasks (e.g. FinOps + Infra + GitHub + Observability). RCA runs after evidence collected.
- No uncontrolled agent-to-agent chat; all coordination through persisted tasks/results.

## 6. Evidence & Confidence Rules
- Every finding must carry evidence refs (source id + hash). No evidence -> marked speculative, excluded from conclusion.
- Confidence is computed from: data completeness, signal agreement, anomaly strength, temporal proximity (not LLM self-score alone).
- Conflicting findings -> supervisor records both + contradiction + requests disambiguation or lowers confidence.
- Causal language restricted: `correlated` (observed co-occurrence) vs `suspected_cause` (strong evidence, unproven) vs `inconclusive`.

## 7. Budgets & Limits
- Per investigation: max wall time, max total tokens, max tool calls, max concurrent tasks, max follow-ups.
- Per task: timeout, max attempts (retryable errors only), token cap.
- Circuit breaker stops repeated failing tool/provider.
- Cancellation flag checked between steps; safe stop with partial report.

## 8. Human-in-the-Loop
- Mutating action proposals produce `ApprovalRequest` (PENDING). Execution blocked until APPROVED.
- Default: all cloud integrations read-only; mutation tools disabled.

## 9. Failure Handling
- Tool timeout/error -> retry (exp backoff+jitter) up to max; then task FAILED with limitation.
- Partial results preserved. Supervisor may conclude with reduced confidence.
- Workflow state persisted after each step (durable); resume idempotently.

## 10. MCP Tool Groups (exposed)
- **Cloud Cost:** `get_cloud_costs`, `compare_cost_periods`, `analyze_cost_anomalies`, `forecast_cloud_spending`
- **Infrastructure:** `get_resource_inventory`, `analyze_terraform_changes`, `inspect_resource_configuration`
- **GitHub:** `list_recent_commits`, `analyze_pull_request`, `get_deployment_history`
- **Observability:** `query_performance_metrics`, `analyze_incident`, `compare_performance_periods`
- **Investigation:** `create_investigation`, `retrieve_investigation`, `collect_evidence`, `generate_investigation_report`

Each: input/output JSON schema, authz scope, tenant binding, timeout, audit record, rate limit.
