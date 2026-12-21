"""Tokenising helpers shared by BM25, the hashing embedder, the guard and the
faithfulness checker. Kept deliberately simple and deterministic."""
from __future__ import annotations

import re

STOPWORDS = set(
    """a about above after again all am an and any are as at be because been before being below
    between both but by can could did do does doing down during each few for from further had has
    have having he her here hers him his how i if in into is it its itself just me more most my no
    nor not of off on once only or other our ours out over own same she should so some such than
    that the their theirs them then there these they this those through to too under until up very
    was we were what when where which while who whom why will with would you your yours yourself
    ledgerly hi hello thanks thank please pls get got go use using want need like know tell much
    many also there's what's it's i'm we're can't don't doesn't isn't long take takes happen happens
    able possible way still ever currently okay ok someone something anything really exactly
    whats hows wheres whos whys im ive youre theyre theres dont cant doesnt isnt didnt wont arent""".split()
)

_WORD = re.compile(r"[a-z0-9]+(?:[._-][a-z0-9]+)*")
_CITATION = re.compile(r"\[\d+\]")


IRREGULAR = {
    "sent": "send", "paid": "pay", "made": "make", "bought": "buy", "took": "take", "lost": "lose",
    "left": "leave", "built": "build", "found": "find", "kept": "keep", "shown": "show", "chosen": "choose",
    "given": "give", "written": "write", "ran": "run", "went": "go", "gone": "go", "deleted": "delete",
}


def stem(word: str) -> str:
    """Very small suffix stripper. Good enough to match invoice/invoices,
    refund/refunded/refunds, sync/syncs/syncing."""
    if word in IRREGULAR:
        return IRREGULAR[word]
    if re.fullmatch(r"\d+s", word):
        return word[:-1]  # "429s" -> "429"
    if len(word) <= 3 or any(ch.isdigit() for ch in word):
        return word
    for suffix in ("ations", "ation", "ingly", "ings", "ing", "edly", "ies", "ied", "ed", "es", "s"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            base = word[: -len(suffix)]
            if suffix in ("ies", "ied"):
                return base + "y"
            if suffix == "es" and not base.endswith(("s", "x", "z", "ch", "sh")):
                return word[:-1]
            if suffix in ("ing", "ed") and len(base) >= 4 and base[-1] == base[-2] and base[-1] not in "lsz":
                return base[:-1]  # planned -> plan, getting -> get
            return base
    return word


_CONTRACTION = re.compile(r"(?<=[a-z])['’](?:s|t|re|m|ll|ve|d)\b")


def words(text: str) -> list[str]:
    text = text.lower().replace("n't", " not").replace("n’t", " not")
    text = _CONTRACTION.sub("", text)
    return [w for w in _WORD.findall(text) if len(w) > 1 or w.isdigit()]


def tokens(text: str) -> list[str]:
    """Content tokens: lowercase, stopwords removed, stemmed."""
    out = (stem(w) for w in words(text) if w not in STOPWORDS)
    return [t for t in out if t not in STOPWORDS]  # "getting" -> "get" is still filler


def strip_citations(text: str) -> str:
    return _CITATION.sub("", text).strip()


_SENT_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"(])")


def sentences(text: str) -> list[str]:
    """Split a passage into sentences. List items and lines count as their own
    sentences so bullets are never merged."""
    out: list[str] = []
    for line in text.splitlines():
        line = re.sub(r"^\s*(?:[-*]|\d+\.)\s+", "", line).strip()
        line = line.replace("**", "")
        if not line or line.startswith("#"):
            continue
        out.extend(s.strip() for s in _SENT_SPLIT.split(line) if s.strip())
    return out


# Words that describe the kind of answer wanted rather than the topic. The
# guard counts them at a fraction of their weight so "how often does X sync"
# is judged on "X sync", not on "often".
INTENT_TERMS = {stem(w) for w in """often usual usually maximum minimum max min cause causes reason why fix fixed
    solve resolve workaround type types kind size even though right wrong problem issue issues help best
    should must allowed normal expected work works working supposed whole
    actually look looks want wants say says said first far today directly""".split()}
