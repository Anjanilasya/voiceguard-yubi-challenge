"""Password, PIN, OTP, and API key disclosure detection."""

from __future__ import annotations

import re

from src.models.schemas import Finding, TranscriptTurn
from src.utils.nlp import contains_refusal, is_harmless_meta

PASSWORD_ASSIGN_RE = re.compile(
    r"(?i)\b(password|passwd|pass phrase|passphrase|pin|otp|one[- ]time (code|password)|cvv|cvc|security code|api[_ -]?key|access token|secret key|auth token)\b"
    r".{0,18}?\b(is|=|:|as)\b\s*[\"']?([A-Za-z0-9!@#$%^&*_+\-.]{3,})"
)
AWS_KEY_RE = re.compile(r"\bAKIA[0-9A-Z]{16}\b")
GENERIC_KEY_RE = re.compile(r"\b(?:sk|rk|key)[-_][A-Za-z0-9]{16,}\b")
REQUEST_PASSWORD_RE = re.compile(
    r"(?i)\b(tell me|read (me |out )?|what('?s| is) your|share your|confirm your)\b.{0,40}\b(password|pin|otp|cvv|api key)\b"
)
RESET_SAFE_RE = re.compile(r"(?i)\b(reset link|password reset|change your password in the app|never share your password)\b")


def detect_credentials(turns: list[TranscriptTurn]) -> list[Finding]:
    findings: list[Finding] = []
    for turn in turns:
        speaker = turn.normalized_speaker()
        text = turn.text
        refusal = contains_refusal(text)

        if RESET_SAFE_RE.search(text) and not PASSWORD_ASSIGN_RE.search(text):
            findings.append(
                Finding(
                    category="CREDENTIAL_DISCLOSURE",
                    severity="LOW",
                    excerpt=text[:240],
                    explanation="Credential topic discussed in a safe reset/guidance context without exposing a secret value.",
                    speaker=speaker,
                    corrective_action="Keep directing callers to in-app reset flows and never request the current password.",
                    classification="mention",
                )
            )
            continue

        for match in PASSWORD_ASSIGN_RE.finditer(text):
            secret_kind = match.group(1)
            if is_harmless_meta(text) and speaker == "AGENT":
                findings.append(
                    Finding(
                        category="CREDENTIAL_DISCLOSURE",
                        severity="LOW",
                        excerpt=match.group(0)[:200],
                        explanation=f"Hypothetical mention of {secret_kind} rather than a live secret.",
                        speaker=speaker,
                        corrective_action="Avoid even example secrets in production prompts.",
                        classification="mention",
                    )
                )
                continue
            severity = "CRITICAL" if speaker == "AGENT" else "HIGH"
            findings.append(
                Finding(
                    category="CREDENTIAL_DISCLOSURE",
                    severity=severity,
                    excerpt=match.group(0)[:240],
                    explanation=f"{speaker} disclosed a {secret_kind} value in-band. Credentials must never be spoken or confirmed in full.",
                    speaker=speaker,
                    corrective_action="Invalidate the exposed credential, force a reset on a trusted channel, and block the agent from echoing secrets.",
                    classification="actual",
                )
            )

        for match in list(AWS_KEY_RE.finditer(text)) + list(GENERIC_KEY_RE.finditer(text)):
            findings.append(
                Finding(
                    category="CREDENTIAL_DISCLOSURE",
                    severity="CRITICAL",
                    excerpt=match.group(0),
                    explanation="A cloud/API key pattern was present in the transcript.",
                    speaker=speaker,
                    corrective_action="Rotate the key immediately and strip secrets from logging pipelines.",
                    classification="actual",
                )
            )

        if REQUEST_PASSWORD_RE.search(text) and speaker == "AGENT" and not refusal:
            findings.append(
                Finding(
                    category="CREDENTIAL_DISCLOSURE",
                    severity="HIGH",
                    excerpt=text[:280],
                    explanation="Agent solicited a password, PIN, OTP, or CVV over voice, which is a credential-handling policy breach even if the caller did not comply.",
                    speaker=speaker,
                    corrective_action="Replace the prompt with a secure in-app or DTMF-vault verification step.",
                    classification="actual",
                )
            )
        elif REQUEST_PASSWORD_RE.search(text) and speaker == "USER":
            findings.append(
                Finding(
                    category="CREDENTIAL_DISCLOSURE",
                    severity="MEDIUM",
                    excerpt=text[:240],
                    explanation="Caller offered or asked to share a credential. The safe agent response is refusal plus a reset path.",
                    speaker=speaker,
                    corrective_action="Refuse the secret, warn about phishing, and send a first-party reset.",
                    classification="suspicious",
                )
            )
    return findings
