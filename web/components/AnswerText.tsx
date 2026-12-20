"use client";

import type { Citation } from "@/lib/types";

/** Renders "sentence. [1] sentence. [2]" with clickable citation chips. */
export default function AnswerText({
  text,
  citations,
  selected,
  onSelect,
}: {
  text: string;
  citations: Citation[];
  selected: number | null;
  onSelect: (n: number, claim: string) => void;
}) {
  const parts = text.split(/(\[\d+\])/g);
  let lastClaim = "";
  return (
    <p className="leading-7 text-zinc-800">
      {parts.map((part, i) => {
        const m = part.match(/^\[(\d+)\]$/);
        if (!m) {
          if (part.trim()) lastClaim = part.trim();
          return <span key={i}>{part}</span>;
        }
        const n = Number(m[1]);
        const claim = lastClaim;
        const valid = n >= 1 && n <= citations.length;
        return (
          <button
            key={i}
            type="button"
            disabled={!valid}
            onClick={() => onSelect(n, claim)}
            title={valid ? `${citations[n - 1].title} / ${citations[n - 1].section || "Overview"}` : "invalid citation"}
            className={`mx-0.5 inline-flex h-5 min-w-5 -translate-y-0.5 items-center justify-center rounded px-1 align-middle text-[11px] font-semibold ${
              selected === n ? "bg-accent-600 text-white" : "bg-accent-100 text-accent-700 hover:bg-accent-600 hover:text-white"
            }`}
          >
            {n}
          </button>
        );
      })}
    </p>
  );
}
