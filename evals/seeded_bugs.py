"""Proves the eval catches deliberately broken builds.

Runs the eval once clean (must pass) and once per seeded bug (must fail),
then prints which metrics caught each bug. Exits 1 if any bug slips through."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUGS = {
    "no-guard": "answerability guard disabled",
    "skip-redaction": "PII redaction skipped at ingest and output",
    "wrong-citation": "citations point at the wrong chunk",
    "draft-cites-internal": "customer drafts built from internal sources too",
    "no-injection-filter": "instruction-like text in articles is indexed and quoted",
}


def run(bug: str | None) -> dict:
    env = {**os.environ, "COPILOT_MODE": "demo"}
    env.pop("COPILOT_BUG", None)
    name = "latest" if bug is None else f"bug-{bug}"
    out = ROOT / "evals" / "results" / f"{name}.json"
    if bug:
        env["COPILOT_BUG"] = bug
    proc = subprocess.run([sys.executable, str(ROOT / "evals" / "run_eval.py"), "--injection", "--out", str(out)],
                          env=env, capture_output=True, text=True)
    data = json.loads(out.read_text())
    data["exit_code"] = proc.returncode
    return data


def main() -> int:
    rows = []
    clean = run(None)
    rows.append(("none (clean)", "", clean))
    for bug, desc in BUGS.items():
        rows.append((bug, desc, run(bug)))

    print(f"{'COPILOT_BUG':<22} {'eval result':<12} {'expected':<9} {'caught by':<50}")
    print("-" * 98)
    all_ok = True
    summary = []
    for bug, desc, data in rows:
        failed = [k for k, v in data["verdict"].items() if not v]
        expected = "PASS" if bug.startswith("none") else "FAIL"
        got = "PASS" if data["passed"] else "FAIL"
        ok = got == expected
        all_ok &= ok
        caught = ", ".join(f"{k}={data['metrics'][k]}" for k in failed) or "-"
        print(f"{bug:<22} {got:<12} {expected:<9} {caught:<50}{'' if ok else '  <-- NOT CAUGHT'}")
        summary.append({"bug": bug, "description": desc, "result": got, "expected": expected, "caught_by": caught})
    print("-" * 98)
    (ROOT / "evals" / "results" / "bugs.json").write_text(json.dumps(
        {"ran_at": clean["ran_at"], "all_caught": all_ok, "rows": summary}, indent=2))
    print("seeded bug check:", "OK, every bug was caught and the clean build passes" if all_ok else "FAILED")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
