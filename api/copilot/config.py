"""Runtime settings. Everything is read from the environment at call time so
tests and the eval runner can switch modes and seeded bugs per run."""
from __future__ import annotations

import os
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]

KNOWN_BUGS = {"no-guard", "skip-redaction", "wrong-citation"}


def active_bugs() -> set[str]:
    raw = os.getenv("COPILOT_BUG", "")
    return {b.strip() for b in raw.split(",") if b.strip()}


def bug(name: str) -> bool:
    return name in active_bugs()


def db_path() -> Path:
    return Path(os.getenv("COPILOT_DB", REPO_ROOT / "data" / "copilot.db"))


def fixtures_dir() -> Path:
    return Path(os.getenv("COPILOT_FIXTURES", REPO_ROOT / "fixtures"))


def glossary_path() -> Path:
    return fixtures_dir() / "glossary.json"


def openai_key() -> str | None:
    key = os.getenv("OPENAI_API_KEY", "").strip()
    return key or None


def mode() -> str:
    """"demo" runs fully offline and deterministic. "openai" uses the API for
    embeddings and answer wording. COPILOT_MODE=demo forces demo even with a key."""
    forced = os.getenv("COPILOT_MODE", "").strip().lower()
    if forced == "demo":
        return "demo"
    return "openai" if openai_key() else "demo"


def openai_base_url() -> str:
    """Point at any OpenAI-compatible endpoint, for example one hosted in the
    customer's own region."""
    return os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")


def openai_chat_model() -> str:
    return os.getenv("OPENAI_MODEL", "gpt-4o-mini")


def openai_embed_model() -> str:
    return os.getenv("OPENAI_EMBED_MODEL", "text-embedding-3-small")
