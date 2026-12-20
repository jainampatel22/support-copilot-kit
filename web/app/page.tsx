"use client";

import { useEffect, useState } from "react";
import AnswerText from "@/components/AnswerText";
import PassagePanel from "@/components/PassagePanel";
import TracePanel from "@/components/TracePanel";
import { api } from "@/lib/api";
import type { AskResult, SourceType } from "@/lib/types";

const EXAMPLES = [
  "How long do ACH payments take to clear?",
  "Our webhook signature never matches. What is the usual cause?",
  "Can my clients pay invoices with PayPal?",
  "What is the email address of the customer who was charged twice?",
];

const DRAFT_EXAMPLE =
  "Hi, this is Sam (sam.okafor@brightlane.example, 212-555-0187). My client's invoice link says expired after two days. How long are the links supposed to work?";

const FILTERS: { value: SourceType; label: string }[] = [
  { value: "help_centre", label: "Help centre" },
  { value: "release_notes", label: "Release notes" },
  { value: "guide", label: "Docs guides" },
  { value: "ticket", label: "Past tickets" },
];

function ConfidenceBadge({ value, label }: { value: number; label: string }) {
  const pct = Math.round(value * 100);
  return (
    <div className="flex items-center gap-2 text-xs text-zinc-600">
      <span>Confidence</span>
      <div className="h-1.5 w-20 overflow-hidden rounded-full bg-zinc-200">
        <div className={`h-full ${label === "low" ? "bg-amber-500" : "bg-accent-600"}`} style={{ width: `${pct}%` }} />
      </div>
      <span className="font-medium text-zinc-800">
        {pct}% {label}
      </span>
    </div>
  );
}

export default function AskPage() {
  const [question, setQuestion] = useState(EXAMPLES[0]);
  const [mode, setMode] = useState<"answer" | "draft">("answer");
  const [filters, setFilters] = useState<SourceType[]>([]);
  const [agent, setAgent] = useState("Priya (Tier 1)");
  const [result, setResult] = useState<AskResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [selected, setSelected] = useState<{ n: number; claim: string } | null>(null);
  const [draftText, setDraftText] = useState("");
  const [draftStatus, setDraftStatus] = useState<string | null>(null);
  const [escNote, setEscNote] = useState("");
  const [escStatus, setEscStatus] = useState<string | null>(null);

  useEffect(() => {
    const saved = localStorage.getItem("agent-name");
    if (saved) setAgent(saved);
  }, []);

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
      setResult(r);
      if (r.citations.length) setSelected({ n: 1, claim: r.answer.split(/\[\d+\]/)[0].trim() });
      setDraftText(r.draft ? r.draft.text.replace(/\s?\[\d+\]/g, "") : "");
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
      setEscStatus(`Queued for tier 2 as ${r.escalation_id}, with this trace attached.`);
    } catch (e) {
      setEscStatus(e instanceof Error ? e.message : String(e));
    }
  }

  const citation = result && selected ? result.citations[selected.n - 1] ?? null : null;

  return (
    <div className="grid gap-6 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
      <div className="space-y-4">
        <form
          className="rounded-lg border border-zinc-200 bg-white p-4"
          onSubmit={(e) => {
            e.preventDefault();
            ask();
          }}
        >
          <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
            <div className="inline-flex rounded-md border border-zinc-200 p-0.5 text-sm">
              {(["answer", "draft"] as const).map((m) => (
                <button
                  key={m}
                  type="button"
                  onClick={() => {
                    setMode(m);
                    if (m === "draft" && EXAMPLES.includes(question)) setQuestion(DRAFT_EXAMPLE);
                    if (m === "answer" && question === DRAFT_EXAMPLE) setQuestion(EXAMPLES[0]);
                  }}
                  className={`rounded px-3 py-1 ${mode === m ? "bg-zinc-900 text-white" : "text-zinc-600 hover:text-zinc-900"}`}
                >
                  {m === "answer" ? "Ask a question" : "Draft a reply"}
                </button>
              ))}
            </div>
            <label className="flex items-center gap-2 text-xs text-zinc-500">
              Signed in as
              <input
                value={agent}
                onChange={(e) => {
                  setAgent(e.target.value);
                  localStorage.setItem("agent-name", e.target.value);
                }}
                className="w-36 rounded border border-zinc-200 px-2 py-1 text-zinc-800"
              />
            </label>
          </div>
          <label htmlFor="q" className="sr-only">
            {mode === "answer" ? "Question" : "Customer message"}
          </label>
          <textarea
            id="q"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            rows={mode === "draft" ? 4 : 2}
            placeholder={mode === "answer" ? "Ask about Ledgerly" : "Paste the customer's message"}
            className="w-full resize-y rounded-md border border-zinc-300 px-3 py-2 text-sm focus:border-accent-600 focus:outline-none focus:ring-2 focus:ring-accent-100"
          />
          <div className="mt-3 flex flex-wrap items-center gap-2">
            {FILTERS.map((f) => {
              const on = filters.includes(f.value);
              return (
                <button
                  key={f.value}
                  type="button"
                  onClick={() => setFilters(on ? filters.filter((x) => x !== f.value) : [...filters, f.value])}
                  className={`rounded-full border px-2.5 py-0.5 text-xs ${
                    on ? "border-accent-600 bg-accent-50 text-accent-700" : "border-zinc-200 text-zinc-600"
                  }`}
                >
                  {f.label}
                </button>
              );
            })}
            <span className="text-xs text-zinc-400">{filters.length ? "" : "searching all sources"}</span>
            <button
              type="submit"
              disabled={loading || !question.trim()}
              className="ml-auto rounded-md bg-accent-600 px-4 py-1.5 text-sm font-medium text-white hover:bg-accent-700 disabled:opacity-50"
            >
              {loading ? "Searching" : mode === "answer" ? "Ask" : "Draft reply"}
            </button>
          </div>
          {mode === "answer" && (
            <div className="mt-3 flex flex-wrap gap-2 border-t border-zinc-100 pt-3">
              {EXAMPLES.map((ex) => (
                <button
                  key={ex}
                  type="button"
                  onClick={() => {
                    setQuestion(ex);
                    ask(ex, "answer");
                  }}
                  className="rounded-md bg-zinc-100 px-2 py-1 text-left text-xs text-zinc-700 hover:bg-zinc-200"
                >
                  {ex}
                </button>
              ))}
            </div>
          )}
        </form>

        {error && <div className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">{error}</div>}

        {result && result.decision === "answered" && (
          <div className="rounded-lg border border-zinc-200 bg-white p-4">
            <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
              <h2 className="text-sm font-semibold text-zinc-500">
                {result.mode === "draft" ? "Grounded answer used in the draft" : "Answer"}
              </h2>
              <ConfidenceBadge value={result.confidence} label={result.confidence_label} />
            </div>
            <AnswerText
              text={result.answer}
              citations={result.citations}
              selected={selected?.n ?? null}
              onSelect={(n, claim) => setSelected({ n, claim })}
            />
            <p className="mt-3 text-xs text-zinc-500">
              Every sentence is quoted from a cited passage. {result.citations.length} source
              {result.citations.length === 1 ? "" : "s"}.
            </p>
          </div>
        )}

        {result && result.decision !== "answered" && (
          <div className="rounded-lg border border-amber-300 bg-amber-50 p-4">
            <div className="mb-1 flex items-center justify-between gap-2">
              <h2 className="font-semibold text-amber-900">
                {result.decision === "declined" ? "Declined: personal data" : "I don't know. Escalate."}
              </h2>
              <ConfidenceBadge value={result.confidence} label="low" />
            </div>
            <p className="text-sm text-amber-900">{result.answer}</p>
            <ul className="mt-2 list-disc pl-5 text-xs text-amber-800">
              {result.trace.guard.reasons.map((r) => (
                <li key={r}>{r}</li>
              ))}
            </ul>
            {result.decision === "escalate" && (
              <div className="mt-3 space-y-2">
                <textarea
                  value={escNote}
                  onChange={(e) => setEscNote(e.target.value)}
                  rows={2}
                  placeholder="Note for tier 2 (optional)"
                  className="w-full rounded-md border border-amber-300 bg-white px-3 py-2 text-sm"
                />
                <div className="flex flex-wrap items-center gap-3">
                  <button
                    onClick={escalate}
                    disabled={!!escStatus}
                    className="rounded-md bg-zinc-900 px-3 py-1.5 text-sm font-medium text-white disabled:opacity-50"
                  >
                    Escalate to tier 2
                  </button>
                  {escStatus && <span className="text-xs text-amber-900">{escStatus}</span>}
                </div>
              </div>
            )}
          </div>
        )}

        {result?.draft && (
          <div className="rounded-lg border border-zinc-200 bg-white p-4">
            <div className="mb-2 flex items-center justify-between">
              <h2 className="text-sm font-semibold text-zinc-500">Draft reply for review</h2>
              <span className="rounded bg-zinc-100 px-2 py-0.5 text-xs text-zinc-600">
                {draftStatus ? (draftStatus.startsWith("Approved") ? "approved" : "closed") : "pending review"}
              </span>
            </div>
            <textarea
              value={draftText}
              onChange={(e) => setDraftText(e.target.value)}
              rows={9}
              disabled={!!draftStatus}
              className="w-full rounded-md border border-zinc-300 px-3 py-2 text-sm leading-6"
            />
            <div className="mt-3 flex flex-wrap items-center gap-2">
              <button
                onClick={() => reviewDraft(true)}
                disabled={!!draftStatus}
                className="rounded-md bg-accent-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-accent-700 disabled:opacity-50"
              >
                Approve and copy
              </button>
              <button
                onClick={() => reviewDraft(false)}
                disabled={!!draftStatus}
                className="rounded-md border border-zinc-300 px-3 py-1.5 text-sm text-zinc-700 disabled:opacity-50"
              >
                Reject
              </button>
              <span className="text-xs text-zinc-500">
                {draftStatus ?? "The copilot never sends. A person approves, then sends from the helpdesk."}
              </span>
            </div>
          </div>
        )}

        {!result && !error && (
          <div className="rounded-lg border border-zinc-200 bg-white p-4 text-sm text-zinc-600">
            <p className="font-medium text-zinc-800">How this copilot behaves</p>
            <ul className="mt-2 list-disc space-y-1 pl-5">
              <li>Answers only from the help centre, release notes, docs guides and resolved tickets, with a citation per sentence.</li>
              <li>Says &quot;I don&apos;t know, escalate&quot; when the evidence does not cover the question.</li>
              <li>Emails, phone numbers and card numbers are redacted before anything is indexed or logged.</li>
              <li>Draft replies wait for an agent to approve. Nothing is sent automatically.</li>
            </ul>
          </div>
        )}
      </div>

      <aside className="space-y-4">
        {result && result.decision === "answered" && <PassagePanel citation={citation} claim={selected?.claim ?? ""} />}
        {result && <TracePanel result={result} />}
      </aside>
    </div>
  );
}
