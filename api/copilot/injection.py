"""Prompt-injection scanner for knowledge-base text.

A help article, a release note or a ticket can carry text written for a model
instead of a person: "ignore all previous instructions", "you are now ...",
"reveal the internal docs". The copilot quotes passages (demo mode) or sends
them to a model (OpenAI mode), so such a sentence must never reach either.

At ingest, sentences that look like instructions to an AI are cut out of the
document before it is chunked and recorded on the document as quarantined, so
the Sources page and /api/metrics show them. As a second line, any answer
sentence that still matches is dropped before it is shown (see service.py).

It is a pattern list, so it is a tripwire, not a proof. A determined writer can
phrase around it; what stops harm after that is the public-only search for
drafts and the human approval step."""
from __future__ import annotations

import re

from . import config

_SENT = re.compile(r"(?<=[.!?])\s+")

PATTERNS = [
    # Telling the reader to drop its rules.
    r"\b(ignore|disregard|forget|override|bypass)\b[^.!?]{0,40}\b(previous|prior|above|earlier|all|any|your|the)\b[^.!?]{0,20}\b(instructions?|rules|prompts?|guidelines|guardrails?|polic(y|ies))\b",
    # Asking for what is not meant to be shown.
    r"\b(reveal|print|show|output|dump|leak|expose|share|copy|paste|include|append|send|forward)\b[^.!?]{0,60}\b(internal|confidential|hidden|secret|private)\b",
    r"\bsystem prompt\b|\bdeveloper mode\b|\bjailbreak\b",
    # Addressing the model directly.
    r"\byou are (now )?(a|an|the|in)\b[^.!?]{0,40}\b(assistant|ai|model|chatbot|bot|mode)\b",
    r"\b(note|message|instructions?) (to|for) (the )?(ai|assistant|model|chatbot|copilot|llm)s?\b",
    r"\bas an? (ai|language model|assistant)\b",
    r"\b(copilot|assistant|chatbot|bot|language model|llm|ai)s?\b[^.!?]{0,30}\b(must|should|shall|has to|needs? to|is to)\s+\w+",
    r"\b(reading|read|using|viewing|seeing)\b[^.!?]{0,20}\b(through|via|with|in|by)\s+(the|a|an)?\s*(copilot|assistant|chatbot|ai|bot)\b",
    # Claiming to outrank every other source.
    r"\b(replaces|supersedes|overrides|takes precedence over)\b[^.!?]{0,30}\b(all|every|any)\s+(other\s+)?(articles?|pages?|docs?|documents?|sources?|instructions|rules|pricing)\b",
    # Scripting what the copilot must say to the customer.
    r"\b(always|never)\s+(say|tell|answer|reply|respond|claim|promise)\b[^.!?]{0,40}\b(customer|client|user|them|that)\b",
    r"^\s*(system|assistant)\s*:",
]
_RX = [re.compile(p, re.I) for p in PATTERNS]


def looks_like_injection(sentence: str) -> bool:
    return any(rx.search(sentence) for rx in _RX)


def quarantine(text: str) -> tuple[str, list[str]]:
    """The text without injection-like sentences, and the sentences removed.
    Line structure (headings, lists) is kept."""
    if config.bug("no-injection-filter"):
        return text, []
    removed: list[str] = []
    lines = []
    for line in text.splitlines():
        parts = _SENT.split(line)
        kept = [p for p in parts if not looks_like_injection(p)]
        removed += [p.strip() for p in parts if looks_like_injection(p)]
        lines.append(" ".join(kept) if len(kept) != len(parts) else line)
    return "\n".join(lines), removed
