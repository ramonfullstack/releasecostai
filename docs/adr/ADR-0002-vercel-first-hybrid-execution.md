# ADR-0002: Vercel-First Hybrid Execution Model

- Status: Accepted
- Date: 2026-12-09

## Context
The product must be deployable on Vercel. The spec also requires Kafka/Ollama/heavy data processing (Polars, CUR/Athena ingestion), durable agent workflows, and continuous consumers. Vercel Functions are stateless, time/bundle constrained, and not suited for always-on or heavy jobs.

## Decision
Use a **hybrid, Vercel-first** model:
- **On Vercel:** Next.js (App Router, RSC) web app; BFF/API route handlers; serverless Python endpoints (FastAPI-style handlers) for lightweight request/response; Vercel AI SDK for app-facing AI; durable workflow execution for long-running investigations (Vercel Workflow/Queues-compatible abstraction) with persisted state.
- **External worker tier (independently deployable, same codebase):** containerized workers for CUR ingestion, Polars batch analytics, event consumers, Kafka/Ollama adapters, scheduled reprocessing. Default deploy target: AWS (ECS Fargate / Lambda for batch) near S3/Athena; can also run as a plain Docker worker.
- **Never on Vercel Functions:** Kafka brokers/consumers-as-services, Ollama runtime, large in-memory dataset processing.

A shared `packages/` core (domain, contracts, adapters) is used by both tiers. Configuration selects adapters (e.g. queue = SQS/QStash/Kafka; model = gateway/openai/ollama).

## Consequences
- (+) Satisfies Vercel-first while remaining honest about runtime limits.
- (+) Heavy/continuous work scales independently; no forced rewrites.
- (-) Two deploy surfaces to operate (Vercel + worker infra). Mitigated by IaC and shared packages.
