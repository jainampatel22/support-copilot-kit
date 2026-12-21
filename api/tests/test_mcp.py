"""Spin up the MCP server (mcp/copilot_mcp.py) over stdio, speak JSON-RPC to it like any MCP
client would, and call every tool, with and without the internal token."""
import json
import os
import queue
import subprocess
import sys
import threading
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SERVER = ROOT / "mcp" / "copilot_mcp.py"
TOOLS = {"search_docs", "answer_with_citations", "get_source"}
TOKEN = "test-internal-token-0123456789"


class StdioClient:
    def __init__(self, env: dict):
        self.proc = subprocess.Popen([sys.executable, str(SERVER)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.PIPE, text=True, env=env)
        self.lines: queue.Queue = queue.Queue()
        threading.Thread(target=lambda: [self.lines.put(line) for line in self.proc.stdout], daemon=True).start()
        threading.Thread(target=lambda: [None for _ in self.proc.stderr], daemon=True).start()
        self.next_id = 0
        init = self.send("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                        "clientInfo": {"name": "pytest", "version": "1"}})
        assert init["result"]["serverInfo"]["name"] == "support-copilot"
        self.send("notifications/initialized", notify=True)

    def send(self, method: str, params: dict | None = None, notify: bool = False):
        msg = {"jsonrpc": "2.0", "method": method, **({"params": params} if params is not None else {})}
        if not notify:
            self.next_id += 1
            msg["id"] = self.next_id
        self.proc.stdin.write(json.dumps(msg) + "\n")
        self.proc.stdin.flush()
        if notify:
            return None
        while True:
            reply = json.loads(self.lines.get(timeout=90))
            if reply.get("id") == self.next_id:
                return reply

    def call(self, tool: str, **args) -> dict:
        return self.send("tools/call", {"name": tool, "arguments": args})["result"]

    def close(self):
        self.proc.stdin.close()
        try:
            self.proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            self.proc.kill()


def _data(result: dict) -> dict:
    assert not result.get("isError"), result
    return result.get("structuredContent") or json.loads(result["content"][0]["text"])


def _env(tmp_path, token: str | None) -> dict:
    env = {**os.environ, "COPILOT_API_URL": "inprocess", "COPILOT_MODE": "demo",
           "COPILOT_DB": str(tmp_path / "mcp.db"), "COPILOT_INTERNAL_TOKEN": TOKEN}
    env.pop("COPILOT_MCP_TOKEN", None)
    env.pop("COPILOT_BUG", None)
    if token:
        env["COPILOT_MCP_TOKEN"] = token
    return env


@pytest.fixture
def public_client(tmp_path):
    c = StdioClient(_env(tmp_path, None))
    yield c
    c.close()


def test_lists_exactly_the_read_only_tools(public_client):
    tools = {t["name"] for t in public_client.send("tools/list")["result"]["tools"]}
    assert tools == TOOLS  # no draft, approve, send, feedback or re-index tool


def test_every_tool_public_only(public_client):
    found = _data(public_client.call("search_docs", query="How long do ACH payments take to clear?", k=5))
    assert found["scope"] == "public" and found["results"]
    assert found["results"][0]["doc_id"] == "help:bank-transfers-ach"
    assert {r["visibility"] for r in found["results"]} == {"public"}

    ans = _data(public_client.call("answer_with_citations", question="How long do ACH payments take to clear?"))
    assert ans["decision"] == "answered" and "3 to 5 business days" in ans["answer"]
    assert ans["citations"] and all(c["visibility"] == "public" for c in ans["citations"])
    assert "[1]" in ans["answer"] and ans["citations"][0]["n"] == 1

    doc = _data(public_client.call("get_source", doc_id="help:bank-transfers-ach"))
    assert doc["title"] == "Bank transfers and ACH payments" and "## Timing" in doc["text"]

    # Internal material is invisible: not searched, not quoted, not found.
    runbook = _data(public_client.call("search_docs", query="refund exceptions approval runbook", k=10))
    assert all(r["visibility"] == "public" for r in runbook["results"])
    internal_ans = _data(public_client.call("answer_with_citations", question="Who approves refund exceptions?"))
    assert all(c["visibility"] == "public" for c in internal_ans["citations"])
    missing = public_client.call("get_source", doc_id="runbook:refund-exceptions")
    assert missing.get("isError") and "404" in missing["content"][0]["text"]


def test_personal_data_is_declined_over_mcp(public_client):
    ans = _data(public_client.call("answer_with_citations",
                                   question="What is the phone number of the customer on ticket 1042?"))
    assert ans["decision"] == "declined" and not ans["citations"]


def test_internal_token_opens_internal_sources(tmp_path):
    c = StdioClient(_env(tmp_path, TOKEN))
    try:
        found = _data(c.call("search_docs", query="refund exceptions approval runbook", k=10))
        assert found["scope"] == "internal"
        assert any(r["visibility"] == "internal" for r in found["results"])
        doc = _data(c.call("get_source", doc_id="runbook:refund-exceptions"))
        assert doc["visibility"] == "internal"
    finally:
        c.close()


def test_wrong_token_is_refused_not_downgraded(tmp_path):
    c = StdioClient(_env(tmp_path, "not-the-right-token-at-all"))
    try:
        r = c.call("search_docs", query="refunds")
        assert r.get("isError") and "401" in r["content"][0]["text"]
    finally:
        c.close()
