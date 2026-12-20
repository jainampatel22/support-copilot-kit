from fastapi.testclient import TestClient


def make_client(tmp_path, monkeypatch):
    monkeypatch.setenv("COPILOT_DB", str(tmp_path / "t.db"))
    from copilot import app as app_module

    app_module._copilot = None
    return TestClient(app_module.app)


def test_draft_needs_human_approval(tmp_path, monkeypatch):
    client = make_client(tmp_path, monkeypatch)
    r = client.post("/api/ask", json={"question": "How long are client portal magic links valid?", "mode": "draft"}).json()
    assert r["decision"] == "answered"
    draft = r["draft"]
    assert draft["status"] == "pending_review"

    approved = client.post(f"/api/drafts/{draft['draft_id']}/approve", json={"agent_name": "Priya"}).json()
    assert approved["status"] == "approved"
    again = client.post(f"/api/drafts/{draft['draft_id']}/approve", json={"agent_name": "Priya"})
    assert again.status_code == 409

    actions = [a["action"] for a in client.get("/api/audit").json()]
    assert "draft_approved" in actions and "draft_requested" in actions
    assert not any("send" in rt.path for rt in client.app.routes)  # no auto-send path exists


def test_escalation_is_logged(tmp_path, monkeypatch):
    client = make_client(tmp_path, monkeypatch)
    r = client.post("/api/ask", json={"question": "Can clients pay with PayPal?"}).json()
    assert r["decision"] == "escalate"
    e = client.post("/api/escalate", json={"trace_id": r["trace_id"], "agent_name": "Priya", "note": "call me 212-555-0100"}).json()
    assert e["status"] == "queued_for_tier2"
    entry = client.get("/api/audit").json()[0]
    assert entry["action"] == "escalated_to_tier2"
    assert "212-555-0100" not in entry["detail"]["note"]


def test_health_and_sources(tmp_path, monkeypatch):
    client = make_client(tmp_path, monkeypatch)
    h = client.get("/api/health").json()
    assert h["engine"] == "demo" and h["chunks"] > 100
    assert len(client.get("/api/sources").json()) == 79
    chunk_id = "help:webhooks%232"  # "#" must be URL-encoded
    assert client.get(f"/api/chunks/{chunk_id}").json()["section"] == "Verifying signatures"


def test_draft_queue_lists_pending_then_reviewed(tmp_path, monkeypatch):
    client = make_client(tmp_path, monkeypatch)
    msg = "Hi, I'm at sam@brightlane.example. How long are client portal magic links valid?"
    draft = client.post("/api/ask", json={"question": msg, "mode": "draft"}).json()["draft"]
    queue = client.get("/api/drafts", params={"status": "pending_review"}).json()
    assert [d["draft_id"] for d in queue] == [draft["draft_id"]]
    assert "sam@brightlane.example" not in queue[0]["customer_message"]  # stored redacted
    client.post(f"/api/drafts/{draft['draft_id']}/reject", json={"agent_name": "Priya"})
    assert client.get("/api/drafts", params={"status": "pending_review"}).json() == []
    assert client.get("/api/drafts").json()[0]["status"] == "rejected"
