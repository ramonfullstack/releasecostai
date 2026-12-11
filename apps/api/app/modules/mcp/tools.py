"""Executable MCP-style tool registry for the API tier.

Read-only tools run directly against tenant-scoped stores. Write-capable tools
are refused unless the caller presents an approved human approval gate whose
`target_ref` matches the tool's action. Every invocation is audited by the route.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from app.core.outbox import outbox
from app.core.security import ActorContext, require_role
from app.modules.approvals.service import approval_store
from app.modules.costs.anomaly import detect_cost_anomalies
from app.modules.costs.service import cost_store
from app.modules.investigations.service import investigation_store


class ToolInputError(ValueError):
    pass


class ToolPermissionError(PermissionError):
    pass


class ApprovalRequired(PermissionError):
    pass


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    read_only: bool
    handler: Callable[[ActorContext, dict[str, Any]], dict[str, Any]]


def _get_cloud_costs(actor: ActorContext, args: dict[str, Any]) -> dict[str, Any]:
    period = args.get("billing_period")
    if period is not None and not isinstance(period, str):
        raise ToolInputError("billing_period must be a string")
    return cost_store.summary(tenant_id=actor.tenant_id, billing_period=period)


def _analyze_cost_anomalies(actor: ActorContext, args: dict[str, Any]) -> dict[str, Any]:
    signals = args.get("signals")
    if not isinstance(signals, list) or not signals:
        raise ToolInputError("signals must be a non-empty list")
    threshold = float(args.get("threshold", 2.0))
    results = detect_cost_anomalies(signals, threshold=threshold)
    anomalies = [r.__dict__ for r in results if r.is_anomaly]
    for a in anomalies:
        outbox.add(
            tenant_id=actor.tenant_id,
            event_type="CostAnomalyDetected",
            payload={"service": a["service"], "z_score": a["z_score"], "confidence": a["confidence"]},
        )
    return {"items": [r.__dict__ for r in results], "anomaly_count": len(anomalies)}


def _retrieve_investigation(actor: ActorContext, args: dict[str, Any]) -> dict[str, Any]:
    inv_id = args.get("investigation_id")
    if not isinstance(inv_id, str) or not inv_id:
        raise ToolInputError("investigation_id is required")
    inv = investigation_store.get(inv_id, tenant_id=actor.tenant_id)
    if inv is None:
        raise LookupError("investigation not found")
    return inv.__dict__


def _create_investigation(actor: ActorContext, args: dict[str, Any]) -> dict[str, Any]:
    approval_id = args.get("approval_id")
    objective = args.get("objective")
    if not isinstance(objective, str) or not objective.strip():
        raise ToolInputError("objective is required")
    if not isinstance(approval_id, str) or not approval_id:
        raise ApprovalRequired("approval_id is required for write tools")

    approval = approval_store.get(approval_id, tenant_id=actor.tenant_id)
    if approval is None:
        raise ApprovalRequired("approval not found")
    if approval.status != "APPROVED":
        raise ApprovalRequired("approval is not approved")
    if approval.target_ref != "mcp.create_investigation":
        raise ApprovalRequired("approval does not cover this tool")

    inv = investigation_store.create(
        tenant_id=actor.tenant_id, objective=objective, trigger="mcp"
    )
    outbox.add(
        tenant_id=actor.tenant_id,
        event_type="InvestigationRequested",
        payload={"investigation_id": inv.id, "trigger": inv.trigger, "objective": inv.objective},
    )
    return inv.__dict__


TOOLS: dict[str, ToolSpec] = {
    t.name: t
    for t in [
        ToolSpec(
            "get_cloud_costs",
            "Get aggregated cloud costs for the tenant (optionally by billing period).",
            True,
            _get_cloud_costs,
        ),
        ToolSpec(
            "analyze_cost_anomalies",
            "Detect statistical cost anomalies from baseline/current signals.",
            True,
            _analyze_cost_anomalies,
        ),
        ToolSpec(
            "retrieve_investigation",
            "Retrieve one tenant-scoped investigation with evidence.",
            True,
            _retrieve_investigation,
        ),
        ToolSpec(
            "create_investigation",
            "Create an investigation. Requires an approved human approval gate.",
            False,
            _create_investigation,
        ),
    ]
}


def list_tool_specs() -> list[dict[str, Any]]:
    return [
        {"name": t.name, "description": t.description, "read_only": t.read_only}
        for t in TOOLS.values()
    ]


def call_tool(actor: ActorContext, *, tool: str, arguments: dict[str, Any]) -> dict[str, Any]:
    spec = TOOLS.get(tool)
    if spec is None:
        raise LookupError(tool)
    if not spec.read_only:
        require_role(actor, {"OWNER", "ADMIN", "FINOPS", "ENGINEER"})
    return spec.handler(actor, arguments)
