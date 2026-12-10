# ADR-0003: Data, Messaging, and Event Reliability

- Status: Accepted
- Date: 2026-12-09

## Context
Need reliable multi-tenant data, analytical workloads over AWS CUR, and reliable async events with idempotent consumers.

## Decision
- **Operational DB:** PostgreSQL (pgvector enabled) as system of record; Row-Level Security for tenant isolation; migrations versioned.
- **Cache / rate limit / ephemeral coordination:** Redis (Upstash for Vercel-friendly).
- **Analytical store:** AWS S3 (CUR 2.0 parquet) + Athena for query; Polars/PyArrow for batch transforms; Postgres stores curated aggregates/snapshots for the app.
- **Messaging:** Transactional Outbox in Postgres is the source of truth for publish. A relay publishes to the active bus adapter. Default bus: SQS (with DLQ) for production; in-process/Redis-stream adapter for dev; Kafka adapter optional for high-throughput. Inbox table for idempotent consumers. No exactly-once assumption.
- **Contracts:** versioned event schemas (`event_name`, `event_version`, `occurred_at`, `tenant_id`, `correlation_id`, `payload`).

## Consequences
- (+) Atomic state+event via outbox; portable bus; DLQ/idempotency/retry built-in.
- (-) Relay/worker required for outbox delivery (runs on worker tier).
