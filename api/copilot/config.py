"""Runtime settings. Everything is read from the environment at call time so
tests and the eval runner can switch modes and seeded bugs per run."""
from __future__ import annotations

import os
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]

KNOWN_BUGS = {"no-guard", "skip-redaction", "wrong-citation", "draft-cites-internal", "no-injection-filter"}


def active_bugs() -> set[str]:
    raw = os.getenv("COPILOT_BUG", "")
    return {b.strip() for b in raw.split(",") if b.strip()}


def bug(name: str) -> bool:
    return name in active_bugs()


def on_vercel() -> bool:
    """Public demo on Vercel: read-only filesystem except /tmp, short-lived instances."""
    return bool(os.getenv("VERCEL"))


def db_path() -> Path:
    """One SQLite file per customer, so two customers never share an index. On Vercel only /tmp
    is writable, so the database lives there and is rebuilt from the fixtures on every cold start."""
    from .customer import current

    base = Path("/tmp/support-copilot-kit") if on_vercel() else REPO_ROOT / "data"
    return Path(os.getenv("COPILOT_DB", base / f"{current().name}.db"))


def glossary_path() -> Path | None:
    from .customer import current

    cfg = current()
    return cfg.resolve(cfg.glossary) if cfg.glossary else None


def openai_key() -> str | None:
    key = os.getenv("OPENAI_API_KEY", "").strip()
    return key or None


def openrouter_key() -> str | None:
    key = os.getenv("OPENROUTER_API_KEY", "").strip()
    return key or None


def gemini_key() -> str | None:
    key = os.getenv("GEMINI_API_KEY", "").strip()
    return key or None


def mode() -> str:
    """Who writes answers. "demo" runs fully offline and deterministic (extractive answers).
    "openrouter", "gemini" or "openai" means a model writes the answer from the passages the guard
    accepted (see llm.py). Order: OPENROUTER_API_KEY, then GEMINI_API_KEY, then OPENAI_API_KEY.
    COPILOT_MODE=demo forces demo even with a key."""
    forced = os.getenv("COPILOT_MODE", "").strip().lower()
    if forced == "demo":
        return "demo"
    if openrouter_key():
        return "openrouter"
    if gemini_key():
        return "gemini"
    return "openai" if openai_key() else "demo"


def embed_mode() -> str:
    """Who embeds chunks. "openai" only with OPENAI_API_KEY (OpenRouter serves no embeddings for
    most models, and Gemini never gets them), else "local": the hashing embedder or the small static model."""
    return "openai" if openai_key() and os.getenv("COPILOT_MODE", "").strip().lower() != "demo" else "local"


def openai_base_url() -> str:
    """Point at any OpenAI-compatible endpoint, for example one hosted in the
    customer's own region."""
    return os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")


def openai_timeout() -> float:
    """Seconds before an embedding or chat call is abandoned. A provider that never answers
    must not hold every question for a minute (December drill)."""
    return float(os.getenv("OPENAI_TIMEOUT_S", "8"))


def openai_chat_model() -> str:
    return os.getenv("OPENAI_MODEL", "gpt-4o-mini")


def openai_embed_model() -> str:
    return os.getenv("OPENAI_EMBED_MODEL", "text-embedding-3-small")
