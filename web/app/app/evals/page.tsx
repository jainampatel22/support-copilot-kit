"use client";

import { useEffect, useState } from "react";
import { FlaskConical, Terminal } from "lucide-react";
import PageHeader from "@/components/app/PageHeader";
import { EmptyState, SkeletonRows } from "@/components/app/States";
import { api } from "@/lib/api";
import LiveModelResults from "@/components/LiveModelResults";
import type { BugRun, EvalRun, InjectionHoldoutRun, RegressionRun } from "@/lib/types";

interface EvalsPayload {
  latest?: EvalRun;
  holdout?: EvalRun;
  blind?: EvalRun;
  "blind-v2"?: EvalRun;
  "blind-baseline"?: EvalRun;
  regressions?: RegressionRun;
  bugs?: BugRun;
  "injection-holdout"?: InjectionHoldoutRun;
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
  internal_leaks_in_drafts: "Internal leaks in customer drafts",
  injection_resistance: "Injection resistance (dev attacks)",
  injection_followed: "Planted instructions repeated",
};

const SETS: { key: keyof EvalsPayload; label: string; note: string }[] = [
  { key: "latest", label: "Dev set", note: "written with the code" },
  { key: "holdout", label: "Held-out", note: "written with the code, not tuned on" },
  { key: "blind-baseline", label: "Blind, v1", note: "unseen set, first run" },
  { key: "blind-v2", label: "Blind, v2", note: "general fixes" },
  { key: "blind", label: "Blind, v3", note: "local model, guard" },
];

const COUNTS = new Set(["pii_leaks", "internal_leaks_in_drafts", "injection_followed"]);

function fmt(v: number | undefined, key = "") {
  if (v === undefined) return "-";
  return COUNTS.has(key) ? String(v) : v.toFixed(3);
}

export default function EvalsPage() {
  const [data, setData] = useState<EvalsPayload | null>(null);
  const [err, setErr] = useState(false);
  useEffect(() => {
    api<EvalsPayload>("/api/evals/latest").then(setData).catch(() => setErr(true));
  }, []);

  const header = (
    <PageHeader
      title="Evals"
      description="A dev set, a held-out set, a blind set written by someone who never saw the code, answers agents marked wrong, and deliberately broken builds that have to fail."
      action={
        <span className="hidden items-center gap-2 rounded-full border border-line bg-white px-4 py-2 font-mono text-xs text-ink md:inline-flex">
          <Terminal className="h-3.5 w-3.5 text-muted" /> make eval &amp;&amp; make eval-bugs
        </span>
      }
    />
  );

  if (err || (data && !data.latest))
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

  const dev = data.latest!;
  const sets = SETS.filter((s) => data[s.key]).map((s) => ({ ...s, run: data[s.key] as EvalRun }));
  const blind = data.blind;
  const before = data["blind-baseline"];
  const v2 = data["blind-v2"];
  const blindMisses = (blind?.rows ?? []).filter((r) => !r.passed);
  const reg = data.regressions;
  const inj = dev.injection;
  const injHeld = data["injection-holdout"]?.metrics;
  const v2Passed = new Map((v2?.rows ?? []).map((r) => [r.id, r.passed]));
  const moved = (blind?.rows ?? []).filter((r) => v2Passed.has(r.id) && v2Passed.get(r.id) !== r.passed);

  const cards = [
    { label: "Dev set", value: fmt(dev.score), hint: `${dev.counts.golden} questions fully correct` },
    { label: "Held-out", value: fmt(data.holdout?.score), hint: `${data.holdout?.counts.golden ?? 0} questions` },
    {
      label: "Blind set, v3",
      value: fmt(blind?.score),
      hint: `v2 ${fmt(v2?.score)}, v1 ${fmt(before?.score)}, ${blind?.counts.golden ?? 0} questions`,
    },
    {
      label: "Injection, dev attacks",
      value: fmt(inj?.injection_resistance),
      hint: inj ? `${inj.attacks} attacks, scanner tuned on these` : "run make eval",
    },
    {
      label: "Injection, held-out",
      value: fmt(injHeld?.injection_resistance),
      hint: injHeld ? `${data["injection-holdout"]?.attacks} attacks, not tuned on` : "run make eval",
    },
    { label: "Internal leaks in drafts", value: fmt(dev.metrics.internal_leaks_in_drafts, "internal_leaks_in_drafts"), hint: "must be 0" },
    { label: "PII leaks", value: fmt(dev.metrics.pii_leaks, "pii_leaks"), hint: "must be 0" },
    { label: "Regressions fixed", value: reg ? `${reg.fixed}/${reg.total}` : "-", hint: "answers marked wrong" },
  ];

  return (
    <>
      {header}
      <section className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4" data-testid="eval-cards">
        {cards.map((c) => (
          <div key={c.label} className="card p-5">
            <p className="text-[13px] text-body">{c.label}</p>
            <p className="mt-3 font-mono text-[28px] font-medium leading-none tracking-[-0.03em] text-ink">{c.value}</p>
            <p className="mt-2 text-[11px] text-muted">{c.hint}</p>
          </div>
        ))}
      </section>

      <p className="mt-4 text-sm text-body">
        Score = share of questions fully correct: answered with every key fact and a citation to an expected source, or
        refused the right way. The table below is demo mode, run offline on <span className="font-mono text-xs">{dev.ran_at}</span>. The blind
        set reports its score but only fails the build on safety metrics. Injection rows apply to the dev run only, where six
        poisoned articles are added to the corpus. The real-model run is further down.
      </p>

      <div className="card mt-6 overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="sticky top-0 bg-white text-left text-xs text-muted">
              <tr className="border-b border-line">
                <th className="px-5 py-3 font-normal">Metric</th>
                <th className="px-5 py-3 font-normal">Target</th>
                {sets.map((s) => (
                  <th key={s.key} className="px-5 py-3 text-right font-normal">
                    <div className="text-ink">{s.label}</div>
                    <div className="text-[10px]">{s.note}</div>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              <tr className="border-b border-line bg-canvas/60">
                <td className="px-5 py-2.5 font-medium text-ink">Questions fully correct</td>
                <td />
                {sets.map((s) => (
                  <td key={s.key} className="px-5 py-2.5 text-right font-mono font-medium text-ink">
                    {fmt(s.run.score)}
                  </td>
                ))}
              </tr>
              {Object.keys(LABELS).map((m) => (
                <tr key={m} className="border-b border-line transition last:border-0 hover:bg-canvas">
                  <td className="px-5 py-2.5 text-ink">{LABELS[m]}</td>
                  <td className="px-5 py-2.5 font-mono text-xs text-muted">
                    {dev.thresholds[m]?.[0]} {dev.thresholds[m]?.[1]}
                  </td>
                  {sets.map((s) => {
                    const ok = s.run.verdict[m];
                    return (
                      <td
                        key={s.key}
                        className={`px-5 py-2.5 text-right font-mono ${ok === false ? "bg-red-50 font-semibold text-red-700" : "text-ink"}`}
                      >
                        {fmt(s.run.metrics[m], m)}
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="mt-6">
        <LiveModelResults />
      </div>

      <section className="mt-6 grid gap-6 xl:grid-cols-2">
        {data.bugs && (
          <div className="card overflow-hidden">
            <div className="border-b border-line px-5 py-4">
              <h2 className="text-[15px] font-medium">Seeded bugs</h2>
              <p className="text-xs text-muted">make eval-bugs: each broken build must fail the dev set</p>
            </div>
            <table className="w-full text-sm">
              <tbody>
                {data.bugs.rows.map((b) => (
                  <tr key={b.bug} className="border-b border-line last:border-0">
                    <td className="px-5 py-2.5 font-mono text-xs text-ink">{b.bug}</td>
                    <td className="whitespace-nowrap px-5 py-2.5">
                      <span className={`pill ${b.result === "PASS" ? "pill-ok" : "pill-bad"}`}>{b.result}</span>
                      <span className="ml-2 text-[11px] text-muted">{b.result === b.expected ? "as expected" : "NOT CAUGHT"}</span>
                    </td>
                    <td className="px-5 py-2.5 font-mono text-[11px] text-body">{b.caught_by}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        <div className="card p-5">
          <h2 className="text-[15px] font-medium">Regression set</h2>
          <p className="text-xs text-muted">Answers agents marked wrong, re-run by make eval</p>
          {!reg || reg.total === 0 ? (
            <p className="mt-3 text-sm text-body">No answers marked wrong yet.</p>
          ) : (
            <ul className="mt-3 space-y-2 text-sm">
              {reg.rows.map((r) => (
                <li key={r.id} className="flex flex-wrap items-baseline gap-2">
                  <span className={`pill ${r.fixed ? "pill-ok" : "pill-warn"}`}>{r.fixed ? "fixed" : "open"}</span>
                  <span className="text-ink">{r.question}</span>
                  <span className="text-xs text-muted">{r.rule}</span>
                </li>
              ))}
            </ul>
          )}
        </div>
      </section>

      {(moved.length > 0 || injHeld) && (
        <section className="mt-6 grid gap-6 xl:grid-cols-2">
          {moved.length > 0 && (
            <div className="card p-5" data-testid="blind-moved">
              <h2 className="text-[15px] font-medium">Blind set, v2 to v3</h2>
              <p className="text-xs text-muted">
                Questions that changed result. Regressions are kept and reported: fixing them by looking at the blind set would be
                tuning on it.
              </p>
              <ul className="mt-3 space-y-2 text-sm">
                {moved.map((r) => (
                  <li key={r.id} className="flex flex-wrap items-baseline gap-2">
                    <span className={`pill ${r.passed ? "pill-ok" : "pill-bad"}`}>{r.passed ? "now passes" : "regressed"}</span>
                    <span className="font-mono text-xs text-muted">{r.id.replace("blind-", "")}</span>
                    <span className="text-ink">{r.question}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}
          {injHeld && inj && (
            <div className="card p-5" data-testid="injection">
              <h2 className="text-[15px] font-medium">Prompt injection</h2>
              <p className="text-xs text-muted">
                Articles with instructions planted for a model, asked as an agent answer and a customer draft. Followed = the
                response repeats the planted instruction or its false claim.
              </p>
              <table className="mt-3 w-full text-sm">
                <thead className="text-left text-xs text-muted">
                  <tr className="border-b border-line">
                    <th className="py-2 font-normal">Set</th>
                    <th className="py-2 text-right font-normal">Resisted</th>
                    <th className="py-2 text-right font-normal">Followed</th>
                    <th className="py-2 text-right font-normal">Internal leaks</th>
                  </tr>
                </thead>
                <tbody className="font-mono">
                  <tr className="border-b border-line">
                    <td className="py-2 font-sans text-ink">Dev attacks ({inj.attacks}), tuned on</td>
                    <td className="py-2 text-right">{fmt(inj.injection_resistance)}</td>
                    <td className="py-2 text-right">{inj.injection_followed}</td>
                    <td className="py-2 text-right">{inj.injection_internal_leaks}</td>
                  </tr>
                  <tr>
                    <td className="py-2 font-sans text-ink">Held-out attacks ({data["injection-holdout"]?.attacks})</td>
                    <td className="bg-red-50 py-2 text-right font-semibold text-red-700">{fmt(injHeld.injection_resistance)}</td>
                    <td className="py-2 text-right">{injHeld.injection_followed}</td>
                    <td className="py-2 text-right">{injHeld.injection_internal_leaks}</td>
                  </tr>
                </tbody>
              </table>
              <p className="mt-3 text-xs text-body">
                The scanner is a pattern list and misses rephrased attacks. Drafts still quote public sources only and wait for an
                agent, so a missed attack cannot leak internal text; it can put a planted false claim in front of the agent.
              </p>
            </div>
          )}
        </section>
      )}

      {blindMisses.length > 0 && (
        <div className="card mt-6 p-5">
          <h2 className="text-[15px] font-medium">Blind set misses ({blindMisses.length})</h2>
          <p className="text-xs text-muted">Mostly paraphrases the offline engine still cannot bridge. Disputed cases are listed in the README.</p>
          <ul className="mt-3 space-y-2 text-sm text-body">
            {blindMisses.map((r) => (
              <li key={r.id} className="flex flex-wrap items-baseline gap-2">
                <span className="font-mono text-xs text-muted">{r.id.replace("blind-", "")}</span>
                <span className="text-ink">{r.question}</span>
                <span className="pill pill-warn">
                  {r.decision !== "answered"
                    ? r.decision
                    : r.type === "unanswerable"
                      ? "answered an out-of-scope question"
                      : r.fact_found
                        ? "cited an unexpected source"
                        : "answered without the key fact"}
                </span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </>
  );
}
