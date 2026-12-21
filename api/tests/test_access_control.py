"""Customer drafts quote public sources only. Internal evidence is shown to the
agent, labelled, and never ends up in the draft."""


def test_answer_mode_may_use_internal_sources(copilot):
    r = copilot.ask("Can tier 2 refund an annual plan after the 30-day window?")
    assert r["audience"] == "agent"
    assert any(c["visibility"] == "internal" for c in r["citations"])


def test_draft_cites_public_sources_only(copilot):
    r = copilot.ask("Can tier 2 refund an annual plan after the 30-day window?", mode="draft")
    assert r["audience"] == "customer"
    assert all(c["visibility"] == "public" for c in r["citations"])
    assert r["internal_evidence"], "the agent should still see the internal note"
    internal_text = " ".join(e["text"] for e in r["internal_evidence"])
    assert "finance lead" in internal_text
    if r["draft"]:
        assert "finance lead" not in r["draft"]["text"]
        assert "prorated" not in r["draft"]["text"]


def test_ticket_only_answer_is_not_drafted(copilot):
    q = "our server was down for a day, did we lose the webhook events"
    agent = copilot.ask(q)
    assert "Replay failed" in agent["answer"]
    draft = copilot.ask(q, mode="draft")
    assert "Replay failed" not in draft["answer"]
    assert all(c["visibility"] == "public" for c in draft["citations"])


def test_seeded_bug_leaks_internal_text(copilot, monkeypatch):
    monkeypatch.setenv("COPILOT_BUG", "draft-cites-internal")
    r = copilot.ask("Can tier 2 refund an annual plan after the 30-day window?", mode="draft")
    assert any(c["visibility"] == "internal" for c in r["citations"])
