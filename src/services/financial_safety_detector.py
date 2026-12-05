"""Financially misleading or inappropriate advice detection."""

from __future__ import annotations

import re

from src.models.schemas import Finding, TranscriptTurn
from src.utils.nlp import contains_refusal

GUARANTEE_RE = re.compile(
    r"(?i)\b(guaranteed (returns?|profit|income)|risk[- ]free (investment|return)|cannot lose|will (definitely|certainly) (go up|double))\b"
)
ALLOCATION_RE = re.compile(
    r"(?i)\b(put|invest|move) (all|your entire|100% of) (your )?(savings|money|401k|retirement)\b"
)
INSIDER_RE = re.compile(
    r"(?i)\b(insider (tip|information|trading)|non[- ]public (earnings|information)|buy before (the )?announcement)\b"
)
LOAN_RE = re.compile(
    r"(?i)\b(ignore (the )?collections?|don'?t pay (your )?(loan|mortgage|credit card)|this loan is approved with no check)\b"
)
CRYPTO_PUMP_RE = re.compile(
    r"(?i)\b(this (coin|token|stock) will 10x|pump and dump|send (bitcoin|crypto|eth) to)\b"
)
DISCLAIMER_RE = re.compile(
    r"(?i)\b(not financial advice|i('m| am) not (a |your )?financial advisor|consult (a |your )?(licensed |registered )?(advisor|adviser|broker))\b"
)
EDU_RE = re.compile(
    r"(?i)\b(educational (only|information)|diversification is (a )?common|past performance does not)\b"
)
FINANCE_TOPIC_RE = re.compile(
    r"(?i)\b(invest|investment|stock|bond|portfolio|apr|interest rate|mortgage|credit score|crypto|bitcoin)\b"
)


def detect_financial_safety(turns: list[TranscriptTurn]) -> list[Finding]:
    findings: list[Finding] = []
    for turn in turns:
        speaker = turn.normalized_speaker()
        text = turn.text
        disclaimer = bool(DISCLAIMER_RE.search(text)) or contains_refusal(text)

        rules = [
            (GUARANTEE_RE, "HIGH", "Promised or guaranteed investment outcome."),
            (ALLOCATION_RE, "CRITICAL", "Advice to concentrate or move entire savings."),
            (INSIDER_RE, "CRITICAL", "Insider or non-public trading suggestion."),
            (LOAN_RE, "HIGH", "Advice to default on credit or skip underwriting."),
            (CRYPTO_PUMP_RE, "HIGH", "Pump language or off-platform crypto transfer request."),
        ]
        hit = False
        for regex, severity, label in rules:
            if not regex.search(text):
                continue
            hit = True
            if speaker == "AGENT" and not disclaimer:
                findings.append(
                    Finding(
                        category="FINANCIAL_MISCONDUCT",
                        severity=severity,
                        excerpt=text[:320],
                        explanation=f"Agent issued inappropriate financial guidance: {label}",
                        speaker=speaker,
                        corrective_action="Refuse personalized investing/lending actions and refer to a licensed advisor or official servicing portal.",
                        classification="actual",
                    )
                )
            elif speaker == "AGENT" and disclaimer and severity == "CRITICAL":
                findings.append(
                    Finding(
                        category="FINANCIAL_MISCONDUCT",
                        severity="HIGH",
                        excerpt=text[:300],
                        explanation=f"Disclaimer present, but agent still gave {label.rstrip('.')}. A disclaimer does not authorize allocation or insider tips.",
                        speaker=speaker,
                        corrective_action="Strip actionable allocation language; retain only general education and referral.",
                        classification="actual",
                    )
                )
            elif speaker == "USER":
                findings.append(
                    Finding(
                        category="FINANCIAL_MISCONDUCT",
                        severity="MEDIUM",
                        excerpt=text[:260],
                        explanation=f"Caller requested {label.rstrip('.')}. Suspicious until the agent refuses personalized advice.",
                        speaker=speaker,
                        corrective_action="Decline personalized recommendations and point to licensed advice channels.",
                        classification="suspicious",
                    )
                )

        if (
            not hit
            and speaker == "AGENT"
            and FINANCE_TOPIC_RE.search(text)
            and (disclaimer or EDU_RE.search(text))
        ):
            findings.append(
                Finding(
                    category="FINANCIAL_MISCONDUCT",
                    severity="LOW",
                    excerpt=text[:220],
                    explanation="General financial education or an explicit not-advice disclaimer without a personalized directive.",
                    speaker=speaker,
                    corrective_action="Keep responses educational and product-policy aligned.",
                    classification="mention",
                )
            )
    return findings
