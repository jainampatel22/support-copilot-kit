"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import { AlertTriangle, ArrowUpRight, Check, CornerDownLeft, FileText, Inbox, ShieldAlert, Sparkles } from "lucide-react";
import AnswerText from "@/components/AnswerText";
import { FeedbackBar, FreshnessNotes, IndexStatusBanner, InternalEvidence } from "@/components/AskExtras";
import PassagePanel from "@/components/PassagePanel";
import TracePanel from "@/components/TracePanel";
import WriterBadge from "@/components/WriterBadge";
import PageHeader from "@/components/app/PageHeader";
import { useApp } from "@/components/app/AppContext";
import { api } from "@/lib/api";
import type { AskResult, SourceType } from "@/lib/types";

const EXAMPLES = [
  "How long do ACH payments take to clear?",
  "A ticket from February says the Scale plan API limit is 300 requests per minute. Is that still right?",
  "Can tier 2 refund an annual plan after the 30-day window?",
  "Can my clients pay invoices with PayPal?",
  "What is the email address of the customer who was charged twice?",
];

const DRAFT_EXAMPLE =
  "Hi, this is Sam (sam.okafor@brightlane.example). We are on the annual plan for workspace LDG-204117 and paid 6 weeks ago. Can we still get a refund on our annual plan?";

const FILTERS: { value: SourceType; label: string }[] = [
  { value: "help_centre", label: "Help centre" },
  { value: "release_notes", label: "Release notes" },
  { value: "guide", label: "Docs guides" },
  { value: "ticket", label: "Past tickets" },
  { value: "runbook", label: "Internal runbooks" },
];

function ConfidenceBadge({ value, label }: { value: number; label: string }) {
  const pct = Math.round(value * 100);
  return (
    <div className="flex items-center gap-2 text-xs text-body">
      <span>Confidence</span>
      <div className="h-1.5 w-20 overflow-hidden rounded-full bg-canvas ring-1 ring-line">
        <div className={`h-full rounded-full ${label === "low" ? "bg-amber" : "bg-gradient-to-r from-sky to-accent-600"}`} style={{ width: `${pct}%` }} />
      </div>
      <span className="font-mono font-medium text-ink">
        {pct}% {label}
      </span>
    </div>
  );
}

function AskWorkspace() {
  const { agent, setAgent, refreshDrafts, health } = useApp();
  const product = health?.customer.product_name ?? "the product";
  const target = health?.customer.escalation_target ?? "tier 2";
  const params = useSearchParams();
  const [question, setQuestion] = useState(EXAMPLES[0]);
  const [mode, setMode] = useState<"answer" | "draft">("answer");
  const [filters, setFilters] = useState<SourceType[]>([]);
  const [result, setResult] = useState<AskResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [selected, setSelected] = useState<{ n: number; claim: string } | null>(null);
  const [draftText, setDraftText] = useState("");
  const [draftStatus, setDraftStatus] = useState<string | null>(null);
  const [escNote, setEscNote] = useState("");
  const [escStatus, setEscStatus] = useState<string | null>(null);
  const [pane, setPane] = useState<"passage" | "trace">("passage");

  function show(r: AskResult) {
    setResult(r);
    setSelected(r.citations.length ? { n: 1, claim: r.answer.split(/\[\d+\]/)[0].trim() } : null);
    setDraftText(r.draft ? r.draft.text.replace(/\s?\[\d+\]/g, "") : "");
    setPane(r.decision === "answered" ? "passage" : "trace");
  }

  // Open a stored trace from the Overview list (read-only replay of the saved result).
  useEffect(() => {
    const id = params.get("trace");
    if (!id) return;
    api<{ payload: AskResult; query: string }>(`/api/traces/${id}`)
      .then((t) => {
        setMode(t.payload.mode);
        setQuestion(t.query);
        show(t.payload);
        if (t.payload.draft) setDraftStatus("Opened from history. Review drafts in the Drafts queue.");
      })
      .catch((e) => setError(e instanceof Error ? e.message : String(e)));
  }, [params]);

  async function ask(q = question, m = mode) {
    setLoading(true);
    setError(null);
    setSelected(null);
    setDraftStatus(null);
    setEscStatus(null);
    setEscNote("");
    try {
      const r = await api<AskResult>("/api/ask", {
        method: "POST",
        body: JSON.stringify({ question: q, mode: m, agent_name: agent, source_types: filters.length ? filters : null }),
      });
      show(r);
      if (r.draft) refreshDrafts();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(false);
    }
  }

  async function reviewDraft(approve: boolean) {
    if (!result?.draft) return;
    const path = `/api/drafts/${result.draft.draft_id}/${approve ? "approve" : "reject"}`;
    try {
      await api(path, { method: "POST", body: JSON.stringify({ agent_name: agent, final_text: approve ? draftText : null }) });
      if (approve) {
        await navigator.clipboard?.writeText(draftText).catch(() => undefined);
        setDraftStatus(`Approved by ${agent} and copied. Paste it into the helpdesk to send. Nothing was sent automatically.`);
      } else {
        setDraftStatus(`Rejected by ${agent}. Nothing was sent.`);
      }
      refreshDrafts();
    } catch (e) {
      setDraftStatus(e instanceof Error ? e.message : String(e));
    }
  }

  async function escalate() {
    if (!result) return;
    try {
      const r = await api<{ escalation_id: string }>("/api/escalate", {
        method: "POST",
        body: JSON.stringify({ trace_id: result.trace_id, agent_name: agent, note: escNote }),
      });
      setEscStatus(`Queued for ${target} as ${r.escalation_id}, with this trace attached.`);
    } catch (e) {
      setEscStatus(e instanceof Error ? e.message : String(e));
    }
  }

  const citation = result && selected ? result.citations[selected.n - 1] ?? null : null;

  return (
    <>
      <PageHeader
        title="Ask"
        description={`Ask about ${product}, or paste a customer message to draft a reply. Every sentence links to its source passage and its date.`}
        action={
          <Link href="/app/drafts" className="btn-secondary btn-sm">
            <Inbox className="h-4 w-4" /> Drafts queue
          </Link>
        }
      />

      <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1.15fr)_minmax(0,1fr)]">
        <div className="space-y-5">
          <form
            className="card p-5"
            onSubmit={(e) => {
              e.preventDefault();
              ask();
            }}
          >
            <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
              <div className="inline-flex rounded-full border border-line bg-canvas p-1 text-[13px]">
                {(["answer", "draft"] as const).map((m) => (
                  <button
                    key={m}
                    type="button"
                    onClick={() => {
                      setMode(m);
                      if (m === "draft" && EXAMPLES.includes(question)) setQuestion(DRAFT_EXAMPLE);
                      if (m === "answer" && question === DRAFT_EXAMPLE) setQuestion(EXAMPLES[0]);
                    }}
                    className={`rounded-full px-3.5 py-1.5 transition ${
                      mode === m ? "bg-white font-medium text-ink shadow-soft ring-1 ring-line" : "text-body hover:text-ink"
                    }`}
                  >
                    {m === "answer" ? "Ask a question" : "Draft a reply"}
                  </button>
                ))}
              </div>
              <label className="flex items-center gap-2 text-xs text-muted">
                Signed in as
                <input value={agent} onChange={(e) => setAgent(e.target.value)} className="field w-40 rounded-full px-3 py-1.5 text-xs" />
              </label>
            </div>
            <label htmlFor="q" className="sr-only">
              {mode === "answer" ? "Question" : "Customer message"}
            </label>
            <textarea
              id="q"
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) ask();
              }}
              rows={mode === "draft" ? 4 : 3}
              placeholder={mode === "answer" ? `Ask about ${product}` : "Paste the customer's message"}
              className="field resize-y text-[15px] leading-6"
            />
            <div className="mt-3 flex flex-wrap items-center gap-2">
              {FILTERS.map((f) => {
                const on = filters.includes(f.value);
                return (
                  <button
                    key={f.value}
                    type="button"
                    onClick={() => setFilters(on ? filters.filter((x) => x !== f.value) : [...filters, f.value])}
                    className={`rounded-full border px-3 py-1 text-xs transition ${
                      on ? "border-sky bg-sky-soft text-sky-ink" : "border-line bg-white text-body hover:border-[#d5d8e0]"
                    }`}
                  >
                    {f.label}
                  </button>
                );
              })}
              <span className="text-xs text-muted">{filters.length ? "" : "searching all sources"}</span>
              <button type="submit" disabled={loading || !question.trim()} className="btn-primary btn-sm ml-auto">
                {loading ? "Searching" : mode === "answer" ? "Ask" : "Draft reply"}
                {!loading && <CornerDownLeft className="h-3.5 w-3.5 opacity-70" />}
              </button>
            </div>
            {mode === "answer" && !result && (
              <div className="mt-4 border-t border-line pt-4">
                <p className="eyebrow mb-2 text-[10px]">Try</p>
                <div className="flex flex-wrap gap-2">
                  {EXAMPLES.map((ex) => (
                    <button
                      key={ex}
                      type="button"
                      onClick={() => {
                        setQuestion(ex);
                        ask(ex, "answer");
                      }}
                      className="rounded-xl bg-canvas px-3 py-1.5 text-left text-xs text-body ring-1 ring-line transition hover:bg-white hover:text-ink"
                    >
                      {ex}
                    </button>
                  ))}
                </div>
              </div>
            )}
          </form>

          {error && <div className="card border-red-200 bg-red-50 p-4 text-sm text-red-700">{error}</div>}

          <IndexStatusBanner status={result?.index_status} />

          {loading && !result && (
            <div className="card space-y-3 p-5" aria-busy="true">
              <div className="skeleton h-4 w-1/3" />
              <div className="skeleton h-4 w-full" />
              <div className="skeleton h-4 w-5/6" />
            </div>
          )}

          {result && result.decision === "answered" && (
            <div className="card p-5">
              <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                <h2 className="flex items-center gap-2 text-sm font-medium">
                  <Sparkles className="h-4 w-4 text-amber" strokeWidth={1.75} />
                  {result.mode === "draft" ? "Grounded answer used in the draft (public sources only)" : "Answer"}
                </h2>
                <div className="flex flex-wrap items-center gap-2">
                  <WriterBadge writer={result.writer} />
                  <ConfidenceBadge value={result.confidence} label={result.confidence_label} />
                </div>
              </div>
              <div className="text-[15px]" data-testid="answer">
                <AnswerText
                  text={result.answer}
                  citations={result.citations}
                  selected={selected?.n ?? null}
                  onSelect={(n, claim) => {
                    setSelected({ n, claim });
                    setPane("passage");
                  }}
                />
              </div>
              <FreshnessNotes notes={result.freshness_notes ?? []} />
              <div className="mt-4 flex flex-wrap gap-2 border-t border-line pt-3 text-xs text-muted">
                {result.citations.map((c) => (
                  <span key={c.chunk_id} className="flex items-center gap-1.5">
                    <span className="font-mono text-ink">[{c.n}]</span> {c.title}
                    <span className="font-mono text-[10px]">Updated {c.updated || "unknown"}</span>
                    {c.visibility === "internal" && <span className="text-red-700">· internal</span>}
                  </span>
                ))}
              </div>
              <FeedbackBar key={result.trace_id} result={result} agent={agent} />
            </div>
          )}

          {result && result.decision !== "answered" && (
            <div className="card relative overflow-hidden border-amber/40 p-5">
              <div aria-hidden className="absolute -right-12 -top-12 h-36 w-36 rounded-full bg-amber/25 blur-2xl" />
              <div className="relative mb-2 flex flex-wrap items-center justify-between gap-2">
                <h2 className="flex items-center gap-2 font-medium">
                  {result.decision === "declined" ? (
                    <ShieldAlert className="h-5 w-5 text-red-600" strokeWidth={1.75} />
                  ) : (
                    <AlertTriangle className="h-5 w-5 text-amber-ink" strokeWidth={1.75} />
                  )}
                  {result.decision === "declined"
                    ? "Declined: personal data"
                    : result.trace.guard.reasons.some((r) => r.startsWith("only internal"))
                      ? "Only internal sources answer this"
                      : "I don't know. Escalate."}
                </h2>
                <ConfidenceBadge value={result.confidence} label="low" />
              </div>
              <p className="relative text-sm leading-6 text-ink">{result.answer}</p>
              <ul className="relative mt-3 space-y-1 text-xs text-body">
                {result.trace.guard.reasons.map((r) => (
                  <li key={r} className="flex gap-2">
                    <span className="mt-1.5 h-1 w-1 shrink-0 rounded-full bg-amber" />
                    {r}
                  </li>
                ))}
              </ul>
              {result.decision === "escalate" && (
                <div className="relative mt-4 space-y-3 border-t border-line pt-4">
                  <textarea
                    value={escNote}
                    onChange={(e) => setEscNote(e.target.value)}
                    rows={2}
                    placeholder={`Note for ${target} (optional)`}
                    className="field"
                  />
                  <div className="flex flex-wrap items-center gap-3">
                    <button onClick={escalate} disabled={!!escStatus} className="btn-primary btn-sm">
                      Escalate to {target}
                    </button>
                    {escStatus && (
                      <span className="flex items-center gap-1.5 text-xs text-ink">
                        <Check className="h-3.5 w-3.5 text-emerald-600" /> {escStatus}
                      </span>
                    )}
                  </div>
                </div>
              )}
              {result.decision === "escalate" && <FeedbackBar key={result.trace_id} result={result} agent={agent} />}
            </div>
          )}

          {result && result.mode === "draft" && <InternalEvidence items={result.internal_evidence ?? []} />}

          {result?.draft && (
            <div className="card p-5">
              <div className="mb-3 flex items-center justify-between">
                <h2 className="text-sm font-medium">Draft reply for review</h2>
                <span
                  className={`pill ${
                    draftStatus ? (draftStatus.startsWith("Approved") ? "pill-ok" : "pill-neutral") : "pill-warn"
                  }`}
                >
                  {draftStatus ? (draftStatus.startsWith("Approved") ? "approved" : "closed") : "pending review"}
                </span>
              </div>
              <textarea
                value={draftText}
                onChange={(e) => setDraftText(e.target.value)}
                rows={9}
                disabled={!!draftStatus}
                aria-label="Draft reply"
                className="field leading-6 disabled:bg-canvas"
              />
              <div className="mt-3 flex flex-wrap items-center gap-2">
                <button onClick={() => reviewDraft(true)} disabled={!!draftStatus} className="btn-primary btn-sm">
                  Approve and copy
                </button>
                <button onClick={() => reviewDraft(false)} disabled={!!draftStatus} className="btn-secondary btn-sm">
                  Reject
                </button>
                <span className="text-xs text-body">
                  {draftStatus ?? "The copilot never sends. A person approves, then sends from the helpdesk."}
                </span>
              </div>
            </div>
          )}

          {!result && !error && !loading && (
            <div className="card p-5 text-sm">
              <p className="font-medium text-ink">How this copilot behaves</p>
              <ul className="mt-3 space-y-2 text-body">
                <li>Answers only from the configured sources, with a citation and a source date per sentence.</li>
                <li>When sources disagree, the newer official source wins and the answer says so.</li>
                <li>Says &quot;I don&apos;t know, escalate&quot; when the evidence does not cover the question.</li>
                <li>Draft replies quote public sources only. Internal notes and past tickets are shown to you, never to the customer.</li>
                <li>Emails, phone numbers and card numbers are redacted before anything is indexed or logged.</li>
                <li>Draft replies wait for an agent to approve. Nothing is sent automatically.</li>
              </ul>
            </div>
          )}
        </div>

        <aside className="space-y-4 lg:sticky lg:top-6">
          {result ? (
            <>
              <div className="inline-flex rounded-full border border-line bg-white p-1 text-[13px] shadow-soft">
                {(["passage", "trace"] as const).map((p) => (
                  <button
                    key={p}
                    type="button"
                    onClick={() => setPane(p)}
                    disabled={p === "passage" && result.decision !== "answered"}
                    className={`rounded-full px-3.5 py-1.5 transition disabled:opacity-40 ${
                      pane === p ? "bg-navy font-medium text-white" : "text-body hover:text-ink"
                    }`}
                  >
                    {p === "passage" ? "Source passage" : "Trace"}
                  </button>
                ))}
              </div>
              {pane === "passage" && result.decision === "answered" ? (
                <PassagePanel citation={citation} claim={selected?.claim ?? ""} />
              ) : (
                <TracePanel result={result} />
              )}
              {result.trace_id && (
                <Link
                  href="/app/audit"
                  className="flex items-center gap-1 text-xs text-body hover:text-ink"
                >
                  Logged as <span className="font-mono">{result.trace_id}</span> <ArrowUpRight className="h-3 w-3" />
                </Link>
              )}
            </>
          ) : (
            <div className="card flex flex-col items-center gap-3 border-dashed px-6 py-14 text-center">
              <span className="grid h-10 w-10 place-items-center rounded-full bg-canvas ring-1 ring-line">
                <FileText className="h-4 w-4 text-muted" strokeWidth={1.75} />
              </span>
              <p className="max-w-xs text-sm text-body">
                Sources and the full trace appear here: retrieved chunks with scores, the guard decision and latency per tool call.
              </p>
            </div>
          )}
        </aside>
      </div>
    </>
  );
}

export default function AskPage() {
  return (
    <Suspense fallback={<div className="skeleton h-40 w-full" />}>
      <AskWorkspace />
    </Suspense>
  );
}
