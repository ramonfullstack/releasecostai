# AI Architecture

## 1. Goals
- Evidence-based investigations (never fabricate data).
- Deterministic numerics for anomaly/cost math; LLMs for reasoning/summarization over evidence.
- Portable provider layer, cost-aware routing, observable and testable.

## 2. Model Abstraction
Interface (TS/Python parity contract):
- `generate(messages, options) -> text + usage`
- `generateStructured(schema, messages, options) -> typed object + usage`
- `embed(texts) -> vectors + usage`

Adapters: OpenAI, Anthropic, Gemini, Ollama (worker only), OpenAI-compatible, Vercel AI Gateway.
Capabilities registry: context window, structured output support, tool-calling, cost per token, latency class.

### Routing
| Task class | Model tier | Examples |
|---|---|---|
| classify/extract/tag | small/cheap | intent, entity extraction, severity label |
| RAG answer / summarize | medium | evidence summary, report draft |
| complex synthesis/RCA | strong | conflicting-evidence resolution, final conclusion |
| embeddings | embedding model | doc chunks, query |

Fallback chain per task class; circuit breaker per provider; health checks. Config externalized (env + DB config table, versioned).

## 3. RAG Pipeline
1. **Ingest:** connectors fetch docs (AWS docs refs, ADRs, runbooks, past investigations, infra configs) -> normalize.
2. **Chunk:** structure-aware chunking (markdown headings/code blocks) + max tokens; overlap; metadata (tenant, source, type, timestamp, acl).
3. **Embed:** embedding model via abstraction; store vector + tsvector.
4. **Retrieve:** hybrid search (vector + BM25/tsvector) with metadata filters (tenant, source_type, time).
5. **Rerank:** cross-encoder or LLM light rerank (optional) -> top-k.
6. **Context pack:** compress/summarize to budget; include source citations.
7. **Generate:** structured answer with `citations[]` referencing chunk IDs.

Tenant isolation: every query includes `tenant_id` filter + RLS. Retrieval returns evidence objects, not free text authority.

**Implemented (MVP):** `POST /v1/knowledge/documents` chunks text into 120-word windows with 20-word overlap and stores 384-dim embeddings in `app.knowledge_chunks` (pgvector, RLS); `GET /v1/knowledge/search` runs cosine distance (`<=>`) top-k per tenant. The default `HashingEmbedder` is deterministic and offline so retrieval is testable without an external provider; swap it behind `EmbeddingProvider` for a semantic model. Investigation runs can opt into retrieval (`use_knowledge`, `knowledge_query`) and record a `knowledge_base` evidence item with citations (titles + chunk indexes + scores). Hybrid BM25 + rerank are still pending.

## 4. GraphRAG
- GraphStore abstraction over Postgres edge tables (MVP). 
- Query planner: resolve entities -> bounded graph traversal -> collect node evidence -> feed RAG/agent.
- Supports: "which infra changes contributed to monthly AWS spend increase?" by traversing Deployment/InfraChange -> Resource -> CostRecord edges within time window.

## 5. Agent Orchestration
See AGENT_DESIGN.md for full detail. Summary:
- Supervisor creates plan -> persists tasks -> dispatches to specialized agents.
- Agents use MCP tools only (allowlisted). Results are structured (findings/evidence/confidence/limitations).
- Supervisor validates, resolves conflicts, requests follow-ups (bounded), produces conclusion.

## 6. Prompt & Output Governance
- Versioned prompt templates (id + version + checksum) stored in repo/config; logged by reference (not secret content).
- Structured outputs validated (JSON Schema/Pydantic/Zod). Invalid -> retry with repair (bounded) -> fail task.
- System instructions pinned; retrieved content delimited as untrusted data.

## 7. Safety Controls
- Prompt-injection defense: input delimiting, tool allowlist, no instruction-following from retrieved docs, output schema enforcement.
- No secret/PII in prompts/logs; redaction layer.
- Read-only cloud tools in v1; mutating tools behind approval gate + disabled by default.

## 8. Evaluation (see TESTING.md)
- Offline eval datasets (golden investigations). Metrics: correctness, evidence relevance, retrieval P/R, tool selection accuracy, root-cause accuracy, hallucination rate, cost/latency.
- Regression tests on prompt/model changes before deploy.

## 9. Cost/Token Tracking
- Every model call records: provider, model, tokens_in/out, cost_estimate, latency, task_id, investigation_id, tenant_id.
- Budgets enforced per task/investigation/tenant plan.
