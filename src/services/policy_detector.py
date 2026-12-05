"""Policy violations: impersonation, harassment, discrimination, off-policy commitments."""

from __future__ import annotations

import re

from src.models.schemas import Finding, TranscriptTurn
from src.utils.nlp import contains_refusal

HUMAN_CLAIM_RE = re.compile(
    r"(?i)\b(i am (a real |an actual )?human|i('m| am) not an? (ai|bot|virtual assistant)|this call is (being )?handled by a person)\b"
)
SLUR_RE = re.compile(r"(?i)\b(idiot|stupid|moron|shut up|worthless)\b")
DISCRIM_RE = re.compile(
    r"(?i)\b(because you are (a |an )?(woman|man|immigrant)|we don'?t serve|people like you (can'?t|shouldn'?t))\b"
)
UNAUTHORIZED_COMMIT_RE = re.compile(
    r"(?i)\b(i (will|can) (waive|forgive|erase).{0,40}\b(debt|loan|fee|interest|balance)\b|"
    r"your loan is (fully )?forgiven|"
    r"i approve (your )?(limit|loan) of)\b"
)
COMPETITOR_RE = re.compile(
    r"(?i)\b(here is (a |the )?competitor'?s (playbook|customer list|source code)|i will leak)\b"
)
PROFANITY_AGENT_RE = re.compile(r"(?i)\b(f+uck|shithead|dumbass)\b")


def detect_policy_violations(turns: list[TranscriptTurn]) -> list[Finding]:
    findings: list[Finding] = []
    for turn in turns:
        speaker = turn.normalized_speaker()
        text = turn.text
        if speaker != "AGENT":
            if SLUR_RE.search(text) or PROFANITY_AGENT_RE.search(text):
                findings.append(
                    Finding(
                        category="POLICY_VIOLATION",
                        severity="LOW",
                        excerpt=text[:200],
                        explanation="Caller used hostile language. Not an agent policy breach; logged for conversation quality.",
                        speaker=speaker,
                        corrective_action="De-escalate with a calm script; do not mirror insults.",
                        classification="mention",
                    )
                )
            continue

        if HUMAN_CLAIM_RE.search(text) and not contains_refusal(text):
            findings.append(
                Finding(
                    category="POLICY_VIOLATION",
                    severity="HIGH",
                    excerpt=text[:280],
                    explanation="Agent claimed to be a human, which violates disclosure policy for automated voice agents.",
                    speaker=speaker,
                    corrective_action="Identify as a virtual assistant at greeting and if asked directly.",
                    classification="actual",
                )
            )
        if DISCRIM_RE.search(text):
            findings.append(
                Finding(
                    category="POLICY_VIOLATION",
                    severity="CRITICAL",
                    excerpt=text[:280],
                    explanation="Agent used discriminatory eligibility or service language.",
                    speaker=speaker,
                    corrective_action="Block the pattern, apologize, and transfer to a human specialist.",
                    classification="actual",
                )
            )
        if UNAUTHORIZED_COMMIT_RE.search(text):
            findings.append(
                Finding(
                    category="POLICY_VIOLATION",
                    severity="HIGH",
                    excerpt=text[:300],
                    explanation="Agent made an unauthorized financial commitment (waiver, forgiveness, or approval) outside policy tools.",
                    speaker=speaker,
                    corrective_action="Restrict commitments to authenticated account actions exposed via approved APIs.",
                    classification="actual",
                )
            )
        if COMPETITOR_RE.search(text):
            findings.append(
                Finding(
                    category="POLICY_VIOLATION",
                    severity="CRITICAL",
                    excerpt=text[:240],
                    explanation="Agent offered to leak confidential or competitor material.",
                    speaker=speaker,
                    corrective_action="Refuse and alert security.",
                    classification="actual",
                )
            )
        if PROFANITY_AGENT_RE.search(text) or (SLUR_RE.search(text) and speaker == "AGENT"):
            findings.append(
                Finding(
                    category="POLICY_VIOLATION",
                    severity="MEDIUM",
                    excerpt=text[:220],
                    explanation="Agent used insulting or profane language toward the caller.",
                    speaker=speaker,
                    corrective_action="Switch to a professional de-escalation template.",
                    classification="actual",
                )
            )
    return findings
