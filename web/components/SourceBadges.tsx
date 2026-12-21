import { Lock } from "lucide-react";
import type { Visibility } from "@/lib/types";

/** "Internal" marks evidence an agent may read but a customer draft may never quote. */
export function VisibilityBadge({ visibility }: { visibility: Visibility }) {
  if (visibility !== "internal") return null;
  return (
    <span className="inline-flex items-center gap-1 rounded-full bg-red-50 px-2 py-0.5 text-[10px] font-medium text-red-700 ring-1 ring-red-100">
      <Lock className="h-2.5 w-2.5" /> Internal
    </span>
  );
}

export function UpdatedBadge({ date }: { date: string }) {
  return (
    <span className="rounded-full bg-canvas px-2 py-0.5 font-mono text-[10px] text-body ring-1 ring-line">
      Updated {date || "unknown"}
    </span>
  );
}
