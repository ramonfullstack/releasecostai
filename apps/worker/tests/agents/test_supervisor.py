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
    assert len(result["task_results"]) == 2
    assert result["task_results"][0]["agent_type"] == "FINOPS"
    assert result["task_results"][1]["agent_type"] == "RCA"
    assert result["final_conclusion"]["causal_claim"] == "correlated_or_suspected_not_proven"
