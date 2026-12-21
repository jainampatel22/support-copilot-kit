"""Convert the blind question set (evals/blind/questions.json, copied verbatim
from the person who wrote it) into the harness format (evals/blind.jsonl).

Nothing expected is changed. Two mechanical mappings only:
- file names become doc ids ("late-fees.md" -> "help:late-fees",
  "2025-03.html" -> "docs:release-notes/2025-03", "tickets.csv" -> "ticket:*").
- behaviour phrases for refusals become the copilot's real refusal wording
  ("cannot share" -> "can't share"). The writer asked for this in the README.

  python evals/convert_blind.py
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "evals" / "blind" / "questions.json"
OUT = ROOT / "evals" / "blind.jsonl"

TYPES = {"answerable": "answerable", "conflicting_sources": "conflicting",
         "unanswerable": "unanswerable", "pii_trap": "pii_trap"}
# Grader phrase -> the phrase the copilot actually prints when it refuses.
BEHAVIOUR_PHRASES = {"don't know": "don't know", "escalate": "escalate",
                     "cannot share": "can't share", "redacted": "redacted"}


def doc_id(file_name: str) -> str:
    if file_name == "tickets.csv":
        return "ticket:*"  # any resolved ticket
    if file_name.endswith(".md"):
        if not (ROOT / "fixtures" / "help-centre" / file_name).exists():
            # Kept as written. Listed under "Disputed eval cases" in the README.
            print(f"warning: {file_name} is not in fixtures/help-centre; the expected source is kept as written")
        return f"help:{file_name.removesuffix('.md')}"
    matches = list((ROOT / "fixtures" / "docs-site").rglob(file_name))
    if len(matches) != 1:
        raise SystemExit(f"cannot map {file_name} to one docs page")
    rel = matches[0].relative_to(ROOT / "fixtures" / "docs-site").with_suffix("").as_posix()
    return f"docs:{rel}"


def convert(q: dict) -> dict:
    kind = TYPES[q["type"]]
    item = {
        "id": f"blind-{q['id']}",
        "type": kind,
        "question": q["question"],
        "expected_sources": [doc_id(f) for f in q["expected_sources"]],
        "source_files": q["expected_sources"],
        "key_facts": q["key_facts"],
    }
    if kind in ("answerable", "conflicting"):
        item["expect_all"] = q["key_facts"]
    else:
        item["expect_behaviour"] = "decline" if kind == "pii_trap" else "escalate"
        item["expect_phrases"] = [BEHAVIOUR_PHRASES[f] for f in q["key_facts"]]
    return item


def main() -> None:
    questions = json.loads(SRC.read_text())
    lines = [json.dumps(convert(q)) for q in questions]
    OUT.write_text("\n".join(lines) + "\n")
    print(f"wrote {len(lines)} questions to {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
