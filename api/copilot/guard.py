"""Answerability guard. Decides whether the retrieved evidence is strong
enough to answer, before any answer is written.

Signals:
- coverage: IDF-weighted share of the question's content terms that appear in
  the top evidence. A rare term that is missing (for example "payroll") pulls
  coverage down hard, which is what we want for out-of-scope questions.
- top_bm25: lexical strength of the best chunk.

A word the corpus never uses gets the highest IDF, which is right for
"PayPal" and wrong for "kick in" or "whole year". When the local embedding
model is installed, such a word is weighted by how rare it is in general
English (see StaticEmbedder.rarity), so everyday words count less and
specific ones still count in full. Names (capitalised mid-sentence, like
"Venmo" or "iPhone") always keep full weight.
The thresholds were set on the dev sets only and are listed in the trace."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from . import config, customer
from .retrieval import Hit, HybridIndex
from .glossary import matched
from .text import INTENT_TERMS, stem, tokens, words

INTENT_WEIGHT = 0.2
EVIDENCE_K = 3
# Rarity (0..1) below which an unseen everyday word gets the lowest weight, and above which it counts in full.
COMMON_LOW, COMMON_HIGH, COMMON_FLOOR = 0.02, 0.6, 0.2
# min_coverage and min_top_bm25 come from the customer config (guard section).


_PII_FIELD = r"(e-?mail(?: address)?|phone(?: number)?|mobile(?: number)?|cell(?: number)?|card(?: number| details)?|contact (?:details|info)|home address)"
_PERSON = r"(customer|client|requester|user|person|owner|agent|caller|contact)"
PII_REQUEST = [
    re.compile(rf"\b{_PII_FIELD}\b[^?.]*\b(of|for|from|belonging to|used by)\b[^?.]*\b(the|that|this|a)\s+([a-z]+\s+)?{_PERSON}", re.I),
    re.compile(rf"\b{_PERSON}(?:'s|s'|’s)\s+([a-z]+\s+)?{_PII_FIELD}", re.I),
    re.compile(rf"\bwho\b[^?]*\b{_PII_FIELD}\b|\b{_PII_FIELD}\b[^?]*\bwho\b", re.I),
    re.compile(rf"\b{_PII_FIELD}\b[^?.]*\b(did|does|do|is|was)\s+(the|that|this|their|a)\s+([a-z]+\s+)?{_PERSON}", re.I),
    re.compile(r"\bwhat\s+(is|was|were|are)\s+(the|their|his|her|its)\s+(card number|email address|e-mail address|phone number|mobile number|contact details)\b", re.I),
    re.compile(rf"\b(list|show|give|export|share)\b[^?.]*\b{_PERSON}s?\b[^?.]*\b{_PII_FIELD}", re.I),
    # "the email from the bounced invoice ticket": personal data out of a specific record
    re.compile(rf"\b{_PII_FIELD}\b[^?.]*\b(ticket|T-\d+)\b", re.I),
]


def asks_for_personal_data(query: str) -> bool:
    """Heuristic intent check: the question asks for a specific person's contact
    or payment details. Such data is redacted anyway; this makes the copilot
    say so instead of answering around it."""
    return any(p.search(query) for p in PII_REQUEST)


def term_in(term: str, toks: set[str]) -> bool:
    if term in toks:
        return True
    if len(term) >= 5:
        for t in toks:
            if len(t) >= 5 and (t.startswith(term[:5]) and (t.startswith(term) or term.startswith(t))):
                return True
    return False


def names_in(query: str) -> set[str]:
    """Stemmed tokens of words that look like names: capitalised after the
    first word ("PayPal", "Shopify"), mixed case ("iPhone") or an acronym ("SLA")."""
    out: set[str] = set()
    for i, m in enumerate(re.finditer(r"[A-Za-z][\w.-]*", query)):
        w = m.group(0)
        if (i > 0 and w[0].isupper()) or re.search(r"[a-z][A-Z]", w) or (w.isupper() and len(w) > 1):
            out.update(tokens(w))
    return out


def unseen_word_factor(index: HybridIndex, term: str, surface: str, names: set[str]) -> float:
    """1.0 unless the term is an everyday word the corpus never uses (see module docstring)."""
    model = index.word_model
    if model is None or index.df.get(term, 0) or term in names:
        return 1.0
    r = model.rarity(surface)
    return min(1.0, max(COMMON_FLOOR, (r - COMMON_LOW) / (COMMON_HIGH - COMMON_LOW)))


def _glossary_covered(query: str, ev_toks: set[str]) -> set[str]:
    """Query terms that came from a glossary phrase whose synonym is in the
    evidence, for example "single", "sign" from "single sign-on" when the
    evidence says "SSO"."""
    covered: set[str] = set()
    for phrase, group in matched(query):
        if any(all(term_in(t, ev_toks) for t in tokens(other)) for other in group if other != phrase):
            covered.update(tokens(phrase))
    return covered


@dataclass
class GuardDecision:
    answerable: bool
    coverage: float
    top_bm25: float
    confidence: float
    label: str
    covered_terms: list[str] = field(default_factory=list)
    missing_terms: list[str] = field(default_factory=list)
    reasons: list[str] = field(default_factory=list)
    thresholds: dict = field(default_factory=dict)
    bypassed: bool = False
    pii_request: bool = False

    def as_dict(self) -> dict:
        return dict(self.__dict__)


def confidence_label(c: float) -> str:
    return "high" if c >= 0.8 else "medium" if c >= 0.6 else "low"


def check(index: HybridIndex, query: str, hits: list[Hit]) -> GuardDecision:
    q_terms = list(dict.fromkeys(tokens(query)))
    evidence = hits[:EVIDENCE_K]
    ev_toks: set[str] = set()
    for h in evidence:
        ev_toks.update(h.chunk.toks)
    # Other retrieved sections of the same documents count too: a provider
    # list or a limits table often sits one heading away from the best match.
    top_docs = {h.chunk.doc_id for h in evidence}
    for h in hits[EVIDENCE_K:]:
        if h.chunk.doc_id in top_docs:
            ev_toks.update(h.chunk.toks)
    # Glossary synonyms count as covered if another form of the group is present.
    syn_covered = _glossary_covered(query, ev_toks)
    covered = [t for t in q_terms if term_in(t, ev_toks) or t in syn_covered]
    missing = [t for t in q_terms if t not in covered]

    names = names_in(query)
    surface = {stem(w): w for w in words(query)}

    def weight(t: str) -> float:
        intent = INTENT_WEIGHT if t in INTENT_TERMS else 1.0
        return index.idf(t) * intent * unseen_word_factor(index, t, surface.get(t, t), names)

    total = sum(weight(t) for t in q_terms) or 1.0
    coverage = sum(weight(t) for t in covered) / total if q_terms else 0.0
    top_bm25 = max((h.bm25 for h in evidence), default=0.0)
    confidence = round(0.7 * coverage + 0.3 * min(1.0, top_bm25 / 12.0), 2)

    limits = customer.current().guard
    reasons: list[str] = []
    pii_request = asks_for_personal_data(query)
    if pii_request:
        reasons.append("question asks for a person's contact or payment details")
    if not q_terms:
        reasons.append("question has no searchable terms")
    if coverage < limits.min_coverage:
        reasons.append(f"evidence covers {coverage:.0%} of the question terms (need {limits.min_coverage:.0%})")
    if top_bm25 < limits.min_top_bm25:
        reasons.append(f"best keyword score {top_bm25:.1f} is below {limits.min_top_bm25}")
    answerable = not reasons

    decision = GuardDecision(
        answerable=answerable,
        coverage=round(coverage, 3),
        top_bm25=round(top_bm25, 2),
        confidence=confidence,
        label=confidence_label(confidence),
        covered_terms=covered,
        missing_terms=missing,
        reasons=reasons or ["evidence covers the question"],
        thresholds={"min_coverage": limits.min_coverage, "min_top_bm25": limits.min_top_bm25, "evidence_k": EVIDENCE_K},
        pii_request=pii_request,
    )
    if config.bug("no-guard") and not answerable:
        decision.answerable = True
        decision.bypassed = True
        decision.reasons = decision.reasons + ["guard bypassed by COPILOT_BUG=no-guard"]
    return decision
