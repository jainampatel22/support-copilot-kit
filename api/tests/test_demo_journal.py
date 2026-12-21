"""Public demo on serverless: a visitor's requests land on different instances, each with its own
/tmp database. The browser sends a journal of what it did; an instance replays what it has not seen,
through the same checks and with the same ids, and never with a model call."""
import base64
import json
import uuid

import pytest

DRAFT_MSG = ("Hi, this is Sam (sam.okafor@brightlane.example). We are on the annual plan and paid 6 weeks ago. "
             "Can we still get a refund on our annual plan?")


def header(entries):
    return base64.urlsafe_b64encode(json.dumps(entries).encode()).decode().rstrip("=")


class Browser:
    """What web/lib/api.ts does: an op id per write, a journal of the writes that succeeded."""

    def __init__(self, client):
        self.client, self.journal = client, []

    def post(self, path, body):
        op = str(uuid.uuid4())
        headers = {"X-Demo-Op": op}
        if self.journal:
            headers["X-Demo-Journal"] = header(self.journal)
        r = self.client.post(path, json=body, headers=headers)
        if r.status_code == 200:
            self.journal.append({"id": op, "method": "POST", "path": path, "body": body})
        return r


@pytest.fixture
def instances(tmp_path, monkeypatch):
    """switch(name) points the app at another instance: its own database, nothing applied yet."""
    from fastapi.testclient import TestClient
    from copilot import app as app_module

    monkeypatch.setenv("COPILOT_DEMO_JOURNAL", "1")

    def switch(name):
        if app_module._copilot:
            app_module._copilot.conn.close()
        app_module._copilot = None
        app_module.APPLIED_OPS.clear()
        monkeypatch.setenv("COPILOT_DB", str(tmp_path / f"{name}.db"))
        return TestClient(app_module.app)

    yield switch
    if app_module._copilot:
        app_module._copilot.conn.close()
    app_module._copilot = None
    app_module.APPLIED_OPS.clear()


def audit_actions(client):
    return [a["action"] for a in client.get("/api/audit").json()]


def test_draft_made_on_one_instance_is_approved_on_another(instances):
    a = instances("a")
    browser = Browser(a)
    draft = browser.post("/api/ask", {"question": DRAFT_MSG, "mode": "draft", "agent_name": "Priya"}).json()["draft"]
    assert draft["status"] == "pending_review"

    b = instances("b")  # the approve lands on a fresh instance that never saw the draft
    browser.client = b
    r = browser.post(f"/api/drafts/{draft['draft_id']}/approve", {"agent_name": "Priya", "final_text": draft["text"]})
    assert r.status_code == 200 and r.json()["status"] == "approved"
    assert "sam.okafor" not in r.json()["final_text"]
    rows = b.get("/api/drafts").json()
    assert [(d["draft_id"], d["status"]) for d in rows] == [(draft["draft_id"], "approved")]
    assert "demo_replay" in audit_actions(b) and "draft_approved" in audit_actions(b)

    # Approving again is refused by the same rule as before, journal or not.
    again = browser.post(f"/api/drafts/{draft['draft_id']}/approve", {"agent_name": "Priya"})
    assert again.status_code == 409


def test_feedback_and_escalation_on_a_trace_from_another_instance(instances):
    browser = Browser(instances("a"))
    answered = browser.post("/api/ask", {"question": "How long do ACH payments take to clear?"}).json()
    unknown = browser.post("/api/ask", {"question": "Can my clients pay invoices with PayPal?"}).json()
    assert unknown["decision"] == "escalate"

    browser.client = instances("b")
    fb = browser.post("/api/feedback", {"trace_id": answered["trace_id"], "verdict": "helpful", "agent_name": "Priya"})
    esc = browser.post("/api/escalate", {"trace_id": unknown["trace_id"], "agent_name": "Priya", "note": "PayPal"})
    assert fb.status_code == 200 and esc.status_code == 200
    # A third instance replays all four entries and ends up with the same trace ids.
    c = instances("c")
    browser.client = c
    browser.post("/api/ask", {"question": "How long do ACH payments take to clear?"})
    ids = {t["trace_id"] for t in c.get("/api/traces").json()}
    assert {answered["trace_id"], unknown["trace_id"]} <= ids
    assert c.get("/api/feedback").json()["helpful"] == 1
    assert "escalated_to_tier2" in audit_actions(c)


def test_replay_runs_the_same_checks_and_ignores_other_routes(instances):
    client = instances("a")
    forged = [
        {"id": str(uuid.uuid4()), "method": "POST", "path": "/api/drafts/dr_doesnotexist/approve",
         "body": {"agent_name": "x"}},
        {"id": str(uuid.uuid4()), "method": "POST", "path": "/api/reindex", "body": {}},
        {"id": str(uuid.uuid4()), "method": "POST", "path": "/api/ask", "body": {"question": "x" * 5000}},
        {"id": "short", "method": "POST", "path": "/api/ask", "body": {"question": "How long do ACH payments take?"}},
    ]
    r = client.get("/api/health", headers={"X-Demo-Journal": header(forged)})
    assert r.status_code == 200
    actions = audit_actions(client)
    assert "demo_replay" not in actions and actions.count("reindex") == 1  # only the startup index
    assert client.get("/api/traces").json() == []
    assert client.get("/api/health", headers={"X-Demo-Journal": "not base64 !!"}).status_code == 200


def test_replayed_question_never_calls_the_model(instances, monkeypatch):
    import copilot.llm as llm

    calls = []

    def no_network(req, timeout=0):
        calls.append(req)
        raise OSError("no model calls in this test")

    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test")
    monkeypatch.setattr(llm.urllib.request, "urlopen", no_network)
    client = instances("a")
    entry = {"id": str(uuid.uuid4()), "method": "POST", "path": "/api/ask",
             "body": {"question": "How long do ACH payments take to clear?"}}
    client.get("/api/health", headers={"X-Demo-Journal": header([entry])})
    (trace,) = client.get("/api/traces").json()
    payload = client.get(f"/api/traces/{trace['trace_id']}").json()["payload"]
    assert payload["writer"] == {"mode": "demo"} and calls == []


def test_journal_is_ignored_outside_the_public_demo(instances, monkeypatch):
    browser = Browser(instances("a"))
    monkeypatch.delenv("COPILOT_DEMO_JOURNAL")
    draft = browser.post("/api/ask", {"question": DRAFT_MSG, "mode": "draft"}).json()["draft"]
    browser.client = instances("b")
    monkeypatch.delenv("COPILOT_DEMO_JOURNAL", raising=False)
    r = browser.post(f"/api/drafts/{draft['draft_id']}/approve", {"agent_name": "Priya"})
    assert r.status_code == 404
