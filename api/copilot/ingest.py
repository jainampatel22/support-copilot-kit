"""Ingestion pipeline: connector -> redact -> hash -> chunk -> embed -> store.

Re-indexing is incremental. A document is re-chunked only when its redacted
content (or its source, or its visibility) changes; documents that disappear
from a healthy source are deleted. Chunks are also re-embedded when the
embedding model changes.

A broken source never wipes the index. If a source fails to load, or loads
with errors, or suddenly returns zero documents, nothing from it is deleted
this run and its status says why (see the source_runs table). The same holds
when a run would delete more than ingest.max_removal_share of a source: a
half-synced export folder must not wipe the help centre (December drill).

Sentences that look like instructions to an AI are cut out before chunking
and recorded on the document (see injection.py).

If the embedding provider is down, chunks are stored without vectors and
keyword search still finds them; the next re-index fills the vectors in."""
from __future__ import annotations

import hashlib
import json
import logging
import sqlite3
import time
from dataclasses import dataclass, field

from .breaker import EMBEDDING
from .chunking import chunk_document
from .connectors import RawDoc, SourceError
from . import customer
from .embeddings import get_embedder, pack
from .injection import quarantine
from .obs import log
from .redact import pattern_names, redact


@dataclass
class IngestStats:
    added: int = 0
    updated: int = 0
    unchanged: int = 0
    removed: int = 0
    chunks_written: int = 0
    reembedded: int = 0
    quarantined: list = field(default_factory=list)  # {"doc_id", "sentences"} for injection-like text
    warnings: list = field(default_factory=list)
    redactions: dict = field(default_factory=lambda: {k: 0 for k in pattern_names()})
    sources: list = field(default_factory=list)  # one status dict per source
    seconds: float = 0.0

    def as_dict(self) -> dict:
        return dict(self.__dict__)


def _hash(doc: RawDoc, text: str, title: str) -> str:
    h = hashlib.sha256()
    for part in (doc.source, doc.source_type, doc.visibility, title, doc.url, doc.updated, text):
        h.update(part.encode())
        h.update(b"\x00")
    return h.hexdigest()


def _load(connector) -> tuple[list[RawDoc], list[str], bool]:
    """All docs from one source, its item errors, and whether it failed outright.
    Loads everything first so a failure halfway through changes nothing."""
    try:
        return list(connector.load()), list(connector.errors), False
    except SourceError as exc:
        return [], [str(exc)], True
    except Exception as exc:  # an unexpected bug in a connector is still a source error, not a crash
        return [], [f"{type(exc).__name__}: {exc}"], True


def _embed(embedder, texts: list[str], stats: IngestStats) -> list | None:
    """Vectors, or None when the provider fails: the chunks are still stored and keyword-searchable."""
    if EMBEDDING.skip() and stats.warnings:
        return None  # already failed in this run: one timeout per re-index, not one per document
    try:
        vectors = embedder.embed(texts)
    except Exception as exc:  # network, auth, timeout: the provider is not ours to fix here
        msg = f"embedding provider failed ({type(exc).__name__}: {exc}); stored chunks without vectors"
        if msg not in stats.warnings:
            stats.warnings.append(msg)
        EMBEDDING.failed(embedder.name, exc, during="ingest")
        return None
    EMBEDDING.ok()
    return vectors


def _write_doc(conn: sqlite3.Connection, doc: RawDoc, title: str, body: str, digest: str, counts: dict, embedder,
               stats: IngestStats, meta: dict) -> int:
    chunks = chunk_document(doc.doc_id, body)
    # Title and section go into the embedded text so short sections still match.
    vectors = _embed(embedder, [f"{title}. {c.section}. {c.text}" for c in chunks], stats)
    conn.execute("DELETE FROM chunks WHERE doc_id = ?", (doc.doc_id,))
    conn.execute(
        """INSERT INTO documents (doc_id, source, source_type, title, url, updated, content_hash, redactions,
                                  indexed_at, meta, visibility)
           VALUES (?,?,?,?,?,?,?,?,?,?,?)
           ON CONFLICT(doc_id) DO UPDATE SET source=excluded.source, source_type=excluded.source_type,
           title=excluded.title, url=excluded.url, updated=excluded.updated, content_hash=excluded.content_hash,
           redactions=excluded.redactions, indexed_at=excluded.indexed_at, meta=excluded.meta,
           visibility=excluded.visibility""",
        (doc.doc_id, doc.source, doc.source_type, title, doc.url, doc.updated, digest, json.dumps(counts),
         time.time(), json.dumps(meta), doc.visibility),
    )
    conn.executemany(
        "INSERT INTO chunks (chunk_id, doc_id, ord, section, text, embedding, embed_model) VALUES (?,?,?,?,?,?,?)",
        [(c.chunk_id, c.doc_id, c.ord, c.section, c.text, pack(vectors[i]) if vectors else None,
          embedder.name if vectors else None) for i, c in enumerate(chunks)],
    )
    return len(chunks)


def _source_run(conn: sqlite3.Connection, connector, kind: str, status: str, loaded: int, errors: list[str]) -> dict:
    kept = conn.execute("SELECT COUNT(*) FROM documents WHERE source = ?", (connector.name,)).fetchone()[0]
    row = {"source": connector.name, "kind": kind, "visibility": getattr(connector, "visibility", "public"),
           "status": status, "docs_loaded": loaded, "docs_kept": kept, "errors": errors[:50], "ran_at": time.time()}
    conn.execute(
        """INSERT INTO source_runs (source, kind, visibility, status, docs_loaded, docs_kept, errors, ran_at)
           VALUES (?,?,?,?,?,?,?,?) ON CONFLICT(source) DO UPDATE SET kind=excluded.kind,
           visibility=excluded.visibility, status=excluded.status, docs_loaded=excluded.docs_loaded,
           docs_kept=excluded.docs_kept, errors=excluded.errors, ran_at=excluded.ran_at""",
        (row["source"], kind, row["visibility"], status, loaded, kept, json.dumps(row["errors"]), row["ran_at"]),
    )
    return row


def ingest(conn: sqlite3.Connection, connectors: list, prune_unknown: bool = False,
           allow_removals: bool = False) -> IngestStats:
    """prune_unknown: the connectors are the full customer config, so documents
    from sources no longer in it are removed.
    allow_removals: accept a run that deletes more than max_removal_share of a source.
    Runs in one transaction: an error part way rolls everything back."""
    try:
        stats = _ingest(conn, connectors, prune_unknown, allow_removals)
    except BaseException:
        conn.rollback()
        raise
    conn.commit()
    return stats


def _ingest(conn: sqlite3.Connection, connectors: list, prune_unknown: bool, allow_removals: bool) -> IngestStats:
    start = time.perf_counter()
    max_share = customer.current().ingest.max_removal_share
    stats = IngestStats()
    embedder = get_embedder()

    for connector in connectors:
        kind = type(connector).__name__.removesuffix("Connector")
        docs, errors, failed = _load(connector)
        existing = conn.execute("SELECT COUNT(*) FROM documents WHERE source = ?", (connector.name,)).fetchone()[0]
        if failed:
            stats.sources.append(_source_run(conn, connector, kind, "error", 0, errors + [
                f"kept the {existing} documents already indexed from this source"]))
            continue
        if not docs and existing:
            stats.sources.append(_source_run(conn, connector, kind, "error", 0, errors + [
                f"source returned no documents; kept the {existing} already indexed"]))
            continue

        seen: set[str] = set()
        for doc in docs:
            seen.add(doc.doc_id)
            body = redact(doc.text)
            title = redact(doc.title)
            counts = {k: body.counts.get(k, 0) + title.counts.get(k, 0) for k in body.counts}
            for k, v in counts.items():
                stats.redactions[k] = stats.redactions.get(k, 0) + v
            text, removed = quarantine(body.text)
            meta = dict(doc.meta)
            if removed:
                meta["quarantined"] = [r[:200] for r in removed]
                stats.quarantined.append({"doc_id": doc.doc_id, "sentences": len(removed)})
                log("injection_quarantined", logging.WARNING, doc_id=doc.doc_id, source=connector.name,
                    sentences=len(removed), first=removed[0][:120])
            digest = _hash(doc, text, title.text)
            row = conn.execute("SELECT content_hash FROM documents WHERE doc_id = ?", (doc.doc_id,)).fetchone()
            if row and row["content_hash"] == digest:
                stats.unchanged += 1
                continue
            stats.chunks_written += _write_doc(conn, doc, title.text, text, digest, counts, embedder, stats, meta)
            if row:
                stats.updated += 1
            else:
                stats.added += 1

        if errors:
            # Some items failed to load. Their old copies stay; nothing is deleted on a bad run.
            stats.sources.append(_source_run(conn, connector, kind, "incomplete", len(docs), errors + [
                "skipped removal of missing documents because this run had errors"]))
            continue
        stale = [r["doc_id"] for r in conn.execute("SELECT doc_id FROM documents WHERE source = ?", (connector.name,))
                 if r["doc_id"] not in seen]
        if stale and not allow_removals and len(stale) > max_share * existing:
            msg = (f"this run would remove {len(stale)} of {existing} documents ({len(stale) / existing:.0%}), "
                   f"more than the {max_share:.0%} limit; kept them. If the source really shrank, re-index with "
                   f"allow_removals")
            log("removal_blocked", logging.WARNING, source=connector.name, would_remove=len(stale), existing=existing)
            stats.sources.append(_source_run(conn, connector, kind, "incomplete", len(docs), [msg]))
            continue
        for doc_id in stale:
            conn.execute("DELETE FROM chunks WHERE doc_id = ?", (doc_id,))
            conn.execute("DELETE FROM documents WHERE doc_id = ?", (doc_id,))
        stats.removed += len(stale)
        stats.sources.append(_source_run(conn, connector, kind, "ok", len(docs), []))

    if prune_unknown and connectors:
        names = [c.name for c in connectors]
        marks = ",".join("?" * len(names))
        gone = [r["doc_id"] for r in conn.execute(f"SELECT doc_id FROM documents WHERE source NOT IN ({marks})", names)]
        for doc_id in gone:
            conn.execute("DELETE FROM chunks WHERE doc_id = ?", (doc_id,))
            conn.execute("DELETE FROM documents WHERE doc_id = ?", (doc_id,))
        stats.removed += len(gone)
        conn.execute(f"DELETE FROM source_runs WHERE source NOT IN ({marks})", names)

    # Embedding model switched (for example demo -> OpenAI): re-embed in place.
    old = conn.execute(
        """SELECT c.chunk_id, c.section, c.text, d.title FROM chunks c JOIN documents d USING(doc_id)
           WHERE c.embed_model IS NOT ?""",
        (embedder.name,),
    ).fetchall()
    vectors = _embed(embedder, [f"{r['title']}. {r['section']}. {r['text']}" for r in old], stats) if old else None
    if vectors:
        conn.executemany(
            "UPDATE chunks SET embedding = ?, embed_model = ? WHERE chunk_id = ?",
            [(pack(v), embedder.name, r["chunk_id"]) for r, v in zip(old, vectors)],
        )
        stats.reembedded = len(old)
    stats.seconds = round(time.perf_counter() - start, 3)
    return stats


def source_status(conn: sqlite3.Connection) -> list[dict]:
    rows = conn.execute("SELECT * FROM source_runs ORDER BY source").fetchall()
    return [{**dict(r), "errors": json.loads(r["errors"])} for r in rows]
