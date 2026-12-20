import shutil

from copilot import store
from copilot.chunking import chunk_document
from copilot.config import REPO_ROOT
from copilot.connectors import default_connectors, html_to_doc_text
from copilot.ingest import ingest


def test_chunks_follow_sections():
    chunks = chunk_document("d", "Intro line.\n\n## First\n\nAlpha.\n\n## Second\n\nBeta.")
    assert [c.section for c in chunks] == ["", "First", "Second"]
    assert chunks[1].chunk_id == "d#1"


def test_html_extracts_main_only():
    title, text = html_to_doc_text(
        "<title>Notes | Docs</title><nav>menu</nav><main><h1>Notes</h1><p class='meta'>Published x</p>"
        "<h2>Thing</h2><p>Body text.</p><ul><li>Item</li></ul></main><footer>foot</footer>"
    )
    assert title == "Notes"
    assert text == "## Thing\n\nBody text.\n\n- Item"


def test_all_three_connectors_load():
    docs = {c.name: list(c.load()) for c in default_connectors(REPO_ROOT / "fixtures")}
    assert len(docs["markdown"]) >= 30
    assert len(docs["sitemap"]) == 8
    assert len(docs["tickets"]) == 40  # open tickets are skipped
    assert all("requester" not in d.text for d in docs["tickets"])


def test_incremental_reindex(tmp_path):
    fixtures = tmp_path / "fixtures"
    shutil.copytree(REPO_ROOT / "fixtures", fixtures)
    conn = store.connect(":memory:")

    first = ingest(conn, default_connectors(fixtures))
    assert first.added == 79 and first.updated == 0

    again = ingest(conn, default_connectors(fixtures))
    assert (again.added, again.updated, again.removed, again.chunks_written) == (0, 0, 0, 0)
    assert again.unchanged == 79

    doc = fixtures / "help-centre" / "late-fees.md"
    doc.write_text(doc.read_text().replace("at most 5%", "at most 4%"))
    (fixtures / "help-centre" / "custom-branding.md").unlink()
    third = ingest(conn, default_connectors(fixtures))
    assert (third.added, third.updated, third.removed) == (0, 1, 1)
    text = " ".join(r["text"] for r in conn.execute("SELECT text FROM chunks WHERE doc_id = 'help:late-fees'"))
    assert "at most 4%" in text
    assert conn.execute("SELECT COUNT(*) FROM chunks WHERE doc_id = 'help:custom-branding'").fetchone()[0] == 0


def test_index_holds_no_raw_pii(copilot):
    rows = copilot.conn.execute("SELECT text FROM chunks").fetchall()
    blob = " ".join(r["text"] for r in rows)
    assert "harborbakery" not in blob
    assert "4242 4242" not in blob
    assert "[EMAIL]" in blob and "[CARD]" in blob
