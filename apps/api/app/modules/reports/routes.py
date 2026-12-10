from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.core.security import ActorContext, get_actor, require_role

router = APIRouter(prefix="/v1/reports", tags=["reports"])
ActorDep = Annotated[ActorContext, Depends(get_actor)]


class ReportPreviewRequest(BaseModel):
    investigation_id: str
    summary: str


@router.post("/preview")
def preview_report(body: ReportPreviewRequest, actor: ActorDep) -> dict:
    require_role(actor, {"OWNER", "ADMIN", "FINOPS", "ENGINEER", "AUDITOR"})
    return {
        "tenant_id": actor.tenant_id,
        "investigation_id": body.investigation_id,
        "format": "markdown",
        "content": (
            f"# Investigation Report\n\n"
            f"- Investigation: {body.investigation_id}\n"
            f"- Summary: {body.summary}\n"
            f"- Causation: not proven (correlation/evidence-based hypothesis only)\n"
        ),
    }
