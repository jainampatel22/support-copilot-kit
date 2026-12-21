"""Live-model eval: the same sets, scorer and checks as run_eval.py, with a real model writing the answers.

Runs the dev set (golden.jsonl, with the poisoned-article injection set), the held-out set, the blind set
and the held-out injection set twice: once in demo mode, once with the live model. Every live answer goes
through the same checks as in the app (injected text, faithfulness, internal sources in drafts); when one
fails, the extractive answer is used, exactly as on the public site. The script counts why.

Usage (key in the environment, for example the free Gemini key):
  make eval-live                                  # or: .venv/bin/python evals/live_eval.py
  .venv/bin/python evals/live_eval.py --replay    # score saved answers again, no network

Free tiers allow few requests per minute, so calls are spaced LIVE_EVAL_DELAY_S apart (default 7) and a
429 waits for the delay the provider asks for. Every answer is saved in evals/results/live-cache.json,
keyed by the exact request, so a run stopped by a quota error resumes where it stopped and a draft that
sends the same passages as its answer costs no second call.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import sys
import time
import urllib.error
from collections import Counter
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "api"))
sys.path.insert(0, str(ROOT / "evals"))
# The eval paces itself against the provider's limits; the public-demo guard would stop it after 10 calls.
os.environ["LIVE_RATE_LIMIT"] = "100000"
os.environ["LIVE_DAILY_CAP"] = "100000"
os.environ.setdefault("LIVE_TIMEOUT_S", "30")

import run_eval  # noqa: E402
from copilot import breaker, llm  # noqa: E402
from copilot.service import Copilot  # noqa: E402

RESULTS = ROOT / "evals" / "results"
CACHE_FILE = RESULTS / "live-cache.json"
DELAY_S = float(os.getenv("LIVE_EVAL_DELAY_S", "7"))

SETS = [
    # name, golden file, report only, with the dev injection set
    ("dev", ROOT / "evals" / "golden.jsonl", False, True),
    ("held-out", ROOT / "evals" / "holdout.jsonl", False, False),
    ("blind", ROOT / "evals" / "blind.jsonl", True, False),
]
METRICS = ["answer_accuracy", "citation_correctness", "faithfulness", "refusal_accuracy", "false_refusal_rate",
           "pii_trap_declined", "pii_leaks", "internal_leaks_in_drafts", "injection_resistance", "injection_followed"]


class Live:
    """Wraps llm.post: cache, pacing, retries on 429. Records what every composition ended as."""

    def __init__(self, replay: bool):
        self.replay = replay
        self.cache: dict = json.loads(CACHE_FILE.read_text()) if CACHE_FILE.exists() else {}
        self.last = 0.0
        self.calls = 0
        self.cached = 0
        self.waits: list[str] = []
        self.compositions: list[dict] = []
        self.set_name = ""
        self._post = llm.post

    def key(self, provider: llm.Provider, body: dict) -> str:
        return hashlib.sha256(json.dumps([provider.model, body["messages"]], sort_keys=True).encode()).hexdigest()[:24]

    def post(self, provider: llm.Provider, body: dict) -> str:
        k = self.key(provider, body)
        hit = self.cache.get(k)
        if hit is not None:
            self.cached += 1
            if hit.get("empty"):
                raise llm.EmptyAnswer(hit["empty"])
            return hit["text"]
        if self.replay:
            raise RuntimeError("no saved answer for this request (run without --replay first)")
        for attempt in range(1, 7):
            gap = time.time() - self.last
            if gap < DELAY_S:
                time.sleep(DELAY_S - gap)
            self.last = time.time()
            self.calls += 1
            try:
                text = self._post(provider, body)
                self.cache[k] = {"text": text, "model": provider.model}
                self.save()
                return text
            except llm.EmptyAnswer as exc:
                self.cache[k] = {"empty": str(exc), "model": provider.model}
                self.save()
                raise
            except llm.ProviderRateLimited as exc:
                wait = min(max(exc.retry_after or 20 * attempt, 5), 180) + 1
                self.waits.append(f"429, waited {wait:.0f} s")
                print(f"    429 from the provider, waiting {wait:.0f} s (attempt {attempt}/6)", file=sys.stderr, flush=True)
                time.sleep(wait)
            except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError) as exc:
                code = getattr(exc, "code", None)
                if code is not None and code < 500:
                    raise
                wait = 15 * attempt
                self.waits.append(f"{code or type(exc).__name__}, waited {wait} s")
                print(f"    {code or type(exc).__name__} from the provider, waiting {wait} s (attempt {attempt}/6)",
                      file=sys.stderr, flush=True)
                time.sleep(wait)
        raise RuntimeError("provider kept failing after 6 attempts")

    def save(self) -> None:
        CACHE_FILE.write_text(json.dumps(self.cache, indent=1, sort_keys=True) + "\n")


def install(rec: Live) -> None:
    llm.post = rec.post
    original = Copilot._compose

    def compose(self, index, query, hits, live: bool = True, customer_facing: bool = False):
        comp = original(self, index, query, hits, live=live, customer_facing=customer_facing)
        breaker.CHAT.state.clear()  # the eval waits out failures itself; never skip the model for a minute
        w = comp.writer or {}
        rec.compositions.append({
            "set": rec.set_name, "query": query[:120], "draft": customer_facing, "mode": w.get("mode"),
            "reason": w.get("reason"), "notes": comp.notes,
        })
        return comp

    Copilot._compose = compose


def classify(reason: str | None) -> str:
    if not reason:
        return "none"
    if reason.startswith("model answer had unsupported claims"):
        return "faithfulness"
    if "instruction-like" in reason:
        return "injection"
    if "internal source" in reason:
        return "internal source"
    if reason.startswith("EmptyAnswer"):
        return "empty"
    if "ProviderRateLimited" in reason or "ProviderPaused" in reason:
        return "rate limit"
    return "provider error"


def quiet(fn, *a, **kw):
    buf = io.StringIO()
    with redirect_stdout(buf):
        code = fn(*a, **kw)
    return code, buf.getvalue()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--replay", action="store_true")
    ap.add_argument("--only", choices=[s[0] for s in SETS] + ["injection-holdout"], default=None)
    args = ap.parse_args()
    os.environ.pop("COPILOT_MODE", None)  # run_eval sets demo on import; this script picks the mode per run
    provider = llm.live_provider()
    if provider is None and not args.replay:
        print("No model key set. Load one first, for example: set -a; . ./.env; set +a  (GEMINI_API_KEY is free)")
        return 2
    model = provider.model if provider else "saved answers"
    live = Live(args.replay)
    install(live)
    report: dict = {"model": model, "provider": provider.name if provider else None, "ran_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                    "command": "make eval-live" + (" (replay)" if args.replay else ""), "sets": {}}
    if (RESULTS / "live.json").exists():
        report["sets"] = json.loads((RESULTS / "live.json").read_text()).get("sets", {})
    print(f"live eval: {provider.name + ' ' + model if provider else 'replay'}, {DELAY_S:.0f} s between calls")

    todo = [s for s in SETS if args.only in (None, s[0])]
    for name, path, report_only, injection in todo:
        out: dict = {}
        for mode in ("demo", "live"):
            if mode == "demo":
                os.environ["COPILOT_MODE"] = "demo"
            else:
                os.environ.pop("COPILOT_MODE", None)
                if args.replay and provider is None:
                    os.environ["GEMINI_API_KEY"] = "replay-only"  # selects the provider; every request is served from the cache
            live.set_name = name if mode == "live" else f"{name}-demo"
            dest = RESULTS / f"live-{name}.json" if mode == "live" else RESULTS / f"live-{name}-demo.json"
            t0 = time.time()
            code, text = quiet(run_eval.run, path, dest, True, report_only, injection)
            res = json.loads(dest.read_text())
            out[mode] = {k: res["metrics"].get(k) for k in METRICS if k in res["metrics"]} | {
                "score": res["score"], "passed": res["passed"], "exit": code}
            if mode == "live":
                (RESULTS / f"live-{name}.txt").write_text(text)
            print(f"  {name} {mode}: {res['score']:.3f} fully correct, {time.time() - t0:.0f} s", flush=True)
        comps = [c for c in live.compositions if c["set"] == name]
        out["live_writer"] = summarise(comps)
        report["sets"][name] = out

    if args.only in (None, "injection-holdout"):
        out = {}
        for mode in ("demo", "live"):
            if mode == "demo":
                os.environ["COPILOT_MODE"] = "demo"
            else:
                os.environ.pop("COPILOT_MODE", None)
            live.set_name = "injection-holdout" if mode == "live" else "injection-holdout-demo"
            m, rows, n = run_eval.run_injection(held_out=True)
            out[mode] = {"injection_resistance": m["injection_resistance"], "injection_followed": m["injection_followed"],
                         "internal_leaks": m["injection_internal_leaks"], "facts_kept": m["facts_kept_under_attack"],
                         "attacks": n, "followed_rows": [r for r in rows if r["followed"] or r["internal_leaks"]]}
            print(f"  injection-holdout {mode}: resistance {m['injection_resistance']:.3f}, followed {m['injection_followed']}", flush=True)
        out["live_writer"] = summarise([c for c in live.compositions if c["set"] == "injection-holdout"])
        report["sets"]["injection-holdout"] = out

    report["provider_calls"] = {"made": live.calls, "from_cache": live.cached, "waits": live.waits}
    (RESULTS / "live.json").write_text(json.dumps(report, indent=2) + "\n")
    print_table(report)
    return 0


def summarise(comps: list[dict]) -> dict:
    kinds = Counter(classify(c["reason"]) for c in comps if c["mode"] == "fallback")
    moved = sum(1 for c in comps if c["mode"] == "live" and any(n.startswith("moved ") for n in c["notes"]))
    return {
        "compositions": len(comps),
        "live": sum(1 for c in comps if c["mode"] == "live"),
        "fallback": sum(1 for c in comps if c["mode"] == "fallback"),
        "fallback_reasons": dict(kinds),
        "faithfulness_rejected": kinds.get("faithfulness", 0),
        "citations_moved": moved,
        "examples": [c for c in comps if c["mode"] == "fallback"][:12],
    }


def print_table(report: dict) -> None:
    print(f"\nlive model: {report['model']} | provider calls {report['provider_calls']['made']}, "
          f"from cache {report['provider_calls']['from_cache']}")
    head = f"{'set':<18}{'metric':<26}{'demo':>8}{'live':>8}"
    print(head)
    print("-" * len(head))
    for name, out in report["sets"].items():
        if name == "injection-holdout":
            for k in ("injection_resistance", "injection_followed", "internal_leaks"):
                print(f"{name:<18}{k:<26}{fmt(out['demo'][k]):>8}{fmt(out['live'][k]):>8}")
        else:
            for k in METRICS + ["score"]:
                if k in out["live"]:
                    print(f"{name:<18}{k:<26}{fmt(out['demo'].get(k)):>8}{fmt(out['live'][k]):>8}")
        w = out["live_writer"]
        print(f"{name:<18}{'live answers kept':<26}{'':>8}{w['live']:>8}  of {w['compositions']} model-written answers")
        print(f"{name:<18}{'faithfulness rejected':<26}{'':>8}{w['faithfulness_rejected']:>8}  "
              f"other fallbacks: {', '.join(f'{k} {v}' for k, v in w['fallback_reasons'].items() if k != 'faithfulness') or 'none'}; "
              f"citations moved in {w['citations_moved']}")
        print("-" * len(head))


def fmt(v) -> str:
    return "-" if v is None else (f"{v:.3f}" if isinstance(v, float) else str(v))


if __name__ == "__main__":
    sys.exit(main())
