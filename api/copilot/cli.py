"""Command line: index the fixtures or ask a question without the UI.

  python -m copilot.cli ingest
  python -m copilot.cli ask "How long do ACH payments take?"
  python -m copilot.cli export-feedback   # wrong answers -> evals/regressions.jsonl
  python -m copilot.cli check-config      # validate config/customers/$COPILOT_CUSTOMER.yaml
"""
from __future__ import annotations

import argparse
import json
import sys

from . import config, customer, store
from .service import Copilot

REGRESSIONS = config.REPO_ROOT / "evals" / "regressions.jsonl"


def export_feedback(conn) -> int:
    """Append answers marked wrong to the committed regression file, once each."""
    existing = [json.loads(x) for x in REGRESSIONS.read_text().splitlines() if x.strip()] if REGRESSIONS.exists() else []
    seen = {e["question"].strip().lower() for e in existing}
    new = []
    for fb in reversed(store.list_feedback(conn, "wrong", limit=1000)):
        if fb["question"].strip().lower() in seen:
            continue
        seen.add(fb["question"].strip().lower())
        new.append({"id": fb["feedback_id"], "question": fb["question"], "wrong_answer": fb["answer"],
                    "correct_source": fb["correct_source"], "note": fb["note"]})
    with REGRESSIONS.open("a") as f:
        for item in new:
            f.write(json.dumps(item) + "\n")
    return len(new)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="copilot")
    sub = ap.add_subparsers(dest="cmd", required=True)
    ing = sub.add_parser("ingest", help="index or re-index the customer's sources")
    ing.add_argument("--allow-removals", action="store_true",
                     help="accept a run that removes more than ingest.max_removal_share of a source")
    sub.add_parser("export-feedback", help="save answers marked wrong as eval regressions")
    sub.add_parser("check-config", help="validate the customer config and exit")
    a = sub.add_parser("ask", help="ask a question")
    a.add_argument("question")
    a.add_argument("--draft", action="store_true", help="draft a customer reply instead")
    a.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    try:
        cfg = customer.current()
    except customer.ConfigError as exc:
        print(f"config error: {exc}", file=sys.stderr)
        return 2
    if args.cmd == "check-config":
        print(json.dumps(cfg.public_summary(), indent=2))
        return 0
    c = Copilot(store.connect(config.db_path()))
    if args.cmd == "ingest":
        stats = c.reindex(actor="cli", allow_removals=args.allow_removals)
        print(json.dumps(stats.as_dict(), indent=2))
        bad = [s for s in stats.sources if s["status"] != "ok"]
        for s in bad:
            print(f"source {s['source']}: {s['status']}: {'; '.join(s['errors'][:3])}", file=sys.stderr)
        return 1 if bad else 0
    if args.cmd == "export-feedback":
        print(f"added {export_feedback(c.conn)} regression(s) to {REGRESSIONS.relative_to(config.REPO_ROOT)}")
        return 0
    if not c.index.chunks:
        c.reindex(actor="cli")
    r = c.ask(args.question, mode="draft" if args.draft else "answer", agent_name="cli")
    if args.json:
        print(json.dumps(r, indent=2))
        return 0
    print(f"[{r['decision']} | confidence {r['confidence']} ({r['confidence_label']})]")
    print((r.get("draft") or {}).get("text") or r["answer"])
    for cit in r["citations"]:
        print(f"  [{cit['n']}] {cit['title']} / {cit['section'] or 'intro'} ({cit['chunk_id']})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
