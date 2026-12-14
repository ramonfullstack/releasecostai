from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse

from app.core.config import settings
from app.core.observability import (
    observe_request,
    render_metrics,
    set_correlation_id,
    timer,
)
from app.modules.analysis.routes import router as analysis_router
from app.modules.approvals.routes import router as approvals_router
from app.modules.audit.routes import router as audit_router
from app.modules.billing.routes import router as billing_router
from app.modules.costs.routes import router as costs_router
from app.modules.events.routes import router as events_router
from app.modules.graph.routes import router as graph_router
from app.modules.integrations.routes import router as integrations_router
from app.modules.investigations.routes import router as investigations_router
from app.modules.knowledge.routes import router as knowledge_router
from app.modules.mcp.routes import router as mcp_router
from app.modules.organizations.routes import router as organizations_router
from app.modules.recommendations.routes import router as recommendations_router
from app.modules.reports.routes import router as reports_router
from app.modules.status import router as status_router

if settings.auth_mode not in {"header", "oidc", "supabase"}:
    raise RuntimeError(f"unsupported AUTH_MODE: {settings.auth_mode}")
if settings.auth_mode == "header" and settings.app_env == "production":
    raise RuntimeError("AUTH_MODE=header is not allowed when APP_ENV=production")
if settings.auth_mode in {"oidc", "supabase"} and not settings.oidc_jwks_url:
    raise RuntimeError("OIDC_JWKS_URL is required for JWT authentication")
if settings.auth_mode == "supabase" and not settings.oidc_issuer:
    raise RuntimeError("OIDC_ISSUER is required when AUTH_MODE=supabase")
if settings.auth_mode == "supabase" and settings.repository_mode != "postgres":
    raise RuntimeError("REPOSITORY_MODE=postgres is required when AUTH_MODE=supabase")
if settings.app_env == "production" and settings.repository_mode != "postgres":
    raise RuntimeError("REPOSITORY_MODE=postgres is required in production")
if settings.app_env == "production" and "localhost" in settings.app_database_url:
    raise RuntimeError("APP_DATABASE_URL must point to the hosted Postgres database in production")

cors_origins = settings.cors_origins()
if settings.app_env == "production" and "*" in cors_origins:
    raise RuntimeError("CORS_ALLOW_ORIGINS must list explicit origins in production")


app = FastAPI(
    title="ReleaseCost AI API",
    version="0.1.0",
    description="Evidence-based cloud cost and operational investigations.",
)

# The web dashboard runs on a different origin (Vercel / localhost:3000), so the
# browser needs CORS preflight. Credentials are not used: auth travels in the
# Authorization header (prod) or dev headers.
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Correlation-Id"],
    allow_credentials=False,
    max_age=600,
)


@app.middleware("http")
async def correlation_middleware(request: Request, call_next):
    cid = set_correlation_id(request.headers.get("X-Correlation-Id"))
    started = timer()
    status = 500
    try:
        response = await call_next(request)
        status = response.status_code
        response.headers["X-Correlation-Id"] = cid
        return response
    finally:
        route = request.scope.get("route")
        path = getattr(route, "path", None) or request.url.path
        observe_request(request.method, path, status, timer() - started)

app.include_router(status_router)
app.include_router(organizations_router)
app.include_router(integrations_router)
app.include_router(costs_router)
app.include_router(investigations_router)
app.include_router(knowledge_router)
app.include_router(analysis_router)
app.include_router(recommendations_router)
app.include_router(reports_router)
app.include_router(approvals_router)
app.include_router(mcp_router)
app.include_router(events_router)
app.include_router(graph_router)
app.include_router(billing_router)
app.include_router(audit_router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "releasecostai-api"}


@app.get("/metrics", response_class=PlainTextResponse, include_in_schema=False)
def metrics() -> str:
    # Internal scrape endpoint. Restrict at the ingress in production; it is not
    # tenant data, but it exposes traffic shape.
    return render_metrics()


@app.get("/v1/meta")
def meta() -> dict[str, object]:
    return {
        "service": "releasecostai-api",
        "version": "0.1.0",
        "mode": "read-only",
        "modules": [
            "identity-access",
            "organization-management",
            "cloud-cost-management",
            "financial-intelligence",
            "infrastructure-intelligence",
            "engineering-intelligence",
            "observability",
            "ai-investigation",
            "ai-agent-management",
            "recommendations",
            "reporting",
            "billing-subscription",
            "integration-management",
            "audit-compliance",
        ],
    }
