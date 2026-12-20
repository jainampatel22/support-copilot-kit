"""Command line: index the fixtures or ask a question without the UI.

  python -m copilot.cli ingest
  python -m copilot.cli ask "How long do ACH payments take?"
"""
from __future__ import annotations

import argparse
import json
import sys

from . import config, store
from .service import Copilot


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="copilot")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("ingest", help="index or re-index the fixture sources")
    a = sub.add_parser("ask", help="ask a question")
    a.add_argument("question")
    a.add_argument("--draft", action="store_true", help="draft a customer reply instead")
    a.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    c = Copilot(store.connect(config.db_path()))
    if args.cmd == "ingest":
        stats = c.reindex(actor="cli")
        print(json.dumps(stats.as_dict(), indent=2))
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
