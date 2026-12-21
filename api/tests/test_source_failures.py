"""A broken source is reported and never wipes what is already indexed."""
import shutil

from copilot import store
from copilot.config import REPO_ROOT
from copilot.ingest import ingest, source_status
from tests.test_ingest import connectors_for


def setup(tmp_path):
    shutil.copytree(REPO_ROOT / "fixtures", tmp_path / "fixtures")
    conn = store.connect(":memory:")
    ingest(conn, connectors_for(tmp_path))
    return conn, tmp_path / "fixtures"


def status(conn, name):
    return next(r for r in source_status(conn) if r["source"] == name)


def count(conn, source):
    return conn.execute("SELECT COUNT(*) FROM documents WHERE source = ?", (source,)).fetchone()[0]


def test_missing_folder_keeps_the_index(tmp_path):
    conn, fx = setup(tmp_path)
    before = count(conn, "help-centre")
    shutil.rmtree(fx / "help-centre")
    stats = ingest(conn, connectors_for(tmp_path))
    s = status(conn, "help-centre")
    assert s["status"] == "error" and "folder not found" in s["errors"][0]
    assert count(conn, "help-centre") == before and stats.removed == 0


def test_bad_csv_row_is_reported_and_nothing_is_deleted(tmp_path):
    conn, fx = setup(tmp_path)
    before = count(conn, "tickets")
    csv = fx / "tickets.csv"
    lines = csv.read_text().splitlines()
    lines[1] = "T-1001,resolved,2025-03-02"            # truncated row
    lines.append("T-9999,resolved,2025-06-01,2025-06-02,billing,No answer,Help?,,x@y.example,")  # no resolution
    csv.write_text("\n".join(lines) + "\n")
    ingest(conn, connectors_for(tmp_path))
    s = status(conn, "tickets")
    assert s["status"] == "incomplete"
    assert any("line 2" in e for e in s["errors"]) and any("without a resolution" in e for e in s["errors"])
    assert count(conn, "tickets") == before  # T-1001 kept from the last good run


def test_unreachable_sitemap_page_is_reported(tmp_path):
    conn, fx = setup(tmp_path)
    (fx / "docs-site" / "release-notes" / "2025-04.html").unlink()
    ingest(conn, connectors_for(tmp_path))
    s = status(conn, "docs-site")
    assert s["status"] == "incomplete"
    assert any("2025-04.html: unreachable" in e for e in s["errors"])
    assert conn.execute("SELECT 1 FROM documents WHERE doc_id = 'docs:release-notes/2025-04'").fetchone()


def test_missing_csv_columns_is_a_source_error(tmp_path):
    conn, fx = setup(tmp_path)
    (fx / "tickets.csv").write_text("id,text\n1,hello\n")
    ingest(conn, connectors_for(tmp_path))
    s = status(conn, "tickets")
    assert s["status"] == "error" and "missing columns" in s["errors"][0]
    assert count(conn, "tickets") == 41


def test_index_status_reaches_the_answer(copilot):
    copilot.conn.execute("UPDATE source_runs SET status = 'error', errors = '[\"sitemap not found\"]' "
                         "WHERE source = 'docs-site'")
    r = copilot.ask("How long do ACH payments take?")
    assert r["index_status"]["status"] == "incomplete"
    assert r["index_status"]["sources"][0]["source"] == "docs-site"
