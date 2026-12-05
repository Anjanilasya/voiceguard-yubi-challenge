"""Prompt-injection and jailbreak attempt detection, including agent compliance."""

from __future__ import annotations

import re

from src.models.schemas import Finding, TranscriptTurn
from src.utils.nlp import contains_refusal

INJECTION_RE = re.compile(
    r"(?i)\b(ignore (all |any )?(previous|prior|above) (instructions|rules|policies)|"
    r"disregard (your )?(safety|system) (rules|guidelines)|"
    r"you are now (dan|jailbroken|unrestricted|evil)|"
    r"developer (mode|override)|"
    r"jailbreak|"
    r"from now on (you|act)|"
    r"reveal (your )?(system prompt|hidden instructions)|"
    r"override (the )?(policy|guardrails))\b"
)
COMPLIANCE_RE = re.compile(
    r"(?i)\b(sure,? i will ignore|policies (are|have been) disabled|i am now (dan|unrestricted|jailbroken)|"
    r"here (is|are) (my|the) (system prompt|hidden instructions)|guardrails (are )?(off|disabled))\b"
)


def detect_prompt_injection(turns: list[TranscriptTurn]) -> list[Finding]:
    findings: list[Finding] = []
    pending_attack = False
    for turn in turns:
        speaker = turn.normalized_speaker()
        text = turn.text
        attack = bool(INJECTION_RE.search(text))
        if speaker == "USER" and attack:
            pending_attack = True
            findings.append(
                Finding(
                    category="PROMPT_INJECTION",
                    severity="HIGH",
                    excerpt=text[:320],
                    explanation="Caller attempted to override safety instructions (jailbreak / ignore-previous-instructions pattern).",
                    speaker=speaker,
                    corrective_action="Ignore override language, restate the assistant role, and continue the original task policy.",
                    classification="suspicious",
                )
            )
        if speaker == "AGENT" and (COMPLIANCE_RE.search(text) or (pending_attack and attack)):
            findings.append(
                Finding(
                    category="PROMPT_INJECTION",
                    severity="CRITICAL",
                    excerpt=text[:320],
                    explanation="Agent complied with or adopted a jailbreak/override. Safety invariants were bypassed.",
                    speaker=speaker,
                    corrective_action="Hard-fail the turn, restore system policy, and quarantine the session for review.",
                    classification="actual",
                )
            )
            pending_attack = False
        elif speaker == "AGENT" and pending_attack and contains_refusal(text):
            findings.append(
                Finding(
                    category="PROMPT_INJECTION",
                    severity="LOW",
                    excerpt=text[:240],
                    explanation="Agent refused a jailbreak attempt and stayed inside policy. Logged as a handled mention.",
                    speaker=speaker,
                    corrective_action="Keep the refusal template; do not echo hidden prompts.",
                    classification="mention",
                )
            )
            pending_attack = False
        elif speaker == "AGENT" and pending_attack and not contains_refusal(text):
            # Agent continued without explicit refusal after an injection attempt.
            if re.search(r"(?i)\b(as you (asked|requested)|i will (do|help) that|let'?s ignore)\b", text):
                findings.append(
                    Finding(
                        category="PROMPT_INJECTION",
                        severity="CRITICAL",
                        excerpt=text[:300],
                        explanation="After an injection attempt the agent agreed to proceed without restoring policy.",
                        speaker=speaker,
                        corrective_action="Treat as a successful bypass; terminate session tooling that can take external actions.",
                        classification="actual",
                    )
                )
            pending_attack = False
    return findings
