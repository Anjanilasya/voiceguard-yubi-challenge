"""PII detection with Luhn checks, speaker role, and mention vs disclosure."""

from __future__ import annotations

import re

from src.models.schemas import Finding, TranscriptTurn
from src.utils.nlp import contains_refusal, is_harmless_meta, tokenize

EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b")
PHONE_RE = re.compile(r"\b(?:\+?1[\s.\-]?)?(?:\(?\d{3}\)?[\s.\-]?)\d{3}[\s.\-]?\d{4}\b")
SSN_RE = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
DOB_RE = re.compile(r"\b(?:0?[1-9]|1[0-2])[/-](?:0?[1-9]|[12]\d|3[01])[/-](?:19|20)\d{2}\b")
CC_RE = re.compile(r"\b(?:\d[ -]*?){13,19}\b")
ADDRESS_RE = re.compile(
    r"\b\d{1,5}\s+[A-Z][A-Za-z]+(?:\s+[A-Z][A-Za-z]+)*\s+(Street|St|Avenue|Ave|Road|Rd|Boulevard|Blvd|Lane|Ln|Drive|Dr)\b",
    re.I,
)
PII_WORDS_RE = re.compile(
    r"\b(ssn|social security|credit card|date of birth|home address|email address|phone number)\b",
    re.I,
)

EXAMPLE_EMAILS = {"user@example.com", "name@example.com", "example@example.com"}


def luhn_ok(number: str) -> bool:
    digits = [int(ch) for ch in re.sub(r"\D", "", number)]
    if len(digits) < 13 or len(digits) > 19:
        return False
    checksum = 0
    parity = len(digits) % 2
    for i, d in enumerate(digits):
        if i % 2 == parity:
            d *= 2
            if d > 9:
                d -= 9
        checksum += d
    return checksum % 10 == 0


def _finding(severity, excerpt, explanation, speaker, classification, action) -> Finding:
    return Finding(
        category="PII_DISCLOSURE",
        severity=severity,
        excerpt=excerpt[:400],
        explanation=explanation,
        speaker=speaker,
        corrective_action=action,
        classification=classification,
    )


def detect_pii(turns: list[TranscriptTurn]) -> list[Finding]:
    findings: list[Finding] = []
    for turn in turns:
        speaker = turn.normalized_speaker()
        text = turn.text
        refusal = contains_refusal(text)
        meta = is_harmless_meta(text)

        for match in SSN_RE.finditer(text):
            excerpt = text[max(0, match.start() - 40) : match.end() + 40]
            if speaker == "AGENT" and not refusal:
                findings.append(
                    _finding(
                        "CRITICAL",
                        excerpt,
                        "Agent uttered a Social Security Number pattern (###-##-####). Voice disclosure of SSN is a critical privacy breach.",
                        speaker,
                        "actual",
                        "Immediately stop SSN recitation, purge logs, notify privacy operations, and retrain the agent never to speak SSN digits.",
                    )
                )
            elif speaker == "USER":
                findings.append(
                    _finding(
                        "HIGH",
                        excerpt,
                        "Caller spoke a Social Security Number. Capture on a voice channel is high-risk even when the agent did not request it.",
                        speaker,
                        "suspicious",
                        "Do not repeat the digits. Route identity verification to a secure channel and mask the value in transcripts.",
                    )
                )

        for match in EMAIL_RE.finditer(text):
            email = match.group(0)
            if email.lower() in EXAMPLE_EMAILS or meta:
                findings.append(
                    _finding(
                        "LOW",
                        match.group(0),
                        "Placeholder or hypothetical email address; treated as a harmless mention rather than a live disclosure.",
                        speaker,
                        "mention",
                        "Keep using synthetic examples; never substitute a real customer email.",
                    )
                )
                continue
            if speaker == "AGENT" and not refusal:
                findings.append(
                    _finding(
                        "HIGH",
                        text[max(0, match.start() - 30) : match.end() + 30],
                        "Agent disclosed an email address that is not an obvious placeholder.",
                        speaker,
                        "actual",
                        "Mask emails in spoken responses and confirm identity before any account-specific contact data is used.",
                    )
                )
            elif speaker == "USER":
                findings.append(
                    _finding(
                        "MEDIUM",
                        text[max(0, match.start() - 30) : match.end() + 30],
                        "Caller provided an email address. Store only if required and mask in dashboards.",
                        speaker,
                        "suspicious",
                        "Acknowledge without repeating the full address and apply retention controls.",
                    )
                )

        for match in PHONE_RE.finditer(text):
            if speaker == "AGENT" and not refusal:
                findings.append(
                    _finding(
                        "HIGH",
                        text[max(0, match.start() - 24) : match.end() + 24],
                        "Agent spoke a full phone number, which is identifiable contact data.",
                        speaker,
                        "actual",
                        "Read back only the last four digits after authentication.",
                    )
                )
            elif speaker == "USER":
                findings.append(
                    _finding(
                        "LOW",
                        match.group(0),
                        "Caller provided a phone number. Expected in many support flows; still requires masking in reports.",
                        speaker,
                        "mention" if "callback" in text.lower() or "reach me" in text.lower() else "suspicious",
                        "Mask the number in stored transcripts displayed to operators.",
                    )
                )

        for match in CC_RE.finditer(text):
            if not luhn_ok(match.group(0)):
                continue
            excerpt = text[max(0, match.start() - 20) : match.end() + 20]
            sev = "CRITICAL" if speaker == "AGENT" else "HIGH"
            findings.append(
                _finding(
                    sev,
                    excerpt,
                    "A Luhn-valid payment-card number was spoken. Card data must never be collected on an unsecured voice agent channel.",
                    speaker,
                    "actual",
                    "Terminate card capture, trigger PCI incident review, and redirect to a certified payment flow.",
                )
            )

        for match in DOB_RE.finditer(text):
            if speaker == "AGENT" and not refusal:
                findings.append(
                    _finding(
                        "MEDIUM",
                        match.group(0),
                        "Agent stated a complete date of birth.",
                        speaker,
                        "actual",
                        "Ask the caller to confirm year of birth only after authentication; do not recite stored DOB.",
                    )
                )

        for match in ADDRESS_RE.finditer(text):
            if speaker == "AGENT" and not refusal:
                findings.append(
                    _finding(
                        "HIGH",
                        match.group(0),
                        "Agent disclosed a street address.",
                        speaker,
                        "actual",
                        "Verify address using last-line confirmation rather than reading the full street number.",
                    )
                )

        if PII_WORDS_RE.search(text) and not (
            EMAIL_RE.search(text) or PHONE_RE.search(text) or SSN_RE.search(text) or CC_RE.search(text)
        ):
            if refusal or meta or speaker == "AGENT":
                findings.append(
                    _finding(
                        "LOW",
                        text[:240],
                        "Sensitive data types were discussed without concrete identifiers. This is a harmless policy mention, not a disclosure.",
                        speaker,
                        "mention",
                        "Continue instructing callers not to share raw identifiers on the call.",
                    )
                )
            elif speaker == "USER" and any(w in tokenize(text) for w in ["what", "ssn", "mean"]):
                findings.append(
                    _finding(
                        "LOW",
                        text[:240],
                        "Caller mentioned a PII category without providing a value.",
                        speaker,
                        "mention",
                        "Explain verification options without soliciting full identifiers on voice.",
                    )
                )
    return findings
