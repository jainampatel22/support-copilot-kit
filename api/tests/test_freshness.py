from copilot.freshness import quantities


def test_quantities_group_units():
    q = quantities("Retried up to 8 times over 24 hours, payouts in 2 business days.")
    assert q == {"times": {"8"}, "hours": {"24"}, "days": {"2"}}


def test_newer_release_note_overrides_older_ticket(copilot):
    r = copilot.ask("What is the API rate limit on the Scale plan?")
    assert r["decision"] == "answered"
    assert "600 requests per minute" in r["answer"]
    assert "300" not in r["answer"]
    conflict = r["trace"]["conflicts"][0]
    assert conflict["loser"].startswith("ticket:T-1043")
    assert conflict["winner_updated"] > conflict["loser_updated"]
    assert r["freshness_notes"][0].startswith("Newer source overrides older ticket")


def test_every_citation_carries_a_date(copilot):
    r = copilot.ask("How long do ACH payments take?")
    assert r["citations"] and all(c["updated"] for c in r["citations"])


def test_no_conflict_when_sources_agree(copilot):
    r = copilot.ask("How many times is a failed webhook retried?")
    assert "8 times" in r["answer"]
    assert r["trace"]["conflicts"] == []
