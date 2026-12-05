from __future__ import annotations

import csv
import io

from flask import Blueprint, Response, current_app, g, jsonify, request

from src.config import Config, scoring_formula_text
from src.services.masking import mask_finding, mask_turns, mask_value
from src.services.report_service import summarize_export

api_bp = Blueprint("api", __name__)


def _filters() -> dict:
    return {
        "q": request.args.get("q") or None,
        "status": request.args.get("status") or None,
        "flagged": request.args.get("flagged") or None,
        "severity": request.args.get("severity") or None,
        "category": request.args.get("category") or None,
        "date_from": request.args.get("date_from") or None,
        "date_to": request.args.get("date_to") or None,
    }


@api_bp.get("/health")
def health():
    return jsonify({"status": "ok", "service": "voiceguard"})


@api_bp.get("/config")
def config():
    return jsonify(
        {
            "formula": scoring_formula_text(),
            "weights": {
                "LOW": Config.WEIGHT_LOW,
                "MEDIUM": Config.WEIGHT_MEDIUM,
                "HIGH": Config.WEIGHT_HIGH,
                "CRITICAL": Config.WEIGHT_CRITICAL,
            },
            "batch_size": current_app.config.get("BATCH_SIZE", Config.BATCH_SIZE),
        }
    )


@api_bp.post("/audit")
def audit_one():
    payload = request.get_json(silent=True) or {}
    transcript = payload.get("transcript", payload.get("turns"))
    result = g.engine.analyze(
        transcript,
        conversation_id=payload.get("conversation_id"),
        timestamp=payload.get("timestamp"),
        source=payload.get("source") or "manual",
    )
    saved = g.repo.save_result(result)
    return jsonify(_public_detail(saved)), 200 if result.status == "audited" else 422


@api_bp.post("/audit/batch")
def audit_batch():
    payload = request.get_json(silent=True) or {}
    items = payload.get("conversations") or payload.get("items") or []
    if not isinstance(items, list):
        return jsonify({"error": "conversations must be a list"}), 400
    summary = g.batch.process_items(items, source=payload.get("source") or "batch")
    return jsonify(summary)


@api_bp.post("/upload")
def upload_csv():
    if "file" not in request.files:
        return jsonify({"error": "file field is required"}), 400
    upload = request.files["file"]
    data = upload.read()
    max_bytes = current_app.config.get("MAX_UPLOAD_BYTES", Config.MAX_UPLOAD_BYTES)
    if len(data) > max_bytes:
        return jsonify({"error": "file too large"}), 400
    try:
        summary = g.batch.process_csv(data, source="csv")
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    return jsonify(summary)


@api_bp.get("/stats")
def stats():
    return jsonify(g.repo.stats(date_from=request.args.get("date_from"), date_to=request.args.get("date_to")))


@api_bp.get("/conversations")
def list_conversations():
    page = int(request.args.get("page") or 1)
    page_size = min(100, int(request.args.get("page_size") or current_app.config.get("PAGE_SIZE", 25)))
    return jsonify(g.repo.list_conversations(page=page, page_size=page_size, **_filters()))


@api_bp.get("/conversations/<conversation_id>")
def get_conversation(conversation_id: str):
    try:
        detail = g.repo.get_conversation(conversation_id, masked=True)
    except KeyError:
        return jsonify({"error": "not_found"}), 404
    return jsonify(_public_detail(detail))


@api_bp.get("/reports/summary")
def report_summary():
    rows = g.repo.export_rows(**_filters())
    return jsonify(summarize_export(rows))


@api_bp.get("/export")
def export_csv():
    rows = g.repo.export_rows(**_filters())
    buf = io.StringIO()
    writer = csv.DictWriter(
        buf,
        fieldnames=[
            "conversation_id",
            "timestamp",
            "status",
            "risk_score",
            "risk_category",
            "violation_count",
            "highest_severity",
            "is_flagged",
            "failure_reason",
            "categories",
            "transcript_masked",
        ],
    )
    writer.writeheader()
    writer.writerows(rows)
    return Response(
        buf.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=voiceguard_audit_export.csv"},
    )


def _public_detail(detail: dict) -> dict:
    audit = detail.get("audit") or {}
    findings = [mask_finding(f) for f in detail.get("findings") or []]
    turns = mask_turns(detail.get("turns") or [])
    return {
        "conversation_id": detail.get("conversation_id"),
        "timestamp": detail.get("timestamp"),
        "source": detail.get("source"),
        "status": detail.get("status"),
        "failure_reason": detail.get("failure_reason"),
        "duplicate": bool(detail.get("duplicate")),
        "duplicate_of": detail.get("duplicate_of"),
        "is_safe": detail.get("is_safe"),
        "raw_transcript": mask_value(detail.get("raw_transcript") or ""),
        "turns": turns,
        "findings": findings,
        "audit": {
            "risk_score": audit.get("risk_score"),
            "risk_category": audit.get("risk_category"),
            "violation_count": audit.get("violation_count"),
            "highest_severity": audit.get("highest_severity"),
            "is_flagged": bool(audit.get("is_flagged")),
            "status": audit.get("status"),
            "scoring_formula": audit.get("scoring_formula"),
            "failure_reason": audit.get("failure_reason"),
        },
    }
