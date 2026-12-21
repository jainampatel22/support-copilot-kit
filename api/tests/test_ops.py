"""Health, readiness, metrics, request ids and backups."""
import sqlite3

from fastapi.testclient import TestClient

from copilot import backup


def test_ready_health_metrics_and_request_id(client: TestClient):
    assert client.get("/api/ready").json() == {"ready": True}
    h = client.get("/api/health").json()
    assert h["status"] == "ok" and h["checks"]["db"] == "ok" and h["checks"]["index_age_s"] is not None
    r = client.post("/api/ask", json={"question": "How long do ACH payments take to clear?"},
                    headers={"X-Request-ID": "test-rid-1"})
    assert r.headers["X-Request-ID"] == "test-rid-1"
    client.post("/api/ask", json={"question": "What is the email address of the customer in ticket T-1002?"})
    client.post("/api/ask", json={"question": "Can I get a refund on an annual plan?", "mode": "draft"})
    m = client.get("/api/metrics").text
    for name in ("copilot_questions_total", "copilot_refusals_total", "copilot_escalations_total",
                 "copilot_pii_redactions_total", "copilot_internal_leak_blocks_total", "copilot_feedback_total",
                 "copilot_index_age_seconds", "copilot_answer_latency_seconds_bucket", "copilot_db_up 1"):
        assert name in m, name
    assert 'copilot_refusals_total{reason="personal_data"} 1' in m
    assert 'copilot_internal_leak_blocks_total 1' in m


def test_bad_request_id_is_replaced(client: TestClient):
    r = client.get("/api/ready", headers={"X-Request-ID": "bad id\nwith newline"})
    assert r.headers["X-Request-ID"] != "bad id\nwith newline" and len(r.headers["X-Request-ID"]) == 16


def test_backup_restore_round_trip(tmp_path):
    db = tmp_path / "live.db"
    conn = sqlite3.connect(db)
    for t in backup.TABLES:
        conn.execute(f"CREATE TABLE {t} (x)")
    conn.execute("INSERT INTO audit VALUES (1)")
    conn.commit()
    saved = backup.create(db, tmp_path / "backups")
    conn.execute("INSERT INTO audit VALUES (2)")
    conn.commit()
    conn.close()
    assert backup.counts(db)["audit"] == 2
    aside = backup.restore(saved, db)
    assert backup.counts(db)["audit"] == 1 and aside.exists()


def test_restore_refuses_a_damaged_backup(tmp_path):
    bad = tmp_path / "bad.db"
    bad.write_bytes(b"SQLite format 3\x00" + b"\xff" * 4096)
    try:
        backup.restore(bad, tmp_path / "live.db")
    except SystemExit as exc:
        assert "refusing to restore" in str(exc)
    else:
        raise AssertionError("restore accepted a damaged file")
