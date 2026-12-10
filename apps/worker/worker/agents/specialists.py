from __future__ import annotations

from worker.agents.base import AgentResult, AgentTask


class FinOpsAgent:
    agent_type = "FINOPS"

    def run(self, task: AgentTask) -> AgentResult:
        signals = task.input_context.get("cost_signals", [])
        top = max(signals, key=lambda s: s.get("delta", 0), default=None)
        findings = []
        if top:
            findings.append(
                {
                    "summary": f"Top cost delta driver: {top.get('service')}",
                    "delta": top.get("delta"),
                    "delta_pct": top.get("delta_pct"),
                }
            )
        return AgentResult(
            task_id=task.task_id,
            agent_type=self.agent_type,
            findings=findings,
            evidence_references=[{"type": "cost_signal", "ref": "input_context.cost_signals"}],
            confidence=0.6 if top else 0.1,
            limitations=["Uses provided aggregates only; no live AWS call."],
            recommendations=[],
        )


class RootCauseAgent:
    agent_type = "RCA"

    def run(self, task: AgentTask) -> AgentResult:
        cost = task.input_context.get("cost_findings", [])
        deploys = task.input_context.get("deployments", [])
        hypothesis = "Insufficient evidence"
        confidence = 0.2
        evidence = []
        if cost and deploys:
            hypothesis = "Cost increase is temporally correlated with a deployment window"
            confidence = 0.55
            evidence = [{"type": "deployment", "ref": deploys[0].get("id", "unknown")}]
        elif cost:
            hypothesis = "Cost increase detected without correlated deployment evidence"
            confidence = 0.35
        return AgentResult(
            task_id=task.task_id,
            agent_type=self.agent_type,
            findings=[{"hypothesis": hypothesis, "causal_claim": "correlated_or_suspected_not_proven"}],
            evidence_references=evidence,
            confidence=confidence,
            limitations=["Correlation is not causation; missing telemetry may reduce confidence."],
            recommendations=[{"action": "Collect deployment + infra diff for the anomaly window", "requires_human_approval": False}],
        )
