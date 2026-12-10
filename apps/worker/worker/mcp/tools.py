from __future__ import annotations

from typing import Any

from worker.anomaly.detector import detect_zscore
from worker.mcp.server import MCPToolServer, Tool


def build_default_server() -> MCPToolServer:
    server = MCPToolServer()

    def get_cloud_costs(payload: dict[str, Any]) -> dict[str, Any]:
        # Placeholder: real impl queries curated cost tables/Athena. Tenant is required.
        tenant_id = payload["tenant_id"]
        return {"tenant_id": tenant_id, "items": payload.get("items", []), "source": "fixture"}

    def analyze_cost_anomalies(payload: dict[str, Any]) -> dict[str, Any]:
        values = [float(v) for v in payload.get("baseline", [])]
        current = float(payload.get("current", 0))
        r = detect_zscore(values, current)
        return {
            "is_anomaly": r.is_anomaly,
            "z_score": r.z_score,
            "confidence": r.confidence,
            "baseline_mean": r.baseline_mean,
        }

    def create_investigation(payload: dict[str, Any]) -> dict[str, Any]:
        # write-capable tool (gated)
        return {"investigation_id": payload.get("investigation_id", "pending"), "status": "REQUESTED"}

    server.register(Tool("get_cloud_costs", "Get cloud costs (tenant scoped)", True, get_cloud_costs))
    server.register(Tool("analyze_cost_anomalies", "Detect cost anomalies statistically", True, analyze_cost_anomalies))
    server.register(Tool("create_investigation", "Create investigation record", False, create_investigation))
    return server
