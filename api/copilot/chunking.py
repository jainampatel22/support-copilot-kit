"""Section-aware chunking. A chunk never crosses a "## " heading, and long
sections are packed paragraph by paragraph up to a word budget."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

MAX_WORDS = 120


@dataclass
class Chunk:
    chunk_id: str
    doc_id: str
    ord: int
    section: str
    text: str
    meta: dict = field(default_factory=dict)


def split_sections(text: str) -> list[tuple[str, str]]:
    sections: list[tuple[str, str]] = []
    current_title, buf = "", []
    for line in text.splitlines():
        m = re.match(r"^#{2,3}\s+(.*)", line)
        if m:
            if "\n".join(buf).strip():
                sections.append((current_title, "\n".join(buf).strip()))
            current_title, buf = m.group(1).strip(), []
        else:
            buf.append(line)
    if "\n".join(buf).strip():
        sections.append((current_title, "\n".join(buf).strip()))
    return sections


def chunk_document(doc_id: str, text: str, meta: dict | None = None, max_words: int = MAX_WORDS) -> list[Chunk]:
    chunks: list[Chunk] = []
    for section, body in split_sections(text):
        paras = [p.strip() for p in re.split(r"\n\s*\n", body) if p.strip()]
        buf: list[str] = []
        count = 0
        for para in paras:
            n = len(para.split())
            if buf and count + n > max_words:
                chunks.append(Chunk("", doc_id, 0, section, "\n\n".join(buf)))
                buf, count = [], 0
            buf.append(para)
            count += n
        if buf:
            chunks.append(Chunk("", doc_id, 0, section, "\n\n".join(buf)))
    for i, c in enumerate(chunks):
        c.ord = i
        c.chunk_id = f"{doc_id}#{i}"
        c.meta = dict(meta or {})
    return chunks
