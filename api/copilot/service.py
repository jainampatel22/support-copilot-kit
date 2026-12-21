"""The copilot pipeline: redact the question, search, guard, compose, check,
log a trace. Every step is a typed tool call and is recorded with timing."""
from __future__ import annotations

import json
import re
import sqlite3
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Callable

from . import config, customer, freshness, guard, llm, store
from .compose import Composition, check_faithfulness, compose_extractive, compose_live
from .connectors import build_connectors
from .ingest import IngestStats, ingest, source_status
from .redact import redact
from .retrieval import Hit, HybridIndex, passage
from .tools import (
    CheckAnswerabilityOut,
    ComposeAnswerOut,
    CreateDraftOut,
    SearchHit,
    SearchKnowledgeIn,
    SearchKnowledgeOut,
)

def escalate_text() -> str:
    cfg = customer.current()
    return (f"I don't know. The {cfg.product_name} sources do not cover this well enough to answer safely. "
            f"Escalate to {cfg.escalation.target}.")


INTERNAL_ONLY_REASON = "only internal sources cover this; a customer draft may quote public sources only"


def internal_only_text() -> str:
    return ("Only internal sources answer this, so I did not write a customer draft. Read the internal evidence, "
            f"reply in your own words if policy allows, or escalate to {customer.current().escalation.target}.")


DECLINE_PII_TEXT = (
    "I can't share a customer's contact or payment details. Personal data is redacted before indexing. "
    "Open the original ticket in the helpdesk if you are allowed to see it."
)


def _summarise_hits(hs: list[Hit]) -> dict:
    return SearchKnowledgeOut(hits=[
        SearchHit(chunk_id=h.chunk.chunk_id, title=h.chunk.title, section=h.chunk.section,
                  source_type=h.chunk.source_type, bm25=round(h.bm25, 3), vector=round(h.vector, 3),
                  fused=round(h.fused, 4)) for h in hs]).model_dump()


@dataclass
class Step:
    tool: str
    ms: float
    input: dict
    output: dict


@dataclass
class Tracer:
    steps: list[Step] = field(default_factory=list)

    def call(self, tool: str, inp: dict, fn: Callable[[], Any], summarise: Callable[[Any], dict]) -> Any:
        t0 = time.perf_counter()
        result = fn()
        ms = round((time.perf_counter() - t0) * 1000, 2)
        self.steps.append(Step(tool, ms, inp, summarise(result)))
        return result


class Copilot:
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn
        # One shared SQLite connection: a re-index holds this lock for its whole transaction, and every
        # other write takes it too, so a question cannot commit half of a re-index (December drill).
        self._lock = threading.RLock()
        self.index = HybridIndex(conn)

    # ---------------------------------------------------------------- ingest
    def reindex(self, connectors: list | None = None, actor: str = "system", allow_removals: bool = False) -> IngestStats:
        with self._lock:
            if connectors is None:
                stats = ingest(self.conn, build_connectors(customer.current()), prune_unknown=True,
                               allow_removals=allow_removals)
            else:
                stats = ingest(self.conn, connectors, allow_removals=allow_removals)
            self.index = HybridIndex(self.conn)
            store.audit(self.conn, actor, "reindex", None, stats.as_dict())
        return stats

    # ---------------------------------------------------------------- ask
    def ask(self, question: str, mode: str = "answer", source_types: list[str] | None = None,
            agent_name: str = "Support agent", k: int = 5, public_only: bool = False, live: bool = True) -> dict:
        """public_only: search and answer from public sources only, for callers outside the support
        team (the MCP server without the internal token). Drafts are always public only.
        live=False: never call a model, even with a key (used when the public demo replays a request)."""
        t_start = time.perf_counter()
        tracer = Tracer()
        red = redact(question)
        query = red.text
        # "[EMAIL]" or "[PHONE]" in a pasted message is not something to search for.
        search_query = re.sub(r"\[[A-Z_]+\]", " ", query)
        # A pasted customer message is mostly story. The guard judges the actual
        # question sentences; search still uses the whole message for context.
        asked = [s for s in re.split(r"(?<=[.!?])\s+", search_query) if s.strip().endswith("?")]
        guard_query = " ".join(asked) if mode == "draft" and asked else search_query
        index = self.index

        # A draft goes to a customer, so it may only quote public sources.
        # The agent still sees what the internal sources say, clearly labelled.
        customer_facing = mode == "draft"
        args = SearchKnowledgeIn(query=search_query, k=k, source_types=source_types)  # validates input
        hits: list[Hit] = tracer.call(
            "search_knowledge", args.model_dump(),
            lambda: index.search(args.query, args.k, args.source_types, public_only=public_only),
            _summarise_hits,
        )
        evidence = hits
        if customer_facing and not config.bug("draft-cites-internal"):
            evidence = tracer.call(
                "search_knowledge", args.model_dump() | {"public_only": True},
                lambda: index.search(args.query, args.k, args.source_types, public_only=True),
                _summarise_hits,
            )
        internal_seen = [h for h in hits if h.chunk.visibility == "internal"] if customer_facing else []

        decision = tracer.call(
            "check_answerability", {"query": query, "chunk_ids": [h.chunk.chunk_id for h in evidence[:guard.EVIDENCE_K]]},
            lambda: guard.check(index, guard_query, evidence),
            lambda d: CheckAnswerabilityOut(answerable=d.answerable, coverage=d.coverage, top_bm25=d.top_bm25,
                                            confidence=d.confidence, reasons=d.reasons).model_dump(),
        )

        if customer_facing and not decision.answerable and not decision.pii_request and internal_seen:
            if guard.check(index, guard_query, hits).answerable:
                decision.reasons.append(INTERNAL_ONLY_REASON)

        # Older or less official passages that disagree with a newer source are set aside.
        comp_hits, conflicts = freshness.resolve(search_query, evidence)
        comp: Composition | None = None
        if decision.answerable:
            comp = tracer.call(
                "compose_answer", {"query": query, "chunk_ids": [h.chunk.chunk_id for h in comp_hits],
                                   "set_aside": [c.loser.chunk.chunk_id for c in conflicts]},
                lambda: self._compose(index, search_query, comp_hits, live=live, customer_facing=customer_facing),
                lambda c: ComposeAnswerOut(text=c.text, cited_chunk_ids=[h.chunk.chunk_id for h in c.citations],
                                           method=c.method).model_dump(),
            )
            if not comp.text:
                decision.answerable = False
                decision.reasons.append("no sentence in the evidence matched the question")

        answered = bool(decision.answerable and comp and comp.text)
        if answered and comp:
            answer_text = redact(comp.text).text  # output filter, second line of defence
            outcome = "answered"
        elif decision.pii_request:
            answer_text, outcome = DECLINE_PII_TEXT, "declined"
        elif INTERNAL_ONLY_REASON in decision.reasons:
            answer_text, outcome = internal_only_text(), "escalate"
        else:
            answer_text, outcome = escalate_text(), "escalate"
        citations = []
        if answered and comp:
            for n, h in enumerate(comp.citations, start=1):
                d = h.as_dict()
                d["n"] = n
                d["text"] = redact(d["text"]).text
                citations.append(d)

        trace_id = store.new_id("tr")
        draft = None
        if mode == "draft" and answered:
            draft = tracer.call(
                "create_draft_reply", {"customer_message": query, "agent_name": agent_name},
                lambda: self._create_draft(trace_id, query, answer_text, agent_name),
                lambda d: CreateDraftOut(draft_id=d["draft_id"], status="pending_review").model_dump(),
            )

        total_ms = round((time.perf_counter() - t_start) * 1000, 2)
        result = {
            "trace_id": trace_id,
            "mode": mode,
            "engine": config.mode(),
            # Who wrote the answer: demo (extractive), live: <model>, or a demo fallback with its reason.
            # "none" when the guard escalated or declined before anything was written (no model call).
            "writer": comp.writer if comp else {"mode": "none"},
            "bugs": sorted(config.active_bugs()),
            "decision": outcome,
            "answer": answer_text,
            "citations": citations,
            "confidence": decision.confidence if answered else min(decision.confidence, 0.5),
            "confidence_label": decision.label if answered else "low",
            "draft": draft,
            "freshness_notes": [c.note() for c in conflicts] if answered else [],
            "audience": "customer" if customer_facing else "agent",
            # Shown to the agent only, never put in the draft.
            "internal_evidence": [h.as_dict() | {"text": redact(h.chunk.text).text} for h in internal_seen],
            "index_status": self.index_status(),
            "trace": {
                "search_mode": index.search_mode(),
                "conflicts": [c.as_dict() for c in conflicts],
                "query": question if not red.total else query,
                "query_redactions": red.counts,
                "retrieved": [h.as_dict() | {"text": redact(h.chunk.text).text} for h in hits],
                "guard": decision.as_dict(),
                "composition": {
                    "method": comp.method if comp else None,
                    "faithfulness": comp.faithfulness if comp else None,
                    "notes": comp.notes if comp else [],
                    "writer": comp.writer if comp else {"mode": "none"},
                },
                "steps": [s.__dict__ for s in tracer.steps],
                "latency_ms": {"total": total_ms, **{s.tool: s.ms for s in tracer.steps}},
            },
        }
        with self._lock:
            store.save_trace(self.conn, trace_id, mode, query, result["decision"], result)
            store.audit(self.conn, agent_name, "ask" if mode == "answer" else "draft_requested", trace_id,
                        {"decision": result["decision"], "confidence": result["confidence"],
                         "cited": [c["chunk_id"] for c in citations]})
        return result

    def _compose(self, index: HybridIndex, query: str, hits: list[Hit], live: bool = True,
                 customer_facing: bool = False) -> Composition:
        """live=False forces the extractive composer (a replayed request on the public demo never
        spends a model call). Everything the extractive answer must pass, a model answer must pass
        too: no injected text, every claim supported by the passage it cites, and a customer draft
        cites public sources only. If any check fails, the extractive answer is used and labelled
        as a demo fallback with the reason."""
        provider = llm.live_provider() if live else None
        if provider is None:
            comp = compose_extractive(index, query, hits)
        else:
            reason = None
            try:
                comp = compose_live(index, query, hits)
            except llm.LiveUnavailable as exc:
                reason = str(exc)
            except Exception as exc:  # network or API error, a paused provider, or the model echoed injected text
                reason = f"{type(exc).__name__}: {str(exc)[:120]}"
            else:
                comp.writer = {"mode": "live", "provider": provider.name, "model": provider.model}
                comp.faithfulness = check_faithfulness(comp.text, [passage(h.chunk) for h in comp.citations])
                if comp.text and comp.faithfulness["score"] < 1.0:
                    reason = "model answer had unsupported claims"
                elif customer_facing and any(h.chunk.visibility != "public" for h in comp.citations):
                    reason = "model answer cited an internal source in a customer draft"
            if reason:
                fallback = compose_extractive(index, query, hits)
                fallback.method = "extractive-fallback"
                fallback.notes.append(f"{reason}; used the extractive answer")
                fallback.writer = {"mode": "fallback", "provider": provider.name, "model": provider.model,
                                   "reason": reason}
                comp = fallback
        if not comp.faithfulness:
            comp.faithfulness = check_faithfulness(comp.text, [passage(h.chunk) for h in comp.citations])
        return comp

    # ---------------------------------------------------------------- drafts
    def _create_draft(self, trace_id: str, message: str, answer_text: str, agent_name: str) -> dict:
        body = (
            "Hi there,\n\n"
            "Thanks for getting in touch. "
            f"{answer_text}\n\n"
            "Let me know if anything else comes up.\n\n"
            f"Best regards,\n{agent_name}"
        )
        draft_id = store.new_id("dr")
        with self._lock:
            self._insert_draft(draft_id, trace_id, message, body)
        return {"draft_id": draft_id, "status": "pending_review", "text": body}

    def _insert_draft(self, draft_id: str, trace_id: str, message: str, body: str) -> None:
        self.conn.execute(
            "INSERT INTO drafts (draft_id, trace_id, created_at, customer_message, draft_text, status) VALUES (?,?,?,?,?,?)",
            (draft_id, trace_id, time.time(), message, body, "pending_review"),
        )
        self.conn.commit()

    def review_draft(self, draft_id: str, approve: bool, agent_name: str, final_text: str | None = None) -> dict:
        with self._lock:
            return self._review_draft(draft_id, approve, agent_name, final_text)

    def _review_draft(self, draft_id: str, approve: bool, agent_name: str, final_text: str | None) -> dict:
        row = self.conn.execute("SELECT * FROM drafts WHERE draft_id = ?", (draft_id,)).fetchone()
        if not row:
            raise KeyError(draft_id)
        if row["status"] != "pending_review":
            raise ValueError(f"draft is already {row['status']}")
        status = "approved" if approve else "rejected"
        final = redact(final_text if final_text is not None else row["draft_text"]).text if approve else None
        self.conn.execute(
            "UPDATE drafts SET status = ?, reviewed_by = ?, reviewed_at = ?, final_text = ? WHERE draft_id = ?",
            (status, agent_name, time.time(), final, draft_id),
        )
        self.conn.commit()
        store.audit(self.conn, agent_name, f"draft_{status}", draft_id,
                    {"trace_id": row["trace_id"], "edited": bool(final_text and final_text != row["draft_text"]),
                     "sent_by": "human (copied to helpdesk)" if approve else None})
        return {"draft_id": draft_id, "status": status, "final_text": final}

    def escalate(self, trace_id: str, agent_name: str, note: str = "") -> dict:
        trace = store.get_trace(self.conn, trace_id)
        if not trace:
            raise KeyError(trace_id)
        esc_id = store.new_id("esc")
        with self._lock:
            store.audit(self.conn, agent_name, "escalated_to_tier2", trace_id,
                        {"escalation_id": esc_id, "note": redact(note).text, "query": trace["query"],
                         "guard_reasons": trace["payload"]["trace"]["guard"]["reasons"]})
        return {"escalation_id": esc_id, "trace_id": trace_id, "status": "queued_for_tier2"}

    # ---------------------------------------------------------------- feedback
    def feedback(self, trace_id: str, verdict: str, agent_name: str, correct_source: str | None = None,
                 note: str = "") -> dict:
        """An agent marks an answer helpful or wrong. Wrong answers become a
        regression set that make eval re-runs (see evals/run_eval.py)."""
        trace = store.get_trace(self.conn, trace_id)
        if not trace:
            raise KeyError(trace_id)
        if correct_source:
            correct_source = correct_source.split("#")[0]  # a chunk id points at its document
            if not self.conn.execute("SELECT 1 FROM documents WHERE doc_id = ?", (correct_source,)).fetchone():
                raise ValueError(f"unknown source {correct_source}")
        payload = trace["payload"]
        row = {
            "feedback_id": store.new_id("fb"), "trace_id": trace_id, "created_at": time.time(), "agent": agent_name,
            "verdict": verdict, "question": trace["query"], "answer": payload["answer"],
            "cited": json.dumps([c["doc_id"] for c in payload["citations"]]),
            "correct_source": correct_source if verdict == "wrong" else None, "note": redact(note).text,
        }
        with self._lock:
            self.conn.execute(f"INSERT INTO feedback ({','.join(row)}) VALUES ({','.join('?' * len(row))})",
                              tuple(row.values()))
            self.conn.commit()
            store.audit(self.conn, agent_name, f"feedback_{verdict}", trace_id,
                        {"correct_source": row["correct_source"], "note": row["note"]})
        return {**row, "cited": json.loads(row["cited"])}

    def index_status(self) -> dict:
        bad = [r for r in source_status(self.conn) if r["status"] != "ok"]
        return {"status": "incomplete" if bad else "ok",
                "sources": [{"source": r["source"], "status": r["status"], "errors": r["errors"][:3]} for r in bad]}

    # ---------------------------------------------------------------- reads
    def source_runs(self) -> list[dict]:
        return source_status(self.conn)

    def sources(self) -> list[dict]:
        rows = self.conn.execute(
            """SELECT d.doc_id, d.source, d.source_type, d.title, d.url, d.updated, d.indexed_at, d.redactions,
                      d.visibility, d.meta, COUNT(c.chunk_id) AS chunks
               FROM documents d LEFT JOIN chunks c USING(doc_id) GROUP BY d.doc_id ORDER BY d.source_type, d.title"""
        ).fetchall()
        out = []
        for r in rows:
            row = {k: r[k] for k in r.keys() if k != "meta"}
            row["redactions"] = json.loads(r["redactions"])
            row["quarantined"] = json.loads(r["meta"] or "{}").get("quarantined", [])
            out.append(row)
        return out

    def search(self, query: str, k: int = 5, source_types: list[str] | None = None,
               public_only: bool = True) -> list[dict]:
        """Ranked passages, without answering. Text is redacted (again) on the way out."""
        args = SearchKnowledgeIn(query=re.sub(r"\[[A-Z_]+\]", " ", redact(query).text), k=k,
                                 source_types=source_types)
        hits = self.index.search(args.query, args.k, args.source_types, public_only=public_only)
        return [h.as_dict() | {"text": redact(h.chunk.text).text} for h in hits]

    def document(self, doc_id: str, public_only: bool = True) -> dict | None:
        """One indexed document, as the index holds it: redacted, injection text cut out.
        None when it does not exist or is internal and the caller may only see public sources."""
        chunks = [c for c in self.index.chunks if c.doc_id == doc_id]
        if not chunks or (public_only and chunks[0].visibility != "public"):
            return None
        row = self.conn.execute("SELECT meta FROM documents WHERE doc_id = ?", (doc_id,)).fetchone()
        meta = json.loads(row[0]) if row and row[0] else {}
        first = chunks[0]
        ordered = sorted(chunks, key=lambda c: int(c.chunk_id.rsplit("#", 1)[1]))  # "<doc_id>#<ord>"
        body = "\n\n".join((f"## {c.section}\n" if c.section else "") + redact(c.text).text for c in ordered)
        return {"doc_id": doc_id, "title": first.title, "url": first.url, "updated": first.updated,
                "source_type": first.source_type, "visibility": first.visibility, "text": body,
                "chunks": [c.chunk_id for c in ordered],
                "quarantined_sentences": len(meta.get("quarantined", []))}

    def chunk(self, chunk_id: str) -> dict | None:
        c = self.index.by_id.get(chunk_id)
        if not c:
            return None
        return {"chunk_id": c.chunk_id, "doc_id": c.doc_id, "title": c.title, "section": c.section,
                "source_type": c.source_type, "url": c.url, "updated": c.updated, "visibility": c.visibility,
                "text": c.text}
