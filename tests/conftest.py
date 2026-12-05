from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.app import create_app
from src.database import connect, init_db
from src.services.audit_engine import AuditEngine
from src.services.batch_processor import BatchProcessor
from src.services.repository import AuditRepository


@pytest.fixture()
def db_path(tmp_path):
    return str(tmp_path / "test.db")


@pytest.fixture()
def conn(db_path):
    connection = connect(db_path)
    init_db(connection)
    yield connection
    connection.close()


@pytest.fixture()
def engine():
    return AuditEngine()


@pytest.fixture()
def repo(conn):
    return AuditRepository(conn)


@pytest.fixture()
def batch(engine, repo):
    return BatchProcessor(engine, repo, batch_size=10)


@pytest.fixture()
def app(db_path):
    application = create_app({"TESTING": True, "DATABASE_PATH": db_path})
    return application


@pytest.fixture()
def client(app):
    return app.test_client()
