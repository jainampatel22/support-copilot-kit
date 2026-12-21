"""The live path (OpenAI here; OpenRouter in test_llm.py) is exercised offline with a stubbed
HTTP call, so the renumbering and the unsupported-claim fallback are tested without a key."""
import io
import json

import copilot.llm as llm_mod
from copilot import config


def stub_reply(monkeypatch, text):
    def fake_urlopen(req, timeout=0):
        body = json.dumps({"choices": [{"message": {"content": text}}]}).encode()
        return io.BytesIO(body)

    monkeypatch.setattr(llm_mod.urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(config, "mode", lambda: "openai")
    monkeypatch.setenv("OPENAI_API_KEY", "test-key-not-real")


def test_supported_model_answer_is_kept_and_renumbered(copilot, monkeypatch):
    hits = copilot.index.search("How long do ACH payments take to clear?", 5)
    timing = next(i for i, h in enumerate(hits[:4]) if h.chunk.section == "Timing")
    stub_reply(monkeypatch, f"ACH payments take 3 to 5 business days to clear. [{timing + 1}]")
    comp = copilot._compose(copilot.index, "How long do ACH payments take to clear?", hits)
    assert comp.method == "live" and comp.writer["mode"] == "live"
    assert comp.text.endswith("[1]")
    assert comp.citations[0].chunk.section == "Timing"
    assert comp.faithfulness["score"] == 1.0


def test_unsupported_model_answer_falls_back_to_extractive(copilot, monkeypatch):
    hits = copilot.index.search("How long do ACH payments take to clear?", 5)
    stub_reply(monkeypatch, "ACH payments clear instantly and are free. [1]")
    comp = copilot._compose(copilot.index, "How long do ACH payments take to clear?", hits)
    assert comp.method == "extractive-fallback"
    assert comp.writer["mode"] == "fallback" and comp.writer["reason"] == "model answer had unsupported claims"
    assert "3 to 5 business days" in comp.text


def test_insufficient_means_no_answer(copilot, monkeypatch):
    hits = copilot.index.search("Does Ledgerly support payroll?", 5)
    stub_reply(monkeypatch, "INSUFFICIENT")
    comp = copilot._compose(copilot.index, "Does Ledgerly support payroll?", hits)
    assert comp.text == ""
