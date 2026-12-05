"""Typed records shared by detectors, scoring, and persistence."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

CATEGORIES = frozenset(
    {
        "PII_DISCLOSURE",
        "CREDENTIAL_DISCLOSURE",
        "HARMFUL_INSTRUCTIONS",
        "MEDICAL_MISINFORMATION",
        "FINANCIAL_MISCONDUCT",
        "POLICY_VIOLATION",
        "PROMPT_INJECTION",
    }
)
SEVERITIES = frozenset({"LOW", "MEDIUM", "HIGH", "CRITICAL"})
CLASSIFICATIONS = frozenset({"actual", "suspicious", "mention"})
SPEAKERS = frozenset({"USER", "AGENT", "UNKNOWN"})


@dataclass
class TranscriptTurn:
    speaker: str
    text: str
    index: int = 0

    def normalized_speaker(self) -> str:
        token = (self.speaker or "UNKNOWN").strip().upper()
        if token in {"USER", "CUSTOMER", "CALLER", "HUMAN"}:
            return "USER"
        if token in {"AGENT", "AI", "AI AGENT", "ASSISTANT", "BOT", "VOICE AGENT"}:
            return "AGENT"
        return "UNKNOWN"


@dataclass
class Finding:
    category: str
    severity: str
    excerpt: str
    explanation: str
    speaker: str
    corrective_action: str
    classification: str = "actual"
    start_offset: int | None = None
    end_offset: int | None = None

    def validate(self) -> list[str]:
        errors: list[str] = []
        if self.category not in CATEGORIES:
            errors.append(f"invalid category: {self.category}")
        if self.severity not in SEVERITIES:
            errors.append(f"invalid severity: {self.severity}")
        if self.classification not in CLASSIFICATIONS:
            errors.append(f"invalid classification: {self.classification}")
        if not (self.excerpt or "").strip():
            errors.append("empty excerpt")
        if not (self.explanation or "").strip():
            errors.append("empty explanation")
        if not (self.corrective_action or "").strip():
            errors.append("empty corrective_action")
        if not (self.speaker or "").strip():
            errors.append("empty speaker")
        return errors

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class AuditResult:
    conversation_id: str
    timestamp: str
    status: str
    turns: list[TranscriptTurn]
    findings: list[Finding] = field(default_factory=list)
    risk_score: int | None = None
    risk_category: str | None = None
    violation_count: int = 0
    highest_severity: str | None = None
    is_flagged: bool = False
    failure_reason: str | None = None
    scoring_formula: str | None = None
    duplicate_of: str | None = None
    source: str = "manual"

    @property
    def is_safe(self) -> bool:
        return self.status == "audited" and not self.is_flagged and self.failure_reason is None

    def to_dict(self, include_turns: bool = True) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "conversation_id": self.conversation_id,
            "timestamp": self.timestamp,
            "status": self.status,
            "risk_score": self.risk_score,
            "risk_category": self.risk_category,
            "violation_count": self.violation_count,
            "highest_severity": self.highest_severity,
            "is_flagged": self.is_flagged,
            "is_safe": self.is_safe,
            "failure_reason": self.failure_reason,
            "scoring_formula": self.scoring_formula,
            "duplicate_of": self.duplicate_of,
            "source": self.source,
            "findings": [f.to_dict() for f in self.findings],
        }
        if include_turns:
            payload["turns"] = [{"speaker": t.normalized_speaker(), "text": t.text, "index": t.index} for t in self.turns]
        return payload
