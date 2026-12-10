from fastapi import FastAPI

app = FastAPI(
    title="ReleaseCost AI API",
    version="0.1.0",
    description="Evidence-based cloud cost and operational investigations.",
)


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
