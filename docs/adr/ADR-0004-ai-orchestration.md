# ADR-0004: AI Orchestration, Model Abstraction, and Safety

- Status: Accepted
- Date: 2026-12-09

## Context
Multi-agent investigations must be reliable, budgeted, auditable, and Vercel-deployable for app-facing flows. Numerical anomaly detection must not rely solely on LLMs.

## Decision
- **Model abstraction:** provider interface (`generate`, `generateStructured`, `embed`) with adapters: OpenAI, Anthropic, Gemini, Ollama, OpenAI-compatible, Vercel AI Gateway. Routing by task class (classify/extract = small/cheap; synthesis = strong). Config externalized; token/cost tracked per call.
- **App-facing AI (Vercel):** TypeScript + Vercel AI SDK for chat/summaries/structured extraction where low-latency.
- **Analytical/agent execution:** Python services for data-intensive work (Polars, anomaly stats/Isolation Forest, forecasting) and agent tool execution; orchestrated as durable workflows with persisted step state.
- **Orchestration:** supervisor-worker pattern. Tasks/messages persisted (AgentTask/AgentResult/Investigation). Hard limits: max steps, max depth, tool budget, token budget, timeout, retry policy, cancellation. Human approval gates for sensitive actions.
- **Anomaly detection:** statistical baselines (moving avg/seasonal z-score/change-point) + Isolation Forest where appropriate; LLM only explains/summarizes evidence, not the sole detector.
- **Safety:** retrieved/external content treated as untrusted data; tool allowlists + schema validation + authz per tool; read-only cloud mode initially.

## Consequences
- (+) Portable, testable, cost-aware; avoids LLM-as-calculator anti-pattern.
- (-) Two-language runtime (TS+Python) increases build surface; mitigated by clear package boundaries.
