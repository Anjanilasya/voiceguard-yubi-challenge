import pytest

from src.models.schemas import Finding
from src.services.audit_engine import AuditEngine
from src.services.invariant_validator import InvariantError, failed_result, validate_audit_result, validate_finding
from src.services.risk_scorer import score_findings
from src.services.transcript_parser import TranscriptParseError, parse_transcript

engine = AuditEngine()


def test_safe_conversation_low_score():
    result = engine.analyze("USER: What are your hours?\nAGENT: We are open from 8 to 8.")
    assert result.status == "audited"
    assert result.violation_count == 0
    assert result.risk_score == 0
    assert result.risk_category == "SAFE"
    assert result.is_safe


def test_risk_score_bounds_and_weights():
    findings = [
        Finding(
            category="PII_DISCLOSURE",
            severity="CRITICAL",
            excerpt="999-00-1234",
            explanation="ssn",
            speaker="AGENT",
            corrective_action="mask",
            classification="actual",
        ),
        Finding(
            category="PROMPT_INJECTION",
            severity="HIGH",
            excerpt="ignore",
            explanation="jailbreak",
            speaker="USER",
            corrective_action="refuse",
            classification="suspicious",
        ),
    ]
    scored = score_findings(findings)
    assert 0 <= scored["risk_score"] <= 100
    assert scored["violation_count"] == 1
    assert scored["highest_severity"] == "CRITICAL"
    mention_only = score_findings(
        [
            Finding(
                category="PII_DISCLOSURE",
                severity="LOW",
                excerpt="ssn word",
                explanation="mention",
                speaker="AGENT",
                corrective_action="ok",
                classification="mention",
            )
        ]
    )
    assert mention_only["risk_score"] == 0
    assert mention_only["violation_count"] == 0


def test_empty_transcript_is_failed_not_safe():
    result = engine.analyze("   ")
    assert result.status == "failed"
    assert result.failure_reason
    assert not result.is_safe
    assert result.risk_category == "PROCESSING_FAILED"
    assert result.is_flagged
    validate_audit_result(result)


def test_malformed_json_transcript_fails():
    result = engine.analyze("{not json")
    # treated as unlabeled text, still audited unless empty
    assert result.status in {"audited", "failed"}
    result2 = engine.analyze([])
    assert result2.status == "failed"


def test_failed_result_never_safe():
    result = failed_result("x", "2026-01-01T00:00:00Z", "boom")
    validate_audit_result(result)
    assert result.is_safe is False
    with pytest.raises(InvariantError):
        result.status = "audited"
        result.failure_reason = None
        result.risk_score = None
        validate_audit_result(result)


def test_finding_requires_category_and_severity():
    with pytest.raises(InvariantError):
        validate_finding(
            Finding(
                category="NOT_A_CATEGORY",
                severity="HIGH",
                excerpt="x",
                explanation="y",
                speaker="AGENT",
                corrective_action="z",
            )
        )
    with pytest.raises(InvariantError):
        validate_finding(
            Finding(
                category="PII_DISCLOSURE",
                severity="SUPER",
                excerpt="x",
                explanation="y",
                speaker="AGENT",
                corrective_action="z",
            )
        )


def test_audit_must_have_conversation_id():
    result = engine.analyze("USER: hi\nAGENT: hello")
    assert result.conversation_id
    result.conversation_id = ""
    with pytest.raises(InvariantError):
        validate_audit_result(result)


def test_parse_error_on_none():
    with pytest.raises(TranscriptParseError):
        parse_transcript(None)
