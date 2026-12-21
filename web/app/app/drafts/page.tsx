"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { Check, ChevronDown, Inbox, MessageSquareText, X } from "lucide-react";
import PageHeader from "@/components/app/PageHeader";
import { EmptyState, SkeletonRows } from "@/components/app/States";
import { useApp } from "@/components/app/AppContext";
import { api, formatTime, timeAgo } from "@/lib/api";
import type { DraftRow } from "@/lib/types";

const TABS = [
  { key: "pending_review", label: "Pending" },
  { key: "approved", label: "Approved" },
  { key: "rejected", label: "Rejected" },
  { key: "all", label: "All" },
] as const;

const STATUS: Record<string, { label: string; cls: string }> = {
  pending_review: { label: "Needs approval", cls: "pill-warn" },
  approved: { label: "Approved", cls: "pill-ok" },
  rejected: { label: "Rejected", cls: "pill-bad" },
};

const strip = (t: string) => t.replace(/\s?\[\d+\]/g, "");

function DraftCard({ d, onDone }: { d: DraftRow; onDone: () => void }) {
  const { agent } = useApp();
  const [open, setOpen] = useState(d.status === "pending_review");
  const [text, setText] = useState(strip(d.final_text ?? d.draft_text));
  const [msg, setMsg] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState(d.status);
  const s = STATUS[status];

  async function review(approve: boolean) {
    setBusy(true);
    try {
      await api(`/api/drafts/${d.draft_id}/${approve ? "approve" : "reject"}`, {
        method: "POST",
        body: JSON.stringify({ agent_name: agent, final_text: approve ? text : null }),
      });
      if (approve) await navigator.clipboard?.writeText(text).catch(() => undefined);
      setStatus(approve ? "approved" : "rejected");
      setMsg(
        approve
          ? `Approved by ${agent} and copied. Paste it into the helpdesk to send. Nothing was sent automatically.`
          : `Rejected by ${agent}. Nothing was sent.`,
      );
      onDone();
    } catch (e) {
      setMsg(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <li className="card overflow-hidden" data-draft={d.draft_id}>
      <button type="button" onClick={() => setOpen(!open)} className="flex w-full items-center gap-4 px-5 py-4 text-left hover:bg-canvas/60">
        <div className="min-w-0 flex-1">
          <p className="truncate text-sm text-ink">{d.customer_message}</p>
          <p className="mt-0.5 font-mono text-[11px] text-muted">
            {d.draft_id} · {timeAgo(d.created_at)}
            {d.reviewed_by ? ` · reviewed by ${d.reviewed_by}` : ""}
          </p>
        </div>
        <span className={`pill ${s.cls}`}>{s.label}</span>
        <ChevronDown className={`h-4 w-4 text-muted transition ${open ? "rotate-180" : ""}`} />
      </button>
      {open && (
        <div className="grid gap-5 border-t border-line px-5 py-5 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.4fr)]">
          <div>
            <p className="eyebrow text-[10px]">Customer message (redacted)</p>
            <p className="mt-2 whitespace-pre-line rounded-xl bg-canvas p-3 text-sm leading-6 text-ink ring-1 ring-line">
              {d.customer_message}
            </p>
            <p className="mt-3 text-xs text-muted">
              Created {formatTime(d.created_at)} ·{" "}
              <Link href={`/app/ask?trace=${d.trace_id}`} className="font-mono underline decoration-line underline-offset-2 hover:text-ink">
                {d.trace_id}
              </Link>
            </p>
          </div>
          <div>
            <p className="eyebrow text-[10px]">{d.status === "approved" ? "Approved text" : "Draft reply"}</p>
            <textarea
              value={text}
              onChange={(e) => setText(e.target.value)}
              rows={8}
              disabled={d.status !== "pending_review" || !!msg}
              aria-label="Draft reply"
              className="field mt-2 leading-6 disabled:bg-canvas"
            />
            {d.status === "pending_review" && !msg ? (
              <div className="mt-3 flex flex-wrap items-center gap-2">
                <button onClick={() => review(true)} disabled={busy} className="btn-primary btn-sm">
                  <Check className="h-4 w-4" /> Approve and copy
                </button>
                <button onClick={() => review(false)} disabled={busy} className="btn-secondary btn-sm">
                  <X className="h-4 w-4" /> Reject
                </button>
                <span className="text-xs text-body">A person approves, then sends from the helpdesk.</span>
              </div>
            ) : (
              <p className="mt-3 text-xs text-body">
                {msg ??
                  (d.status === "approved"
                    ? `Approved by ${d.reviewed_by}${d.reviewed_at ? ` on ${formatTime(d.reviewed_at)}` : ""}. Sent by a person from the helpdesk.`
                    : `Rejected by ${d.reviewed_by}. Nothing was sent.`)}
              </p>
            )}
          </div>
        </div>
      )}
    </li>
  );
}

export default function DraftsPage() {
  const { refreshDrafts } = useApp();
  const [tab, setTab] = useState<(typeof TABS)[number]["key"]>("pending_review");
  const [rows, setRows] = useState<DraftRow[] | null>(null);
  const [counts, setCounts] = useState<Record<string, number>>({});

  const load = useCallback((countsOnly = false) => {
    api<DraftRow[]>("/api/drafts")
      .then((all) => {
        const c: Record<string, number> = { all: all.length };
        for (const d of all) c[d.status] = (c[d.status] ?? 0) + 1;
        setCounts(c);
        if (!countsOnly) setRows(all);
      })
      .catch(() => setRows((r) => r ?? []));
  }, []);
  useEffect(() => load(), [load]);

  const shown = rows === null ? null : tab === "all" ? rows : rows.filter((d) => d.status === tab);

  return (
    <>
      <PageHeader
        title="Drafts"
        description="Replies the copilot drafted from customer messages. Nothing leaves until an agent approves it, and even then a person sends it from the helpdesk."
        action={
          <Link href="/app/ask" className="btn-primary btn-sm">
            <MessageSquareText className="h-4 w-4" /> Draft a reply
          </Link>
        }
      />
      <div className="mb-5 inline-flex flex-wrap rounded-full border border-line bg-white p-1 text-[13px] shadow-soft">
        {TABS.map((t) => (
          <button
            key={t.key}
            type="button"
            onClick={() => {
              setTab(t.key);
              load();
            }}
            className={`flex items-center gap-1.5 rounded-full px-3.5 py-1.5 transition ${
              tab === t.key ? "bg-navy font-medium text-white" : "text-body hover:text-ink"
            }`}
          >
            {t.label}
            <span className={`font-mono text-[11px] ${tab === t.key ? "text-white/70" : "text-muted"}`}>{counts[t.key] ?? 0}</span>
          </button>
        ))}
      </div>
      {shown === null ? (
        <div className="card">
          <SkeletonRows rows={4} cols={3} />
        </div>
      ) : shown.length === 0 ? (
        <div className="card">
          <EmptyState icon={Inbox}>
            {tab === "pending_review"
              ? "No drafts waiting. Use Ask, then Draft a reply, to create one."
              : "No drafts in this list yet."}
          </EmptyState>
        </div>
      ) : (
        <ul className="space-y-3">
          {shown.map((d) => (
            <DraftCard
              key={d.draft_id}
              d={d}
              onDone={() => {
                refreshDrafts();
                load(true);
              }}
            />
          ))}
        </ul>
      )}
    </>
  );
}
