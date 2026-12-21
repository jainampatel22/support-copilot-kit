"use client";

import { useEffect, useMemo, useState } from "react";
import { Check, FileCode2, FileSpreadsheet, FileText, Globe, RefreshCw } from "lucide-react";
import PageHeader from "@/components/app/PageHeader";
import { EmptyState, SkeletonRows } from "@/components/app/States";
import { useApp } from "@/components/app/AppContext";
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

const CONNECTORS = [
  {
    key: "markdown",
    name: "Markdown folder",
    detail: "help-centre/*.md",
    icon: FileText,
    types: ["help_centre"],
  },
  {
    key: "sitemap",
    name: "Sitemap crawl",
    detail: "docs-site/sitemap.xml, HTML pages",
    icon: Globe,
    types: ["release_notes", "guide"],
  },
  {
    key: "csv",
    name: "Ticket CSV export",
    detail: "tickets.csv, resolved only, contact columns dropped",
    icon: FileSpreadsheet,
    types: ["ticket"],
  },
];

export default function SourcesPage() {
  const { agent } = useApp();
  const [docs, setDocs] = useState<SourceDoc[] | null>(null);
  const [stats, setStats] = useState<Stats | null>(null);
  const [busy, setBusy] = useState(false);
  const [filter, setFilter] = useState<string>("all");

  const load = () => api<SourceDoc[]>("/api/sources").then(setDocs).catch(() => setDocs([]));
  useEffect(() => {
    load();
  }, []);

  async function reindex() {
    setBusy(true);
    try {
      setStats(await api<Stats>(`/api/reindex?agent_name=${encodeURIComponent(agent)}`, { method: "POST" }));
      await load();
    } finally {
      setBusy(false);
    }
  }

  const counts = useMemo(() => {
    const c: Record<string, { docs: number; chunks: number; redactions: number; last: number }> = {};
    for (const d of docs ?? []) {
      c[d.source_type] ??= { docs: 0, chunks: 0, redactions: 0, last: 0 };
      c[d.source_type].docs += 1;
      c[d.source_type].chunks += d.chunks;
      c[d.source_type].redactions += Object.values(d.redactions).reduce((a, b) => a + b, 0);
      c[d.source_type].last = Math.max(c[d.source_type].last, d.indexed_at);
    }
    return c;
  }, [docs]);

  const shown = docs === null ? null : filter === "all" ? docs : docs.filter((d) => d.source_type === filter);

  return (
    <>
      <PageHeader
        title="Sources"
        description="Three connectors feed one index. Personal data is redacted before anything is chunked, embedded or stored. Re-index only touches documents whose content hash changed."
        action={
          <button onClick={reindex} disabled={busy} className="btn-primary btn-sm">
            <RefreshCw className={`h-4 w-4 ${busy ? "animate-spin" : ""}`} />
            {busy ? "Re-indexing" : "Re-index now"}
          </button>
        }
      />

      {stats && (
        <div className="card mb-6 flex flex-wrap items-center gap-x-6 gap-y-2 border-sky/40 bg-sky-soft/60 px-5 py-3 text-sm text-ink">
          <span className="flex items-center gap-2 font-medium">
            <Check className="h-4 w-4 text-emerald-600" /> Incremental re-index in {stats.seconds}s
          </span>
          {(["added", "updated", "unchanged", "removed", "chunks_written"] as const).map((k) => (
            <span key={k} className="text-body">
              <span className="font-mono text-ink">{stats[k]}</span> {k.replace("_", " ")}
            </span>
          ))}
        </div>
      )}

      <section className="grid gap-4 md:grid-cols-3">
        {CONNECTORS.map((c) => {
          const agg = c.types.reduce(
            (a, t) => ({
              docs: a.docs + (counts[t]?.docs ?? 0),
              chunks: a.chunks + (counts[t]?.chunks ?? 0),
              red: a.red + (counts[t]?.redactions ?? 0),
              last: Math.max(a.last, counts[t]?.last ?? 0),
            }),
            { docs: 0, chunks: 0, red: 0, last: 0 },
          );
          const Icon = c.icon;
          return (
            <div key={c.key} className="card p-5">
              <div className="flex items-start justify-between">
                <span className="grid h-9 w-9 place-items-center rounded-xl bg-canvas ring-1 ring-line">
                  <Icon className="h-4 w-4 text-ink" strokeWidth={1.75} />
                </span>
                {docs === null ? (
                  <span className="skeleton h-5 w-16" />
                ) : agg.docs ? (
                  <span className="pill pill-ok">Indexed</span>
                ) : (
                  <span className="pill pill-neutral">Empty</span>
                )}
              </div>
              <h2 className="mt-4 text-[15px] font-medium">{c.name}</h2>
              <p className="mt-0.5 font-mono text-[11px] text-muted">{c.detail}</p>
              <dl className="mt-4 grid grid-cols-3 gap-2 border-t border-line pt-4 text-center">
                {[
                  ["docs", agg.docs],
                  ["chunks", agg.chunks],
                  ["redacted", agg.red],
                ].map(([k, v]) => (
                  <div key={k as string}>
                    <dt className="text-[11px] text-muted">{k}</dt>
                    <dd className="font-mono text-lg text-ink">{docs === null ? "-" : v}</dd>
                  </div>
                ))}
              </dl>
              {agg.last > 0 && <p className="mt-3 text-[11px] text-muted">Last indexed {formatTime(agg.last)}</p>}
            </div>
          );
        })}
      </section>

      <section className="card mt-6 overflow-hidden">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line px-5 py-4">
          <h2 className="text-[15px] font-medium">Documents</h2>
          <div className="flex flex-wrap gap-1.5">
            {["all", ...Object.keys(counts)].map((t) => (
              <button
                key={t}
                onClick={() => setFilter(t)}
                className={`rounded-full border px-3 py-1 text-xs transition ${
                  filter === t ? "border-sky bg-sky-soft text-sky-ink" : "border-line text-body hover:text-ink"
                }`}
              >
                {t === "all" ? `All ${docs?.length ?? ""}` : `${SOURCE_LABEL[t] ?? t} ${counts[t].docs}`}
              </button>
            ))}
          </div>
        </div>
        {shown === null ? (
          <SkeletonRows rows={8} cols={5} />
        ) : shown.length === 0 ? (
          <EmptyState icon={FileCode2}>Nothing indexed yet. Click Re-index now to read the source folders.</EmptyState>
        ) : (
          <div className="max-h-[640px] overflow-auto">
            <table className="w-full text-sm">
              <thead className="sticky top-0 z-10 bg-white/95 text-left text-xs text-muted backdrop-blur">
                <tr className="border-b border-line">
                  <th className="px-5 py-2.5 font-normal">Document</th>
                  <th className="px-5 py-2.5 font-normal">Type</th>
                  <th className="px-5 py-2.5 text-right font-normal">Chunks</th>
                  <th className="px-5 py-2.5 font-normal">Redactions</th>
                  <th className="px-5 py-2.5 font-normal">Source updated</th>
                  <th className="px-5 py-2.5 font-normal">Indexed</th>
                </tr>
              </thead>
              <tbody>
                {shown.map((d) => {
                  const red = Object.entries(d.redactions).filter(([, n]) => n > 0);
                  return (
                    <tr key={d.doc_id} className="border-b border-line transition last:border-0 hover:bg-canvas">
                      <td className="px-5 py-2.5">
                        <div className="text-ink">{d.title}</div>
                        <div className="font-mono text-[11px] text-muted">{d.doc_id}</div>
                      </td>
                      <td className="px-5 py-2.5 text-body">{SOURCE_LABEL[d.source_type]}</td>
                      <td className="px-5 py-2.5 text-right font-mono text-ink">{d.chunks}</td>
                      <td className="px-5 py-2.5">
                        {red.length ? (
                          <span className="pill pill-warn">{red.map(([k, n]) => `${n} ${k}`).join(", ")}</span>
                        ) : (
                          <span className="text-xs text-muted">none</span>
                        )}
                      </td>
                      <td className="px-5 py-2.5 font-mono text-xs text-body">{d.updated || "-"}</td>
                      <td className="whitespace-nowrap px-5 py-2.5 text-xs text-body">{formatTime(d.indexed_at)}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </>
  );
}
