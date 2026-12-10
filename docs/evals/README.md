# AI Evaluation (foundation)

This folder holds deterministic evaluation assets for ReleaseCost AI.

## Current (Phase 0/1)
- No live LLM calls are required.
- Deterministic tests cover: anomaly detection, ingestion idempotency/tenant scoping, investigation run evidence+conclusion, MCP tool permission gating.

## Planned
- Golden investigation datasets (JSON) with expected evidence and causal labels.
- Retrieval precision/recall fixtures for RAG (pgvector).
- Tool-selection accuracy tests for agent plans.
- Prompt-injection regression cases.
- Cost/latency budgets per investigation.

## Rule
A prompt/model/orchestration change must not be promoted without eval evidence.
