# Contributing

## Workflow
1. Read relevant docs (`ARCHITECTURE.md`, `DOMAIN_MODEL.md`, ADRs) before changing boundaries.
2. Create branch/worktree; keep changes scoped to one module/concern.
3. Follow module layout: `domain/ application/ infrastructure/ interfaces/`.
4. Add/update tests with the change. Run lint/typecheck/tests locally.
5. Update docs/ADR when architecture or contracts change.

## Conventions
- Domain layer: no framework/ORM/HTTP imports.
- All money as decimal+currency; no floats.
- Every cross-module integration via events/contracts, not internal imports.
- Every new table includes `tenant_id` + RLS policy + isolation test.
- No secrets in code/logs. No real cloud calls in unit tests.

## Commit/PR
- Conventional commits preferred.
- PR must include: what/why, tests run (output), risks/rollout notes.
