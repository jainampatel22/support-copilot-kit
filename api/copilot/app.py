"""HTTP API for the support copilot. There is no send endpoint on purpose:
drafts are approved by an agent and sent from the helpdesk by a human.

On Vercel (VERCEL is set) the filesystem is read-only except /tmp and instances
are short-lived: the database goes to /tmp and each new instance indexes the
fixtures at startup, so health and the first question are ready on a cold start.
Indexing never calls a chat model."""
from __future__ import annotations

import base64
import hmac
import json
import logging
import os
import re
import sqlite3
import time
from collections import OrderedDict
from typing import Literal

from fastapi import FastAPI, Header, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse
from pydantic import BaseModel, Field

from . import backup, config, customer, llm, metrics, store
from .embeddings import static_status
from .obs import REQUEST_ID, Timer, log, new_request_id, setup_logging
from .breaker import CHAT
from .retrieval import vector_status
from .service import Copilot
from .tools import TOOLS, SourceType

setup_logging()
# Fail at startup, not on the first question, if the customer config is wrong.
CUSTOMER = customer.current()
PUBLIC_DEMO = config.on_vercel()  # data resets when an instance restarts; the dashboard says so
# The index should be re-built at least this often (nightly cron). Older means the cron stopped.
STALE_AFTER_S = int(os.getenv("COPILOT_STALE_AFTER_S", str(2 * 86400)))

# A damaged database file stops the API at startup with exit code 3, which systemd does not
# restart-loop on (RestartPreventExitStatus=3). Serving on it gave 503s and a green health (December drill).
_db_file = config.db_path()
if _db_file.exists():
    _problem = backup.integrity(_db_file, quick=True)
    if _problem != "ok":
        log("db_corrupt", logging.CRITICAL, db=str(_db_file), error=_problem[:300],
            fix="Do not delete it. Stop here and restore the latest good backup: see 'Restore' in docs/RUNBOOK.md")
        raise SystemExit(3)

app = FastAPI(title="support-copilot-kit", version="0.3.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in os.getenv("COPILOT_CORS_ORIGINS", "http://localhost:3301").split(",")],
    allow_methods=["*"],
    allow_headers=["*"],
)

_copilot: Copilot | None = None
QUIET_PATHS = {"/api/metrics", "/api/health", "/api/ready"}  # scraped often; log only failures


def client_ip(request: Request) -> str:
    """The visitor, for the model-call rate limit. Vercel and nginx put the real client first in these headers."""
    for header in ("x-vercel-forwarded-for", "x-forwarded-for", "x-real-ip"):
        if value := request.headers.get(header, "").split(",")[0].strip():
            return value
    return request.client.host if request.client else "unknown"


@app.middleware("http")
async def request_log(request: Request, call_next):
    rid = new_request_id(request.headers.get("x-request-id"))
    token = REQUEST_ID.set(rid)
    ip_token = llm.CLIENT_IP.set(client_ip(request))
    timer = Timer()
    try:
        op_id = None
        if journal_on():
            if journal := request.headers.get("x-demo-journal"):
                replay_journal(journal)
            op = request.headers.get("x-demo-op", "")
            if OP_ID.fullmatch(op) and op not in APPLIED_OPS:
                _mark_applied(op)  # this instance applies it now; never replay it here
                op_id = op
        with store.ids_from_op(op_id):
            response = await call_next(request)
    except sqlite3.OperationalError as exc:  # locked or busy: another process holds the write lock
        log("db_busy", logging.ERROR, method=request.method, path=request.url.path, error=str(exc))
        response = JSONResponse({"detail": f"database busy ({exc}), try again shortly", "request_id": rid},
                                status_code=503, headers={"Retry-After": "10"})
    except sqlite3.DatabaseError as exc:
        log("db_error", logging.ERROR, method=request.method, path=request.url.path, error=str(exc))
        response = JSONResponse({"detail": f"database unavailable ({exc}); see docs/RUNBOOK.md",
                                 "request_id": rid}, status_code=503)
    except Exception:
        log("request_failed", logging.ERROR, exc_info=True, method=request.method, path=request.url.path)
        response = JSONResponse({"detail": "internal error", "request_id": rid}, status_code=500)
    response.headers["X-Request-ID"] = rid
    metrics.bump("http", str(response.status_code))
    if request.url.path not in QUIET_PATHS or response.status_code >= 400:
        log("request", logging.WARNING if response.status_code >= 500 else logging.INFO,
            method=request.method, path=request.url.path, status=response.status_code, duration_ms=timer.ms)
    REQUEST_ID.reset(token)
    llm.CLIENT_IP.reset(ip_token)
    return response


def copilot() -> Copilot:
    global _copilot
    if _copilot is None:
        conn = store.connect(config.db_path())
        _copilot = Copilot(conn)
        if not _copilot.index.chunks:
            _copilot.reindex(actor="startup")
    return _copilot


class AskIn(BaseModel):
    question: str = Field(min_length=1, max_length=4000)
    mode: Literal["answer", "draft"] = "answer"
    source_types: list[SourceType] | None = None
    agent_name: str = Field(default="Support agent", max_length=80)


class ReviewIn(BaseModel):
    agent_name: str = Field(min_length=1, max_length=80)
    final_text: str | None = Field(default=None, max_length=8000)


class FeedbackIn(BaseModel):
    trace_id: str
    verdict: Literal["helpful", "wrong"]
    agent_name: str = Field(min_length=1, max_length=80)
    correct_source: str | None = Field(default=None, max_length=200)
    note: str = Field(default="", max_length=2000)


class EscalateIn(BaseModel):
    trace_id: str
    agent_name: str = Field(min_length=1, max_length=80)
    note: str = Field(default="", max_length=2000)


# ---------------------------------------------------------------- public demo journal
# On Vercel several instances answer one visitor, each with its own /tmp database. The browser keeps
# a short journal of what it did (questions, drafts, reviews, feedback, escalations) and sends it with
# every request. An instance replays the entries it has not seen, through the same functions and
# checks as the real call, with the same ids (derived from the entry id) and never with a model call.
# Off unless on Vercel or COPILOT_DEMO_JOURNAL=1.
JOURNAL_MAX = 30
OP_ID = re.compile(r"[A-Za-z0-9-]{8,64}")
APPLIED_OPS: OrderedDict[str, None] = OrderedDict()
_JOURNAL_ROUTES = [
    re.compile(r"^/api/(ask|feedback|escalate)$"),
    re.compile(r"^/api/drafts/([^/]+)/(approve|reject)$"),
]


def journal_on() -> bool:
    return PUBLIC_DEMO or os.getenv("COPILOT_DEMO_JOURNAL") == "1"


def _mark_applied(op: str) -> None:
    APPLIED_OPS[op] = None
    while len(APPLIED_OPS) > 5000:
        APPLIED_OPS.popitem(last=False)


def _apply_journal_entry(path: str, body: dict) -> bool:
    c = copilot()
    if path == "/api/ask":
        a = AskIn(**body)
        c.ask(a.question, mode=a.mode, source_types=a.source_types, agent_name=a.agent_name, live=False)
    elif path == "/api/feedback":
        f = FeedbackIn(**body)
        c.feedback(f.trace_id, f.verdict, f.agent_name, f.correct_source, f.note)
    elif path == "/api/escalate":
        e = EscalateIn(**body)
        c.escalate(e.trace_id, e.agent_name, e.note)
    elif m := _JOURNAL_ROUTES[1].match(path):
        r = ReviewIn(**body)
        c.review_draft(m.group(1), m.group(2) == "approve", r.agent_name, r.final_text)
    else:
        return False
    return True


def replay_journal(header: str) -> int:
    """Apply journal entries this instance has not seen, oldest first. Returns how many were applied."""
    try:
        entries = json.loads(base64.urlsafe_b64decode(header + "=" * (-len(header) % 4)))
    except ValueError:
        return 0
    applied = 0
    for e in (entries if isinstance(entries, list) else [])[-JOURNAL_MAX:]:
        if not isinstance(e, dict):
            continue
        op, path, method = str(e.get("id", "")), str(e.get("path", "")), str(e.get("method", "")).upper()
        if not OP_ID.fullmatch(op) or op in APPLIED_OPS or method != "POST":
            continue
        _mark_applied(op)
        if not any(r.match(path) for r in _JOURNAL_ROUTES):
            continue
        try:
            with store.ids_from_op(op):
                applied += _apply_journal_entry(path, e.get("body") or {})
        except (KeyError, ValueError, TypeError, sqlite3.IntegrityError):
            pass  # already decided here, or no longer valid: the same checks answer as for a real call
    if applied:
        store.audit(copilot().conn, "system", "demo_replay", None,
                    {"replayed": applied, "why": "public demo: decisions this browser made on another instance"})
    return applied


def _index_info() -> dict:
    chunks = _copilot.index.chunks if _copilot else []
    return {"chunks": len(chunks), "documents": len({ch.doc_id for ch in chunks})}


@app.get("/api/health")
def health():
    """Is the service alive and is the index fresh. 503 only when the database cannot be read.
    "degraded" (still 200): a source failed or the last re-index is older than COPILOT_STALE_AFTER_S."""
    c = copilot()
    db, index_age = "ok", None
    try:
        last = c.conn.execute("SELECT MAX(ran_at) FROM source_runs").fetchone()[0]
        index_age = round(time.time() - last) if last else None
        # Reading one table is not enough: in the drill a damaged file still answered this query.
        quick = backup.integrity(config.db_path(), quick=True)
        if quick != "ok":
            db = f"error: database damaged: {quick[:200]}"
    except sqlite3.Error as exc:
        db = f"error: {exc}"
    status_ = c.index_status() if db == "ok" else {"status": "unknown", "sources": []}
    problems = []
    if not c.index.chunks:
        problems.append("index is empty")
    if db != "ok":
        problems.append("database cannot be trusted; restore it (docs/RUNBOOK.md, Restore)")
    elif status_["status"] != "ok":
        bad = [f"{s['source']} ({s['status']})" for s in status_.get("sources", []) if s.get("status") != "ok"]
        problems.append("source not ok in the last re-index: " + (", ".join(bad) or "unknown"))
    if index_age is not None and index_age > STALE_AFTER_S:
        problems.append(f"index is {index_age} s old (limit {STALE_AFTER_S} s)")
    if vector_status():
        problems.append(f"keyword search only: {vector_status()}")
    if CHAT.status():
        problems.append(f"extractive answers only: {CHAT.status()}")
    if c.index.stale_vectors and config.embed_mode() == "openai":
        problems.append(f"{c.index.stale_vectors} chunks have vectors from another model; re-index to refresh them")
    status = "down" if db != "ok" else "degraded" if problems else "ok"
    body = {
        "status": status,
        "checks": {"db": db, "index_age_s": index_age, "problems": problems,
                   "config": f"config/customers/{CUSTOMER.name}.yaml"},
        "engine": config.mode(),
        "llm": llm.info(),
        "llm_mode": llm.llm_mode(),
        "public_demo": PUBLIC_DEMO,
        "bugs": sorted(config.active_bugs()),
        "documents": len({ch.doc_id for ch in c.index.chunks}),
        "chunks": len(c.index.chunks),
        "embedder": c.index.embedder.name,
        "local_model": static_status(),
        "customer": customer.current().public_summary(),
        "index_status": status_,
    }
    return JSONResponse(body, status_code=503 if status == "down" else 200)


@app.get("/api/ready")
def ready():
    """Can this process take traffic: database file intact and readable, index loaded."""
    try:
        c = copilot()
        c.conn.execute("SELECT COUNT(*) FROM documents").fetchone()
    except sqlite3.Error as exc:
        return JSONResponse({"ready": False, "reason": f"database: {exc}"}, status_code=503)
    problem = backup.integrity(config.db_path(), quick=True)
    if problem != "ok":
        return JSONResponse({"ready": False, "reason": f"database damaged: {problem}"}, status_code=503)
    if not c.index.chunks:
        return JSONResponse({"ready": False, "reason": "index is empty"}, status_code=503)
    return {"ready": True}


@app.get("/api/metrics", response_class=PlainTextResponse)
def prometheus_metrics():
    conn = _copilot.conn if _copilot else None
    return PlainTextResponse(metrics.render(conn, _index_info()), media_type="text/plain; version=0.0.4")


@app.get("/api/tools")
def tools() -> list[dict]:
    return [t.model_dump() for t in TOOLS]


@app.post("/api/ask")
def ask(body: AskIn) -> dict:
    return copilot().ask(body.question, mode=body.mode, source_types=body.source_types, agent_name=body.agent_name)


@app.get("/api/chunks/{chunk_id:path}")
def chunk(chunk_id: str) -> dict:
    c = copilot().chunk(chunk_id)
    if not c:
        raise HTTPException(404, "chunk not found")
    return c


# ---------------------------------------------------------------- MCP (read-only)
# The MCP server (mcp/copilot_mcp.py) reads through these three GET routes only. Visibility is
# enforced here, next to the data, not in the MCP process: without the internal token a caller
# sees public sources only, and an internal document answers 404 as if it did not exist.
def _mcp_scope(authorization: str | None) -> str:
    """ "internal" with a matching COPILOT_INTERNAL_TOKEN, "public" with no token, 401 with a wrong one."""
    if not authorization:
        return "public"
    token = os.getenv("COPILOT_INTERNAL_TOKEN", "").strip()
    given = authorization.removeprefix("Bearer ").strip()
    if token and len(token) >= 16 and hmac.compare_digest(given, token):
        return "internal"
    raise HTTPException(401, "internal token not accepted; leave it out for public sources only")


@app.get("/api/mcp/search")
def mcp_search(query: str = Query(min_length=2, max_length=2000), k: int = Query(5, ge=1, le=20),
               source_type: list[SourceType] | None = Query(None),
               authorization: str | None = Header(None)) -> dict:
    scope = _mcp_scope(authorization)
    results = copilot().search(query, k, source_type, public_only=scope == "public")
    keep = ("doc_id", "chunk_id", "title", "section", "source_type", "url", "updated", "visibility", "text")
    return {"scope": scope, "results": [{k_: r[k_] for k_ in keep} | {"score": r["fused"]} for r in results]}


@app.get("/api/mcp/answer")
def mcp_answer(question: str = Query(min_length=2, max_length=4000), authorization: str | None = Header(None)) -> dict:
    scope = _mcp_scope(authorization)
    r = copilot().ask(question, mode="answer", agent_name=f"mcp ({scope})", public_only=scope == "public")
    keep = ("n", "doc_id", "chunk_id", "title", "section", "url", "updated", "visibility", "text")
    return {"scope": scope, "trace_id": r["trace_id"], "decision": r["decision"], "answer": r["answer"],
            "confidence": r["confidence"], "confidence_label": r["confidence_label"],
            "citations": [{k_: c[k_] for k_ in keep} for c in r["citations"]],
            "freshness_notes": r["freshness_notes"]}


@app.get("/api/mcp/sources/{doc_id:path}")
def mcp_source(doc_id: str, authorization: str | None = Header(None)) -> dict:
    scope = _mcp_scope(authorization)
    doc = copilot().document(doc_id, public_only=scope == "public")
    if not doc:
        raise HTTPException(404, "document not found")
    return {"scope": scope} | doc


@app.get("/api/sources")
def sources() -> list[dict]:
    return copilot().sources()


@app.get("/api/sources/status")
def source_runs() -> list[dict]:
    """Last ingest result per source: ok, incomplete (some items failed) or error."""
    return copilot().source_runs()


@app.post("/api/feedback")
def feedback(body: FeedbackIn) -> dict:
    try:
        return copilot().feedback(body.trace_id, body.verdict, body.agent_name, body.correct_source, body.note)
    except KeyError:
        raise HTTPException(404, "trace not found")
    except ValueError as exc:
        raise HTTPException(422, str(exc))


@app.get("/api/feedback")
def feedback_list() -> dict:
    return store.feedback_summary(copilot().conn)


@app.post("/api/reindex")
def reindex(agent_name: str = "Support agent", allow_removals: bool = False) -> dict:
    """allow_removals: accept a run that deletes more than the configured share of a source."""
    stats = copilot().reindex(actor=agent_name, allow_removals=allow_removals).as_dict()
    log("reindex_finished", logging.WARNING if any(s["status"] != "ok" for s in stats["sources"]) else logging.INFO,
        **{k: stats[k] for k in ("added", "updated", "removed", "chunks_written", "seconds")},
        sources={s["source"]: s["status"] for s in stats["sources"]}, quarantined=len(stats["quarantined"]),
        warnings=stats["warnings"])
    return stats


@app.get("/api/drafts")
def drafts(status: Literal["pending_review", "approved", "rejected"] | None = None, limit: int = 100) -> list[dict]:
    """Read-only review queue. Approving still goes through the endpoints below."""
    return store.list_drafts(copilot().conn, status, limit)


@app.post("/api/drafts/{draft_id}/approve")
def approve(draft_id: str, body: ReviewIn) -> dict:
    try:
        return copilot().review_draft(draft_id, True, body.agent_name, body.final_text)
    except KeyError:
        raise HTTPException(404, "draft not found")
    except ValueError as exc:
        raise HTTPException(409, str(exc))


@app.post("/api/drafts/{draft_id}/reject")
def reject(draft_id: str, body: ReviewIn) -> dict:
    try:
        return copilot().review_draft(draft_id, False, body.agent_name)
    except KeyError:
        raise HTTPException(404, "draft not found")
    except ValueError as exc:
        raise HTTPException(409, str(exc))


@app.post("/api/escalate")
def escalate(body: EscalateIn) -> dict:
    try:
        return copilot().escalate(body.trace_id, body.agent_name, body.note)
    except KeyError:
        raise HTTPException(404, "trace not found")


@app.get("/api/audit")
def audit(limit: int = 200) -> list[dict]:
    return store.list_audit(copilot().conn, limit)


@app.get("/api/traces")
def traces(limit: int = 50) -> list[dict]:
    return store.list_traces(copilot().conn, limit)


@app.get("/api/traces/{trace_id}")
def trace(trace_id: str) -> dict:
    t = store.get_trace(copilot().conn, trace_id)
    if not t:
        raise HTTPException(404, "trace not found")
    return t


@app.get("/api/evals/latest")
def eval_latest() -> dict:
    results = config.REPO_ROOT / "evals" / "results"
    out: dict = {}
    for name in ("latest", "holdout", "blind", "blind-v2", "blind-baseline", "regressions", "bugs", "injection-holdout"):
        p = results / f"{name}.json"
        if p.exists():
            data = json.loads(p.read_text())
            if name in ("holdout", "blind-baseline"):  # only the summary is shown
                data.pop("rows", None)
            if name == "blind-v2":  # rows kept: the page lists which questions moved between v2 and v3
                data["rows"] = [{k: r.get(k) for k in ("id", "question", "passed", "decision")} for r in data.get("rows", [])]
            out[name] = data
    if not out:
        raise HTTPException(404, "no eval results yet, run make eval")
    return out


if PUBLIC_DEMO:  # a fresh instance has an empty /tmp: index the fixtures now, not on the first request
    try:
        copilot()
    except Exception:
        log("startup_index_failed", logging.ERROR, exc_info=True)
