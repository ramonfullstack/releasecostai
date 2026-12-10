from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.core.security import ActorContext, get_actor, require_role
from app.modules.analysis.service import CostSignal, summarize_cost_signals

router = APIRouter(prefix="/v1/analysis", tags=["analysis"])
ActorDep = Annotated[ActorContext, Depends(get_actor)]


class SignalIn(BaseModel):
    service: str
    baseline: float
    current: float


class AnalyzeCostsRequest(BaseModel):
    signals: list[SignalIn]


@router.post("/costs")
def analyze_costs(body: AnalyzeCostsRequest, actor: ActorDep) -> dict:
    require_role(actor, {"OWNER", "ADMIN", "FINOPS", "ENGINEER", "VIEWER"})
    summary = summarize_cost_signals(
        [CostSignal(service=s.service, baseline=s.baseline, current=s.current) for s in body.signals]
    )
    return {"tenant_id": actor.tenant_id, **summary, "mode": "read-only"}
