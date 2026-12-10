from __future__ import annotations

from dataclasses import dataclass

from worker.agents.base import AgentResult, AgentTask
from worker.agents.specialists import (
    FinOpsAgent,
    GitHubAgent,
    InfrastructureAgent,
    ObservabilityAgent,
    OptimizationAgent,
    ReportingAgent,
    RootCauseAgent,
    SecurityAgent,
)


@dataclass
class InvestigationPlan:
    investigation_id: str
    tasks: list[AgentTask]


class SupervisorAgent:
    agent_type = "SUPERVISOR"

    def __init__(self) -> None:
        self.agents = {
            "FINOPS": FinOpsAgent(),
            "INFRASTRUCTURE": InfrastructureAgent(),
            "GITHUB": GitHubAgent(),
            "OBSERVABILITY": ObservabilityAgent(),
            "SECURITY": SecurityAgent(),
            "RCA": RootCauseAgent(),
            "OPTIMIZATION": OptimizationAgent(),
            "REPORTING": ReportingAgent(),
        }

    def plan(self, *, investigation_id: str, tenant_id: str, context: dict) -> InvestigationPlan:
        def t(agent_type: str, objective: str, input_context: dict) -> AgentTask:
            return AgentTask(
                task_id=f"{investigation_id}-{agent_type.lower()}",
                investigation_id=investigation_id,
                tenant_id=tenant_id,
                agent_type=agent_type,
                objective=objective,
                input_context=input_context,
            )

        tasks = [
            t("FINOPS", "Analyze cost deltas", {"cost_signals": context.get("cost_signals", [])}),
            t("INFRASTRUCTURE", "Analyze infra changes", {"infra_changes": context.get("infra_changes", [])}),
            t("GITHUB", "Analyze deployments", {"deployments": context.get("deployments", [])}),
            t("OBSERVABILITY", "Analyze incidents/signals", {"incidents": context.get("incidents", [])}),
            t("SECURITY", "Assess security risk signals", {"security_risks": context.get("security_risks", [])}),
            t("RCA", "Correlate evidence", {
                "cost_findings": context.get("cost_signals", []),
                "deployments": context.get("deployments", []),
                "incidents": context.get("incidents", []),
            }),
            t("OPTIMIZATION", "Suggest safe optimizations", {"cost_signals": context.get("cost_signals", [])}),
        ]
        # Reporting runs last with conclusion context.
        return InvestigationPlan(investigation_id=investigation_id, tasks=tasks)

    def run(self, *, investigation_id: str, tenant_id: str, context: dict) -> dict:
        plan = self.plan(investigation_id=investigation_id, tenant_id=tenant_id, context=context)
        results: list[AgentResult] = []
        conclusion = {"summary": "Insufficient evidence", "confidence": 0.2, "causal_claim": "correlated_or_suspected_not_proven"}
        for task in plan.tasks:
            agent = self.agents.get(task.agent_type)
            if not agent:
                raise ValueError(f"unsupported agent type: {task.agent_type}")
            result = agent.run(task)
            results.append(result)
            if task.agent_type == "RCA" and result.findings:
                conclusion = {
                    "summary": result.findings[0].get("hypothesis", conclusion["summary"]),
                    "confidence": result.confidence,
                    "causal_claim": "correlated_or_suspected_not_proven",
                }
        # reporting
        reporting = self.agents["REPORTING"].run(
            AgentTask(
                task_id=f"{investigation_id}-reporting",
                investigation_id=investigation_id,
                tenant_id=tenant_id,
                agent_type="REPORTING",
                objective="Generate report summary",
                input_context={"conclusion": conclusion},
            )
        )
        results.append(reporting)

        return {
            "investigation_id": investigation_id,
            "tenant_id": tenant_id,
            "status": "COMPLETED",
            "task_results": [r.__dict__ for r in results],
            "final_conclusion": conclusion,
        }
