import type { Writer } from "@/lib/types";

/** Who wrote this answer: the extractive composer (demo), a model (live: <model>), or the extractive
 * composer because the model call was refused or failed a check (demo fallback, with the reason). */
export default function WriterBadge({ writer }: { writer?: Writer }) {
  if (!writer || writer.mode === "none") return null;
  if (writer.mode === "live")
    return (
      <span className="pill pill-info" data-testid="writer-badge">
        written by: live: {writer.model}
      </span>
    );
  if (writer.mode === "fallback")
    return (
      <span className="pill pill-warn" data-testid="writer-badge" title={writer.reason}>
        written by: demo fallback ({writer.reason})
      </span>
    );
  return (
    <span className="pill pill-neutral" data-testid="writer-badge">
      written by: demo (extractive)
    </span>
  );
}
