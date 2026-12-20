"""Ingestion pipeline: connector -> redact -> hash -> chunk -> embed -> store.

Re-indexing is incremental. A document is re-chunked only when its redacted
content hash changes; documents that disappear from a source are deleted.
Chunks are also re-embedded when the embedding model changes."""
from __future__ import annotations

import hashlib
import json
import sqlite3
import time
from dataclasses import dataclass, field

from .chunking import chunk_document
from .connectors import RawDoc
from .embeddings import get_embedder, pack
from .redact import redact


@dataclass
class IngestStats:
    added: int = 0
    updated: int = 0
    unchanged: int = 0
    removed: int = 0
    chunks_written: int = 0
    reembedded: int = 0
    redactions: dict = field(default_factory=lambda: {"email": 0, "phone": 0, "card": 0})
    seconds: float = 0.0

    def as_dict(self) -> dict:
        return dict(self.__dict__)


def _hash(doc: RawDoc, text: str, title: str) -> str:
    h = hashlib.sha256()
    for part in (doc.source_type, title, doc.url, doc.updated, text):
        h.update(part.encode())
        h.update(b"\x00")
    return h.hexdigest()


def ingest(conn: sqlite3.Connection, connectors: list) -> IngestStats:
    start = time.perf_counter()
    stats = IngestStats()
    embedder = get_embedder()

    for connector in connectors:
        seen: set[str] = set()
        for doc in connector.load():
            seen.add(doc.doc_id)
            body = redact(doc.text)
            title = redact(doc.title)
            for k in stats.redactions:
                stats.redactions[k] += body.counts[k] + title.counts[k]
            digest = _hash(doc, body.text, title.text)
            row = conn.execute("SELECT content_hash FROM documents WHERE doc_id = ?", (doc.doc_id,)).fetchone()
            if row and row["content_hash"] == digest:
                stats.unchanged += 1
                continue

            chunks = chunk_document(doc.doc_id, body.text)
            # Title and section go into the embedded text so short sections still match.
            vectors = embedder.embed([f"{title.text}. {c.section}. {c.text}" for c in chunks])
            conn.execute("DELETE FROM chunks WHERE doc_id = ?", (doc.doc_id,))
            conn.execute(
                """INSERT INTO documents (doc_id, source, source_type, title, url, updated, content_hash, redactions, indexed_at, meta)
                   VALUES (?,?,?,?,?,?,?,?,?,?)
                   ON CONFLICT(doc_id) DO UPDATE SET source=excluded.source, source_type=excluded.source_type,
                   title=excluded.title, url=excluded.url, updated=excluded.updated, content_hash=excluded.content_hash,
                   redactions=excluded.redactions, indexed_at=excluded.indexed_at, meta=excluded.meta""",
                (
                    doc.doc_id, doc.source, doc.source_type, title.text, doc.url, doc.updated, digest,
                    json.dumps({k: body.counts[k] + title.counts[k] for k in body.counts}), time.time(),
                    json.dumps(doc.meta),
                ),
            )
            conn.executemany(
                "INSERT INTO chunks (chunk_id, doc_id, ord, section, text, embedding, embed_model) VALUES (?,?,?,?,?,?,?)",
                [(c.chunk_id, c.doc_id, c.ord, c.section, c.text, pack(v), embedder.name) for c, v in zip(chunks, vectors)],
            )
            stats.chunks_written += len(chunks)
            if row:
                stats.updated += 1
            else:
                stats.added += 1

        stale = [
            r["doc_id"]
            for r in conn.execute("SELECT doc_id FROM documents WHERE source = ?", (connector.name,)).fetchall()
            if r["doc_id"] not in seen
        ]
        for doc_id in stale:
            conn.execute("DELETE FROM chunks WHERE doc_id = ?", (doc_id,))
            conn.execute("DELETE FROM documents WHERE doc_id = ?", (doc_id,))
        stats.removed += len(stale)

    # Embedding model switched (for example demo -> OpenAI): re-embed in place.
    old = conn.execute(
        """SELECT c.chunk_id, c.section, c.text, d.title FROM chunks c JOIN documents d USING(doc_id)
           WHERE c.embed_model IS NOT ?""",
        (embedder.name,),
    ).fetchall()
    if old:
        vectors = embedder.embed([f"{r['title']}. {r['section']}. {r['text']}" for r in old])
        conn.executemany(
            "UPDATE chunks SET embedding = ?, embed_model = ? WHERE chunk_id = ?",
            [(pack(v), embedder.name, r["chunk_id"]) for r, v in zip(old, vectors)],
        )
        stats.reembedded = len(old)

    conn.commit()
    stats.seconds = round(time.perf_counter() - start, 3)
    return stats
