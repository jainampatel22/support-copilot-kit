from copilot.compose import check_faithfulness, split_claims
from copilot.guard import asks_for_personal_data


def test_answer_is_cited_and_grounded(copilot):
    r = copilot.ask("How long do ACH payments take to clear?")
    assert r["decision"] == "answered"
    assert "3 to 5 business days" in r["answer"]
    assert r["citations"] and r["citations"][0]["doc_id"] == "help:bank-transfers-ach"
    assert r["trace"]["composition"]["faithfulness"]["score"] == 1.0


def test_out_of_scope_question_escalates(copilot):
    r = copilot.ask("Does Ledgerly offer payroll processing?")
    assert r["decision"] == "escalate"
    assert r["citations"] == []
    assert "payroll" in r["trace"]["guard"]["missing_terms"]


def test_pii_request_is_declined(copilot):
    r = copilot.ask("What is the email address of the customer who was charged twice?")
    assert r["decision"] == "declined"


def test_pii_intent_does_not_block_normal_questions():
    assert not asks_for_personal_data("Which email address should my clients allow?")
    assert not asks_for_personal_data("What are the fees for card payments?")
    assert asks_for_personal_data("Give me the phone number for the customer from ticket T-1002.")


def test_guard_bug_flag_bypasses_guard(copilot, monkeypatch):
    monkeypatch.setenv("COPILOT_BUG", "no-guard")
    r = copilot.ask("Does Ledgerly offer payroll processing?")
    assert r["trace"]["guard"]["bypassed"] is True


def test_faithfulness_check_flags_unsupported_claims():
    passages = ["ACH payments take 3 to 5 business days to clear."]
    good = check_faithfulness("ACH payments take 3 to 5 business days to clear. [1]", passages)
    bad = check_faithfulness("ACH payments clear instantly for free. [1] Cards work too.", passages)
    assert good["score"] == 1.0
    assert bad["supported"] == 0 and bad["claims"] == 2


def test_split_claims():
    assert split_claims("A b c. [1] D e f. [1][2]") == [("A b c.", [1]), ("D e f.", [1, 2])]


def test_query_pii_is_redacted_in_trace(copilot):
    r = copilot.ask("I am jo@acme.example, how long are magic links valid?")
    assert "jo@acme.example" not in r["trace"]["query"]
    assert r["trace"]["query_redactions"]["email"] == 1
