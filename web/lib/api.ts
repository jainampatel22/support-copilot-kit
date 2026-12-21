export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, {
    ...init,
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
    cache: "no-store",
  });
  if (!res.ok) {
    const body = await res.text();
    throw new Error(`${res.status}: ${body.slice(0, 200)}`);
  }
  return res.json() as Promise<T>;
}

export const SOURCE_LABEL: Record<string, string> = {
  help_centre: "Help centre",
  release_notes: "Release notes",
  guide: "Docs guide",
  ticket: "Resolved ticket",
  runbook: "Internal runbook",
};

export function formatTime(ts: number): string {
  return new Date(ts * 1000).toLocaleString("en-GB", {
    day: "2-digit",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  });
}

export function timeAgo(ts: number): string {
  const s = Math.max(0, Date.now() / 1000 - ts);
  if (s < 60) return "just now";
  if (s < 3600) return `${Math.floor(s / 60)} min ago`;
  if (s < 86400) return `${Math.floor(s / 3600)} h ago`;
  return `${Math.floor(s / 86400)} d ago`;
}

export const DECISION_PILL: Record<string, { label: string; cls: string }> = {
  answered: { label: "Answered", cls: "pill-ok" },
  escalate: { label: "Escalate", cls: "pill-warn" },
  declined: { label: "Declined", cls: "pill-bad" },
};
