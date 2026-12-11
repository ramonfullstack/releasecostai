# Security

## 1. Principles
Zero Trust, least privilege, defense in depth, tenant isolation by default, auditable actions.

## 2. Identity & Auth
- OAuth2/OIDC (external IdP). Signed JWT access tokens; short-lived; refresh via secure rotation.
- Implemented: `AUTH_MODE=oidc` validates RS256/ES384 JWTs against a cached JWKS, checks `iss`/`aud`/`exp`, and derives tenant + role from configurable claims (`OIDC_TENANT_CLAIM`, `OIDC_ROLES_CLAIM`). Unsupported algorithms are rejected before signature verification.
- Fail-fast guards: `AUTH_MODE=header` is refused when `APP_ENV=production`; `AUTH_MODE=oidc` requires `OIDC_JWKS_URL`. Header mode exists for local dev and tests only.
- Sessions (web): httpOnly, secure, sameSite cookies; CSRF protection for state-changing routes.
- Service-to-service: signed service tokens / workload identity (no shared static secrets).

## 3. Multi-Tenancy & Authorization
- Tenant boundary = Organization. `tenant_id` on all tenant data.
- Postgres RLS: `SET app.tenant_id` per request/transaction; policies deny cross-tenant access.
- RBAC roles: OWNER, ADMIN, FINOPS, ENGINEER, VIEWER, AUDITOR. ABAC for resource/action (e.g. own investigation, env).
- Authorization checked at API layer + tool layer (defense in depth).

## 4. Data Protection
- TLS in transit everywhere. Encryption at rest (DB/S3/Redis provider-managed keys).
- Secrets in secret manager (Vercel env / AWS Secrets Manager for workers); never in code/logs.
- PII minimization; redaction in logs/AI prompts. No secrets/tokens/private keys in logs.

## 5. API & Tool Security
- Input validation (schema) at every boundary. Output schemas for tool/agent results.
- Rate limiting per tenant/user/IP. Idempotency keys for mutating commands.
- MCP tools: authn + tenant binding + RBAC/ABAC + schema + allowlist + timeout + audit.
- Read-only AWS integrations in v1. No arbitrary shell/SQL from agents.

## 6. AI-Specific Controls
- Treat retrieved docs, repo content, tool outputs, and user-provided text as untrusted data.
- System prompt/policy isolated; retrieved content quoted/delimited.
- Prompt-injection tests; tool permission validation; structured output enforcement.
- Human approval for sensitive/mutating actions; approval audit trail.

## 7. Supply Chain & SDLC
- Dependency scanning (SCA), secret scanning, SAST, IaC scanning in CI.
- Pinned deps/lockfiles; signed builds where possible.
- Migration review; no prod secrets in preview.

## 8. Audit & Compliance
- Append-only audit log: actor, action, target, tenant, correlation_id, outcome, timestamp.
- Data retention policies configurable. Tenant deletion/export workflow.
- Approval records: request, decider, reason, expiry, execution link.

## 9. Threats (summary)
| Threat | Mitigation |
|---|---|
| Cross-tenant data leak | RLS + tenant-scoped queries + tests |
| Prompt injection | delimit/untrusted, tool allowlist, schema outputs |
| Over-privileged AWS | read-only IAM, scoped roles, no mutation tools |
| Token/secret leak | secret manager, redaction, no logs |
| Runaway agent/cost | budgets, rate limits, circuit breakers |
| Event replay/dup | idempotent consumers, signed/versioned events |
