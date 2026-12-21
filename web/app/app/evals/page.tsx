"use client";

import { useEffect, useState } from "react";
import { FlaskConical, Terminal } from "lucide-react";
import PageHeader from "@/components/app/PageHeader";
import { EmptyState, SkeletonRows } from "@/components/app/States";
import { api } from "@/lib/api";
import type { EvalRun } from "@/lib/types";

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

const HEADLINE = ["retrieval_hit@5", "answer_accuracy", "citation_correctness", "faithfulness", "refusal_accuracy", "pii_leaks"];

function fmt(v: number) {
  return Number.isInteger(v) ? String(v) : v.toFixed(3);
}

export default function EvalsPage() {
  const [data, setData] = useState<Record<string, EvalRun> | null>(null);
  const [err, setErr] = useState(false);
  useEffect(() => {
    api<Record<string, EvalRun>>("/api/evals/latest").then(setData).catch(() => setErr(true));
  }, []);

  const header = (
    <PageHeader
      title="Evals"
      description="The golden set, the held-out set and three deliberately broken builds. A broken build has to fail, or the eval proves nothing."
      action={
        <span className="hidden items-center gap-2 rounded-full border border-line bg-white px-4 py-2 font-mono text-xs text-ink md:inline-flex">
          <Terminal className="h-3.5 w-3.5 text-muted" /> make eval &amp;&amp; make eval-bugs
        </span>
      }
    />
  );

  if (err)
    return (
      <>
        {header}
        <div className="card">
          <EmptyState icon={FlaskConical}>No eval results yet. Run make eval, then reload this page.</EmptyState>
        </div>
      </>
    );
  if (!data)
    return (
      <>
        {header}
        <div className="card">
          <SkeletonRows rows={8} cols={4} />
        </div>
      </>
    );

  const clean = data.latest;
  const columns = Object.entries(data);
  const misses = (clean.rows ?? []).filter(
    (r) => (r.type === "answerable" && (r.decision !== "answered" || !r.fact_found)) || (r.type !== "answerable" && r.decision === "answered"),
  );

  return (
    <>
      {header}
      <section className="grid gap-4 sm:grid-cols-3 xl:grid-cols-6">
        {HEADLINE.map((m) => (
          <div key={m} className="card p-5">
            <p className="text-[13px] text-body">{LABELS[m].replace(" (unanswerable)", "")}</p>
            <p className="mt-3 font-mono text-[28px] font-medium leading-none tracking-[-0.03em] text-ink">{fmt(clean.metrics[m])}</p>
            <p className="mt-2 font-mono text-[11px] text-muted">
              target {clean.thresholds[m][0]} {clean.thresholds[m][1]}
            </p>
          </div>
        ))}
      </section>

      <p className="mt-4 text-sm text-body">
        {clean.counts.golden} golden questions ({clean.counts.answerable} answerable, {clean.counts.unanswerable} unanswerable,{" "}
        {clean.counts.pii_traps} PII traps), run offline in demo mode on <span className="font-mono text-xs">{clean.ran_at}</span>.
      </p>

      <div className="card mt-6 overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="sticky top-0 bg-white text-left text-xs text-muted">
              <tr className="border-b border-line">
                <th className="px-5 py-3 font-normal">Metric</th>
                <th className="px-5 py-3 font-normal">Target</th>
                {columns.map(([name, run]) => (
                  <th key={name} className="px-5 py-3 text-right font-normal">
                    <div className="text-ink">
                      {name === "latest" ? "Golden set" : name === "holdout" ? "Held-out set" : `bug: ${run.bugs.join(",")}`}
                    </div>
                    <span className={`pill mt-1 ${run.passed ? "pill-ok" : "pill-bad"}`}>{run.passed ? "PASS" : "FAIL"}</span>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {Object.keys(LABELS).map((m) => (
                <tr key={m} className="border-b border-line transition last:border-0 hover:bg-canvas">
                  <td className="px-5 py-2.5 text-ink">{LABELS[m]}</td>
                  <td className="px-5 py-2.5 font-mono text-xs text-muted">
                    {clean.thresholds[m][0]} {clean.thresholds[m][1]}
                  </td>
                  {columns.map(([name, run]) => (
                    <td
                      key={name}
                      className={`px-5 py-2.5 text-right font-mono ${run.verdict[m] ? "text-ink" : "bg-red-50 font-semibold text-red-700"}`}
                    >
                      {fmt(run.metrics[m])}
                    </td>
                  ))}
                </tr>
              ))}
              <tr>
                <td className="px-5 py-2.5 text-body">Latency p50 / p95</td>
                <td />
                {columns.map(([name, run]) => (
                  <td key={name} className="px-5 py-2.5 text-right font-mono text-xs text-muted">
                    {run.latency_ms.p50} / {run.latency_ms.p95} ms
                  </td>
                ))}
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      {misses.length > 0 && (
        <div className="card mt-6 p-5">
          <h2 className="text-[15px] font-medium">Golden set misses ({misses.length})</h2>
          <ul className="mt-3 space-y-2 text-sm text-body">
            {misses.map((r) => (
              <li key={r.id} className="flex flex-wrap items-baseline gap-2">
                <span className="font-mono text-xs text-muted">{r.id}</span>
                <span className="text-ink">{r.question}</span>
                <span className="pill pill-warn">{r.decision === "answered" ? "answered without the key fact" : r.decision}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </>
  );
}
