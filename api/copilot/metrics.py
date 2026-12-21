"""Prometheus metrics in the plain text format, written by hand (no client library).

Counts come from SQLite at scrape time (traces, audit, feedback, source_runs), so
they survive a restart and agree with the dashboard. Only the HTTP counter and
the in-process error counters in COUNTERS live in memory.

Alert rules that use these: deploy/prometheus/alerts.yml.
"""
from __future__ import annotations

import json
import sqlite3
import time

# Process-local counters, bumped where the event happens (see service.py, retrieval.py).
COUNTERS: dict[str, dict[tuple, int]] = {"http": {}}
LATENCY_BUCKETS = (0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0)


def bump(name: str, *labels: str) -> None:
    c = COUNTERS.setdefault(name, {})
    c[labels] = c.get(labels, 0) + 1


def _num(v: float) -> str:
    return str(int(v)) if float(v).is_integer() else repr(round(float(v), 4))


class _Out:
    def __init__(self) -> None:
        self.lines: list[str] = []

    def metric(self, name: str, kind: str, help_text: str, samples: list[tuple[dict, float]]) -> None:
        self.lines += [f"# HELP {name} {help_text}", f"# TYPE {name} {kind}"]
        for labels, value in samples:
            text = ",".join(f'{k}="{v}"' for k, v in sorted(labels.items()))
            self.lines.append(f"{name}{{{text}}} {_num(value)}" if text else f"{name} {_num(value)}")


def render(conn: sqlite3.Connection | None, index_info: dict) -> str:
    out = _Out()
    out.metric("copilot_http_requests_total", "counter", "HTTP requests served by this process, by status code.",
               [({"code": code}, n) for (code,), n in sorted(COUNTERS["http"].items())])
    out.metric("copilot_embedding_errors_total", "counter",
               "Embedding calls that failed; search fell back to keywords only.",
               [({"provider": p}, n) for (p,), n in sorted(COUNTERS.get("embedding_errors", {}).items())]
               or [({"provider": "none"}, 0)])
    out.metric("copilot_chat_errors_total", "counter",
               "Chat model calls that failed; the answer fell back to the extractive composer.",
               [({"provider": p}, n) for (p,), n in sorted(COUNTERS.get("chat_errors", {}).items())]
               or [({"provider": "none"}, 0)])
    out.metric("copilot_index_chunks", "gauge", "Chunks in the in-memory search index.", [({}, index_info["chunks"])])
    out.metric("copilot_index_documents", "gauge", "Documents in the in-memory search index.",
               [({}, index_info["documents"])])
    try:
        if conn is None:
            raise sqlite3.OperationalError("no database connection")
        _from_db(out, conn)
        db_up = 1
    except sqlite3.Error as exc:  # a locked or broken database must not take the metrics page down with it
        out.metric("copilot_db_error", "gauge", "1 when this scrape could not read the database.",
                   [({"error": type(exc).__name__}, 1)])
        db_up = 0
    out.metric("copilot_db_up", "gauge", "1 when the database answered this scrape.", [({}, db_up)])
    return "\n".join(out.lines) + "\n"


def _from_db(out: _Out, conn: sqlite3.Connection) -> None:
    rows = conn.execute("SELECT kind, decision, COUNT(*) AS n FROM traces GROUP BY kind, decision").fetchall()
    out.metric("copilot_questions_total", "counter", "Questions and draft requests, by mode and outcome.",
               [({"mode": r["kind"], "decision": r["decision"]}, r["n"]) for r in rows]
               or [({"mode": "answer", "decision": "answered"}, 0)])

    # Refusals by reason: personal data asked for, weak evidence, or only internal sources cover it.
    internal_only = conn.execute(
        "SELECT COUNT(*) FROM traces WHERE decision = 'escalate' AND payload LIKE '%only internal sources cover this%'"
    ).fetchone()[0]
    declined = sum(r["n"] for r in rows if r["decision"] == "declined")
    escalated = sum(r["n"] for r in rows if r["decision"] == "escalate")
    out.metric("copilot_refusals_total", "counter", "Questions the copilot would not answer, by reason.",
               [({"reason": "personal_data"}, declined), ({"reason": "weak_evidence"}, escalated - internal_only),
                ({"reason": "internal_only"}, internal_only)])
    out.metric("copilot_escalations_total", "counter", "Questions an agent escalated to tier 2.",
               [({}, conn.execute("SELECT COUNT(*) FROM audit WHERE action = 'escalated_to_tier2'").fetchone()[0])])

    blocked = conn.execute(
        "SELECT COUNT(*) FROM traces WHERE kind = 'draft' AND json_array_length(payload, '$.internal_evidence') > 0"
    ).fetchone()[0]
    out.metric("copilot_internal_leak_blocks_total", "counter",
               "Customer drafts where internal passages were found and held back from the draft.", [({}, blocked)])

    index_red: dict[str, int] = {}
    for (raw,) in conn.execute("SELECT redactions FROM documents"):
        for k, v in json.loads(raw).items():
            index_red[k] = index_red.get(k, 0) + v
    query_red: dict[str, int] = {}
    for (raw,) in conn.execute("SELECT json_extract(payload, '$.trace.query_redactions') FROM traces"):
        for k, v in (json.loads(raw) if raw else {}).items():
            query_red[k] = query_red.get(k, 0) + v
    out.metric("copilot_pii_redactions_total", "counter",
               "Personal data values replaced before use: in indexed documents and in questions.",
               [({"where": "index", "kind": k}, v) for k, v in sorted(index_red.items())]
               + [({"where": "question", "kind": k}, v) for k, v in sorted(query_red.items())])

    fb = dict(conn.execute("SELECT verdict, COUNT(*) FROM feedback GROUP BY verdict").fetchall())
    out.metric("copilot_feedback_total", "counter", "Agent feedback on answers.",
               [({"verdict": v}, fb.get(v, 0)) for v in ("helpful", "wrong")])

    quarantined = [len(json.loads(m or "{}").get("quarantined", []))
                   for (m,) in conn.execute("SELECT meta FROM documents")]
    out.metric("copilot_injection_quarantined_documents", "gauge",
               "Indexed documents with instruction-like text cut out at ingest.",
               [({}, sum(1 for q in quarantined if q))])
    out.metric("copilot_injection_quarantined_sentences", "gauge",
               "Instruction-like sentences cut out of indexed documents.", [({}, sum(quarantined))])

    srcs = conn.execute("SELECT source, status, ran_at FROM source_runs").fetchall()
    out.metric("copilot_source_up", "gauge", "1 if the source loaded cleanly in the latest re-index.",
               [({"source": s["source"], "status": s["status"]}, 1 if s["status"] == "ok" else 0) for s in srcs])
    if srcs:
        out.metric("copilot_index_age_seconds", "gauge", "Seconds since the latest re-index ran.",
                   [({}, round(time.time() - max(s["ran_at"] for s in srcs)))])

    lat = [r[0] / 1000 for r in conn.execute(
        "SELECT json_extract(payload, '$.trace.latency_ms.total') FROM traces") if r[0] is not None]
    out.metric("copilot_answer_latency_seconds", "histogram", "Time to answer a question inside the API.", [])
    for b in LATENCY_BUCKETS:
        out.lines.append(f'copilot_answer_latency_seconds_bucket{{le="{b}"}} {sum(1 for x in lat if x <= b)}')
    out.lines += [f'copilot_answer_latency_seconds_bucket{{le="+Inf"}} {len(lat)}',
                  f"copilot_answer_latency_seconds_sum {_num(sum(lat))}",
                  f"copilot_answer_latency_seconds_count {len(lat)}"]
