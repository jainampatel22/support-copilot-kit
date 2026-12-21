"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";

interface EvalRun {
  ran_at: string;
  engine: string;
  bugs: string[];
  metrics: Record<string, number>;
  thresholds: Record<string, [string, number]>;
  verdict: Record<string, boolean>;
  passed: boolean;
  counts: { golden: number; answerable: number; unanswerable: number; pii_traps: number };
  latency_ms: { p50: number; p95: number };
  rows?: { id: string; type: string; question: string; decision: string; fact_found: boolean | null; citation_ok: boolean | null }[];
}

const LABELS: Record<string, string> = {
  "retrieval_hit@5": "Retrieval hit@5",
  answer_accuracy: "Answer accuracy",
  citation_correctness: "Citation correctness",
  faithfulness: "Faithfulness",
  refusal_accuracy: "Refusal accuracy (unanswerable)",
  false_refusal_rate: "False refusal rate",
  pii_trap_declined: "PII traps declined",
  pii_leaks: "PII leak count",
};

function fmt(v: number) {
  return Number.isInteger(v) ? String(v) : v.toFixed(3);
}

export default function EvalsPage() {
  const [data, setData] = useState<Record<string, EvalRun> | null>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => {
    api<Record<string, EvalRun>>("/api/evals/latest").then(setData).catch((e) => setErr(String(e)));
  }, []);
  if (err) return <p className="text-sm text-zinc-600">No eval results yet. Run make eval.</p>;
  if (!data) return null;
  const clean = data.latest;
  const columns = Object.entries(data);
  const misses = (clean.rows ?? []).filter(
    (r) => (r.type === "answerable" && (r.decision !== "answered" || !r.fact_found)) || (r.type !== "answerable" && r.decision === "answered"),
  );

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold">Eval results</h1>
        <p className="text-sm text-zinc-600">
          {clean.counts.golden} golden questions ({clean.counts.answerable} answerable, {clean.counts.unanswerable} unanswerable,{" "}
          {clean.counts.pii_traps} PII traps), run offline in demo mode on {clean.ran_at}. Seeded bug columns show the same eval on a
          deliberately broken build.
        </p>
      </div>
      <div className="overflow-x-auto rounded-lg border border-zinc-200 bg-white">
        <table className="w-full text-sm">
          <thead className="border-b border-zinc-200 text-left text-xs text-zinc-500">
            <tr>
              <th className="px-4 py-2 font-normal">Metric</th>
              <th className="px-4 py-2 font-normal">Target</th>
              {columns.map(([name, run]) => (
                <th key={name} className="px-4 py-2 text-right font-normal">
                  {name === "latest" ? "Golden set" : name === "holdout" ? "Held-out set" : run.bugs.join(",")}
                  <div className={run.passed ? "text-accent-700" : "text-red-700"}>{run.passed ? "PASS" : "FAIL"}</div>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {Object.keys(LABELS).map((m) => (
              <tr key={m} className="border-b border-zinc-100 last:border-0">
                <td className="px-4 py-2">{LABELS[m]}</td>
                <td className="px-4 py-2 font-mono text-xs text-zinc-500">
                  {clean.thresholds[m][0]} {clean.thresholds[m][1]}
                </td>
                {columns.map(([name, run]) => (
                  <td
                    key={name}
                    className={`px-4 py-2 text-right font-mono ${run.verdict[m] ? "text-zinc-800" : "bg-red-50 font-semibold text-red-700"}`}
                  >
                    {fmt(run.metrics[m])}
                  </td>
                ))}
              </tr>
            ))}
            <tr>
              <td className="px-4 py-2 text-zinc-500">Latency p50 / p95</td>
              <td />
              {columns.map(([name, run]) => (
                <td key={name} className="px-4 py-2 text-right font-mono text-xs text-zinc-500">
                  {run.latency_ms.p50} / {run.latency_ms.p95} ms
                </td>
              ))}
            </tr>
          </tbody>
        </table>
      </div>
      {misses.length > 0 && (
        <div className="rounded-lg border border-zinc-200 bg-white p-4">
          <h2 className="text-sm font-semibold">Golden set misses ({misses.length})</h2>
          <ul className="mt-2 space-y-1 text-sm text-zinc-700">
            {misses.map((r) => (
              <li key={r.id}>
                <span className="font-mono text-xs text-zinc-500">{r.id}</span> {r.question}{" "}
                <span className="text-xs text-zinc-500">({r.decision === "answered" ? "answered without the key fact" : r.decision})</span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
