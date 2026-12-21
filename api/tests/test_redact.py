from copilot.redact import find_pii, luhn_ok, redact


def test_redacts_emails_phones_and_cards():
    text = (
        "Mail maria.lopez@harborbakery.example or call +1 (415) 555-0142 / 212-555-0187. "
        "Card 4242 4242 4242 4242 and 5555-5555-5555-4444."
    )
    r = redact(text)
    assert "@harborbakery" not in r.text
    assert "555-0142" not in r.text and "555-0187" not in r.text
    assert "4242" not in r.text and "4444" not in r.text
    assert r.counts == {"email": 1, "phone": 2, "card": 2, "account_id": 0}


def test_custom_pattern_from_customer_config():
    r = redact("Workspace LDG-204117 hit the limit.")
    assert r.text == "Workspace [ACCOUNT_ID] hit the limit."
    assert r.counts["account_id"] == 1
    assert find_pii("see LDG-204117") == ["LDG-204117"]


def test_keeps_numbers_that_are_not_pii():
    text = (
        "Released in 2025-03-01 as version 2025.03.2. INV-2025-0001 has 5,000 rows, costs $49, "
        "sync every 15 minutes at 09:00, rate 8.875%, 1250 minor units, order 1234567890123."
    )
    r = redact(text)
    assert r.text == text
    assert r.total == 0


def test_company_addresses_are_allowed():
    r = redact("Allow invoices@ledgerly.test in your spam filter.")
    assert r.text == "Allow invoices@ledgerly.test in your spam filter."


def test_luhn():
    assert luhn_ok("4242424242424242")
    assert not luhn_ok("4242424242424241")


def test_find_pii_ignores_bug_flag(monkeypatch):
    monkeypatch.setenv("COPILOT_BUG", "skip-redaction")
    assert redact("a@b.example").text == "a@b.example"
    assert find_pii("a@b.example") == ["a@b.example"]
