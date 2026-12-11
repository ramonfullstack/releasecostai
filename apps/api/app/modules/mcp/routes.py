from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.core.security import ActorContext, get_actor, require_role
from app.modules.audit.service import audit_log
from app.modules.mcp.tools import (
    ApprovalRequired,
    ToolInputError,
    ToolPermissionError,
    call_tool,
    list_tool_specs,
)

router = APIRouter(prefix="/v1/mcp", tags=["mcp"])
ActorDep = Annotated[ActorContext, Depends(get_actor)]


class CallToolRequest(BaseModel):
    tool: str = Field(min_length=1)
    arguments: dict[str, Any] = Field(default_factory=dict)


@router.get("/tools")
def list_tools(actor: ActorDep) -> dict:
    require_role(actor, {"OWNER", "ADMIN", "FINOPS", "ENGINEER", "AUDITOR", "VIEWER"})
    return {"tenant_id": actor.tenant_id, "mode": "read-only", "tools": list_tool_specs()}


@router.post("/call")
def call_tool_endpoint(body: CallToolRequest, actor: ActorDep) -> dict:
    require_role(actor, {"OWNER", "ADMIN", "FINOPS", "ENGINEER", "AUDITOR", "VIEWER"})

    def record(outcome: str) -> None:
        audit_log.record(
            tenant_id=actor.tenant_id,
            actor_id=actor.actor_id,
            action="mcp.tool.call",
            target_type="mcp_tool",
            target_id=body.tool,
            outcome=outcome,
        )

    try:
        result = call_tool(actor, tool=body.tool, arguments=body.arguments)
    except LookupError:
        record("not_found")
        raise HTTPException(status_code=404, detail="unknown tool") from None
    except ApprovalRequired as exc:
        record("approval_required")
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ToolPermissionError as exc:
        record("forbidden")
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ToolInputError as exc:
        record("invalid_input")
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except HTTPException:
        record("forbidden")
        raise

    record("ok")
    return {"tool": body.tool, "result": result}
