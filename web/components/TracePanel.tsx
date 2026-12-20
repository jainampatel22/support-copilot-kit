"use client";

import { SOURCE_LABEL } from "@/lib/api";
import type { AskResult } from "@/lib/types";

function Row({ k, v }: { k: string; v: React.ReactNode }) {
  return (
    <div className="flex justify-between gap-4 py-1 text-xs">
      <span className="text-zinc-500">{k}</span>
      <span className="text-right font-mono text-zinc-800">{v}</span>
    </div>
  );
}

export default function TracePanel({ result }: { result: AskResult }) {
  const t = result.trace;
  const g = t.guard;
  const cited = new Set(result.citations.map((c) => c.chunk_id));
  const redacted = Object.entries(t.query_redactions).filter(([, n]) => n > 0);
  return (
    <div className="rounded-lg border border-zinc-200 bg-white text-sm">
      <div className="flex items-center justify-between border-b border-zinc-100 px-4 py-3">
        <h3 className="font-medium">Trace</h3>
        <span className="font-mono text-[11px] text-zinc-500">{result.trace_id}</span>
      </div>

      <section className="border-b border-zinc-100 px-4 py-3">
        <h4 className="mb-1 text-xs font-semibold uppercase tracking-wide text-zinc-500">Query</h4>
        <p className="rounded bg-zinc-50 px-2 py-1.5 font-mono text-xs text-zinc-800">{t.query}</p>
        {redacted.length > 0 && (
          <p className="mt-1 text-xs text-zinc-500">
            Redacted before search and logging: {redacted.map(([k, n]) => `${n} ${k}`).join(", ")}
          </p>
        )}
      </section>

      <section className="border-b border-zinc-100 px-4 py-3">
        <h4 className="mb-1 text-xs font-semibold uppercase tracking-wide text-zinc-500">Guard decision</h4>
        <div className="mb-2 flex items-center gap-2">
          <span
            className={`rounded px-2 py-0.5 text-xs font-medium ${
              result.decision === "answered" ? "bg-accent-100 text-accent-700" : "bg-amber-100 text-amber-800"
            }`}
          >
            {result.decision === "answered" ? "Answer" : result.decision === "declined" ? "Decline" : "Escalate"}
          </span>
          {g.bypassed && <span className="rounded bg-red-50 px-2 py-0.5 text-xs text-red-700">guard bypassed</span>}
        </div>
        <Row k="Term coverage" v={`${(g.coverage * 100).toFixed(0)}% (min ${(g.thresholds.min_coverage * 100).toFixed(0)}%)`} />
        <Row k="Best BM25" v={`${g.top_bm25} (min ${g.thresholds.min_top_bm25})`} />
        <Row k="Confidence" v={`${Math.round(result.confidence * 100)}% (${result.confidence_label})`} />
        {g.missing_terms.length > 0 && <Row k="Missing terms" v={g.missing_terms.join(", ")} />}
        <ul className="mt-1 list-disc pl-4 text-xs text-zinc-600">
          {g.reasons.map((r) => (
            <li key={r}>{r}</li>
          ))}
        </ul>
        {t.composition.faithfulness && (
          <Row
            k="Faithfulness check"
            v={`${t.composition.faithfulness.supported}/${t.composition.faithfulness.claims} claims supported`}
          />
        )}
        {t.composition.method && <Row k="Composer" v={t.composition.method} />}
      </section>

      <section className="border-b border-zinc-100 px-4 py-3">
        <h4 className="mb-2 text-xs font-semibold uppercase tracking-wide text-zinc-500">Retrieved chunks</h4>
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead className="text-left text-zinc-500">
              <tr>
                <th className="py-1 pr-2 font-normal">#</th>
                <th className="py-1 pr-2 font-normal">Chunk</th>
                <th className="py-1 pr-2 text-right font-normal">BM25</th>
                <th className="py-1 pr-2 text-right font-normal">Vector</th>
                <th className="py-1 text-right font-normal">Fused</th>
              </tr>
            </thead>
            <tbody>
              {t.retrieved.map((h, i) => (
                <tr key={h.chunk_id} className="border-t border-zinc-100 align-top">
                  <td className="py-1.5 pr-2 text-zinc-500">{i + 1}</td>
                  <td className="py-1.5 pr-2">
                    <div className="font-medium text-zinc-800">
                      {h.title}
                      {cited.has(h.chunk_id) && (
                        <span className="ml-1 rounded bg-accent-100 px-1 text-[10px] text-accent-700">cited</span>
                      )}
                    </div>
                    <div className="text-zinc-500">
                      {SOURCE_LABEL[h.source_type]} / {h.section || "Overview"}
                    </div>
                  </td>
                  <td className="py-1.5 pr-2 text-right font-mono">
                    {h.bm25.toFixed(2)}
                    <div className="text-zinc-400">#{h.bm25_rank ?? "-"}</div>
                  </td>
                  <td className="py-1.5 pr-2 text-right font-mono">
                    {h.vector.toFixed(3)}
                    <div className="text-zinc-400">#{h.vector_rank ?? "-"}</div>
                  </td>
                  <td className="py-1.5 text-right font-mono">{h.fused.toFixed(4)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="px-4 py-3">
        <h4 className="mb-1 text-xs font-semibold uppercase tracking-wide text-zinc-500">Tool calls and latency</h4>
        {t.steps.map((s) => (
          <Row key={s.tool} k={s.tool} v={`${s.ms.toFixed(1)} ms`} />
        ))}
        <div className="mt-1 border-t border-zinc-100 pt-1">
          <Row k="Total" v={`${t.latency_ms.total.toFixed(1)} ms`} />
        </div>
      </section>
    </div>
  );
}
