"""Source connectors. Each one yields RawDoc objects with a stable doc_id so
re-indexing can tell new, changed, unchanged and removed documents apart."""
from __future__ import annotations

import csv
import re
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path
from typing import Iterator
from urllib.parse import urlparse


@dataclass
class RawDoc:
    doc_id: str
    source: str  # connector name, used to scope deletions
    source_type: str  # help_centre | release_notes | guide | ticket
    title: str
    text: str  # markdown-ish body: "## " lines mark sections
    url: str
    updated: str = ""
    meta: dict = field(default_factory=dict)


# ---------------------------------------------------------------- markdown
_FRONT = re.compile(r"^---\n(.*?)\n---\n", re.S)


def parse_front_matter(raw: str) -> tuple[dict, str]:
    m = _FRONT.match(raw)
    if not m:
        return {}, raw
    meta = {}
    for line in m.group(1).splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip()
    return meta, raw[m.end():]


class MarkdownFolderConnector:
    name = "markdown"

    def __init__(self, folder: Path, source_type: str = "help_centre", url_prefix: str = "help/"):
        self.folder = Path(folder)
        self.source_type = source_type
        self.url_prefix = url_prefix

    def load(self) -> Iterator[RawDoc]:
        for path in sorted(self.folder.rglob("*.md")):
            meta, body = parse_front_matter(path.read_text(encoding="utf-8"))
            rel = path.relative_to(self.folder).with_suffix("").as_posix()
            body = re.sub(r"^# .*\n", "", body.lstrip(), count=1)  # H1 duplicates the title
            yield RawDoc(
                doc_id=f"help:{rel}",
                source=self.name,
                source_type=self.source_type,
                title=meta.get("title", rel),
                text=body.strip(),
                url=f"{self.url_prefix}{rel}",
                updated=meta.get("updated", ""),
                meta={k: v for k, v in meta.items() if k not in ("title", "updated")},
            )


# ---------------------------------------------------------------- sitemap / html
class _MainText(HTMLParser):
    """Pulls the <title> and the readable text inside <main>, turning h2/h3
    into "## " markers and list items into "- " lines."""

    BLOCK = {"p", "li", "h1", "h2", "h3", "h4", "pre", "td"}

    def __init__(self) -> None:
        super().__init__()
        self.title = ""
        self.lines: list[str] = []
        self._buf: list[str] = []
        self._in_title = False
        self._in_main = 0
        self._skip = 0
        self._tag_stack: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag == "title":
            self._in_title = True
        if tag == "main":
            self._in_main += 1
        if tag in ("script", "style", "nav", "footer"):
            self._skip += 1
        if tag in self.BLOCK:
            self._flush()
            self._tag_stack.append(tag)
        if tag == "p" and ("class", "meta") in attrs:
            self._skip += 1
            self._tag_stack[-1] = "p.meta"

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False
        if tag == "main":
            self._in_main -= 1
        if tag in ("script", "style", "nav", "footer"):
            self._skip -= 1
        if tag in self.BLOCK and self._tag_stack:
            opened = self._tag_stack.pop()
            if opened == "p.meta":
                self._skip -= 1
                self._buf = []
                return
            text = " ".join("".join(self._buf).split())
            self._buf = []
            if text and self._in_main:
                prefix = {"h2": "## ", "h3": "### ", "h4": "### ", "li": "- "}.get(opened, "")
                if opened == "h1":
                    return
                self.lines.append(prefix + text)

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        elif self._in_main and not self._skip:
            self._buf.append(data)

    def _flush(self):
        self._buf = []


def html_to_doc_text(html: str) -> tuple[str, str]:
    parser = _MainText()
    parser.feed(html)
    title = parser.title.split("|")[0].strip()
    return title, "\n\n".join(parser.lines)


class SitemapConnector:
    """Crawls every <loc> in a sitemap. URLs are mapped onto a local mirror
    folder when one is given (offline fixture), otherwise fetched over HTTP."""

    name = "sitemap"

    def __init__(self, sitemap: Path, local_root: Path | None = None, timeout: float = 10.0):
        self.sitemap = Path(sitemap)
        self.local_root = Path(local_root) if local_root else None
        self.timeout = timeout

    def _fetch(self, url: str) -> str:
        if self.local_root is not None:
            path = self.local_root / urlparse(url).path.lstrip("/")
            return path.read_text(encoding="utf-8")
        with urllib.request.urlopen(url, timeout=self.timeout) as resp:  # noqa: S310 (customer-configured URL)
            return resp.read().decode("utf-8", "replace")

    def load(self) -> Iterator[RawDoc]:
        ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
        root = ET.parse(self.sitemap).getroot()
        for url_el in root.findall("sm:url", ns):
            loc = url_el.findtext("sm:loc", default="", namespaces=ns).strip()
            lastmod = url_el.findtext("sm:lastmod", default="", namespaces=ns).strip()
            if not loc:
                continue
            title, text = html_to_doc_text(self._fetch(loc))
            path = urlparse(loc).path.strip("/")
            source_type = "release_notes" if path.startswith("release-notes") else "guide"
            yield RawDoc(
                doc_id=f"docs:{path.removesuffix('.html')}",
                source=self.name,
                source_type=source_type,
                title=title,
                text=text,
                url=loc,
                updated=lastmod,
            )


# ---------------------------------------------------------------- tickets csv
class TicketsCsvConnector:
    """Past tickets. Only resolved tickets are indexed, and only an allowlist of
    columns: requester email and phone columns are dropped outright, and free
    text still goes through redaction before indexing."""

    name = "tickets"
    TEXT_FIELDS = ("subject", "customer_message", "resolution")

    def __init__(self, csv_path: Path):
        self.csv_path = Path(csv_path)

    def load(self) -> Iterator[RawDoc]:
        with self.csv_path.open(newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                if row.get("status", "").strip().lower() != "resolved":
                    continue
                tid = row["ticket_id"].strip()
                text = (
                    f"Customer: {row['customer_message'].strip()}\n\n"
                    f"Resolution: {row['resolution'].strip()}"
                )
                yield RawDoc(
                    doc_id=f"ticket:{tid}",
                    source=self.name,
                    source_type="ticket",
                    title=f"{tid}: {row['subject'].strip()}",
                    text=text,
                    url=f"tickets/{tid}",
                    updated=row.get("resolved_at", ""),
                    meta={"category": row.get("category", ""), "ticket_id": tid},
                )


def default_connectors(fixtures: Path) -> list:
    return [
        MarkdownFolderConnector(fixtures / "help-centre"),
        SitemapConnector(fixtures / "docs-site" / "sitemap.xml", local_root=fixtures / "docs-site"),
        TicketsCsvConnector(fixtures / "tickets.csv"),
    ]
