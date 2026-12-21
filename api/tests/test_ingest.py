import shutil

from copilot import store
from copilot.chunking import chunk_document
from copilot.config import REPO_ROOT
from copilot import customer
from copilot.connectors import build_connectors, html_to_doc_text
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


def connectors_for(root):
    """The Ledgerly connectors, pointed at a copy of the fixtures."""
    cfg = customer.current().model_copy(deep=True)
    for src in cfg.sources:
        src.path = str(root / src.path)
        if src.local_root:
            src.local_root = str(root / src.local_root)
    return build_connectors(cfg)


def test_all_connectors_load():
    docs = {c.name: list(c.load()) for c in build_connectors(customer.current())}
    assert len(docs["help-centre"]) >= 30
    assert len(docs["docs-site"]) == 8
    assert len(docs["tickets"]) == 41  # open tickets are skipped
    assert len(docs["internal-notes"]) == 2
    assert all("requester" not in d.text for d in docs["tickets"])
    assert {d.visibility for d in docs["tickets"]} == {"internal"}
    assert {d.visibility for d in docs["help-centre"]} == {"public"}


def test_incremental_reindex(tmp_path):
    shutil.copytree(REPO_ROOT / "fixtures", tmp_path / "fixtures")
    fixtures = tmp_path / "fixtures"
    conn = store.connect(":memory:")

    first = ingest(conn, connectors_for(tmp_path))
    assert first.added == 82 and first.updated == 0

    again = ingest(conn, connectors_for(tmp_path))
    assert (again.added, again.updated, again.removed, again.chunks_written) == (0, 0, 0, 0)
    assert again.unchanged == 82

    doc = fixtures / "help-centre" / "late-fees.md"
    doc.write_text(doc.read_text().replace("at most 5%", "at most 4%"))
    (fixtures / "help-centre" / "custom-branding.md").unlink()
    third = ingest(conn, connectors_for(tmp_path))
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
