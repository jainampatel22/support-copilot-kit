"""SQLite storage: documents, chunks (with embeddings), traces, drafts and the
audit log. One file, so the whole index lives wherever the customer puts it."""
from __future__ import annotations

import hashlib
import json
import sqlite3
import time
import uuid
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path

from .obs import log

SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
  doc_id TEXT PRIMARY KEY,
  source TEXT NOT NULL,
  source_type TEXT NOT NULL,
  title TEXT NOT NULL,
  url TEXT NOT NULL,
  updated TEXT,
  content_hash TEXT NOT NULL,
  redactions TEXT NOT NULL DEFAULT '{}',
  indexed_at REAL NOT NULL,
  meta TEXT NOT NULL DEFAULT '{}',
  visibility TEXT NOT NULL DEFAULT 'public'
);
CREATE TABLE IF NOT EXISTS chunks (
  chunk_id TEXT PRIMARY KEY,
  doc_id TEXT NOT NULL REFERENCES documents(doc_id) ON DELETE CASCADE,
  ord INTEGER NOT NULL,
  section TEXT NOT NULL,
  text TEXT NOT NULL,
  embedding BLOB,
  embed_model TEXT
);
CREATE INDEX IF NOT EXISTS chunks_doc ON chunks(doc_id);
CREATE TABLE IF NOT EXISTS traces (
  trace_id TEXT PRIMARY KEY,
  created_at REAL NOT NULL,
  kind TEXT NOT NULL,
  query TEXT NOT NULL,
  decision TEXT NOT NULL,
  payload TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS drafts (
  draft_id TEXT PRIMARY KEY,
  trace_id TEXT NOT NULL,
  created_at REAL NOT NULL,
  customer_message TEXT NOT NULL,
  draft_text TEXT NOT NULL,
  status TEXT NOT NULL,
  reviewed_by TEXT,
  reviewed_at REAL,
  final_text TEXT
);
CREATE TABLE IF NOT EXISTS source_runs (
  source TEXT PRIMARY KEY,
  kind TEXT NOT NULL,
  visibility TEXT NOT NULL,
  status TEXT NOT NULL,          -- ok | incomplete | error
  docs_loaded INTEGER NOT NULL,
  docs_kept INTEGER NOT NULL,    -- documents left in the index from this source
  errors TEXT NOT NULL DEFAULT '[]',
  ran_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS feedback (
  feedback_id TEXT PRIMARY KEY,
  trace_id TEXT NOT NULL,
  created_at REAL NOT NULL,
  agent TEXT NOT NULL,
  verdict TEXT NOT NULL,         -- helpful | wrong
  question TEXT NOT NULL,
  answer TEXT NOT NULL,
  cited TEXT NOT NULL DEFAULT '[]',
  correct_source TEXT,
  note TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS audit (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts REAL NOT NULL,
  actor TEXT NOT NULL,
  action TEXT NOT NULL,
  target TEXT,
  detail TEXT NOT NULL DEFAULT '{}'
);
"""


def connect(path: Path | str) -> sqlite3.Connection:
    if str(path) != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    conn.executescript(SCHEMA)
    # Databases from v1 have no visibility column. Old rows default to public
    # and are re-indexed with the configured visibility on the next run.
    cols = {r["name"] for r in conn.execute("PRAGMA table_info(documents)")}
    if "visibility" not in cols:
        conn.execute("ALTER TABLE documents ADD COLUMN visibility TEXT NOT NULL DEFAULT 'public'")
        conn.execute("UPDATE documents SET content_hash = ''")  # force a re-index
        conn.commit()
    return conn


# Public demo only: the operation id the browser sent with a request (X-Demo-Op), and how many ids
# of each prefix that request has made so far. While it is set, ids are derived from it, so any
# serverless instance that replays the same operation writes the same trace, draft and feedback ids.
_OP: ContextVar[tuple[str, dict[str, int]] | None] = ContextVar("demo_op", default=None)


@contextmanager
def ids_from_op(op_id: str | None):
    token = _OP.set((op_id, {}) if op_id else None)
    try:
        yield
    finally:
        _OP.reset(token)


def new_id(prefix: str) -> str:
    op = _OP.get()
    if op is None:
        return f"{prefix}_{uuid.uuid4().hex[:12]}"
    op_id, made = op
    n = made.get(prefix, 0)
    made[prefix] = n + 1
    return f"{prefix}_{hashlib.sha256(f'{op_id}:{prefix}:{n}'.encode()).hexdigest()[:12]}"


def audit(conn: sqlite3.Connection, actor: str, action: str, target: str | None = None, detail: dict | None = None) -> None:
    # Mirrored to the JSON log first, so the trail survives a restore from an older backup.
    log("audit", actor=actor, action=action, target=target, detail=detail or {})
    conn.execute(
        "INSERT INTO audit (ts, actor, action, target, detail) VALUES (?,?,?,?,?)",
        (time.time(), actor, action, target, json.dumps(detail or {})),
    )
    conn.commit()


def list_audit(conn: sqlite3.Connection, limit: int = 200) -> list[dict]:
    rows = conn.execute("SELECT * FROM audit ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    return [{**dict(r), "detail": json.loads(r["detail"])} for r in rows]


def save_trace(conn: sqlite3.Connection, trace_id: str, kind: str, query: str, decision: str, payload: dict) -> None:
    conn.execute(
        "INSERT INTO traces (trace_id, created_at, kind, query, decision, payload) VALUES (?,?,?,?,?,?)",
        (trace_id, time.time(), kind, query, decision, json.dumps(payload)),
    )
    conn.commit()


def get_trace(conn: sqlite3.Connection, trace_id: str) -> dict | None:
    r = conn.execute("SELECT * FROM traces WHERE trace_id = ?", (trace_id,)).fetchone()
    return {**dict(r), "payload": json.loads(r["payload"])} if r else None


def list_traces(conn: sqlite3.Connection, limit: int = 50) -> list[dict]:
    rows = conn.execute(
        "SELECT trace_id, created_at, kind, query, decision FROM traces ORDER BY created_at DESC LIMIT ?", (limit,)
    ).fetchall()
    return [dict(r) for r in rows]


def list_drafts(conn: sqlite3.Connection, status: str | None = None, limit: int = 100) -> list[dict]:
    sql = (
        "SELECT d.draft_id, d.trace_id, d.created_at, d.customer_message, d.draft_text, d.status,"
        " d.reviewed_by, d.reviewed_at, d.final_text, t.decision FROM drafts d"
        " LEFT JOIN traces t ON t.trace_id = d.trace_id"
    )
    args: tuple = ()
    if status:
        sql += " WHERE d.status = ?"
        args = (status,)
    sql += " ORDER BY d.created_at DESC LIMIT ?"
    rows = conn.execute(sql, args + (limit,)).fetchall()
    return [dict(r) for r in rows]


def list_feedback(conn: sqlite3.Connection, verdict: str | None = None, limit: int = 200) -> list[dict]:
    sql, args = "SELECT * FROM feedback", ()
    if verdict:
        sql, args = sql + " WHERE verdict = ?", (verdict,)
    rows = conn.execute(sql + " ORDER BY created_at DESC LIMIT ?", args + (limit,)).fetchall()
    return [{**dict(r), "cited": json.loads(r["cited"])} for r in rows]


def feedback_summary(conn: sqlite3.Connection) -> dict:
    counts = dict(conn.execute("SELECT verdict, COUNT(*) FROM feedback GROUP BY verdict").fetchall())
    return {"helpful": counts.get("helpful", 0), "wrong": counts.get("wrong", 0),
            "recent": list_feedback(conn, limit=8)}
