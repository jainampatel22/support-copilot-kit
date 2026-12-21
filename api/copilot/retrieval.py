"""Hybrid retrieval: BM25 over stemmed tokens plus cosine similarity over
embeddings, fused with reciprocal rank fusion (RRF).

If the embedding provider fails, search carries on with BM25 alone and says so
(vector_status). After a failure it does not call the provider again for
RETRY_AFTER_S, so a dead endpoint costs one timeout, not one per question.
Chunk vectors made by a different model than the current one are ignored
until a re-index replaces them: mixing two models' vectors gives noise."""
from __future__ import annotations

import logging
import math
import sqlite3
import threading
import time
from collections import Counter
from dataclasses import dataclass

from .embeddings import cosine, get_embedder, unpack, word_model
from .glossary import expand
from .metrics import bump
from .obs import log
from .text import tokens

RRF_K = 60
RETRY_AFTER_S = 60

_vector_lock = threading.Lock()
_vector_down: dict = {}  # {"since": ts, "last_try": ts, "error": str, "provider": name} while failing


def vector_status() -> str | None:
    """None when vector search works, else why search is keyword only."""
    with _vector_lock:
        if not _vector_down:
            return None
        return (f"embedding provider {_vector_down['provider']} failing since "
                f"{time.strftime('%H:%M:%S', time.localtime(_vector_down['since']))}: {_vector_down['error']}")


@dataclass
class IndexedChunk:
    chunk_id: str
    doc_id: str
    title: str
    section: str
    text: str
    url: str
    source_type: str
    updated: str
    visibility: str
    toks: list[str]
    tf: Counter
    vec: list[float]


def passage(c: "IndexedChunk") -> str:
    """What a citation points at: title, section heading and body."""
    return f"{c.title}\n{c.section}\n{c.text}"


@dataclass
class Hit:
    chunk: IndexedChunk
    bm25: float
    bm25_rank: int | None
    vector: float
    vector_rank: int | None
    fused: float

    def as_dict(self) -> dict:
        c = self.chunk
        return {
            "chunk_id": c.chunk_id,
            "doc_id": c.doc_id,
            "title": c.title,
            "section": c.section,
            "source_type": c.source_type,
            "url": c.url,
            "updated": c.updated,
            "visibility": c.visibility,
            "text": c.text,
            "bm25": round(self.bm25, 3),
            "bm25_rank": self.bm25_rank,
            "vector": round(self.vector, 3),
            "vector_rank": self.vector_rank,
            "fused": round(self.fused, 4),
        }


class HybridIndex:
    def __init__(self, conn: sqlite3.Connection, k1: float = 1.4, b: float = 0.75):
        self.k1, self.b = k1, b
        rows = conn.execute(
            """SELECT c.chunk_id, c.doc_id, c.section, c.text, c.embedding, c.embed_model, d.title, d.url,
                      d.source_type, d.updated, d.visibility FROM chunks c JOIN documents d USING(doc_id)
               ORDER BY c.doc_id, c.ord"""
        ).fetchall()
        self.embedder = get_embedder()
        # Local model for word-level signals (guard weighting, sentence scoring). None if not installed.
        self.word_model = word_model()
        self.chunks: list[IndexedChunk] = []
        self.stale_vectors = 0
        for r in rows:
            # Title and section are indexed with the body so "SSO" finds the SSO article.
            toks = tokens(f"{r['title']} {r['section']} {r['text']}")
            usable = r["embedding"] and r["embed_model"] == self.embedder.name
            self.stale_vectors += 0 if usable else 1
            self.chunks.append(
                IndexedChunk(
                    r["chunk_id"], r["doc_id"], r["title"], r["section"], r["text"], r["url"],
                    r["source_type"], r["updated"] or "", r["visibility"], toks, Counter(toks),
                    unpack(r["embedding"]) if usable else [],
                )
            )
        self.by_id = {c.chunk_id: c for c in self.chunks}
        self.n = len(self.chunks)
        self.avgdl = (sum(len(c.toks) for c in self.chunks) / self.n) if self.n else 1.0
        self.df: Counter = Counter()
        for c in self.chunks:
            self.df.update(set(c.toks))

    def idf(self, term: str) -> float:
        df = self.df.get(term, 0)
        return math.log(1 + (self.n - df + 0.5) / (df + 0.5))

    def bm25(self, q_toks: list[str], chunk: IndexedChunk) -> float:
        score = 0.0
        dl = len(chunk.toks)
        for t in set(q_toks):
            f = chunk.tf.get(t, 0)
            if not f:
                continue
            score += self.idf(t) * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * dl / self.avgdl))
        return score

    def search(self, query: str, k: int = 5, source_types: list[str] | None = None,
               public_only: bool = False) -> list[Hit]:
        """public_only: search only what may be quoted to a customer."""
        query = expand(query)
        q_toks = tokens(query)
        pool = [c for c in self.chunks if (not source_types or c.source_type in source_types)
                and (not public_only or c.visibility == "public")]
        if not pool:
            return []
        bm = {c.chunk_id: self.bm25(q_toks, c) for c in pool}
        q_vec = self._query_vector(query) if any(c.vec for c in pool) else None
        vs = {c.chunk_id: cosine(q_vec, c.vec) if q_vec and c.vec else 0.0 for c in pool}

        bm_order = [cid for cid in sorted(bm, key=lambda x: -bm[x]) if bm[cid] > 0]
        with_vec = [cid for cid in vs if q_vec and self.by_id[cid].vec]
        vec_order = sorted(with_vec, key=lambda x: -vs[x])[:50]
        bm_rank = {cid: i + 1 for i, cid in enumerate(bm_order)}
        vec_rank = {cid: i + 1 for i, cid in enumerate(vec_order)}

        fused: dict[str, float] = {}
        for cid in set(bm_rank) | set(vec_rank):
            s = 0.0
            if cid in bm_rank:
                s += 1.0 / (RRF_K + bm_rank[cid])
            if cid in vec_rank:
                s += 1.0 / (RRF_K + vec_rank[cid])
            fused[cid] = s
        top = sorted(fused, key=lambda x: (-fused[x], -bm[x]))[:k]
        return [
            Hit(self.by_id[cid], bm[cid], bm_rank.get(cid), vs[cid], vec_rank.get(cid), fused[cid])
            for cid in top
        ]

    def _query_vector(self, query: str) -> list[float] | None:
        """The query embedding, or None while the provider is failing (keyword-only search)."""
        now = time.time()
        with _vector_lock:
            if _vector_down and now - _vector_down["last_try"] < RETRY_AFTER_S:
                return None
        try:
            vec = self.embedder.embed([query])[0]
        except Exception as exc:  # network, auth, timeout
            bump("embedding_errors", self.embedder.name)
            with _vector_lock:
                first = not _vector_down
                _vector_down.update({"since": _vector_down.get("since", now), "last_try": now,
                                     "error": f"{type(exc).__name__}: {exc}"[:200], "provider": self.embedder.name})
            log("embedding_failed", logging.ERROR if first else logging.WARNING, provider=self.embedder.name,
                error=str(exc)[:200], during="search", fallback="keyword only")
            return None
        with _vector_lock:
            if _vector_down:
                log("embedding_recovered", provider=self.embedder.name)
            _vector_down.clear()
        return vec
