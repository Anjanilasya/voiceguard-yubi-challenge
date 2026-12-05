"""SQLite persistence with WAL, unique conversation IDs, and duplicate protection."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Generator, Iterable

SCHEMA = """
PRAGMA foreign_keys = ON;
PRAGMA journal_mode = WAL;
PRAGMA busy_timeout = 5000;

CREATE TABLE IF NOT EXISTS conversations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    conversation_id TEXT NOT NULL UNIQUE,
    content_hash TEXT NOT NULL,
    timestamp TEXT NOT NULL,
    source TEXT NOT NULL,
    raw_transcript TEXT NOT NULL,
    turns_json TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('audited', 'failed')),
    failure_reason TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_conversations_hash ON conversations(content_hash);
CREATE INDEX IF NOT EXISTS idx_conversations_ts ON conversations(timestamp);
CREATE INDEX IF NOT EXISTS idx_conversations_status ON conversations(status);

CREATE TABLE IF NOT EXISTS audits (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    conversation_id TEXT NOT NULL UNIQUE,
    risk_score INTEGER,
    risk_category TEXT,
    violation_count INTEGER NOT NULL DEFAULT 0,
    highest_severity TEXT,
    finding_count INTEGER NOT NULL DEFAULT 0,
    is_flagged INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL CHECK (status IN ('audited', 'failed')),
    failure_reason TEXT,
    scoring_formula TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (conversation_id) REFERENCES conversations(conversation_id)
);

CREATE INDEX IF NOT EXISTS idx_audits_flagged ON audits(is_flagged);
CREATE INDEX IF NOT EXISTS idx_audits_score ON audits(risk_score);
CREATE INDEX IF NOT EXISTS idx_audits_created ON audits(created_at);

CREATE TABLE IF NOT EXISTS findings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    conversation_id TEXT NOT NULL,
    category TEXT NOT NULL,
    severity TEXT NOT NULL CHECK (severity IN ('LOW', 'MEDIUM', 'HIGH', 'CRITICAL')),
    classification TEXT NOT NULL CHECK (classification IN ('actual', 'suspicious', 'mention')),
    excerpt TEXT NOT NULL,
    explanation TEXT NOT NULL,
    speaker TEXT NOT NULL,
    corrective_action TEXT NOT NULL,
    start_offset INTEGER,
    end_offset INTEGER,
    FOREIGN KEY (conversation_id) REFERENCES conversations(conversation_id)
);

CREATE INDEX IF NOT EXISTS idx_findings_conv ON findings(conversation_id);
CREATE INDEX IF NOT EXISTS idx_findings_cat ON findings(category);
CREATE INDEX IF NOT EXISTS idx_findings_sev ON findings(severity);
"""


def ensure_parent(path: str) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)


def connect(db_path: str) -> sqlite3.Connection:
    if db_path != ":memory:":
        ensure_parent(db_path)
    conn = sqlite3.connect(db_path, check_same_thread=False, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 5000")
    if db_path != ":memory:":
        conn.execute("PRAGMA journal_mode = WAL")
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA)
    conn.commit()


@contextmanager
def transaction(conn: sqlite3.Connection) -> Generator[sqlite3.Connection, None, None]:
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise


def row_to_dict(row: sqlite3.Row | None) -> dict[str, Any] | None:
    if row is None:
        return None
    return dict(row)


def rows_to_dicts(rows: Iterable[sqlite3.Row]) -> list[dict[str, Any]]:
    return [dict(r) for r in rows]
