"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { ArrowRight, Database, EyeOff, FileStack, FlaskConical, Inbox, MessageSquareText, ShieldCheck } from "lucide-react";
import PageHeader from "@/components/app/PageHeader";
import { EmptyState, Kpi, SkeletonRows } from "@/components/app/States";
import { useApp } from "@/components/app/AppContext";
import { api, DECISION_PILL, SOURCE_LABEL, timeAgo } from "@/lib/api";
import type { EvalRun, SourceDoc, TraceRow } from "@/lib/types";

export default function OverviewPage() {
  const { health, pendingDrafts } = useApp();
  const [sources, setSources] = useState<SourceDoc[] | null>(null);
  const [evals, setEvals] = useState<Record<string, EvalRun> | null>(null);
  const [traces, setTraces] = useState<TraceRow[] | null>(null);

  useEffect(() => {
    api<SourceDoc[]>("/api/sources").then(setSources).catch(() => setSources([]));
    api<Record<string, EvalRun>>("/api/evals/latest").then(setEvals).catch(() => setEvals({}));
    api<TraceRow[]>("/api/traces?limit=6").then(setTraces).catch(() => setTraces([]));
  }, []);

  const redactions = useMemo(() => {
    if (!sources) return null;
    const by: Record<string, number> = {};
    for (const d of sources) for (const [k, n] of Object.entries(d.redactions)) by[k] = (by[k] ?? 0) + n;
    return { total: Object.values(by).reduce((a, b) => a + b, 0), by };
  }, [sources]);

  const byType = useMemo(() => {
    const c: Record<string, { docs: number; chunks: number }> = {};
    for (const d of sources ?? []) {
      c[d.source_type] ??= { docs: 0, chunks: 0 };
      c[d.source_type].docs += 1;
      c[d.source_type].chunks += d.chunks;
    }
    return c;
  }, [sources]);
  const maxChunks = Math.max(1, ...Object.values(byType).map((c) => c.chunks));

  const golden = evals?.latest;
  const passCount = golden ? Object.values(golden.verdict).filter(Boolean).length : 0;

  return (
    <>
      <PageHeader
        title="Overview"
        description="What the copilot has indexed, how it scores on the golden set, and what is waiting for a person."
        action={
          <Link href="/app/ask" className="btn-primary btn-sm">
            <MessageSquareText className="h-4 w-4" /> Ask a question
          </Link>
        }
      />

      <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-5">
        <Kpi label="Docs indexed" icon={FileStack} value={health?.documents} hint="Help centre, docs site and resolved tickets" />
        <Kpi label="Chunks" icon={Database} value={health?.chunks} hint={health ? `Section-aware, ${health.embedder} embeddings` : "Section-aware chunks"} />
        <Kpi
          label="Redactions"
          icon={EyeOff}
          value={redactions?.total}
          hint={redactions ? Object.entries(redactions.by).map(([k, n]) => `${n} ${k}`).join(" · ") + " removed before indexing" : "Removed before indexing"}
        />
        <Kpi
          label="Golden eval score"
          icon={FlaskConical}
          value={golden ? golden.metrics.answer_accuracy.toFixed(3) : evals ? "n/a" : undefined}
          hint={golden ? `Answer accuracy on ${golden.counts.golden} questions · ${passCount}/${Object.keys(golden.verdict).length} metrics pass` : "Run make eval"}
        />
        <Kpi
          label="Open drafts"
          icon={Inbox}
          value={pendingDrafts ?? undefined}
          hint={pendingDrafts ? "Waiting for an agent to approve" : "Nothing waiting for review"}
        />
      </section>

      <section className="mt-6 grid gap-6 xl:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)]">
        <div className="card overflow-hidden">
          <div className="flex items-center justify-between border-b border-line px-5 py-4">
            <div>
              <h2 className="text-[15px] font-medium">Recent questions</h2>
              <p className="text-xs text-muted">Stored redacted, with the full trace</p>
            </div>
            <Link href="/app/audit" className="text-xs text-body hover:text-ink">
              Audit log
            </Link>
          </div>
          {traces === null ? (
            <SkeletonRows rows={5} cols={3} />
          ) : traces.length === 0 ? (
            <EmptyState icon={MessageSquareText}>No questions yet. Ask one and it shows up here with its guard decision.</EmptyState>
          ) : (
            <ul className="divide-y divide-line">
              {traces.map((t) => {
                const p = DECISION_PILL[t.decision] ?? { label: t.decision, cls: "pill-neutral" };
                return (
                  <li key={t.trace_id}>
                    <Link
                      href={`/app/ask?trace=${t.trace_id}`}
                      className="group flex items-center gap-4 px-5 py-3.5 transition hover:bg-canvas"
                    >
                      <div className="min-w-0 flex-1">
                        <p className="truncate text-sm text-ink">{t.query}</p>
                        <p className="mt-0.5 font-mono text-[11px] text-muted">
                          {t.trace_id} · {t.kind === "draft" ? "draft reply" : "question"} · {timeAgo(t.created_at)}
                        </p>
                      </div>
                      <span className={`pill ${p.cls}`}>{p.label}</span>
                      <ArrowRight className="h-4 w-4 text-muted opacity-0 transition group-hover:opacity-100" />
                    </Link>
                  </li>
                );
              })}
            </ul>
          )}
        </div>

        <div className="space-y-6">
          <div className="card p-5">
            <div className="flex items-center justify-between">
              <h2 className="text-[15px] font-medium">Index by source</h2>
              <Link href="/app/sources" className="text-xs text-body hover:text-ink">
                Sources
              </Link>
            </div>
            {sources === null ? (
              <div className="mt-4 space-y-3">
                {[0, 1, 2, 3].map((i) => (
                  <div key={i} className="skeleton h-6" />
                ))}
              </div>
            ) : (
              <ul className="mt-4 space-y-3">
                {Object.entries(byType).map(([type, c]) => (
                  <li key={type}>
                    <div className="flex justify-between text-[13px]">
                      <span className="text-ink">{SOURCE_LABEL[type] ?? type}</span>
                      <span className="font-mono text-xs text-body">
                        {c.docs} docs · {c.chunks} chunks
                      </span>
                    </div>
                    <div className="mt-1.5 h-1.5 overflow-hidden rounded-full bg-canvas">
                      <div
                        className="h-full rounded-full bg-gradient-to-r from-amber to-sky"
                        style={{ width: `${(c.chunks / maxChunks) * 100}%` }}
                      />
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </div>

          <div className="card relative overflow-hidden p-5">
            <div aria-hidden className="absolute -right-10 -top-10 h-32 w-32 rounded-full bg-sky/20 blur-2xl" />
            <ShieldCheck className="h-5 w-5 text-sky-ink" strokeWidth={1.75} />
            <h2 className="mt-3 text-[15px] font-medium">Rules this copilot follows</h2>
            <ul className="mt-2 space-y-1.5 text-[13px] leading-5 text-body">
              <li>Every sentence cites the passage it came from.</li>
              <li>Weak evidence means &quot;I don&apos;t know, escalate&quot;.</li>
              <li>Emails, phones and card numbers never reach the index.</li>
              <li>Drafts wait for a person. There is no send endpoint.</li>
            </ul>
          </div>
        </div>
      </section>
    </>
  );
}
