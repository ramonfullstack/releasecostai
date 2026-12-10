from worker.workflows.investigation import InvestigationWorkflow


def test_workflow_runs_end_to_end_deterministic() -> None:
    wf = InvestigationWorkflow()
    result = wf.run(
        investigation_id="inv-1",
        tenant_id="t1",
        context={
            "cost_signals": [{"service": "AmazonEC2", "delta": 400.0, "delta_pct": 40.0}],
            "deployments": [{"id": "dep-1", "service": "api"}],
        },
    )
    assert result["status"] == "COMPLETED"
    assert [s["name"] for s in result["steps"]] == ["validate_input", "run_agents", "generate_summary"]
    assert result["safety"]["mode"] == "read-only"
    assert result["safety"]["causal_claim"] == "correlated_or_suspected_not_proven"
    assert result["summary"].startswith("MOCK_SUMMARY:")
