from worker.agents.supervisor import SupervisorAgent


def test_golden_cost_spike_with_deploy() -> None:
    """Golden deterministic scenario: spike + deploy => correlated (not proven)."""
    result = SupervisorAgent().run(
        investigation_id="golden-1",
        tenant_id="t1",
        context={
            "cost_signals": [{"service": "AmazonEC2", "delta": 500.0, "delta_pct": 50.0}],
            "deployments": [{"id": "dep-42", "service": "api"}],
        },
    )
    assert result["final_conclusion"]["causal_claim"] == "correlated_or_suspected_not_proven"
    assert result["final_conclusion"]["confidence"] >= 0.5
    rca = next(r for r in result["task_results"] if r["agent_type"] == "RCA")
    assert rca["evidence_references"][0]["ref"] == "dep-42"


def test_golden_cost_spike_without_evidence() -> None:
    result = SupervisorAgent().run(
        investigation_id="golden-2",
        tenant_id="t1",
        context={"cost_signals": [{"service": "AmazonEC2", "delta": 500.0, "delta_pct": 50.0}]},
    )
    assert result["final_conclusion"]["confidence"] < 0.5
    assert "without correlated" in result["final_conclusion"]["summary"].lower()
