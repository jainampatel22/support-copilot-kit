// Public demo only. Serverless instances do not share a database, so the browser keeps a short journal of
// what it did (questions, drafts, reviews, feedback, escalations) and sends it with each request; an instance
// replays the entries it has not seen, with the same ids and the same checks (api/copilot/app.py).
// The API ignores both headers outside the public demo.
const JOURNAL_KEY = "copilot-demo-journal";
const JOURNALED = [/^POST \/api\/(ask|feedback|escalate)$/, /^POST \/api\/drafts\/[^/]+\/(approve|reject)$/];
type JournalEntry = { id: string; method: string; path: string; body: unknown };

function readJournal(): JournalEntry[] {
  if (typeof window === "undefined") return [];
  try {
    return JSON.parse(window.sessionStorage.getItem(JOURNAL_KEY) ?? "[]");
  } catch {
    return [];
  }
}

function journalHeader(entries: JournalEntry[]): string {
  const bytes = new TextEncoder().encode(JSON.stringify(entries));
  let bin = "";
  bytes.forEach((b) => (bin += String.fromCharCode(b)));
  return btoa(bin).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const method = (init?.method ?? "GET").toUpperCase();
  const journal = readJournal();
  const op = JOURNALED.some((r) => r.test(`${method} ${path}`)) ? { id: crypto.randomUUID(), method, path } : null;
  const extra: Record<string, string> = {};
  let recent = journal;
  while (recent.length && journalHeader(recent).length > 6000) recent = recent.slice(1); // stay under header limits
  if (recent.length) extra["X-Demo-Journal"] = journalHeader(recent);
  if (op) extra["X-Demo-Op"] = op.id;
  const res = await fetch(path, {
    ...init,
    headers: { "Content-Type": "application/json", ...extra, ...(init?.headers ?? {}) },
    cache: "no-store",
  });
  if (!res.ok) {
    const body = await res.text();
    throw new Error(`${res.status}: ${body.slice(0, 200)}`);
  }
  if (op && typeof window !== "undefined") {
    const body = typeof init?.body === "string" ? JSON.parse(init.body) : null;
    window.sessionStorage.setItem(JOURNAL_KEY, JSON.stringify([...journal, { ...op, body }].slice(-20)));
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
