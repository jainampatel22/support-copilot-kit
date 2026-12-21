"""Query expansion from a customer glossary (acronyms and house terms).
Lives with the customer's config because every customer has their own words.

Matching is on stemmed content tokens, so "close my account" matches the
glossary phrase "close account" and "api tokens" matches "token"."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from . import config
from .text import tokens


@lru_cache(maxsize=8)
def _load(path: str) -> tuple[tuple[str, ...], ...]:
    p = Path(path)
    if not p.exists():
        return ()
    return tuple(tuple(t.lower() for t in g) for g in json.loads(p.read_text()).get("groups", []))


def groups() -> tuple[tuple[str, ...], ...]:
    path = config.glossary_path()
    return _load(str(path)) if path else ()


def _contains(q_toks: list[str], phrase: str) -> bool:
    p = tokens(phrase)
    return bool(p) and any(q_toks[i:i + len(p)] == p for i in range(len(q_toks) - len(p) + 1))


def matched(query: str) -> list[tuple[str, tuple[str, ...]]]:
    """(phrase found in the query, its glossary group) pairs."""
    q_toks = tokens(query)
    out = []
    for group in groups():
        for phrase in group:
            if _contains(q_toks, phrase):
                out.append((phrase, group))
                break
    return out


def expand(query: str) -> str:
    """Append the other forms of any glossary term found in the query."""
    q_toks = tokens(query)
    extra: list[str] = []
    for _, group in matched(query):
        extra.extend(t for t in group if not _contains(q_toks, t))
    return f"{query} {' '.join(extra)}" if extra else query
