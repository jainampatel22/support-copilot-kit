"use client";

import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { DraftRow, Health } from "@/lib/types";

interface AppState {
  agent: string;
  setAgent: (name: string) => void;
  health: Health | null;
  healthError: boolean;
  pendingDrafts: number | null;
  refreshDrafts: () => void;
}

const Ctx = createContext<AppState | null>(null);
export const DEFAULT_AGENT = "Priya (Tier 1)";

export function AppProvider({ children }: { children: React.ReactNode }) {
  const [agent, setAgentState] = useState(DEFAULT_AGENT);
  const [health, setHealth] = useState<Health | null>(null);
  const [healthError, setHealthError] = useState(false);
  const [pendingDrafts, setPending] = useState<number | null>(null);

  useEffect(() => {
    const saved = localStorage.getItem("agent-name");
    if (saved) setAgentState(saved);
    api<Health>("/api/health")
      .then(setHealth)
      .catch(() => setHealthError(true));
  }, []);

  const refreshDrafts = useCallback(() => {
    api<DraftRow[]>("/api/drafts?status=pending_review")
      .then((d) => setPending(d.length))
      .catch(() => setPending(null));
  }, []);
  useEffect(refreshDrafts, [refreshDrafts]);

  const setAgent = (name: string) => {
    setAgentState(name);
    localStorage.setItem("agent-name", name);
  };

  return (
    <Ctx.Provider value={{ agent, setAgent, health, healthError, pendingDrafts, refreshDrafts }}>{children}</Ctx.Provider>
  );
}

export function useApp(): AppState {
  const v = useContext(Ctx);
  if (!v) throw new Error("useApp must be used inside AppProvider");
  return v;
}
