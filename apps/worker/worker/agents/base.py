from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass(frozen=True)
class AgentTask:
    task_id: str
    investigation_id: str
    tenant_id: str
    agent_type: str
    objective: str
    input_context: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class AgentResult:
    task_id: str
    agent_type: str
    findings: list[dict[str, Any]]
    evidence_references: list[dict[str, Any]]
    confidence: float
    limitations: list[str]
    recommendations: list[dict[str, Any]]


class Agent(Protocol):
    agent_type: str

    def run(self, task: AgentTask) -> AgentResult: ...
