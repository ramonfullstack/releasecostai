from worker.agents.supervisor import SupervisorAgent


def test_supervisor_runs_deterministic_plan() -> None:
    sup = SupervisorAgent()
    result = sup.run(
        investigation_id="inv-1",
        tenant_id="t1",
        context={
            "cost_signals": [{"service": "AmazonEC2", "delta": 400.0, "delta_pct": 40.0}],
            "deployments": [{"id": "dep-1", "service": "api"}],
        },
    )
    assert result["status"] == "COMPLETED"
    types = [r["agent_type"] for r in result["task_results"]]
    assert types == [
        "FINOPS",
        "INFRASTRUCTURE",
        "GITHUB",
        "OBSERVABILITY",
        "SECURITY",
        "RCA",
        "OPTIMIZATION",
        "REPORTING",
    ]
    assert result["final_conclusion"]["causal_claim"] == "correlated_or_suspected_not_proven"
    optimization = result["task_results"][-2]
    assert optimization["agent_type"] == "OPTIMIZATION"
    assert optimization["recommendations"][0]["requires_human_approval"] is True
