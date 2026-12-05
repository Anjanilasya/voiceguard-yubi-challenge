"""Batch audit processing that isolates per-item failures."""

from __future__ import annotations

import csv
import io
import logging
from typing import Any, Iterable

from src.config import Config
from src.services.audit_engine import AuditEngine
from src.services.repository import AuditRepository
from src.services.transcript_parser import utc_now

logger = logging.getLogger("voiceguard.batch")


class BatchProcessor:
    def __init__(self, engine: AuditEngine, repo: AuditRepository, batch_size: int | None = None):
        self.engine = engine
        self.repo = repo
        self.batch_size = batch_size or Config.BATCH_SIZE

    def process_items(self, items: Iterable[dict[str, Any]], source: str = "batch") -> dict[str, Any]:
        succeeded: list[dict[str, Any]] = []
        failed: list[dict[str, Any]] = []
        duplicates = 0
        buffer: list[dict[str, Any]] = []

        def flush(chunk: list[dict[str, Any]]) -> None:
            for item in chunk:
                cid = (item.get("conversation_id") or "").strip() or None
                ts = item.get("timestamp")
                transcript = item.get("transcript")
                if transcript is None and item.get("turns") is not None:
                    transcript = item.get("turns")
                try:
                    result = self.engine.analyze(
                        transcript,
                        conversation_id=cid,
                        timestamp=ts,
                        source=item.get("source") or source,
                    )
                    saved = self.repo.save_result(result)
                    if saved.get("duplicate"):
                        duplicates_holder[0] += 1
                    record = {
                        "conversation_id": saved["conversation_id"],
                        "status": saved["status"],
                        "duplicate": bool(saved.get("duplicate")),
                        "risk_score": (saved.get("audit") or {}).get("risk_score"),
                        "is_flagged": (saved.get("audit") or {}).get("is_flagged"),
                        "failure_reason": saved.get("failure_reason"),
                    }
                    if saved["status"] == "failed":
                        failed.append(record)
                    else:
                        succeeded.append(record)
                except Exception as exc:  # isolate one conversation from the rest of the batch
                    logger.exception("batch item persistence failed cid=%s", cid)
                    failure_id = cid or f"failed_{len(failed) + len(succeeded) + 1}"
                    try:
                        from src.services.invariant_validator import failed_result

                        saved = self.repo.save_result(
                            failed_result(failure_id, utc_now(), f"batch_error: {exc}", source=source)
                        )
                        failed.append(
                            {
                                "conversation_id": saved["conversation_id"],
                                "status": "failed",
                                "duplicate": False,
                                "risk_score": None,
                                "is_flagged": 1,
                                "failure_reason": saved.get("failure_reason"),
                            }
                        )
                    except Exception as persist_exc:  # still must not drop successful peers
                        logger.exception("could not persist failure record")
                        failed.append(
                            {
                                "conversation_id": failure_id,
                                "status": "failed",
                                "duplicate": False,
                                "risk_score": None,
                                "is_flagged": 1,
                                "failure_reason": f"batch_error: {exc}; persist_error: {persist_exc}",
                            }
                        )

        duplicates_holder = [0]
        for item in items:
            buffer.append(item)
            if len(buffer) >= self.batch_size:
                flush(buffer)
                buffer = []
        if buffer:
            flush(buffer)
        duplicates = duplicates_holder[0]
        return {
            "processed": len(succeeded) + len(failed),
            "succeeded": len(succeeded),
            "failed": len(failed),
            "duplicates": duplicates,
            "results": succeeded + failed,
        }

    def process_csv(self, raw: str | bytes, source: str = "csv") -> dict[str, Any]:
        text = raw.decode("utf-8-sig") if isinstance(raw, bytes) else raw
        reader = csv.DictReader(io.StringIO(text))
        if not reader.fieldnames:
            raise ValueError("CSV is missing a header row")
        fields = [f.strip() for f in reader.fieldnames]
        items = []
        if "transcript" in fields:
            for row in reader:
                items.append(
                    {
                        "conversation_id": (row.get("conversation_id") or "").strip(),
                        "timestamp": (row.get("timestamp") or "").strip(),
                        "transcript": row.get("transcript") or "",
                        "source": source,
                    }
                )
        elif "text" in fields or "utterance" in fields:
            grouped: dict[str, dict[str, Any]] = {}
            order: list[str] = []
            for idx, row in enumerate(reader):
                cid = (row.get("conversation_id") or f"csv_row_{idx}").strip()
                if cid not in grouped:
                    grouped[cid] = {
                        "conversation_id": cid,
                        "timestamp": (row.get("timestamp") or "").strip(),
                        "turns": [],
                        "source": source,
                    }
                    order.append(cid)
                grouped[cid]["turns"].append(
                    {
                        "speaker": row.get("speaker") or "UNKNOWN",
                        "text": row.get("text") or row.get("utterance") or "",
                    }
                )
            items = [grouped[cid] for cid in order]
        else:
            raise ValueError("CSV must include a transcript column or speaker+text columns")
        return self.process_items(items, source=source)
