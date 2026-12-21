"""Embedders, in order of preference:

- OpenAI (or any compatible endpoint) when OPENAI_API_KEY is set. Not OpenRouter:
  with only OPENROUTER_API_KEY the model writes answers and embeddings stay local.
- A small static embedding model on CPU, offline, when its files are in
  models/ (`make embed-model` downloads them once). It knows that "charges"
  and "fees" are close, which the hashing embedder cannot.
- A feature-hashing embedder: no files, no network. Always available, so a
  clean clone still runs.

COPILOT_EMBEDDER=hashing forces the fallback (used to compare the two)."""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import struct
import urllib.request
from functools import lru_cache
from pathlib import Path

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
            with urllib.request.urlopen(req, timeout=config.openai_timeout()) as resp:  # noqa: S310
                data = json.loads(resp.read())
            out.extend(d["embedding"] for d in sorted(data["data"], key=lambda d: d["index"]))
        return out


class StaticEmbedder:
    """A model2vec-style static model (minishlab/potion-base-8M, MIT licence):
    one 256-number vector per WordPiece token, averaged over a text. No neural
    network runs at query time, so it is fast on any CPU. Needs numpy and the
    three model files; nothing is fetched at run time."""

    def __init__(self, model_dir: Path):
        import numpy as np  # optional dependency, see api/requirements-embed.txt

        self.np = np
        self.name = f"static:{model_dir.name}"
        raw = (model_dir / "model.safetensors").read_bytes()
        n = struct.unpack("<Q", raw[:8])[0]
        header = json.loads(raw[8:8 + n])
        start, end = header["embeddings"]["data_offsets"]
        self.matrix = np.frombuffer(raw[8 + n + start:8 + n + end], dtype=np.float32).reshape(
            header["embeddings"]["shape"])
        self.vocab: dict[str, int] = json.loads((model_dir / "tokenizer.json").read_text())["model"]["vocab"]
        self.unk = self.vocab.get("[UNK]", 1)

    def _wordpiece(self, word: str) -> list[int]:
        """Greedy longest-match WordPiece, the same split the model was trained with."""
        ids, start = [], 0
        while start < len(word):
            end = len(word)
            while end > start:
                piece = word[start:end] if start == 0 else "##" + word[start:end]
                if piece in self.vocab:
                    ids.append(self.vocab[piece])
                    break
                end -= 1
            else:
                return [self.unk]
            start = end
        return ids

    def token_ids(self, text: str) -> list[int]:
        return [i for w in re.findall(r"\w+|[^\w\s]", text.lower()) for i in self._wordpiece(w)]

    def vector(self, text: str):
        ids = self.token_ids(text) or [self.unk]
        v = self.matrix[ids].mean(axis=0)
        norm = float(self.np.linalg.norm(v)) or 1.0
        return v / norm

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [self.vector(t).tolist() for t in texts]

    def rarity(self, word: str) -> float:
        """0..1: how rare a word is in general English. The model scales each
        token vector by how informative the token is (common tokens get short
        vectors), so the vector length ranked against the whole vocabulary is
        a frequency signal that needs no extra word list."""
        if not hasattr(self, "_sorted_norms"):
            self._norms = self.np.linalg.norm(self.matrix, axis=1)
            self._sorted_norms = self.np.sort(self._norms)
        ids = self.token_ids(word)
        if not ids:
            return 1.0
        top = max(float(self._norms[i]) for i in ids)
        return float(self.np.searchsorted(self._sorted_norms, top)) / len(self._sorted_norms)


def model_dir() -> Path:
    return Path(os.getenv("COPILOT_EMBED_MODEL_DIR", config.REPO_ROOT / "models" / "potion-base-8M"))


@lru_cache(maxsize=4)
def _static(path: str) -> StaticEmbedder | None:
    try:
        return StaticEmbedder(Path(path))
    except (ImportError, OSError, KeyError, ValueError):
        return None  # no numpy or no model files: fall back to hashing


def static_status() -> str:
    """For /api/health and the eval header: which local embedder is in use and why."""
    if os.getenv("COPILOT_EMBEDDER", "").strip().lower() == "hashing":
        return "hashing (forced by COPILOT_EMBEDDER)"
    return f"{model_dir().name} (guard word weights, sentence scoring)" if _static(str(model_dir())) else f"hashing (no model files in {model_dir()})"


def word_model() -> StaticEmbedder | None:
    """The local model, for word-level signals (rarity), whatever embeds the chunks."""
    if os.getenv("COPILOT_EMBEDDER", "").strip().lower() == "hashing":
        return None
    return _static(str(model_dir()))


def get_embedder():
    if config.embed_mode() == "openai":
        return OpenAIEmbedder(config.openai_embed_model(), config.openai_key() or "")
    if os.getenv("COPILOT_EMBEDDER", "").strip().lower() == "static" and word_model():
        return word_model()
    return HashingEmbedder()


def pack(vec: list[float]) -> bytes:
    return struct.pack(f"{len(vec)}f", *vec)


def unpack(blob: bytes) -> list[float]:
    return list(struct.unpack(f"{len(blob) // 4}f", blob))


def cosine(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b))
