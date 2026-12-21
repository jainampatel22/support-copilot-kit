"use client";

import { useState } from "react";
import { AlertOctagon, Check, History, Lock, ThumbsDown, ThumbsUp } from "lucide-react";
import { api, SOURCE_LABEL } from "@/lib/api";
import type { AskResult, IndexStatus, Retrieved } from "@/lib/types";
import { UpdatedBadge } from "@/components/SourceBadges";

/** Shown when the last re-index had a broken source: answers may miss something. */
export function IndexStatusBanner({ status }: { status: IndexStatus | undefined }) {
  if (!status || status.status === "ok") return null;
  return (
    <div className="card flex gap-3 border-red-200 bg-red-50/70 p-4 text-sm" data-testid="index-incomplete">
      <AlertOctagon className="mt-0.5 h-4 w-4 shrink-0 text-red-600" />
      <div>
        <p className="font-medium text-red-800">Index incomplete. This answer may miss something.</p>
        <ul className="mt-1 text-xs text-red-700">
          {status.sources.map((s) => (
            <li key={s.source}>
              {s.source}: {s.status}. {s.errors[0]}
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}

/** "Newer source overrides older ticket" notes from the freshness check. */
export function FreshnessNotes({ notes }: { notes: string[] }) {
  if (!notes.length) return null;
  return (
    <div className="mt-4 space-y-2" data-testid="freshness-notes">
      {notes.map((n) => (
        <p key={n} className="flex gap-2 rounded-xl bg-sky-soft/60 px-3 py-2 text-xs leading-5 text-sky-ink ring-1 ring-sky/30">
          <History className="mt-0.5 h-3.5 w-3.5 shrink-0" />
          {n}
        </p>
      ))}
    </div>
  );
}

/** Internal evidence for the agent's eyes only. Never part of the customer draft. */
export function InternalEvidence({ items }: { items: Retrieved[] }) {
  if (!items.length) return null;
  const unique = items.filter((h, i) => items.findIndex((x) => x.doc_id === h.doc_id) === i);
  return (
    <div className="card border-red-100 p-5" data-testid="internal-evidence">
      <h2 className="flex items-center gap-2 text-sm font-medium">
        <Lock className="h-4 w-4 text-red-600" strokeWidth={1.75} /> Internal evidence, for you only
      </h2>
      <p className="mt-1 text-xs text-body">
        These sources are internal. The draft does not quote them. Use them to decide, not to copy.
      </p>
      <ul className="mt-3 space-y-2">
        {unique.map((h) => (
          <li key={h.chunk_id} className="rounded-xl bg-canvas p-3 text-xs ring-1 ring-line">
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-medium text-ink">{h.title}</span>
              <span className="text-muted">{SOURCE_LABEL[h.source_type]}</span>
              <UpdatedBadge date={h.updated} />
            </div>
            <p className="mt-1 line-clamp-3 text-body">{h.text}</p>
          </li>
        ))}
      </ul>
    </div>
  );
}

/** Helpful / wrong. A wrong answer, with the right source if the agent knows it,
 * is saved and re-run by `make eval` as a regression. */
export function FeedbackBar({ result, agent }: { result: AskResult; agent: string }) {
  const [verdict, setVerdict] = useState<"helpful" | "wrong" | null>(null);
  const [source, setSource] = useState("");
  const [note, setNote] = useState("");
  const [status, setStatus] = useState<string | null>(null);
  const options = result.trace.retrieved.filter((h, i, all) => all.findIndex((x) => x.doc_id === h.doc_id) === i);

  async function send(v: "helpful" | "wrong") {
    try {
      await api("/api/feedback", {
        method: "POST",
        body: JSON.stringify({
          trace_id: result.trace_id,
          verdict: v,
          agent_name: agent,
          correct_source: v === "wrong" && source ? source : null,
          note: v === "wrong" ? note : "",
        }),
      });
      setStatus(
        v === "helpful"
          ? "Marked helpful. Thanks."
          : "Saved as wrong. make eval re-runs it as a regression until it is fixed.",
      );
    } catch (e) {
      setStatus(e instanceof Error ? e.message : String(e));
    }
  }

  if (status) {
    return (
      <p className="mt-4 flex items-center gap-1.5 border-t border-line pt-3 text-xs text-ink" data-testid="feedback-status">
        <Check className="h-3.5 w-3.5 text-emerald-600" /> {status}
      </p>
    );
  }
  return (
    <div className="mt-4 border-t border-line pt-3" data-testid="feedback">
      <div className="flex flex-wrap items-center gap-2 text-xs text-body">
        <span>Was this right?</span>
        <button type="button" onClick={() => send("helpful")} className="btn-secondary btn-sm !py-1">
          <ThumbsUp className="h-3.5 w-3.5" /> Helpful
        </button>
        <button
          type="button"
          onClick={() => setVerdict(verdict === "wrong" ? null : "wrong")}
          className={`btn-secondary btn-sm !py-1 ${verdict === "wrong" ? "ring-2 ring-red-200" : ""}`}
        >
          <ThumbsDown className="h-3.5 w-3.5" /> Wrong
        </button>
      </div>
      {verdict === "wrong" && (
        <div className="mt-3 grid gap-2 sm:grid-cols-[minmax(0,1fr)_minmax(0,1fr)_auto]">
          <label className="sr-only" htmlFor="fb-source">
            Correct source
          </label>
          <select id="fb-source" value={source} onChange={(e) => setSource(e.target.value)} className="field py-1.5 text-xs">
            <option value="">Correct source (optional)</option>
            {options.map((h) => (
              <option key={h.doc_id} value={h.doc_id}>
                {h.title}
              </option>
            ))}
          </select>
          <input
            value={note}
            onChange={(e) => setNote(e.target.value)}
            placeholder="What was wrong? (optional)"
            className="field py-1.5 text-xs"
          />
          <button type="button" onClick={() => send("wrong")} className="btn-primary btn-sm">
            Save as wrong
          </button>
        </div>
      )}
    </div>
  );
}
