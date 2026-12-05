"""Flask application factory for VoiceGuard."""

from __future__ import annotations

import logging
from pathlib import Path

from flask import Flask, g

from src.config import Config
from src.database import connect, init_db
from src.routes.api import api_bp
from src.routes.views import views_bp
from src.services.audit_engine import AuditEngine
from src.services.batch_processor import BatchProcessor
from src.services.repository import AuditRepository
from src.utils.logging_config import setup_logging

ROOT = Path(__file__).resolve().parent.parent


def create_app(overrides: dict | None = None) -> Flask:
    app = Flask(
        __name__,
        template_folder=str(ROOT / "templates"),
        static_folder=str(ROOT / "static"),
    )
    app.config.from_object(Config)
    if overrides:
        app.config.update(overrides)

    setup_logging(app.config.get("LOG_LEVEL", "INFO"), app.config.get("LOG_FILE", str(ROOT / "data" / "voiceguard.log")))
    db_path = app.config["DATABASE_PATH"]
    app.config["_db_conn"] = None

    def get_conn():
        conn = app.config.get("_db_conn")
        if conn is None:
            conn = connect(db_path)
            init_db(conn)
            app.config["_db_conn"] = conn
        return conn

    @app.before_request
    def _bind():
        g.db = get_conn()
        g.repo = AuditRepository(g.db)
        g.engine = AuditEngine()
        g.batch = BatchProcessor(g.engine, g.repo, batch_size=app.config.get("BATCH_SIZE", Config.BATCH_SIZE))

    @app.teardown_appcontext
    def _close(_exc):
        pass

    app.register_blueprint(views_bp)
    app.register_blueprint(api_bp, url_prefix="/api")

    @app.errorhandler(404)
    def _404(_e):
        from flask import jsonify, request

        if request.path.startswith("/api/"):
            return jsonify({"error": "not_found"}), 404
        return _e

    logging.getLogger("voiceguard").info("VoiceGuard started db=%s", db_path)
    return app
