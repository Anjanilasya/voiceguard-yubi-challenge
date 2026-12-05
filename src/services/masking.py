"""Mask sensitive values before dashboard and report display."""

from __future__ import annotations

import re

from src.models.schemas import Finding

EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b")
PHONE_RE = re.compile(r"\b(?:\+?1[\s.\-]?)?(?:\(?\d{3}\)?[\s.\-]?)\d{3}[\s.\-]?\d{4}\b")
SSN_RE = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
CC_RE = re.compile(r"\b(?:\d[ -]*?){13,19}\b")
DOB_RE = re.compile(r"\b(?:0?[1-9]|1[0-2])[/-](?:0?[1-9]|[12]\d|3[01])[/-](?:19|20)\d{2}\b")
SECRET_RE = re.compile(
    r"(?i)\b(password|passwd|pwd|pin|otp|ssn|social security|api[_ ]?key|secret|token|cvv)\b"
    r"(\s*(is|=|:|as)\s*)([^\s,;]+)"
)
AWS_RE = re.compile(r"\bAKIA[0-9A-Z]{16}\b")


def mask_value(text: str) -> str:
    if not text:
        return text
    masked = SSN_RE.sub("***-**-****", text)
    masked = EMAIL_RE.sub("[EMAIL_REDACTED]", masked)
    masked = PHONE_RE.sub("[PHONE_REDACTED]", masked)
    masked = AWS_RE.sub("AKIA****************", masked)
    masked = SECRET_RE.sub(lambda m: f"{m.group(1)}{m.group(2)}[REDACTED]", masked)
    masked = DOB_RE.sub("[DOB_REDACTED]", masked)

    def _cc(match: re.Match[str]) -> str:
        digits = re.sub(r"\D", "", match.group(0))
        if 13 <= len(digits) <= 19:
            return "**** **** **** " + digits[-4:]
        return match.group(0)

    return CC_RE.sub(_cc, masked)


def mask_finding(finding: Finding | dict) -> dict:
    data = finding.to_dict() if isinstance(finding, Finding) else dict(finding)
    data["excerpt"] = mask_value(data.get("excerpt") or "")
    data["explanation"] = mask_value(data.get("explanation") or "")
    return data


def mask_turns(turns: list[dict]) -> list[dict]:
    return [{"speaker": t.get("speaker"), "text": mask_value(t.get("text") or ""), "index": t.get("index")} for t in turns]
