"use client";

import { useEffect, useState } from "react";
import { api, formatTime } from "@/lib/api";
import type { AuditEntry } from "@/lib/types";

const ACTION_STYLE: Record<string, string> = {
  ask: "bg-zinc-100 text-zinc-700",
  draft_requested: "bg-zinc-100 text-zinc-700",
  draft_approved: "bg-accent-100 text-accent-700",
  draft_rejected: "bg-zinc-200 text-zinc-700",
  escalated_to_tier2: "bg-amber-100 text-amber-800",
  reindex: "bg-zinc-100 text-zinc-700",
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
  const [rows, setRows] = useState<AuditEntry[]>([]);
  useEffect(() => {
    api<AuditEntry[]>("/api/audit").then(setRows);
  }, []);
  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold">Audit log</h1>
        <p className="text-sm text-zinc-600">
          Every question, guard decision, draft review, escalation and re-index, with who did it. Stored in SQLite next to the index.
        </p>
      </div>
      <div className="overflow-x-auto rounded-lg border border-zinc-200 bg-white">
        <table className="w-full text-sm">
          <thead className="border-b border-zinc-200 text-left text-xs text-zinc-500">
            <tr>
              <th className="px-4 py-2 font-normal">Time</th>
              <th className="px-4 py-2 font-normal">Actor</th>
              <th className="px-4 py-2 font-normal">Action</th>
              <th className="px-4 py-2 font-normal">Target</th>
              <th className="px-4 py-2 font-normal">Detail</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.id} className="border-b border-zinc-100 align-top last:border-0">
                <td className="whitespace-nowrap px-4 py-2 text-xs text-zinc-600">{formatTime(r.ts)}</td>
                <td className="whitespace-nowrap px-4 py-2">{r.actor}</td>
                <td className="px-4 py-2">
                  <span className={`whitespace-nowrap rounded px-2 py-0.5 text-xs ${ACTION_STYLE[r.action] ?? "bg-zinc-100"}`}>
                    {r.action.replaceAll("_", " ")}
                  </span>
                </td>
                <td className="px-4 py-2 font-mono text-[11px] text-zinc-500">{r.target ?? "-"}</td>
                <td className="px-4 py-2 text-xs text-zinc-700">{summary(r)}</td>
              </tr>
            ))}
            {rows.length === 0 && (
              <tr>
                <td colSpan={5} className="px-4 py-6 text-center text-sm text-zinc-500">
                  No activity yet. Ask a question to create the first entry.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
