"""HTTP API for the support copilot. There is no send endpoint on purpose:
drafts are approved by an agent and sent from the helpdesk by a human."""
from __future__ import annotations

import json
import os
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from . import config, customer, store
from .embeddings import static_status
from .service import Copilot
from .tools import TOOLS, SourceType

# Fail at startup, not on the first question, if the customer config is wrong.
CUSTOMER = customer.current()

app = FastAPI(title="support-copilot-kit", version="0.2.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in os.getenv("COPILOT_CORS_ORIGINS", "http://localhost:3301").split(",")],
    allow_methods=["*"],
    allow_headers=["*"],
)

_copilot: Copilot | None = None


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


@app.get("/api/health")
def health() -> dict:
    c = copilot()
    return {
        "status": "ok",
        "engine": config.mode(),
        "bugs": sorted(config.active_bugs()),
        "documents": len({ch.doc_id for ch in c.index.chunks}),
        "chunks": len(c.index.chunks),
        "embedder": c.index.embedder.name,
        "local_model": static_status(),
        "customer": customer.current().public_summary(),
        "index_status": c.index_status(),
    }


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
def reindex(agent_name: str = "Support agent") -> dict:
    return copilot().reindex(actor=agent_name).as_dict()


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
    for name in ("latest", "holdout", "blind", "blind-baseline", "regressions", "bugs"):
        p = results / f"{name}.json"
        if p.exists():
            data = json.loads(p.read_text())
            if name in ("holdout", "blind-baseline"):  # only the summary is shown
                data.pop("rows", None)
            out[name] = data
    if not out:
        raise HTTPException(404, "no eval results yet, run make eval")
    return out
