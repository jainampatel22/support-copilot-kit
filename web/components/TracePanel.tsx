"use client";

import { SOURCE_LABEL } from "@/lib/api";
import { VisibilityBadge } from "@/components/SourceBadges";
import type { AskResult } from "@/lib/types";

function Row({ k, v }: { k: string; v: React.ReactNode }) {
  return (
    <div className="flex justify-between gap-4 py-1 text-xs">
      <span className="text-muted">{k}</span>
      <span className="text-right font-mono text-ink">{v}</span>
    </div>
  );
}

export default function TracePanel({ result }: { result: AskResult }) {
  const t = result.trace;
  const g = t.guard;
  const cited = new Set(result.citations.map((c) => c.chunk_id));
  const redacted = Object.entries(t.query_redactions).filter(([, n]) => n > 0);
  return (
    <div className="card overflow-hidden text-sm">
      <div className="flex items-center justify-between border-b border-line px-5 py-4">
        <h3 className="font-medium text-ink">Trace</h3>
        <span className="font-mono text-[11px] text-muted">{result.trace_id}</span>
      </div>

      <section className="border-b border-line px-5 py-4">
        <h4 className="mb-1 eyebrow text-[10px]">Query</h4>
        <p className="rounded bg-canvas px-2 py-1.5 font-mono text-xs text-ink">{t.query}</p>
        {redacted.length > 0 && (
          <p className="mt-1 text-xs text-muted">
            Redacted before search and logging: {redacted.map(([k, n]) => `${n} ${k}`).join(", ")}
          </p>
        )}
      </section>

      <section className="border-b border-line px-5 py-4">
        <h4 className="mb-1 eyebrow text-[10px]">Guard decision</h4>
        <div className="mb-2 flex items-center gap-2">
          <span
            className={`rounded px-2 py-0.5 text-xs font-medium ${
              result.decision === "answered" ? "bg-accent-100 text-accent-700" : "bg-amber-soft text-amber-ink"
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
        <ul className="mt-1 list-disc pl-4 text-xs text-body">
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
        {t.composition.writer && t.composition.writer.mode !== "none" && (
          <Row
            k="Written by"
            v={
              t.composition.writer.mode === "live"
                ? `live: ${t.composition.writer.model}`
                : t.composition.writer.mode === "fallback"
                  ? `demo fallback: ${t.composition.writer.reason}`
                  : "demo"
            }
          />
        )}
      </section>

      {(t.conflicts?.length ?? 0) > 0 && (
        <section className="border-b border-line px-5 py-4" data-testid="trace-conflicts">
          <h4 className="mb-2 eyebrow text-[10px]">Freshness: sources disagree</h4>
          {t.conflicts.map((c) => (
            <div key={c.loser} className="mb-2 rounded-lg bg-canvas p-2.5 text-xs ring-1 ring-line">
              <p className="text-ink">
                Kept <span className="font-mono">{c.winner}</span> (updated {c.winner_updated})
              </p>
              <p className="text-body">
                Set aside <span className="font-mono">{c.loser}</span> (updated {c.loser_updated || "unknown"}): different{" "}
                {c.unit}
              </p>
            </div>
          ))}
        </section>
      )}

      <section className="border-b border-line px-5 py-4">
        <h4 className="mb-2 eyebrow text-[10px]">Retrieved chunks</h4>
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead className="text-left text-muted">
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
                <tr key={h.chunk_id} className="border-t border-line align-top">
                  <td className="py-1.5 pr-2 text-muted">{i + 1}</td>
                  <td className="py-1.5 pr-2">
                    <div className="font-medium text-ink">
                      {h.title}
                      {cited.has(h.chunk_id) && (
                        <span className="ml-1 rounded bg-accent-100 px-1 text-[10px] text-accent-700">cited</span>
                      )}
                    </div>
                    <div className="text-muted">
                      {SOURCE_LABEL[h.source_type]} / {h.section || "Overview"} · {h.updated || "no date"}
                    </div>
                    <VisibilityBadge visibility={h.visibility} />
                  </td>
                  <td className="py-1.5 pr-2 text-right font-mono">
                    {h.bm25.toFixed(2)}
                    <div className="text-muted">#{h.bm25_rank ?? "-"}</div>
                  </td>
                  <td className="py-1.5 pr-2 text-right font-mono">
                    {h.vector.toFixed(3)}
                    <div className="text-muted">#{h.vector_rank ?? "-"}</div>
                  </td>
                  <td className="py-1.5 text-right font-mono">{h.fused.toFixed(4)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="px-5 py-4">
        <h4 className="mb-1 eyebrow text-[10px]">Tool calls and latency</h4>
        {t.steps.map((s, i) => (
          <Row key={`${s.tool}-${i}`} k={s.input.public_only ? `${s.tool} (public only)` : s.tool} v={`${s.ms.toFixed(1)} ms`} />
        ))}
        <div className="mt-1 border-t border-line pt-1">
          <Row k="Total" v={`${t.latency_ms.total.toFixed(1)} ms`} />
        </div>
      </section>
    </div>
  );
}
