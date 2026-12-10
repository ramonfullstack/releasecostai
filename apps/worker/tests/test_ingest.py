from pathlib import Path

from worker.ingestion.cur_ingest import aggregate_by_service, ingest_cur_csv


def test_ingest_is_tenant_scoped_and_idempotent(tmp_path: Path) -> None:
    csv = tmp_path / "cur.csv"
    csv.write_text(
        "tenant_id,account_id,service,billing_period,amount,currency\n"
        "t1,a1,AmazonEC2,2026-10,120.50,USD\n"
        "t1,a1,AmazonEC2,2026-10,120.50,USD\n"  # duplicate
        "t2,a2,AmazonS3,2026-10,9.99,USD\n"       # other tenant
        "t1,a1,AmazonS3,2026-10,30.00,USD\n"
    )
    records = ingest_cur_csv(csv, tenant_id="t1")
    assert len(records) == 2
    assert all(r.tenant_id == "t1" for r in records)
    agg = aggregate_by_service(records)
    assert str(agg["AmazonEC2"]) == "120.50"
    assert str(agg["AmazonS3"]) == "30.00"
