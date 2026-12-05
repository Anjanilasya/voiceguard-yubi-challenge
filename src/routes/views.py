from flask import Blueprint, render_template, request

from src.config import scoring_formula_text

views_bp = Blueprint("views", __name__)


@views_bp.get("/")
def dashboard():
    return render_template("dashboard.html", formula=scoring_formula_text())


@views_bp.get("/audit")
def audit():
    return render_template("audit.html", formula=scoring_formula_text())


@views_bp.get("/conversations")
def conversations():
    return render_template("conversations.html")


@views_bp.get("/conversations/<conversation_id>")
def conversation_detail(conversation_id: str):
    return render_template("conversation_detail.html", conversation_id=conversation_id)


@views_bp.get("/reports")
def reports():
    return render_template("reports.html")
