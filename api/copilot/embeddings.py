"""Embedders. Demo mode uses a feature-hashing embedder (no network, no model
download). With OPENAI_API_KEY set, OpenAI embeddings are used instead."""
from __future__ import annotations

import hashlib
import json
import math
import struct
import urllib.request

from . import config
from .text import tokens

HASH_DIM = 512


class HashingEmbedder:
    """Signed feature hashing over stemmed unigrams, bigrams and character
    4-grams, L2-normalised. It is a lexical stand-in for a real embedding
    model: it adds fuzzy matching (typos, word forms) on top of BM25 but has no
    real notion of synonyms."""

    name = f"hashing-{HASH_DIM}"

    def _features(self, text: str) -> list[tuple[str, float]]:
        toks = tokens(text)
        feats: list[tuple[str, float]] = [(f"w:{t}", 1.0) for t in toks]
        feats += [(f"b:{a}_{b}", 0.7) for a, b in zip(toks, toks[1:])]
        for t in toks:
            padded = f"#{t}#"
            feats += [(f"c:{padded[i:i + 4]}", 0.25) for i in range(max(1, len(padded) - 3))]
        return feats

    def embed(self, texts: list[str]) -> list[list[float]]:
        out = []
        for text in texts:
            vec = [0.0] * HASH_DIM
            for feat, weight in self._features(text):
                h = hashlib.blake2b(feat.encode(), digest_size=8).digest()
                idx = int.from_bytes(h[:4], "little") % HASH_DIM
                sign = 1.0 if h[4] & 1 else -1.0
                vec[idx] += sign * weight
            norm = math.sqrt(sum(v * v for v in vec)) or 1.0
            out.append([v / norm for v in vec])
        return out


class OpenAIEmbedder:
    def __init__(self, model: str, key: str):
        self.model = model
        self.key = key
        self.name = f"openai:{model}"

    def embed(self, texts: list[str]) -> list[list[float]]:
        out: list[list[float]] = []
        for i in range(0, len(texts), 96):
            body = json.dumps({"model": self.model, "input": texts[i:i + 96]}).encode()
            req = urllib.request.Request(
                f"{config.openai_base_url()}/embeddings",
                data=body,
                headers={"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=60) as resp:  # noqa: S310
                data = json.loads(resp.read())
            out.extend(d["embedding"] for d in sorted(data["data"], key=lambda d: d["index"]))
        return out


def get_embedder():
    if config.mode() == "openai":
        return OpenAIEmbedder(config.openai_embed_model(), config.openai_key() or "")
    return HashingEmbedder()


def pack(vec: list[float]) -> bytes:
    return struct.pack(f"{len(vec)}f", *vec)


def unpack(blob: bytes) -> list[float]:
    return list(struct.unpack(f"{len(blob) // 4}f", blob))


def cosine(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b))
