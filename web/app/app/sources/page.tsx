"use client";

import { useEffect, useMemo, useState } from "react";
import { api, formatTime, SOURCE_LABEL } from "@/lib/api";
import type { SourceDoc } from "@/lib/types";

interface Stats {
  added: number;
  updated: number;
  unchanged: number;
  removed: number;
  chunks_written: number;
  reembedded: number;
  redactions: Record<string, number>;
  seconds: number;
}

export default function SourcesPage() {
  const [docs, setDocs] = useState<SourceDoc[]>([]);
  const [stats, setStats] = useState<Stats | null>(null);
  const [busy, setBusy] = useState(false);
  const [filter, setFilter] = useState<string>("all");

  const load = () => api<SourceDoc[]>("/api/sources").then(setDocs);
  useEffect(() => {
    load();
  }, []);

  async function reindex() {
    setBusy(true);
    try {
      setStats(await api<Stats>("/api/reindex", { method: "POST" }));
      await load();
    } finally {
      setBusy(false);
    }
  }

  const counts = useMemo(() => {
    const c: Record<string, { docs: number; chunks: number; redactions: number }> = {};
    for (const d of docs) {
      c[d.source_type] ??= { docs: 0, chunks: 0, redactions: 0 };
      c[d.source_type].docs += 1;
      c[d.source_type].chunks += d.chunks;
      c[d.source_type].redactions += Object.values(d.redactions).reduce((a, b) => a + b, 0);
    }
    return c;
  }, [docs]);

  const shown = filter === "all" ? docs : docs.filter((d) => d.source_type === filter);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-lg font-semibold">Indexed sources</h1>
          <p className="text-sm text-zinc-600">
            Markdown help centre, a sitemap crawl of the docs site and a CSV export of resolved tickets. PII is redacted before indexing.
          </p>
        </div>
        <button
          onClick={reindex}
          disabled={busy}
          className="rounded-md bg-accent-600 px-4 py-1.5 text-sm font-medium text-white hover:bg-accent-700 disabled:opacity-50"
        >
          {busy ? "Re-indexing" : "Re-index now"}
        </button>
      </div>

      {stats && (
        <div className="rounded-lg border border-accent-100 bg-accent-50 p-3 text-sm text-accent-700">
          Incremental re-index in {stats.seconds}s: {stats.added} added, {stats.updated} updated, {stats.unchanged} unchanged,{" "}
          {stats.removed} removed, {stats.chunks_written} chunks written.
        </div>
      )}

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {Object.entries(counts).map(([type, c]) => (
          <button
            key={type}
            onClick={() => setFilter(filter === type ? "all" : type)}
            className={`rounded-lg border bg-white p-4 text-left ${filter === type ? "border-accent-600" : "border-zinc-200"}`}
          >
            <div className="text-xs text-zinc-500">{SOURCE_LABEL[type] ?? type}</div>
            <div className="mt-1 text-2xl font-semibold">{c.docs}</div>
            <div className="text-xs text-zinc-500">
              {c.chunks} chunks, {c.redactions} PII redactions
            </div>
          </button>
        ))}
      </div>

      <div className="overflow-x-auto rounded-lg border border-zinc-200 bg-white">
        <table className="w-full text-sm">
          <thead className="border-b border-zinc-200 text-left text-xs text-zinc-500">
            <tr>
              <th className="px-4 py-2 font-normal">Document</th>
              <th className="px-4 py-2 font-normal">Type</th>
              <th className="px-4 py-2 text-right font-normal">Chunks</th>
              <th className="px-4 py-2 font-normal">Redactions</th>
              <th className="px-4 py-2 font-normal">Source updated</th>
              <th className="px-4 py-2 font-normal">Indexed</th>
            </tr>
          </thead>
          <tbody>
            {shown.map((d) => {
              const red = Object.entries(d.redactions).filter(([, n]) => n > 0);
              return (
                <tr key={d.doc_id} className="border-b border-zinc-100 last:border-0">
                  <td className="px-4 py-2">
                    <div className="font-medium">{d.title}</div>
                    <div className="font-mono text-[11px] text-zinc-500">{d.doc_id}</div>
                  </td>
                  <td className="px-4 py-2 text-zinc-600">{SOURCE_LABEL[d.source_type]}</td>
                  <td className="px-4 py-2 text-right font-mono">{d.chunks}</td>
                  <td className="px-4 py-2 text-xs text-zinc-600">
                    {red.length ? red.map(([k, n]) => `${n} ${k}`).join(", ") : "-"}
                  </td>
                  <td className="px-4 py-2 text-xs text-zinc-600">{d.updated || "-"}</td>
                  <td className="px-4 py-2 text-xs text-zinc-600">{formatTime(d.indexed_at)}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
