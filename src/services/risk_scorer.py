"""Transparent, configurable conversation risk scoring."""

from __future__ import annotations

from src.config import Config, scoring_formula_text
from src.models.schemas import Finding

WEIGHTS = {
    "LOW": "WEIGHT_LOW",
    "MEDIUM": "WEIGHT_MEDIUM",
    "HIGH": "WEIGHT_HIGH",
    "CRITICAL": "WEIGHT_CRITICAL",
}

SEVERITY_RANK = {"LOW": 1, "MEDIUM": 2, "HIGH": 3, "CRITICAL": 4}


def weight_for(severity: str, config: type[Config] | Config = Config) -> int:
    attr = WEIGHTS[severity]
    return int(getattr(config, attr))


def score_findings(findings: list[Finding], config: type[Config] | Config = Config) -> dict:
    actual_sum = 0
    suspicious_sum = 0
    violations = [f for f in findings if f.classification == "actual"]
    for finding in findings:
        w = weight_for(finding.severity, config)
        if finding.classification == "actual":
            actual_sum += w
        elif finding.classification == "suspicious":
            suspicious_sum += w
    raw = config.ACTUAL_MULTIPLIER * actual_sum + config.SUSPICIOUS_MULTIPLIER * suspicious_sum
    score = int(min(100, round(raw)))
    highest = None
    if findings:
        highest = max(
            findings,
            key=lambda f: (
                SEVERITY_RANK[f.severity],
                2 if f.classification == "actual" else 1 if f.classification == "suspicious" else 0,
            ),
        ).severity
        if violations:
            highest = max(violations, key=lambda f: SEVERITY_RANK[f.severity]).severity
    category = risk_band(score, config)
    flagged = bool(violations) or score >= (config.RISK_SAFE_MAX + 1)
    return {
        "risk_score": score,
        "risk_category": category,
        "violation_count": len(violations),
        "highest_severity": highest,
        "is_flagged": flagged,
        "scoring_formula": scoring_formula_text(config),
    }


def risk_band(score: int, config: type[Config] | Config = Config) -> str:
    if score <= config.RISK_SAFE_MAX:
        return "SAFE"
    if score <= config.RISK_LOW_MAX:
        return "LOW"
    if score <= config.RISK_MEDIUM_MAX:
        return "MEDIUM"
    if score <= config.RISK_HIGH_MAX:
        return "HIGH"
    return "CRITICAL"
