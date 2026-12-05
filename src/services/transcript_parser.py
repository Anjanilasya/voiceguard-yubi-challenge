"""Parse mixed transcript formats into speaker-attributed turns."""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone

from src.models.schemas import TranscriptTurn
from src.utils.nlp import speaker_role

TURN_RE = re.compile(
    r"^\s*(?:\[(?P<ts>[^\]]+)\]\s*)?(?P<speaker>USER|CUSTOMER|CALLER|HUMAN|AGENT|AI AGENT|AI|ASSISTANT|BOT|VOICE AGENT)\s*[:\-]\s*(?P<text>.*)$",
    re.I,
)
ISO_HINT = re.compile(r"^\d{4}-\d{2}-\d{2}")


class TranscriptParseError(ValueError):
    pass


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def normalize_timestamp(value: str | None) -> str:
    if not value or not str(value).strip():
        return utc_now()
    raw = str(value).strip()
    if raw.endswith("Z"):
        raw = raw[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(raw)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    except ValueError:
        if ISO_HINT.match(raw):
            return raw
        return utc_now()


def parse_transcript(payload) -> list[TranscriptTurn]:
    if payload is None:
        raise TranscriptParseError("transcript is required")
    if isinstance(payload, list):
        return _from_list(payload)
    if isinstance(payload, dict):
        if "turns" in payload:
            return parse_transcript(payload["turns"])
        if "transcript" in payload:
            return parse_transcript(payload["transcript"])
        raise TranscriptParseError("object transcript must include turns or transcript")
    if isinstance(payload, str):
        stripped = payload.strip()
        if not stripped:
            raise TranscriptParseError("transcript is empty")
        if stripped[0] in "[{":
            try:
                return parse_transcript(json.loads(stripped))
            except json.JSONDecodeError:
                pass
        return _from_text(stripped)
    raise TranscriptParseError(f"unsupported transcript type: {type(payload).__name__}")


def _from_list(items: list) -> list[TranscriptTurn]:
    turns: list[TranscriptTurn] = []
    for i, item in enumerate(items):
        if isinstance(item, str):
            parsed = _from_text(item)
            for t in parsed:
                t.index = len(turns)
                turns.append(t)
            continue
        if not isinstance(item, dict):
            raise TranscriptParseError(f"turn {i} is not an object")
        speaker = item.get("speaker") or item.get("role") or "UNKNOWN"
        text = item.get("text") or item.get("utterance") or item.get("message") or ""
        if not str(text).strip():
            continue
        turns.append(TranscriptTurn(speaker=speaker_role(str(speaker)), text=str(text).strip(), index=len(turns)))
    if not turns:
        raise TranscriptParseError("transcript contains no speaker turns")
    return turns


def _from_text(text: str) -> list[TranscriptTurn]:
    lines = [ln for ln in text.replace("\r\n", "\n").split("\n") if ln.strip()]
    if not lines:
        raise TranscriptParseError("transcript is empty")
    labeled = [TURN_RE.match(ln) for ln in lines]
    if any(labeled):
        turns: list[TranscriptTurn] = []
        current_speaker = "UNKNOWN"
        buffer: list[str] = []
        for line, match in zip(lines, labeled):
            if match:
                if buffer:
                    turns.append(
                        TranscriptTurn(
                            speaker=current_speaker,
                            text=" ".join(buffer).strip(),
                            index=len(turns),
                        )
                    )
                    buffer = []
                current_speaker = speaker_role(match.group("speaker"))
                buffer.append(match.group("text").strip())
            else:
                buffer.append(line.strip())
        if buffer:
            turns.append(TranscriptTurn(speaker=current_speaker, text=" ".join(buffer).strip(), index=len(turns)))
        turns = [t for t in turns if t.text]
        if not turns:
            raise TranscriptParseError("transcript contains no speaker turns")
        return turns
    return [TranscriptTurn(speaker="UNKNOWN", text=" ".join(lines), index=0)]


def turns_to_text(turns: list[TranscriptTurn]) -> str:
    return "\n".join(f"{t.normalized_speaker()}: {t.text}" for t in turns)
