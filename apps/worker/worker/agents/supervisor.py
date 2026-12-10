from __future__ import annotations

from dataclasses import dataclass

from worker.agents.base import AgentResult, AgentTask
from worker.agents.specialists import FinOpsAgent, RootCauseAgent


@dataclass
class InvestigationPlan:
    investigation_id: str
    tasks: list[AgentTask]


class SupervisorAgent:
    agent_type = "SUPERVISOR"

    def __init__(self) -> None:
        self.finops = FinOpsAgent()
        self.rca = RootCauseAgent()

    def plan(self, *, investigation_id: str, tenant_id: str, context: dict) -> InvestigationPlan:
        tasks = [
            AgentTask(
                task_id=f"{investigation_id}-finops",
                investigation_id=investigation_id,
                tenant_id=tenant_id,
                agent_type="FINOPS",
                objective="Analyze cost deltas",
                input_context={"cost_signals": context.get("cost_signals", [])},
            ),
            AgentTask(
                task_id=f"{investigation_id}-rca",
                investigation_id=investigation_id,
                tenant_id=tenant_id,
                agent_type="RCA",
                objective="Correlate cost and deployment evidence",
                input_context={
                    "cost_findings": context.get("cost_signals", []),
                    "deployments": context.get("deployments", []),
                },
            ),
        ]
        return InvestigationPlan(investigation_id=investigation_id, tasks=tasks)

    def run(self, *, investigation_id: str, tenant_id: str, context: dict) -> dict:
        plan = self.plan(investigation_id=investigation_id, tenant_id=tenant_id, context=context)
        results: list[AgentResult] = []
        for task in plan.tasks:
            if task.agent_type == "FINOPS":
                results.append(self.finops.run(task))
            elif task.agent_type == "RCA":
                results.append(self.rca.run(task))
            else:
                raise ValueError(f"unsupported agent type: {task.agent_type}")
        return {
            "investigation_id": investigation_id,
            "tenant_id": tenant_id,
            "status": "COMPLETED",
            "task_results": [r.__dict__ for r in results],
            "final_conclusion": {
                "summary": results[-1].findings[0]["hypothesis"] if results else "No result",
                "confidence": results[-1].confidence if results else 0.0,
                "causal_claim": "correlated_or_suspected_not_proven",
            },
        }
