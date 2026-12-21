"""The public demo on Vercel: database in /tmp, fixtures indexed when an instance starts,
and the app reachable from server.py, the entry the Vercel FastAPI preset looks for."""
import json
import os
import subprocess
import sys
from pathlib import Path

from copilot import config

REPO = Path(__file__).resolve().parents[2]


def test_database_goes_to_tmp_on_vercel(monkeypatch):
    monkeypatch.delenv("COPILOT_DB", raising=False)
    monkeypatch.delenv("VERCEL", raising=False)
    assert config.db_path() == REPO / "data" / "ledgerly.db"
    monkeypatch.setenv("VERCEL", "1")
    assert config.db_path() == Path("/tmp/support-copilot-kit/ledgerly.db")
    monkeypatch.setenv("COPILOT_DB", "/tmp/elsewhere.db")
    assert config.db_path() == Path("/tmp/elsewhere.db")


def test_cold_start_indexes_before_the_first_request(tmp_path):
    """A fresh process with VERCEL set: importing server.py builds the index, so health,
    ready and a cited answer work on the very first request, and no model is called."""
    script = """
import json, server
from copilot import app as a
assert a._copilot is not None and len(a._copilot.index.chunks) > 100, "not indexed at import"
from fastapi.testclient import TestClient
c = TestClient(server.app)
h = c.get("/api/health").json()
r = c.post("/api/ask", json={"question": "How long do ACH payments take to clear?"}).json()
e = c.post("/api/ask", json={"question": "Can my clients pay invoices with PayPal?"}).json()
print(json.dumps({"health": h["status"], "public_demo": h["public_demo"], "llm": h["llm_mode"],
                  "ready": c.get("/api/ready").json(), "decision": r["decision"], "cited": len(r["citations"]),
                  "writer": r["writer"], "escalate": e["decision"]}))
"""
    env = {k: v for k, v in os.environ.items() if not k.startswith(("OPENAI_", "OPENROUTER_", "COPILOT_"))}
    env.update({"VERCEL": "1", "COPILOT_DB": str(tmp_path / "cold.db"), "PYTHONPATH": str(REPO)})
    out = subprocess.run([sys.executable, "-c", script], cwd=REPO, env=env, capture_output=True, text=True,
                         timeout=60)
    assert out.returncode == 0, out.stderr[-2000:]
    got = json.loads(out.stdout.strip().splitlines()[-1])
    assert got == {"health": "ok", "public_demo": True, "llm": "demo", "ready": {"ready": True},
                   "decision": "answered", "cited": got["cited"], "writer": {"mode": "demo"},
                   "escalate": "escalate"}
    assert got["cited"] >= 1


def test_vercel_upload_keeps_what_the_api_reads():
    ignored = (REPO / ".vercelignore").read_text().split()
    for needed in ("api", "config", "fixtures", "evals/results", "server.py", "requirements.txt"):
        assert needed not in ignored
    assert "!models/potion-base-8M" in ignored and "web" in ignored
