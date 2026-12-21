"""A new customer is a YAML file, not a code change."""
import pytest

from copilot import customer, store
from copilot.service import Copilot


def test_every_shipped_config_is_valid():
    names = sorted(p.stem for p in customer.CONFIG_DIR.glob("*.yaml"))
    assert names == ["ledgerly", "parcelpilot"]
    for name in names:
        cfg = customer.load(customer.CONFIG_DIR / f"{name}.yaml")
        assert cfg.name == name


def test_bad_config_fails_loudly(tmp_path):
    bad = tmp_path / "broken.yaml"
    bad.write_text(
        "name: broken\nproduct_name: X\nworkspace_label: X\nescalation: {target: tier 2}\n"
        "sources:\n  - {name: docs, kind: pdf, path: x, visibility: secret}\n"
        "redaction:\n  custom_patterns:\n    - {name: acct, pattern: '([', placeholder: '[A]'}\n"
        "guard: {min_coverage: 1.5}\n"
    )
    with pytest.raises(customer.ConfigError) as err:
        customer.load(bad)
    msg = str(err.value)
    for part in ("sources.0.kind", "sources.0.visibility", "custom_patterns.0.pattern", "guard.min_coverage"):
        assert part in msg


def test_unknown_customer_lists_the_known_ones(monkeypatch):
    monkeypatch.setenv("COPILOT_CUSTOMER", "nobody")
    with pytest.raises(customer.ConfigError, match="known: ledgerly, parcelpilot"):
        customer.current()


@pytest.fixture()
def parcelpilot(monkeypatch):
    monkeypatch.setenv("COPILOT_CUSTOMER", "parcelpilot")
    c = Copilot(store.connect(":memory:"))
    c.reindex()
    return c


def test_second_customer_answers_from_its_own_corpus(parcelpilot):
    r = parcelpilot.ask("How long do I have to void a shipping label?")
    assert r["decision"] == "answered"
    assert "28 days" in r["answer"]
    assert r["citations"][0]["doc_id"] == "help:voiding-labels"
    assert {d["source"] for d in parcelpilot.sources()} == {"help", "carrier-runbooks", "tickets"}


def test_second_customer_uses_its_own_rules(parcelpilot):
    blob = " ".join(r["text"] for r in parcelpilot.conn.execute("SELECT text FROM chunks"))
    assert "PP-1042-7781" not in blob and "[ACCOUNT_ID]" in blob
    assert "1Z999AA10123456784" not in blob and "[TRACKING]" in blob
    r = parcelpilot.ask("Do you integrate with Etsy?")
    assert r["decision"] == "escalate"
    assert "Escalate to the shipping ops on-call" in r["answer"]
    assert r["trace"]["guard"]["thresholds"]["min_coverage"] == 0.5


def test_second_customer_drafts_skip_internal_runbooks(parcelpilot):
    r = parcelpilot.ask("What happens during a carrier outage, can you reroute?", mode="draft")
    assert r["draft"] is None
    assert any(e["visibility"] == "internal" for e in r["internal_evidence"])
