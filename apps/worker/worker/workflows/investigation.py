from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from worker.agents.supervisor import SupervisorAgent
from worker.llm.provider import LLMProvider, MockProvider


@dataclass(frozen=True)
class WorkflowStep:
    name: str
    status: str
    detail: dict[str, Any]


class InvestigationWorkflow:
    """Durable-workflow-shaped skeleton.

    State is explicit and stepwise so it can be persisted/resumed by a real
    workflow engine (Vercel Workflow/queue+DB) in a later phase.
    """

    def __init__(self, llm: LLMProvider | None = None) -> None:
        self.supervisor = SupervisorAgent()
        self.llm = llm or MockProvider()

    def run(self, *, investigation_id: str, tenant_id: str, context: dict) -> dict:
        steps: list[WorkflowStep] = []
        steps.append(WorkflowStep("validate_input", "SUCCEEDED", {"tenant_id": tenant_id}))

        agent_result = self.supervisor.run(
            investigation_id=investigation_id, tenant_id=tenant_id, context=context
        )
        steps.append(WorkflowStep("run_agents", "SUCCEEDED", {"task_count": len(agent_result["task_results"])}))

        summary_prompt = f"Summarize investigation {investigation_id}: {agent_result['final_conclusion']}"
        llm = self.llm.generate(summary_prompt)
        steps.append(WorkflowStep("generate_summary", "SUCCEEDED", {"provider": llm.provider, "model": llm.model}))

        return {
            "investigation_id": investigation_id,
            "tenant_id": tenant_id,
            "status": "COMPLETED",
            "steps": [s.__dict__ for s in steps],
            "agent_result": agent_result,
            "summary": llm.content,
            "safety": {
                "mode": "read-only",
                "causal_claim": "correlated_or_suspected_not_proven",
                "requires_human_approval_for_mutations": True,
            },
        }
