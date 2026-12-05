from src.services.report_service import summarize_export


def test_pandas_summary_empty():
    summary = summarize_export([])
    assert summary["row_count"] == 0


def test_pandas_summary_counts():
    summary = summarize_export(
        [
            {"status": "audited", "risk_score": 10, "is_flagged": 0, "highest_severity": None},
            {"status": "audited", "risk_score": 90, "is_flagged": 1, "highest_severity": "CRITICAL"},
            {"status": "failed", "risk_score": None, "is_flagged": 1, "highest_severity": None},
        ]
    )
    assert summary["row_count"] == 3
    assert summary["status_counts"]["audited"] == 2
    assert summary["mean_risk_score"] == 50.0
