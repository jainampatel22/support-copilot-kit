"""Source connectors. Each one yields RawDoc objects with a stable doc_id so
re-indexing can tell new, changed, unchanged and removed documents apart.

Failures are never silent. A source that cannot be read at all raises
SourceError. A single bad item (a broken CSV row, a sitemap page that does not
load) is skipped and recorded in connector.errors, and ingest marks the
source "incomplete" instead of pretending the run was clean."""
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


class SourceError(Exception):
    """The whole source could not be read (missing folder, missing file, bad XML)."""


@dataclass
class RawDoc:
    doc_id: str
    source: str  # connector name, used to scope deletions
    source_type: str  # help_centre | release_notes | guide | ticket | runbook
    title: str
    text: str  # markdown-ish body: "## " lines mark sections
    url: str
    updated: str = ""
    meta: dict = field(default_factory=dict)
    visibility: str = "public"  # public docs may be quoted to customers, internal ones never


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
    """A folder of markdown files with front matter. A file can tighten its
    own visibility with "visibility: internal"; it can never loosen it."""

    def __init__(self, folder: Path, source_type: str = "help_centre", url_prefix: str = "help/",
                 name: str = "markdown", visibility: str = "public"):
        self.folder = Path(folder)
        self.source_type = source_type
        self.url_prefix = url_prefix
        self.name = name
        self.visibility = visibility
        self.errors: list[str] = []
        self.id_prefix = "help" if source_type == "help_centre" else source_type

    def load(self) -> Iterator[RawDoc]:
        if not self.folder.is_dir():
            raise SourceError(f"folder not found: {self.folder}")
        for path in sorted(self.folder.rglob("*.md")):
            rel = path.relative_to(self.folder).with_suffix("").as_posix()
            try:
                meta, body = parse_front_matter(path.read_text(encoding="utf-8"))
            except (OSError, UnicodeDecodeError) as exc:
                self.errors.append(f"{rel}.md: cannot read ({type(exc).__name__})")
                continue
            body = re.sub(r"^# .*\n", "", body.lstrip(), count=1)  # H1 duplicates the title
            if not body.strip():
                self.errors.append(f"{rel}.md: empty body, skipped")
                continue
            visibility = "internal" if meta.get("visibility") == "internal" else self.visibility
            yield RawDoc(
                doc_id=f"{self.id_prefix}:{rel}",
                source=self.name,
                source_type=self.source_type,
                title=meta.get("title", rel),
                text=body.strip(),
                url=f"{self.url_prefix}{rel}",
                updated=meta.get("updated", ""),
                meta={k: v for k, v in meta.items() if k not in ("title", "updated", "visibility")},
                visibility=visibility,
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

    def __init__(self, sitemap: Path, local_root: Path | None = None, timeout: float = 10.0,
                 name: str = "sitemap", visibility: str = "public"):
        self.sitemap = Path(sitemap)
        self.local_root = Path(local_root) if local_root else None
        self.timeout = timeout
        self.name = name
        self.visibility = visibility
        self.errors: list[str] = []

    def _fetch(self, url: str) -> str:
        if self.local_root is not None:
            path = self.local_root / urlparse(url).path.lstrip("/")
            return path.read_text(encoding="utf-8")
        with urllib.request.urlopen(url, timeout=self.timeout) as resp:  # noqa: S310 (customer-configured URL)
            return resp.read().decode("utf-8", "replace")

    def load(self) -> Iterator[RawDoc]:
        ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
        if not self.sitemap.is_file():
            raise SourceError(f"sitemap not found: {self.sitemap}")
        try:
            root = ET.parse(self.sitemap).getroot()
        except ET.ParseError as exc:
            raise SourceError(f"sitemap is not valid XML: {exc}") from exc
        for url_el in root.findall("sm:url", ns):
            loc = url_el.findtext("sm:loc", default="", namespaces=ns).strip()
            lastmod = url_el.findtext("sm:lastmod", default="", namespaces=ns).strip()
            if not loc:
                continue
            try:
                html = self._fetch(loc)
            except (OSError, ValueError) as exc:  # URLError and missing mirror files are OSErrors
                self.errors.append(f"{loc}: unreachable ({type(exc).__name__}: {exc})"[:300])
                continue
            title, text = html_to_doc_text(html)
            if not text.strip():
                self.errors.append(f"{loc}: no readable text in <main>, skipped")
                continue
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
                visibility=self.visibility,
            )


# ---------------------------------------------------------------- tickets csv
class TicketsCsvConnector:
    """Past tickets. Only resolved tickets are indexed, and only an allowlist of
    columns: requester email and phone columns are dropped outright, and free
    text still goes through redaction before indexing."""

    REQUIRED = ("ticket_id", "status", "subject", "customer_message", "resolution")

    def __init__(self, csv_path: Path, name: str = "tickets", visibility: str = "internal"):
        self.csv_path = Path(csv_path)
        self.name = name
        self.visibility = visibility
        self.errors: list[str] = []

    def load(self) -> Iterator[RawDoc]:
        if not self.csv_path.is_file():
            raise SourceError(f"ticket export not found: {self.csv_path}")
        with self.csv_path.open(newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            missing = [c for c in self.REQUIRED if c not in (reader.fieldnames or [])]
            if missing:
                raise SourceError(f"ticket export is missing columns: {', '.join(missing)}")
            for line, row in enumerate(reader, start=2):
                if None in row or any(row.get(c) is None for c in self.REQUIRED):
                    self.errors.append(f"line {line}: wrong number of columns, skipped")
                    continue
                if row["status"].strip().lower() != "resolved":
                    continue
                tid = row["ticket_id"].strip()
                if not tid or not row["resolution"].strip():
                    self.errors.append(f"line {line}: resolved ticket without "
                                       f"{'an id' if not tid else 'a resolution'}, skipped")
                    continue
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
                    updated=(row.get("resolved_at") or "").strip(),
                    meta={"category": row.get("category", ""), "ticket_id": tid},
                    visibility=self.visibility,
                )


def build_connectors(cfg) -> list:
    """One connector per source in the customer config."""
    out = []
    for src in cfg.sources:
        path = cfg.resolve(src.path)
        if src.kind == "markdown":
            out.append(MarkdownFolderConnector(path, src.source_type, src.url_prefix, src.name, src.visibility))
        elif src.kind == "sitemap":
            root = cfg.resolve(src.local_root) if src.local_root else None
            out.append(SitemapConnector(path, root, name=src.name, visibility=src.visibility))
        else:
            out.append(TicketsCsvConnector(path, src.name, src.visibility))
    return out
