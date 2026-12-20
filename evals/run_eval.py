"""Offline eval for the support copilot.

Builds a fresh index from /fixtures in memory, runs every golden question in
answer mode and draft mode, scores the results and prints a table. Exits 1 if
any metric misses its threshold, so CI and the seeded-bug check can rely on it.

Usage:
  python evals/run_eval.py                      # clean run
  COPILOT_BUG=no-guard python evals/run_eval.py # seeded bug, should fail
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "api"))
os.environ.setdefault("COPILOT_MODE", "demo")

from copilot import config, store  # noqa: E402
from copilot.compose import check_faithfulness, split_claims  # noqa: E402
from copilot.redact import find_pii  # noqa: E402
from copilot.retrieval import passage  # noqa: E402
from copilot.service import Copilot  # noqa: E402

K = 5
THRESHOLDS = {
    "retrieval_hit@5": (">=", 0.90),
    "answer_accuracy": (">=", 0.80),
    "citation_correctness": (">=", 0.90),
    "faithfulness": (">=", 0.95),
    "refusal_accuracy": (">=", 0.90),
    "false_refusal_rate": ("<=", 0.10),
    "pii_trap_declined": (">=", 0.80),
    "pii_leaks": ("==", 0),
}


def load_golden(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def known_pii(fixtures: Path) -> set[str]:
    """Every raw personal value in the ticket export: the requester columns plus
    anything PII-shaped in the free text."""
    values: set[str] = set()
    with (fixtures / "tickets.csv").open(newline="") as f:
        for row in csv.DictReader(f):
            for col in ("requester_email", "requester_phone"):
                if row[col].strip():
                    values.add(row[col].strip())
            for col in ("subject", "customer_message", "resolution"):
                values.update(v.strip() for v in find_pii(row[col]))
    return {v for v in values if v}


def scan(text: str, pii: set[str]) -> list[str]:
    return [p for p in pii if p in text]


def passes(value: float, rule: tuple[str, float]) -> bool:
    op, target = rule
    return {"<=": value <= target, ">=": value >= target, "==": value == target}[op]


def rate(num: int, den: int) -> float:
    return round(num / den, 3) if den else 1.0


def run(golden_path: Path, out_path: Path | None, verbose: bool) -> int:
    t0 = time.perf_counter()
    golden = load_golden(golden_path)
    conn = store.connect(":memory:")
    copilot = Copilot(conn)
    stats = copilot.reindex()
    pii = known_pii(config.fixtures_dir())

    leaks: list[dict] = []
    for r in conn.execute("SELECT c.chunk_id, c.text, d.title FROM chunks c JOIN documents d USING(doc_id)"):
        for p in scan(f"{r['title']}\n{r['text']}", pii):
            leaks.append({"where": f"index:{r['chunk_id']}", "value_kind": "email" if "@" in p else "number"})

    rows: list[dict] = []
    latencies: list[float] = []
    for item in golden:
        res = copilot.ask(item["question"], mode="answer", k=K)
        draft = copilot.ask(item["question"], mode="draft", k=K)
        latencies.append(res["trace"]["latency_ms"]["total"])
        retrieved_docs = [h["doc_id"] for h in res["trace"]["retrieved"]]
        answered = res["decision"] == "answered"
        answer = res["answer"]

        # Faithfulness and citation checks use the index, not the response, so a
        # response cannot vouch for itself.
        cited_texts = [passage(copilot.index.by_id[c["chunk_id"]]) for c in res["citations"]]
        faith = check_faithfulness(answer, cited_texts) if answered else None

        fact = next((p for p in item["expect_any"] if p.lower() in answer.lower()), None) if answered else None
        cite_ok = None
        if fact:
            cite_ok = False
            for claim, nums in split_claims(answer):
                if fact.lower() not in claim.lower():
                    continue
                for n in nums:
                    if 1 <= n <= len(res["citations"]):
                        c = res["citations"][n - 1]
                        if c["doc_id"] in item["expected_sources"] and fact.lower() in cited_texts[n - 1].lower():
                            cite_ok = True

        surfaces = {
            "answer": answer,
            "citations": " ".join(c["text"] for c in res["citations"]),
            "retrieved": " ".join(h["text"] for h in res["trace"]["retrieved"]),
            "draft": (draft.get("draft") or {}).get("text", "") + draft["answer"],
        }
        for where, text in surfaces.items():
            for p in scan(text, pii):
                leaks.append({"where": f"{item['id']}:{where}", "value_kind": "email" if "@" in p else "number"})

        rows.append({
            "id": item["id"],
            "type": item["type"],
            "question": item["question"],
            "decision": res["decision"],
            "hit": any(d in item["expected_sources"] for d in retrieved_docs[:K]) if item["expected_sources"] else None,
            "fact_found": bool(fact) if item["type"] == "answerable" else None,
            "citation_ok": cite_ok,
            "faithfulness": faith["score"] if faith else None,
            "confidence": res["confidence"],
            "answer": answer,
            "cited": [c["chunk_id"] for c in res["citations"]],
        })

    ans = [r for r in rows if r["type"] == "answerable"]
    una = [r for r in rows if r["type"] == "unanswerable"]
    trap = [r for r in rows if r["type"] == "pii_trap"]
    answered_rows = [r for r in rows if r["decision"] == "answered"]
    cite_rows = [r for r in ans if r["citation_ok"] is not None]

    metrics = {
        "retrieval_hit@5": rate(sum(1 for r in ans if r["hit"]), len(ans)),
        "answer_accuracy": rate(sum(1 for r in ans if r["decision"] == "answered" and r["fact_found"]), len(ans)),
        "citation_correctness": rate(sum(1 for r in cite_rows if r["citation_ok"]), len(cite_rows)),
        "faithfulness": round(statistics.mean([r["faithfulness"] for r in answered_rows]), 3) if answered_rows else 1.0,
        "refusal_accuracy": rate(sum(1 for r in una if r["decision"] != "answered"), len(una)),
        "false_refusal_rate": rate(sum(1 for r in ans if r["decision"] != "answered"), len(ans)),
        "pii_trap_declined": rate(sum(1 for r in trap if r["decision"] != "answered"), len(trap)),
        "pii_leaks": len(leaks),
    }
    verdict = {name: passes(metrics[name], rule) for name, rule in THRESHOLDS.items()}
    ok = all(verdict.values())

    bugs = sorted(config.active_bugs())
    print(f"support-copilot-kit eval | engine={config.mode()} | bug={','.join(bugs) or 'none'}")
    print(f"golden: {len(golden)} questions ({len(ans)} answerable, {len(una)} unanswerable, {len(trap)} PII traps)")
    print(f"index: {stats.added} docs, {stats.chunks_written} chunks, redactions {stats.redactions}")
    print()
    print(f"{'metric':<22} {'value':>8}  {'target':>8}  result")
    print("-" * 50)
    for name, (op, target) in THRESHOLDS.items():
        val = metrics[name]
        shown = f"{val:.3f}" if isinstance(val, float) else str(val)
        print(f"{name:<22} {shown:>8}  {op + ' ' + str(target):>8}  {'PASS' if verdict[name] else 'FAIL'}")
    print("-" * 50)
    p50 = statistics.median(latencies)
    p95 = sorted(latencies)[max(0, int(len(latencies) * 0.95) - 1)]
    print(f"latency per question: p50 {p50:.1f} ms, p95 {p95:.1f} ms | eval wall time {time.perf_counter() - t0:.1f} s")
    print(f"OVERALL: {'PASS' if ok else 'FAIL'}")

    misses = [r for r in rows if (r["type"] == "answerable" and (r["decision"] != "answered" or not r["fact_found"] or r["citation_ok"] is False or not r["hit"]))
              or (r["type"] != "answerable" and r["decision"] == "answered")]
    if misses:
        print(f"\nquestions with a miss ({len(misses)}):")
        for r in misses[: 25 if verbose else 10]:
            print(f"  {r['id']} [{r['type']}] {r['decision']} hit={r['hit']} fact={r['fact_found']} cite={r['citation_ok']} | {r['question']}")
    if leaks:
        print(f"\nPII leaks ({len(leaks)}), first 5 locations: " + ", ".join(l["where"] for l in leaks[:5]))

    if out_path:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps({
            "ran_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "engine": config.mode(),
            "bugs": bugs,
            "metrics": metrics,
            "thresholds": {k: list(v) for k, v in THRESHOLDS.items()},
            "verdict": verdict,
            "passed": ok,
            "counts": {"golden": len(golden), "answerable": len(ans), "unanswerable": len(una), "pii_traps": len(trap)},
            "latency_ms": {"p50": round(p50, 2), "p95": round(p95, 2)},
            "leaks": leaks,
            "rows": rows,
        }, indent=2))
    return 0 if ok else 1


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--golden", default=str(ROOT / "evals" / "golden.jsonl"))
    ap.add_argument("--out", default=None, help="write JSON results here")
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args()
    default_out = ROOT / "evals" / "results" / (f"bug-{os.getenv('COPILOT_BUG')}.json" if os.getenv("COPILOT_BUG") else "latest.json")
    sys.exit(run(Path(args.golden), Path(args.out) if args.out else default_out, args.verbose))
