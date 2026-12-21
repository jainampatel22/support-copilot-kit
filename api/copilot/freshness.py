"""Source dates and conflicts.

Every chunk carries the date of its source (front matter "updated", sitemap
lastmod, ticket resolved_at). When two retrieved passages state a different
number for the same thing ("300 requests per minute" in an old ticket, "600
requests per minute" in a newer release note), the older or less official one
is set aside before the answer is written, and the trace says why.

Rank: official sources (help centre, guides, release notes) beat tickets; among
equals, the newer date wins."""
from __future__ import annotations

import re
from dataclasses import dataclass

from .retrieval import Hit
from .text import sentences, tokens

OFFICIAL = {"help_centre", "guide", "release_notes"}
# Sentences that describe old behaviour on purpose are not current claims.
HISTORICAL = re.compile(r"^(At the time|Previously|Before (this|the) release|Until (recently|this release))\b", re.I)

_UNITS = [
    (r"requests? per minute", "requests/min"),
    (r"business days?", "days"), (r"days?", "days"), (r"hours?", "hours"), (r"minutes?", "minutes"),
    (r"weeks?", "weeks"), (r"months?", "months"), (r"times", "times"), (r"%|percent", "percent"),
]
QTY = re.compile(r"(\$?\d+(?:[.,]\d+)?)\s*(" + "|".join(u for u, _ in _UNITS) + r")\b", re.I)


def unit_of(raw: str) -> str:
    for pattern, name in _UNITS:
        if re.fullmatch(pattern, raw, re.I):
            return name
    return raw.lower()


def quantities(sentence: str) -> dict[str, set[str]]:
    out: dict[str, set[str]] = {}
    for value, unit in QTY.findall(sentence):
        out.setdefault(unit_of(unit), set()).add(value.replace(",", ""))
    return out


def rank(hit: Hit) -> tuple[int, str]:
    return (1 if hit.chunk.source_type in OFFICIAL else 0, hit.chunk.updated or "")


def label(hit: Hit) -> str:
    kind = "ticket" if hit.chunk.source_type == "ticket" else "doc"
    return f"{hit.chunk.title} ({kind}, updated {hit.chunk.updated or 'unknown'})"


@dataclass
class Conflict:
    winner: Hit
    loser: Hit
    unit: str
    winner_says: str
    loser_says: str

    def note(self) -> str:
        older = "older ticket" if self.loser.chunk.source_type == "ticket" else "older doc"
        return (f"Newer source overrides {older}: {self.loser.chunk.title} (updated {self.loser.chunk.updated or 'unknown'}) "
                f"says \"{self.loser_says}\", {self.winner.chunk.title} (updated {self.winner.chunk.updated or 'unknown'}) "
                f"says \"{self.winner_says}\".")

    def as_dict(self) -> dict:
        return {"winner": self.winner.chunk.chunk_id, "loser": self.loser.chunk.chunk_id, "unit": self.unit,
                "winner_says": self.winner_says, "loser_says": self.loser_says,
                "winner_updated": self.winner.chunk.updated, "loser_updated": self.loser.chunk.updated,
                "note": self.note()}


def _claims(hit: Hit) -> list[str]:
    text = hit.chunk.text
    if hit.chunk.source_type == "ticket":  # the customer's message is a question, not a claim
        m = re.search(r"Resolution:\s*(.*)", text, re.S)
        text = m.group(1) if m else ""
    return [s for s in sentences(text) if not HISTORICAL.match(s) and QTY.search(s)]


UNIT_WORDS = set(tokens("request requests per minute minutes hour hours day days business week weeks month months times percent"))


def _subject(sentence: str) -> set[str]:
    return {t for t in tokens(sentence) if not t[0].isdigit() and not t.startswith("$") and t not in UNIT_WORDS}


def _same_subject(a: str, b: str, q_terms: set[str]) -> bool:
    """Both sentences talk about the same thing: most of their words (numbers
    and units aside) overlap, and the overlap touches the question."""
    sa, sb = _subject(a), _subject(b)
    shared = sa & sb
    return bool(sa | sb) and len(shared) / len(sa | sb) >= 0.4 and bool(shared & q_terms)


def find_conflicts(query: str, hits: list[Hit]) -> list[Conflict]:
    q_terms = set(tokens(query))
    found: list[Conflict] = []
    for i, a in enumerate(hits):
        for b in hits[i + 1:]:
            if a.chunk.doc_id == b.chunk.doc_id:
                continue
            for sa in _claims(a):
                for sb in _claims(b):
                    qa, qb = quantities(sa), quantities(sb)
                    clash = [u for u in qa.keys() & qb.keys() if not qa[u] & qb[u]]
                    if clash and _same_subject(sa, sb, q_terms):
                        win, lose = (a, b) if rank(a) >= rank(b) else (b, a)
                        ws, ls = (sa, sb) if win is a else (sb, sa)
                        found.append(Conflict(win, lose, clash[0], ws, ls))
    # One conflict per losing passage is enough to set it aside.
    seen: set[str] = set()
    unique = []
    for c in found:
        if c.loser.chunk.chunk_id not in seen:
            seen.add(c.loser.chunk.chunk_id)
            unique.append(c)
    return unique


def resolve(query: str, hits: list[Hit]) -> tuple[list[Hit], list[Conflict]]:
    """Hits with the losing side of every conflict removed, plus the conflicts."""
    conflicts = find_conflicts(query, hits)
    losers = {c.loser.chunk.chunk_id for c in conflicts}
    return [h for h in hits if h.chunk.chunk_id not in losers], conflicts
