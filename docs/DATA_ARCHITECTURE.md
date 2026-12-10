# Data Architecture

## 1. Data Stores
| Store | Purpose | Notes |
|---|---|---|
| PostgreSQL (+pgvector) | System of record, RLS multi-tenant, outbox/inbox, curated cost aggregates, graph-edge tables, embeddings | Primary OLTP |
| Redis | Cache, rate limits, short locks, ephemeral session data | Upstash-compatible |
| S3 | Raw CUR 2.0 parquet, evidence snapshots, report artifacts, export files | Partitioned by tenant/account/month |
| Athena | SQL over CUR/S3 | Analytical query engine; no full in-memory loads |
| (Optional) Graph DB | Only if relational traversal insufficient | Not MVP |

## 2. Data Domains
- **Operational:** users/orgs/integrations/investigations/tasks/approvals/audit (Postgres, normalized).
- **Analytical:** cost facts/aggregates, forecasts, anomaly signals (Postgres curated + S3/Athena raw).
- **AI:** embeddings/chunks, investigation evidence, prompt/model configs, eval datasets (Postgres+S3).
- **Graph:** resource/deployment/incident/cost relationships (Postgres edge tables initially).

## 3. CUR Ingestion Pipeline (batch/incremental)
```mermaid
flowchart TD
  CUR[AWS CUR 2.0 -> S3 Parquet] --> MAN[Manifest/Cursor detect]
  MAN --> JOB[Worker Ingestion Job]
  JOB --> ATH[Athena/Parquet scan (partitioned)]
  ATH --> POL[Polars/PyArrow transform+validate]
  POL --> DQ[Data quality checks]
  DQ --> PG[(Postgres curated tables)]
  DQ --> SNAP[Historical snapshot/S3]
  PG --> EVT[CloudCostIngested outbox event]
  DQ --> DLQ[Rejects -> DLQ + alert]
```
- **Incremental:** track CUR manifest/billing period/cursor; reprocess by period idempotently.
- **Idempotency key:** (tenant_id, source_account, billing_period, manifest_id, line_hash).
- **No large in-memory loads:** columnar scan, pushdown filters, batch/chunk writes.
- **Partitioning:** S3 `tenant=/account=/year=/month=/`; Postgres partition cost tables by month.
- **Schema evolution:** versioned ingestion mappers; tolerate additive CUR columns; reject breaking changes to quarantine.

## 4. Data Quality & Lineage
- Checks: schema/version, nulls, currency consistency, non-negative amounts (except credits), duplicate rate, totals reconcile vs source.
- Lineage recorded per batch: source manifest, transform version, row counts, checksum, loaded_at, operator=system.
- Historical snapshots: immutable period snapshots for audit/replay.

## 5. Modeling
- OLTP: 3NF for core entities. 
- Analytics: star-like curated tables (`fact_cost_daily`, `dim_service`, `dim_resource`, `dim_account`, `dim_time`).
- Read models: materialized views for dashboards/investigation summaries.
- Soft-delete only where required; audit is append-only.

## 6. Graph (GraphRAG-ready, relational-first)
Tables:
- `graph_nodes(id, tenant_id, node_type, external_ref, label, metadata_jsonb)`
- `graph_edges(id, tenant_id, from_node, to_node, edge_type, valid_from, valid_to, metadata_jsonb)`
Edge types: `DEPLOYED_AS`, `CHANGED_BY`, `TRIGGERED`, `COST_OF`, `OBSERVED_IN`, `RECOMMENDED_FOR`, `AFFECTS`.
Traversal: bounded-depth SQL CTE for MVP; abstraction `GraphStore` allows future graph DB adapter.

## 7. Vector / RAG Store
- `documents(id, tenant_id, source_type, source_ref, acl, version, checksum)`
- `doc_chunks(id, document_id, tenant_id, chunk_index, content, metadata_jsonb, embedding vector)`
- HNSW index on embedding; always filter by `tenant_id` (+ ACL). Hybrid search = pgvector + full-text (tsvector) + rerank.

## 8. Retention & Privacy
- Audit logs: append-only, retention per policy (configurable). 
- PII minimization: store only required identity fields; redact logs.
- Tenant data deletion workflow (soft lock -> purge job) for compliance.

## 9. Migrations
- Versioned migrations (Alembic for Python / SQL migrations). Forward-only in prod; rollback scripts where safe.
- RLS policies deployed with schema; tests verify tenant isolation.
