"""Query expansion from a customer glossary (acronyms and house terms).
Lives with the fixtures because every customer has their own vocabulary."""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

from . import config


@lru_cache(maxsize=4)
def _groups(path: str) -> list[list[str]]:
    p = Path(path)
    if not p.exists():
        return []
    return [[t.lower() for t in g] for g in json.loads(p.read_text()).get("groups", [])]


def expand(query: str) -> str:
    """Append the other forms of any glossary term found in the query."""
    groups = _groups(str(config.fixtures_dir() / "glossary.json"))
    q = query.lower()
    extra: list[str] = []
    for group in groups:
        if any(re.search(rf"\b{re.escape(term)}\b", q) for term in group):
            extra.extend(t for t in group if not re.search(rf"\b{re.escape(t)}\b", q))
    return f"{query} {' '.join(extra)}" if extra else query
