"use client";

import { SOURCE_LABEL } from "@/lib/api";
import { UpdatedBadge, VisibilityBadge } from "@/components/SourceBadges";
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
      <div className="card border-dashed p-4 text-sm text-muted">
        Click a citation number in the answer to see the exact source passage.
      </div>
    );
  }
  return (
    <div className="card overflow-hidden">
      <div className="border-b border-line px-5 py-4">
        <div className="flex flex-wrap items-center gap-2 text-xs text-muted">
          <span className="rounded bg-accent-600 px-1.5 py-0.5 font-semibold text-white">{citation.n}</span>
          <span>{SOURCE_LABEL[citation.source_type] ?? citation.source_type}</span>
          <UpdatedBadge date={citation.updated} />
          <VisibilityBadge visibility={citation.visibility} />
        </div>
        <h3 className="mt-2 font-medium text-ink">{citation.title}</h3>
        <p className="text-sm text-muted">{citation.section || "Overview"}</p>
      </div>
      <div className="whitespace-pre-line px-5 py-4 text-sm leading-6 text-body">{highlight(citation.text, claim)}</div>
      <div className="border-t border-line px-4 py-2 font-mono text-[11px] text-muted">
        {citation.chunk_id} | {citation.url}
      </div>
    </div>
  );
}
