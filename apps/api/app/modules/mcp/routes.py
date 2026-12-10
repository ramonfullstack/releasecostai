from typing import Annotated

from fastapi import APIRouter, Depends

from app.core.security import ActorContext, get_actor, require_role

router = APIRouter(prefix="/v1/mcp", tags=["mcp"])
ActorDep = Annotated[ActorContext, Depends(get_actor)]

TOOLS = [
    {"name": "get_cloud_costs", "group": "cloud-cost", "read_only": True},
    {"name": "compare_cost_periods", "group": "cloud-cost", "read_only": True},
    {"name": "analyze_cost_anomalies", "group": "cloud-cost", "read_only": True},
    {"name": "forecast_cloud_spending", "group": "cloud-cost", "read_only": True},
    {"name": "get_resource_inventory", "group": "infrastructure", "read_only": True},
    {"name": "analyze_terraform_changes", "group": "infrastructure", "read_only": True},
    {"name": "inspect_resource_configuration", "group": "infrastructure", "read_only": True},
    {"name": "list_recent_commits", "group": "github", "read_only": True},
    {"name": "analyze_pull_request", "group": "github", "read_only": True},
    {"name": "get_deployment_history", "group": "github", "read_only": True},
    {"name": "query_performance_metrics", "group": "observability", "read_only": True},
    {"name": "analyze_incident", "group": "observability", "read_only": True},
    {"name": "compare_performance_periods", "group": "observability", "read_only": True},
    {"name": "create_investigation", "group": "investigation", "read_only": False},
    {"name": "retrieve_investigation", "group": "investigation", "read_only": True},
    {"name": "collect_evidence", "group": "investigation", "read_only": True},
    {"name": "generate_investigation_report", "group": "investigation", "read_only": True},
]


@router.get("/tools")
def list_tools(actor: ActorDep) -> dict:
    require_role(actor, {"OWNER", "ADMIN", "FINOPS", "ENGINEER", "AUDITOR", "VIEWER"})
    return {"tenant_id": actor.tenant_id, "mode": "read-only", "tools": TOOLS}
