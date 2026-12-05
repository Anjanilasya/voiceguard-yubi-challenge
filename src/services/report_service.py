"""Pandas-backed analytics helpers for exports and dashboard summaries."""

from __future__ import annotations

import pandas as pd


def summarize_export(rows: list[dict]) -> dict:
    if not rows:
        return {
            "row_count": 0,
            "mean_risk_score": None,
            "flagged_rate": None,
            "status_counts": {},
        }
    frame = pd.DataFrame(rows)
    flagged = pd.to_numeric(frame.get("is_flagged"), errors="coerce").fillna(0)
    scores = pd.to_numeric(frame.get("risk_score"), errors="coerce")
    return {
        "row_count": int(len(frame)),
        "mean_risk_score": None if scores.dropna().empty else float(scores.mean()),
        "flagged_rate": float(flagged.mean()) if len(frame) else 0.0,
        "status_counts": frame["status"].value_counts().to_dict() if "status" in frame else {},
        "severity_counts": (
            frame["highest_severity"].fillna("NONE").value_counts().to_dict()
            if "highest_severity" in frame
            else {}
        ),
    }
