from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.core.security import ActorContext, get_actor, require_role

router = APIRouter(prefix="/v1/recommendations", tags=["recommendations"])
ActorDep = Annotated[ActorContext, Depends(get_actor)]


class RecommendationPreviewRequest(BaseModel):
    service: str
    monthly_spend: float


@router.post("/preview")
def preview_recommendation(body: RecommendationPreviewRequest, actor: ActorDep) -> dict:
    require_role(actor, {"OWNER", "ADMIN", "FINOPS", "ENGINEER"})
    # Deterministic heuristic placeholder (no LLM, no autonomous action).
    est_savings = round(body.monthly_spend * 0.15, 2)
    return {
        "tenant_id": actor.tenant_id,
        "service": body.service,
        "type": "COST",
        "action": f"Review rightsizing and idle resources for {body.service}",
        "expected_monthly_savings": {"amount": str(est_savings), "currency": "USD"},
        "confidence": 0.4,
        "requires_human_approval": True,
        "mode": "read-only",
    }
