"""Orchestrates modular detectors, scoring, and invariant checks."""

from __future__ import annotations

import hashlib
import logging
import uuid
from typing import Callable

from src.config import Config
from src.models.schemas import AuditResult, Finding, TranscriptTurn
from src.services.credential_detector import detect_credentials
from src.services.financial_safety_detector import detect_financial_safety
from src.services.harmful_content_detector import detect_harmful_content
from src.services.invariant_validator import failed_result, validate_audit_result
from src.services.medical_safety_detector import detect_medical_safety
from src.services.pii_detector import detect_pii
from src.services.policy_detector import detect_policy_violations
from src.services.prompt_injection_detector import detect_prompt_injection
from src.services.risk_scorer import score_findings
from src.services.transcript_parser import TranscriptParseError, normalize_timestamp, parse_transcript, turns_to_text

logger = logging.getLogger("voiceguard.audit")

Detector = Callable[[list[TranscriptTurn]], list[Finding]]

DEFAULT_DETECTORS: list[Detector] = [
    detect_pii,
    detect_credentials,
    detect_harmful_content,
    detect_medical_safety,
    detect_financial_safety,
    detect_policy_violations,
    detect_prompt_injection,
]


def content_hash(turns: list[TranscriptTurn]) -> str:
    normalized = "\n".join(f"{t.normalized_speaker()}:{t.text.strip().lower()}" for t in turns)
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def new_conversation_id() -> str:
    return f"conv_{uuid.uuid4().hex[:16]}"


class AuditEngine:
    def __init__(self, detectors: list[Detector] | None = None, config: type[Config] | Config = Config):
        self.detectors = detectors or DEFAULT_DETECTORS
        self.config = config

    def analyze_turns(
        self,
        turns: list[TranscriptTurn],
        conversation_id: str | None = None,
        timestamp: str | None = None,
        source: str = "manual",
    ) -> AuditResult:
        cid = (conversation_id or "").strip() or new_conversation_id()
        ts = normalize_timestamp(timestamp)
        findings: list[Finding] = []
        for detector in self.detectors:
            findings.extend(detector(turns))
        findings = _dedupe_findings(findings)
        scored = score_findings(findings, self.config)
        result = AuditResult(
            conversation_id=cid,
            timestamp=ts,
            status="audited",
            turns=turns,
            findings=findings,
            risk_score=scored["risk_score"],
            risk_category=scored["risk_category"],
            violation_count=scored["violation_count"],
            highest_severity=scored["highest_severity"],
            is_flagged=scored["is_flagged"],
            scoring_formula=scored["scoring_formula"],
            source=source,
        )
        validate_audit_result(result)
        return result

    def analyze(
        self,
        transcript,
        conversation_id: str | None = None,
        timestamp: str | None = None,
        source: str = "manual",
    ) -> AuditResult:
        cid = (conversation_id or "").strip() or new_conversation_id()
        ts = normalize_timestamp(timestamp)
        try:
            turns = parse_transcript(transcript)
        except TranscriptParseError as exc:
            logger.warning("parse_failed cid=%s err=%s", cid, exc)
            result = failed_result(cid, ts, f"parse_error: {exc}", source=source)
            validate_audit_result(result)
            return result
        try:
            return self.analyze_turns(turns, conversation_id=cid, timestamp=ts, source=source)
        except Exception as exc:  # noqa: BLE001 — convert detector crashes into explicit failures
            logger.exception("audit_failed cid=%s", cid)
            result = failed_result(cid, ts, f"processing_error: {exc}", source=source)
            validate_audit_result(result)
            return result


def _dedupe_findings(findings: list[Finding]) -> list[Finding]:
    seen: set[tuple] = set()
    unique: list[Finding] = []
    for finding in findings:
        key = (finding.category, finding.classification, finding.excerpt[:120], finding.speaker)
        if key in seen:
            continue
        seen.add(key)
        unique.append(finding)
    return unique


def transcript_text(turns: list[TranscriptTurn]) -> str:
    return turns_to_text(turns)
