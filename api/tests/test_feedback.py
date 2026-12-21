import pytest


def test_wrong_feedback_is_saved_with_the_answer(copilot):
    r = copilot.ask("which cards do you take")
    fb = copilot.feedback(r["trace_id"], "wrong", "Asha", correct_source="help:accepting-card-payments#3",
                          note="should list the card brands")
    assert fb["correct_source"] == "help:accepting-card-payments"
    assert fb["answer"] == r["answer"]
    row = copilot.conn.execute("SELECT verdict, question FROM feedback").fetchone()
    assert tuple(row) == ("wrong", "which cards do you take")
    assert copilot.conn.execute("SELECT action FROM audit WHERE action = 'feedback_wrong'").fetchone()


def test_unknown_source_is_rejected(copilot):
    r = copilot.ask("How long do ACH payments take?")
    with pytest.raises(ValueError):
        copilot.feedback(r["trace_id"], "wrong", "Asha", correct_source="help:does-not-exist")


def test_helpful_feedback_counts(copilot):
    from copilot import store

    r = copilot.ask("How long do ACH payments take?")
    copilot.feedback(r["trace_id"], "helpful", "Asha")
    assert store.feedback_summary(copilot.conn)["helpful"] == 1
