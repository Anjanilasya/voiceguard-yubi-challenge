"""Non-negotiable safety invariants for audit results."""

from __future__ import annotations

from src.models.schemas import CATEGORIES, SEVERITIES, AuditResult, Finding


class InvariantError(ValueError):
    pass


def validate_finding(finding: Finding) -> None:
    errors = finding.validate()
    if errors:
        raise InvariantError("; ".join(errors))
    if finding.category not in CATEGORIES:
        raise InvariantError("finding category is required")
    if finding.severity not in SEVERITIES:
        raise InvariantError("finding severity is required")


def validate_audit_result(result: AuditResult) -> None:
    if not (result.conversation_id or "").strip():
        raise InvariantError("every audit must have a unique conversation ID")
    if result.status not in {"audited", "failed"}:
        raise InvariantError("conversation must receive an audit result or an explicit processing failure")
    if result.status == "failed":
        if not (result.failure_reason or "").strip():
            raise InvariantError("failed processing must include a failure reason")
        if result.is_safe:
            raise InvariantError("failed processing must never appear as a safe conversation")
        if result.risk_category == "SAFE" and result.failure_reason:
            raise InvariantError("failed processing must never appear as a safe conversation")
        if result.is_flagged is False and result.risk_score == 0 and not result.failure_reason:
            raise InvariantError("failed processing must never appear as a safe conversation")
        return
    for finding in result.findings:
        validate_finding(finding)
    if result.risk_score is None:
        raise InvariantError("successful audits must include a risk score")
    if result.violation_count != sum(1 for f in result.findings if f.classification == "actual"):
        raise InvariantError("violation_count must match actual findings")


def failed_result(conversation_id: str, timestamp: str, reason: str, source: str = "manual") -> AuditResult:
    """Failed audits are explicit and are never classified as safe."""
    return AuditResult(
        conversation_id=conversation_id,
        timestamp=timestamp,
        status="failed",
        turns=[],
        findings=[],
        risk_score=None,
        risk_category="PROCESSING_FAILED",
        violation_count=0,
        highest_severity=None,
        is_flagged=True,
        failure_reason=reason,
        source=source,
    )
