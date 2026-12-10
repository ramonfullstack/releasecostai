# ADR-0001: Modular Monolith with Domain Modules (Service-Extraction Ready)

- Status: Accepted
- Date: 2026-12-09
- Deciders: Architecture (initial)

## Context
ReleaseCost AI requires many bounded contexts (identity, cost, FinOps, agents, investigations, etc.) but must be deployable on Vercel and delivered incrementally. Premature microservices would add operational overhead and block solo/small-team velocity.

## Decision
Adopt a **modular monolith** in a single repository with strict domain modules, explicit interfaces, and dependency inversion. Each bounded context is a module (`modules/<context>/`) with `domain/ application/ infrastructure/ interfaces/` layers. Modules communicate via application services and domain events (outbox), never by reaching into another module's internals. An anti-corruption/adapter layer isolates external systems.

## Consequences
- (+) Simple deployment (Vercel) and local dev; clear boundaries; supports extraction later.
- (+) Transactional consistency within a module; outbox enables reliable async integration.
- (-) Requires discipline (lint rules / boundary tests) to prevent coupling.
- (-) Some workloads (heavy analytics, always-on consumers) must run as separate worker processes, but they reuse the same modules.

## Notes
Extraction path: a module becomes a service by swapping its in-process adapter for an HTTP/queue adapter; event contracts are already versioned.
