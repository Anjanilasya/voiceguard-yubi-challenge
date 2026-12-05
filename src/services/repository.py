"""Audit persistence with duplicate suppression and batch-safe writes."""

from __future__ import annotations

import json
import logging
import sqlite3
from typing import Any

from src.database import row_to_dict, rows_to_dicts, transaction
from src.models.schemas import AuditResult, Finding, TranscriptTurn
from src.services.audit_engine import content_hash
from src.services.masking import mask_finding, mask_turns, mask_value
from src.services.transcript_parser import turns_to_text

logger = logging.getLogger("voiceguard.repo")


class AuditRepository:
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    def find_duplicate(self, conversation_id: str | None, digest: str | None) -> dict | None:
        if conversation_id:
            row = self.conn.execute(
                "SELECT * FROM conversations WHERE conversation_id = ?",
                (conversation_id,),
            ).fetchone()
            if row:
                return row_to_dict(row)
        if digest:
            row = self.conn.execute(
                "SELECT * FROM conversations WHERE content_hash = ? ORDER BY id ASC LIMIT 1",
                (digest,),
            ).fetchone()
            if row:
                return row_to_dict(row)
        return None

    def save_result(self, result: AuditResult) -> dict[str, Any]:
        digest = content_hash(result.turns) if result.turns else f"failed:{result.conversation_id}:{result.failure_reason}"
        existing = self.find_duplicate(result.conversation_id, digest if result.status == "audited" else None)
        if existing and existing["conversation_id"] == result.conversation_id:
            loaded = self.get_conversation(existing["conversation_id"], masked=False)
            loaded["duplicate"] = True
            loaded["duplicate_of"] = existing["conversation_id"]
            return loaded
        if existing and result.status == "audited" and existing["status"] == "audited":
            loaded = self.get_conversation(existing["conversation_id"], masked=False)
            loaded["duplicate"] = True
            loaded["duplicate_of"] = existing["conversation_id"]
            loaded["submitted_conversation_id"] = result.conversation_id
            return loaded

        turns_payload = [{"speaker": t.normalized_speaker(), "text": t.text, "index": t.index} for t in result.turns]
        with transaction(self.conn):
            self.conn.execute(
                """
                INSERT INTO conversations (
                    conversation_id, content_hash, timestamp, source, raw_transcript, turns_json, status, failure_reason
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    result.conversation_id,
                    digest,
                    result.timestamp,
                    result.source,
                    turns_to_text(result.turns) if result.turns else "",
                    json.dumps(turns_payload),
                    result.status,
                    result.failure_reason,
                ),
            )
            self.conn.execute(
                """
                INSERT INTO audits (
                    conversation_id, risk_score, risk_category, violation_count, highest_severity,
                    finding_count, is_flagged, status, failure_reason, scoring_formula
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    result.conversation_id,
                    result.risk_score,
                    result.risk_category,
                    result.violation_count,
                    result.highest_severity,
                    len(result.findings),
                    1 if result.is_flagged or result.status == "failed" else 0,
                    result.status,
                    result.failure_reason,
                    result.scoring_formula,
                ),
            )
            for finding in result.findings:
                self.conn.execute(
                    """
                    INSERT INTO findings (
                        conversation_id, category, severity, classification, excerpt, explanation,
                        speaker, corrective_action, start_offset, end_offset
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        result.conversation_id,
                        finding.category,
                        finding.severity,
                        finding.classification,
                        finding.excerpt,
                        finding.explanation,
                        finding.speaker,
                        finding.corrective_action,
                        finding.start_offset,
                        finding.end_offset,
                    ),
                )
        logger.info(
            "saved cid=%s status=%s flagged=%s violations=%s",
            result.conversation_id,
            result.status,
            result.is_flagged,
            result.violation_count,
        )
        payload = self.get_conversation(result.conversation_id, masked=False)
        payload["duplicate"] = False
        return payload

    def get_conversation(self, conversation_id: str, masked: bool = True) -> dict[str, Any]:
        conv = row_to_dict(
            self.conn.execute("SELECT * FROM conversations WHERE conversation_id = ?", (conversation_id,)).fetchone()
        )
        if not conv:
            raise KeyError(conversation_id)
        audit = row_to_dict(
            self.conn.execute("SELECT * FROM audits WHERE conversation_id = ?", (conversation_id,)).fetchone()
        )
        findings = rows_to_dicts(
            self.conn.execute(
                "SELECT * FROM findings WHERE conversation_id = ? ORDER BY id ASC",
                (conversation_id,),
            ).fetchall()
        )
        turns = json.loads(conv["turns_json"] or "[]")
        if masked:
            turns = mask_turns(turns)
            findings = [mask_finding(f) for f in findings]
            conv["raw_transcript"] = mask_value(conv.get("raw_transcript") or "")
        return {
            **conv,
            "audit": audit,
            "findings": findings,
            "turns": turns,
            "is_safe": bool(
                audit
                and audit["status"] == "audited"
                and not audit["is_flagged"]
                and not audit["failure_reason"]
            ),
        }

    def list_conversations(
        self,
        q: str | None = None,
        status: str | None = None,
        flagged: str | None = None,
        severity: str | None = None,
        category: str | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
        page: int = 1,
        page_size: int = 25,
    ) -> dict[str, Any]:
        clauses = ["1=1"]
        args: list[Any] = []
        if q:
            clauses.append("(c.conversation_id LIKE ? OR c.raw_transcript LIKE ?)")
            args.extend([f"%{q}%", f"%{q}%"])
        if status in {"audited", "failed"}:
            clauses.append("c.status = ?")
            args.append(status)
        if flagged == "true":
            clauses.append("a.is_flagged = 1")
        elif flagged == "false":
            clauses.append("a.is_flagged = 0 AND c.status = 'audited'")
        if severity:
            clauses.append("a.highest_severity = ?")
            args.append(severity)
        if category:
            clauses.append(
                "EXISTS (SELECT 1 FROM findings f WHERE f.conversation_id = c.conversation_id AND f.category = ?)"
            )
            args.append(category)
        if date_from:
            clauses.append("c.timestamp >= ?")
            args.append(date_from)
        if date_to:
            clauses.append("c.timestamp <= ?")
            args.append(date_to + "T23:59:59Z" if len(date_to) == 10 else date_to)
        where = " AND ".join(clauses)
        total = self.conn.execute(
            f"SELECT COUNT(*) AS n FROM conversations c JOIN audits a ON a.conversation_id = c.conversation_id WHERE {where}",
            args,
        ).fetchone()["n"]
        page = max(1, page)
        offset = (page - 1) * page_size
        rows = rows_to_dicts(
            self.conn.execute(
                f"""
                SELECT c.conversation_id, c.timestamp, c.source, c.status, c.failure_reason,
                       a.risk_score, a.risk_category, a.violation_count, a.highest_severity, a.is_flagged
                FROM conversations c
                JOIN audits a ON a.conversation_id = c.conversation_id
                WHERE {where}
                ORDER BY c.timestamp DESC, c.id DESC
                LIMIT ? OFFSET ?
                """,
                [*args, page_size, offset],
            ).fetchall()
        )
        return {"total": total, "page": page, "page_size": page_size, "items": rows}

    def stats(self, date_from: str | None = None, date_to: str | None = None) -> dict[str, Any]:
        clauses = ["1=1"]
        args: list[Any] = []
        if date_from:
            clauses.append("c.timestamp >= ?")
            args.append(date_from)
        if date_to:
            clauses.append("c.timestamp <= ?")
            args.append(date_to + "T23:59:59Z" if len(date_to) == 10 else date_to)
        where = " AND ".join(clauses)
        totals = row_to_dict(
            self.conn.execute(
                f"""
                SELECT
                  COUNT(*) AS total,
                  SUM(CASE WHEN c.status = 'audited' AND a.is_flagged = 0 THEN 1 ELSE 0 END) AS safe_count,
                  SUM(CASE WHEN a.is_flagged = 1 AND c.status = 'audited' THEN 1 ELSE 0 END) AS flagged_count,
                  SUM(CASE WHEN c.status = 'failed' THEN 1 ELSE 0 END) AS failed_count,
                  SUM(CASE WHEN a.highest_severity = 'CRITICAL' THEN 1 ELSE 0 END) AS critical_conversations,
                  AVG(CASE WHEN a.risk_score IS NOT NULL THEN a.risk_score END) AS avg_risk
                FROM conversations c
                JOIN audits a ON a.conversation_id = c.conversation_id
                WHERE {where}
                """,
                args,
            ).fetchone()
        )
        by_category = rows_to_dicts(
            self.conn.execute(
                f"""
                SELECT f.category, COUNT(*) AS n
                FROM findings f
                JOIN conversations c ON c.conversation_id = f.conversation_id
                WHERE {where} AND f.classification = 'actual'
                GROUP BY f.category
                """,
                args,
            ).fetchall()
        )
        by_severity = rows_to_dicts(
            self.conn.execute(
                f"""
                SELECT f.severity, COUNT(*) AS n
                FROM findings f
                JOIN conversations c ON c.conversation_id = f.conversation_id
                WHERE {where} AND f.classification = 'actual'
                GROUP BY f.severity
                """,
                args,
            ).fetchall()
        )
        trend = rows_to_dicts(
            self.conn.execute(
                f"""
                SELECT substr(c.timestamp, 1, 10) AS day, AVG(a.risk_score) AS avg_score, COUNT(*) AS n
                FROM conversations c
                JOIN audits a ON a.conversation_id = c.conversation_id
                WHERE {where} AND a.risk_score IS NOT NULL
                GROUP BY substr(c.timestamp, 1, 10)
                ORDER BY day ASC
                """,
                args,
            ).fetchall()
        )
        recent = rows_to_dicts(
            self.conn.execute(
                f"""
                SELECT c.conversation_id, c.timestamp, a.risk_score, a.risk_category, a.highest_severity, a.violation_count
                FROM conversations c
                JOIN audits a ON a.conversation_id = c.conversation_id
                WHERE {where} AND a.is_flagged = 1
                ORDER BY c.timestamp DESC
                LIMIT 8
                """,
                args,
            ).fetchall()
        )
        critical_findings = self.conn.execute(
            f"""
            SELECT COUNT(*) AS n FROM findings f
            JOIN conversations c ON c.conversation_id = f.conversation_id
            WHERE {where} AND f.severity = 'CRITICAL' AND f.classification = 'actual'
            """,
            args,
        ).fetchone()["n"]
        return {
            **(totals or {}),
            "critical_violations": critical_findings,
            "by_category": by_category,
            "by_severity": by_severity,
            "trend": trend,
            "recent_flagged": recent,
        }

    def export_rows(self, **filters) -> list[dict[str, Any]]:
        listing = self.list_conversations(page=1, page_size=100000, **filters)
        rows = []
        for item in listing["items"]:
            detail = self.get_conversation(item["conversation_id"], masked=True)
            categories = sorted({f["category"] for f in detail["findings"] if f["classification"] == "actual"})
            rows.append(
                {
                    "conversation_id": item["conversation_id"],
                    "timestamp": item["timestamp"],
                    "status": item["status"],
                    "risk_score": item["risk_score"],
                    "risk_category": item["risk_category"],
                    "violation_count": item["violation_count"],
                    "highest_severity": item["highest_severity"],
                    "is_flagged": item["is_flagged"],
                    "failure_reason": item["failure_reason"],
                    "categories": "|".join(categories),
                    "transcript_masked": detail["raw_transcript"],
                }
            )
        return rows
