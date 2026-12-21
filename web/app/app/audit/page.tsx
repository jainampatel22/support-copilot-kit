"use client";

import { useEffect, useState } from "react";
import { RefreshCw, ScrollText } from "lucide-react";
import PageHeader from "@/components/app/PageHeader";
import { EmptyState, SkeletonRows } from "@/components/app/States";
import { api, formatTime } from "@/lib/api";
import type { AuditEntry } from "@/lib/types";

const ACTION_STYLE: Record<string, string> = {
  ask: "pill-neutral",
  draft_requested: "pill-info",
  draft_approved: "pill-ok",
  draft_rejected: "pill-bad",
  escalated_to_tier2: "pill-warn",
  reindex: "pill-neutral",
};

function summary(e: AuditEntry): string {
  const d = e.detail as Record<string, unknown>;
  switch (e.action) {
    case "ask":
    case "draft_requested":
      return `${d.decision}, confidence ${d.confidence}${(d.cited as string[])?.length ? `, cited ${(d.cited as string[]).join(", ")}` : ""}`;
    case "draft_approved":
      return `approved${d.edited ? " after edits" : " as drafted"}, sent by a human from the helpdesk`;
    case "draft_rejected":
      return "rejected, nothing sent";
    case "escalated_to_tier2":
      return `${d.escalation_id}: ${d.query}${d.note ? ` (note: ${d.note})` : ""}`;
    case "reindex":
      return `${d.added} added, ${d.updated} updated, ${d.unchanged} unchanged, ${d.removed} removed`;
    default:
      return JSON.stringify(d);
  }
}

export default function AuditPage() {
  const [rows, setRows] = useState<AuditEntry[] | null>(null);
  const load = () => api<AuditEntry[]>("/api/audit").then(setRows).catch(() => setRows([]));
  useEffect(() => {
    load();
  }, []);
  return (
    <>
      <PageHeader
        title="Audit log"
        description="Every question, guard decision, draft review, escalation and re-index, with who did it. Stored in SQLite next to the index."
        action={
          <button onClick={load} className="btn-secondary btn-sm">
            <RefreshCw className="h-4 w-4" /> Refresh
          </button>
        }
      />
      <div className="card overflow-hidden">
        {rows === null ? (
          <SkeletonRows rows={8} cols={5} />
        ) : rows.length === 0 ? (
          <EmptyState icon={ScrollText}>No activity yet. Ask a question to create the first entry.</EmptyState>
        ) : (
          <div className="max-h-[720px] overflow-auto">
            <table className="w-full text-sm">
              <thead className="sticky top-0 z-10 bg-white/95 text-left text-xs text-muted backdrop-blur">
                <tr className="border-b border-line">
                  <th className="px-5 py-2.5 font-normal">Time</th>
                  <th className="px-5 py-2.5 font-normal">Actor</th>
                  <th className="px-5 py-2.5 font-normal">Action</th>
                  <th className="px-5 py-2.5 font-normal">Target</th>
                  <th className="px-5 py-2.5 font-normal">Detail</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((r) => (
                  <tr key={r.id} className="border-b border-line align-top transition last:border-0 hover:bg-canvas">
                    <td className="whitespace-nowrap px-5 py-2.5 font-mono text-xs text-body">{formatTime(r.ts)}</td>
                    <td className="whitespace-nowrap px-5 py-2.5 text-ink">{r.actor}</td>
                    <td className="px-5 py-2.5">
                      <span className={`pill ${ACTION_STYLE[r.action] ?? "pill-neutral"}`}>{r.action.replaceAll("_", " ")}</span>
                    </td>
                    <td className="px-5 py-2.5 font-mono text-[11px] text-muted">{r.target ?? "-"}</td>
                    <td className="px-5 py-2.5 text-xs leading-5 text-body">{summary(r)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </>
  );
}
