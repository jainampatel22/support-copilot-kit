"""Every metric an alert rule uses must be exported, or the alert can never fire."""
import re
from pathlib import Path

import yaml

ALERTS = Path(__file__).resolve().parents[2] / "deploy" / "prometheus" / "alerts.yml"


def test_alert_rules_only_use_exported_metrics(client):
    client.post("/api/ask", json={"question": "How long do ACH payments take to clear?"})
    exported = {line.split("{")[0].split(" ")[0] for line in client.get("/api/metrics").text.splitlines()
                if line and not line.startswith("#")}
    rules = [r for g in yaml.safe_load(ALERTS.read_text())["groups"] for r in g["rules"]]
    assert rules
    for rule in rules:
        for name in set(re.findall(r"\b(copilot_[a-z_]+)", rule["expr"])):
            assert name in exported, f"{rule['alert']} uses {name}, which /api/metrics does not export"
