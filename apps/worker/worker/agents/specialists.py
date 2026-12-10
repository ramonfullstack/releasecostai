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


class InfrastructureAgent:
    agent_type = "INFRASTRUCTURE"

    def run(self, task: AgentTask) -> AgentResult:
        changes = task.input_context.get("infra_changes", [])
        findings = [{"summary": f"Infra changes observed: {len(changes)}", "changes": changes[:5]}]
        return AgentResult(
            task_id=task.task_id,
            agent_type=self.agent_type,
            findings=findings,
            evidence_references=[{"type": "infra_change", "ref": c.get("id", "unknown")} for c in changes[:5]],
            confidence=0.5 if changes else 0.1,
            limitations=["No live Terraform/CloudTrail integration; uses provided context only."],
            recommendations=[],
        )


class GitHubAgent:
    agent_type = "GITHUB"

    def run(self, task: AgentTask) -> AgentResult:
        deployments = task.input_context.get("deployments", [])
        findings = [{"summary": f"Deployments observed: {len(deployments)}", "deployments": deployments[:5]}]
        return AgentResult(
            task_id=task.task_id,
            agent_type=self.agent_type,
            findings=findings,
            evidence_references=[{"type": "deployment", "ref": d.get("id", "unknown")} for d in deployments[:5]],
            confidence=0.5 if deployments else 0.1,
            limitations=["No live GitHub integration; uses provided context only."],
            recommendations=[],
        )


class ObservabilityAgent:
    agent_type = "OBSERVABILITY"

    def run(self, task: AgentTask) -> AgentResult:
        incidents = task.input_context.get("incidents", [])
        findings = [{"summary": f"Incidents/signals observed: {len(incidents)}", "incidents": incidents[:5]}]
        return AgentResult(
            task_id=task.task_id,
            agent_type=self.agent_type,
            findings=findings,
            evidence_references=[{"type": "incident", "ref": i.get("id", "unknown")} for i in incidents[:5]],
            confidence=0.5 if incidents else 0.1,
            limitations=["No live metrics backend; uses provided context only."],
            recommendations=[],
        )


class SecurityAgent:
    agent_type = "SECURITY"

    def run(self, task: AgentTask) -> AgentResult:
        risks = task.input_context.get("security_risks", [])
        return AgentResult(
            task_id=task.task_id,
            agent_type=self.agent_type,
            findings=[{"summary": f"Security risks observed: {len(risks)}", "risks": risks[:5]}],
            evidence_references=[{"type": "security_risk", "ref": r.get("id", "unknown")} for r in risks[:5]],
            confidence=0.5 if risks else 0.1,
            limitations=["No live IAM/config scan; read-only assessment only."],
            recommendations=[],
        )


class OptimizationAgent:
    agent_type = "OPTIMIZATION"

    def run(self, task: AgentTask) -> AgentResult:
        signals = task.input_context.get("cost_signals", [])
        recs = []
        for s in signals[:3]:
            if s.get("delta", 0) > 0:
                recs.append(
                    {
                        "action": f"Review rightsizing/idle resources for {s.get('service')}",
                        "expected_impact": {"delta": s.get("delta")},
                        "risk": "low",
                        "requires_human_approval": True,
                    }
                )
        return AgentResult(
            task_id=task.task_id,
            agent_type=self.agent_type,
            findings=[{"summary": f"Optimization candidates: {len(recs)}"}],
            evidence_references=[{"type": "cost_signal", "ref": "input_context.cost_signals"}] if signals else [],
            confidence=0.4 if recs else 0.1,
            limitations=["Heuristic recommendations only; no autonomous changes."],
            recommendations=recs,
        )


class ReportingAgent:
    agent_type = "REPORTING"

    def run(self, task: AgentTask) -> AgentResult:
        conclusion = task.input_context.get("conclusion", {})
        return AgentResult(
            task_id=task.task_id,
            agent_type=self.agent_type,
            findings=[{"summary": "Report prepared", "conclusion": conclusion}],
            evidence_references=[],
            confidence=float(conclusion.get("confidence", 0.2)),
            limitations=["Report based on provided evidence only."],
            recommendations=[],
        )


class RootCauseAgent:
    agent_type = "RCA"

    def run(self, task: AgentTask) -> AgentResult:
        cost = task.input_context.get("cost_findings", [])
        deploys = task.input_context.get("deployments", [])
        incidents = task.input_context.get("incidents", [])
        hypothesis = "Insufficient evidence"
        confidence = 0.2
        evidence = []
        if cost and deploys:
            hypothesis = "Cost increase is temporally correlated with a deployment window"
            confidence = 0.55
            evidence = [{"type": "deployment", "ref": deploys[0].get("id", "unknown")}]
        elif cost and incidents:
            hypothesis = "Cost increase is temporally correlated with an incident window"
            confidence = 0.45
            evidence = [{"type": "incident", "ref": incidents[0].get("id", "unknown")}]
        elif cost:
            hypothesis = "Cost increase detected without correlated deployment/incident evidence"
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
