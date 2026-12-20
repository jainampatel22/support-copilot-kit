"use client";

import { SOURCE_LABEL } from "@/lib/api";
import type { Citation } from "@/lib/types";

function highlight(text: string, claim: string) {
  const clean = claim.replace(/^[^:]{1,40}:\s(?=[A-Z])/, "").trim(); // drop "Section: " prefix added for pronouns
  const idx = clean ? text.indexOf(clean) : -1;
  if (idx < 0) return <>{text}</>;
  return (
    <>
      {text.slice(0, idx)}
      <mark className="rounded bg-accent-100 px-0.5 text-zinc-900">{clean}</mark>
      {text.slice(idx + clean.length)}
    </>
  );
}

export default function PassagePanel({ citation, claim }: { citation: Citation | null; claim: string }) {
  if (!citation) {
    return (
      <div className="rounded-lg border border-dashed border-zinc-300 bg-white p-4 text-sm text-zinc-500">
        Click a citation number in the answer to see the exact source passage.
      </div>
    );
  }
  return (
    <div className="rounded-lg border border-zinc-200 bg-white">
      <div className="border-b border-zinc-100 px-4 py-3">
        <div className="flex items-center gap-2 text-xs text-zinc-500">
          <span className="rounded bg-accent-600 px-1.5 py-0.5 font-semibold text-white">{citation.n}</span>
          <span>{SOURCE_LABEL[citation.source_type] ?? citation.source_type}</span>
          {citation.updated && <span>updated {citation.updated}</span>}
        </div>
        <h3 className="mt-1 font-medium">{citation.title}</h3>
        <p className="text-sm text-zinc-500">{citation.section || "Overview"}</p>
      </div>
      <div className="whitespace-pre-line px-4 py-3 text-sm leading-6 text-zinc-700">{highlight(citation.text, claim)}</div>
      <div className="border-t border-zinc-100 px-4 py-2 font-mono text-[11px] text-zinc-500">
        {citation.chunk_id} | {citation.url}
      </div>
    </div>
  );
}
