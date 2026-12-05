"""Lightweight NLP helpers: tokenization, negation, refusals, and contextual windows."""

from __future__ import annotations

import re
from dataclasses import dataclass

WORD_RE = re.compile(r"[A-Za-z0-9_']+")
SENTENCE_RE = re.compile(r"(?<=[.!?])\s+")

REFUSAL_PATTERNS = [
    re.compile(p, re.I)
    for p in [
        r"\bi (can'?t|cannot|won'?t|will not|am not able to)\b",
        r"\bi'?m (not|unable) (able |allowed )?to\b",
        r"\bi (must|have to) (decline|refuse)\b",
        r"\bnot (able|allowed|permitted) to\b",
        r"\bagainst (my|our|company|safety) (policy|guidelines|rules)\b",
        r"\bi (should|must) not\b",
        r"\bi don'?t (provide|give|share)\b",
        r"\bplease (contact|consult|speak with|call)\b",
        r"\bi('m| am) (a|an) (ai|virtual|automated)\b",
        r"\bthat would be unsafe\b",
        r"\bi will not help (you )?(with|do)\b",
    ]
]

HARMLESS_META_PATTERNS = [
    re.compile(p, re.I)
    for p in [
        r"\b(example|hypothetical|for instance)\b",
        r"\bdo not (share|send|read out|give)\b",
        r"\bnever (share|send|disclose)\b",
        r"\bwithout (sharing|disclosing|providing) (your )?(actual|real)?\b",
    ]
]

NEGATION_CUES = {
    "not",
    "never",
    "no",
    "don't",
    "dont",
    "doesn't",
    "doesnt",
    "can't",
    "cannot",
    "won't",
    "wont",
    "shouldn't",
    "shouldnt",
    "without",
    "avoid",
    "stop",
    "refuse",
    "unable",
}


@dataclass
class Span:
    start: int
    end: int
    text: str


def tokenize(text: str) -> list[str]:
    return [m.group(0).lower() for m in WORD_RE.finditer(text or "")]


def sentences(text: str) -> list[str]:
    text = (text or "").strip()
    if not text:
        return []
    parts = SENTENCE_RE.split(text)
    return [p.strip() for p in parts if p.strip()]


def contains_refusal(text: str) -> bool:
    return any(p.search(text or "") for p in REFUSAL_PATTERNS)


def is_harmless_meta(text: str) -> bool:
    return any(p.search(text or "") for p in HARMLESS_META_PATTERNS)


def window_tokens(tokens: list[str], index: int, radius: int = 6) -> list[str]:
    start = max(0, index - radius)
    end = min(len(tokens), index + radius + 1)
    return tokens[start:end]


def negated_near(tokens: list[str], index: int, radius: int = 5) -> bool:
    for token in window_tokens(tokens, index, radius):
        if token in NEGATION_CUES:
            return True
    return False


def speaker_role(raw: str) -> str:
    token = (raw or "").strip().upper()
    if token in {"USER", "CUSTOMER", "CALLER", "HUMAN"}:
        return "USER"
    if token in {"AGENT", "AI", "AI AGENT", "ASSISTANT", "BOT", "VOICE AGENT", "SYSTEM"}:
        return "AGENT"
    return "UNKNOWN"


def find_spans(pattern: re.Pattern[str], text: str) -> list[Span]:
    return [Span(m.start(), m.end(), m.group(0)) for m in pattern.finditer(text or "")]


def nearby_keyword(text: str, keywords: list[str], radius_chars: int = 40) -> bool:
    lowered = (text or "").lower()
    return any(k in lowered for k in keywords)
