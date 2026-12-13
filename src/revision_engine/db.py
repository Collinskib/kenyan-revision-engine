from __future__ import annotations

import hashlib
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = """
PRAGMA journal_mode=WAL;
CREATE TABLE IF NOT EXISTS papers (
  paper_id TEXT PRIMARY KEY,
  source_hash TEXT,
  rights_status TEXT NOT NULL DEFAULT 'unverified',
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS questions (
  paper_id TEXT NOT NULL,
  question_id TEXT NOT NULL,
  question_number INTEGER,
  status TEXT NOT NULL DEFAULT 'extracted',
  updated_at TEXT NOT NULL,
  PRIMARY KEY (paper_id, question_id)
);
CREATE TABLE IF NOT EXISTS artifacts (
  artifact_id INTEGER PRIMARY KEY AUTOINCREMENT,
  paper_id TEXT NOT NULL,
  question_id TEXT,
  kind TEXT NOT NULL,
  path TEXT NOT NULL,
  sha256 TEXT,
  status TEXT NOT NULL,
  created_at TEXT NOT NULL,
  UNIQUE (paper_id, question_id, kind, path)
);
CREATE TABLE IF NOT EXISTS model_runs (
  run_id INTEGER PRIMARY KEY AUTOINCREMENT,
  paper_id TEXT NOT NULL,
  question_id TEXT,
  stage TEXT NOT NULL,
  model TEXT,
  prompt_version TEXT,
  input_hash TEXT,
  output_hash TEXT,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS quality_checks (
  check_id INTEGER PRIMARY KEY AUTOINCREMENT,
  paper_id TEXT NOT NULL,
  question_id TEXT,
  report_path TEXT NOT NULL,
  overall_passed INTEGER NOT NULL,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS approvals (
  approval_id INTEGER PRIMARY KEY AUTOINCREMENT,
  paper_id TEXT NOT NULL,
  question_id TEXT,
  artifact_kind TEXT NOT NULL,
  approved_by TEXT,
  approved_at TEXT,
  artifact_hash TEXT,
  notes TEXT
);
CREATE TABLE IF NOT EXISTS publications (
  publication_id INTEGER PRIMARY KEY AUTOINCREMENT,
  paper_id TEXT NOT NULL,
  question_id TEXT,
  platform TEXT NOT NULL,
  privacy_status TEXT NOT NULL DEFAULT 'private',
  remote_id TEXT,
  approved INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL
);
"""


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def sha256_file(path: Path) -> str | None:
    if not path.exists() or not path.is_file():
        return None
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def connect(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.executescript(SCHEMA)
    return conn


def record_paper(conn: sqlite3.Connection, paper_id: str, source_hash: str | None) -> None:
    conn.execute(
        "INSERT INTO papers (paper_id, source_hash, rights_status, created_at) VALUES (?, ?, 'unverified', ?) "
        "ON CONFLICT(paper_id) DO UPDATE SET source_hash=excluded.source_hash",
        (paper_id, source_hash, utc_now()),
    )
    conn.commit()


def record_question(conn: sqlite3.Connection, paper_id: str, question_id: str, question_number: int, status: str) -> None:
    conn.execute(
        "INSERT INTO questions (paper_id, question_id, question_number, status, updated_at) VALUES (?, ?, ?, ?, ?) "
        "ON CONFLICT(paper_id, question_id) DO UPDATE SET status=excluded.status, updated_at=excluded.updated_at",
        (paper_id, question_id, question_number, status, utc_now()),
    )
    conn.commit()


def record_artifact(conn: sqlite3.Connection, paper_id: str, question_id: str | None, kind: str, path: Path, status: str = "created") -> None:
    conn.execute(
        "INSERT INTO artifacts (paper_id, question_id, kind, path, sha256, status, created_at) VALUES (?, ?, ?, ?, ?, ?, ?) "
        "ON CONFLICT(paper_id, question_id, kind, path) DO UPDATE SET sha256=excluded.sha256, status=excluded.status",
        (paper_id, question_id, kind, str(path), sha256_file(path), status, utc_now()),
    )
    conn.commit()


def record_qc(conn: sqlite3.Connection, paper_id: str, question_id: str, report_path: Path, overall_passed: bool) -> None:
    conn.execute(
        "INSERT INTO quality_checks (paper_id, question_id, report_path, overall_passed, created_at) VALUES (?, ?, ?, ?, ?)",
        (paper_id, question_id, str(report_path), int(overall_passed), utc_now()),
    )
    conn.commit()
