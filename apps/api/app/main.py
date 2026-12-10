from fastapi import FastAPI

from app.modules.audit.routes import router as audit_router
from app.modules.integrations.routes import router as integrations_router
from app.modules.investigations.routes import router as investigations_router
from app.modules.organizations.routes import router as organizations_router

app = FastAPI(
    title="ReleaseCost AI API",
    version="0.1.0",
    description="Evidence-based cloud cost and operational investigations.",
)

app.include_router(organizations_router)
app.include_router(integrations_router)
app.include_router(investigations_router)
app.include_router(audit_router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "releasecostai-api"}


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
