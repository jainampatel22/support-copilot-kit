"use client";

import { useState } from "react";
import { Check, Copy } from "lucide-react";

export interface CodeTab {
  label: string;
  lines: { text: string; kind?: "cmd" | "out" | "note" }[];
}

export default function CodeTabs({ tabs }: { tabs: CodeTab[] }) {
  const [active, setActive] = useState(0);
  const [copied, setCopied] = useState(false);
  const tab = tabs[active];

  async function copy() {
    const text = tab.lines
      .filter((l) => (l.kind ?? "cmd") === "cmd")
      .map((l) => l.text)
      .join("\n");
    await navigator.clipboard?.writeText(text).catch(() => undefined);
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  }

  return (
    <div className="overflow-hidden rounded-2xl border border-line bg-white shadow-soft">
      <div className="flex items-center border-b border-line bg-[#fafbfc]">
        <div role="tablist" className="flex">
          {tabs.map((t, i) => (
            <button
              key={t.label}
              role="tab"
              aria-selected={i === active}
              onClick={() => setActive(i)}
              className={`relative px-5 py-3 text-[13px] transition ${
                i === active ? "bg-white font-medium text-ink" : "text-body hover:text-ink"
              }`}
            >
              {t.label}
              {i === active && <span className="absolute inset-x-0 top-0 h-0.5 bg-gradient-to-r from-amber to-sky" />}
            </button>
          ))}
        </div>
        <button onClick={copy} className="ml-auto mr-3 flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-xs text-body hover:bg-white hover:text-ink">
          {copied ? <Check className="h-3.5 w-3.5 text-emerald-600" /> : <Copy className="h-3.5 w-3.5" />}
          {copied ? "Copied" : "Copy"}
        </button>
      </div>
      <pre className="overflow-x-auto px-6 py-5 font-mono text-[13px] leading-7">
        {tab.lines.map((l, i) => (
          <div key={i} className={l.kind === "out" ? "text-muted" : l.kind === "note" ? "text-sky-ink" : "text-ink"}>
            {(l.kind ?? "cmd") === "cmd" && <span className="select-none text-amber-ink">$ </span>}
            {l.text || "\u00a0"}
          </div>
        ))}
      </pre>
    </div>
  );
}
