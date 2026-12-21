"use client";

import { Info } from "lucide-react";
import { useApp } from "./AppContext";

/** Shown on the hosted demo only: each serverless instance keeps its data in /tmp. */
export default function PublicDemoNote() {
  const { health } = useApp();
  if (!health?.public_demo) return null;
  return (
    <div className="mb-6 flex items-start gap-2 rounded-xl border border-line bg-white/80 px-4 py-2.5 text-[13px] text-body">
      <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-sky-ink" />
      <span>
        <span className="font-medium text-ink">Public demo: data resets when the server restarts.</span> Your own questions,
        drafts and approvals follow you in this browser tab. Answers are written by{" "}
        {health.llm.mode === "live" ? `a live model (${health.llm.model}) with a demo fallback` : "the offline demo composer"}.
      </span>
    </div>
  );
}
