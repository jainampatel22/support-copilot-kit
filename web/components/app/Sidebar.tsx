"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import {
  ArrowLeft,
  Database,
  FlaskConical,
  Inbox,
  LayoutDashboard,
  Menu,
  MessageSquareText,
  ScrollText,
  X,
} from "lucide-react";
import Wordmark from "@/components/Wordmark";
import { useApp } from "./AppContext";

export const NAV = [
  { href: "/app", label: "Overview", icon: LayoutDashboard },
  { href: "/app/ask", label: "Ask", icon: MessageSquareText },
  { href: "/app/drafts", label: "Drafts", icon: Inbox },
  { href: "/app/sources", label: "Sources", icon: Database },
  { href: "/app/audit", label: "Audit log", icon: ScrollText },
  { href: "/app/evals", label: "Evals", icon: FlaskConical },
];

export function isActive(path: string, href: string) {
  return href === "/app" ? path === "/app" : path.startsWith(href);
}

function SidebarBody({ onNavigate }: { onNavigate?: () => void }) {
  const path = usePathname();
  const { health, healthError, pendingDrafts } = useApp();
  return (
    <div className="flex h-full flex-col">
      <div className="px-4 pt-5">
        <Wordmark href="/app" className="px-1" />
        <div className="mt-4 flex items-center gap-2 rounded-xl border border-line bg-canvas px-2.5 py-2">
          <span className="grid h-5 w-5 shrink-0 place-items-center rounded-md bg-amber-soft text-[10px] font-semibold text-amber-ink">
            {(health?.customer.product_name ?? "S")[0]}
          </span>
          <span className="min-w-0 whitespace-nowrap text-[12px] tracking-[-0.01em] text-ink">
            {health?.customer.workspace_label ?? "Support"} <span className="text-muted">· fictional</span>
          </span>
        </div>
      </div>
      <nav className="mt-6 flex-1 space-y-0.5 px-3" aria-label="Dashboard">
        {NAV.map(({ href, label, icon: Icon }) => {
          const on = isActive(path, href);
          return (
            <Link
              key={href}
              href={href}
              onClick={onNavigate}
              aria-current={on ? "page" : undefined}
              className={`flex items-center gap-3 rounded-full px-3 py-2 text-sm transition ${
                on
                  ? "bg-gradient-to-r from-amber-soft to-sky-soft font-medium text-ink ring-1 ring-amber/25"
                  : "text-body hover:bg-canvas hover:text-ink"
              }`}
            >
              <Icon className={`h-4 w-4 ${on ? "text-amber-ink" : "text-muted"}`} strokeWidth={1.75} />
              <span>{label}</span>
              {href === "/app/drafts" && pendingDrafts ? (
                <span className="ml-auto rounded-full bg-navy px-1.5 text-[11px] font-medium leading-5 text-white">
                  {pendingDrafts}
                </span>
              ) : null}
            </Link>
          );
        })}
      </nav>
      <div className="space-y-3 border-t border-line px-5 py-4">
        {healthError ? (
          <span className="pill pill-bad">API not reachable</span>
        ) : (
          <span className="pill pill-ok">
            <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" />
            {health ? (health.llm?.mode === "live" ? health.llm_mode : "Demo mode · offline") : "Demo mode"}
          </span>
        )}
        {health?.public_demo && <span className="pill pill-info block w-fit">Public demo · resets on restart</span>}
        {health && health.bugs.length > 0 && <span className="pill pill-bad block w-fit">Seeded bug: {health.bugs.join(", ")}</span>}
        <Link href="/" className="flex items-center gap-1.5 text-[13px] text-body hover:text-ink">
          <ArrowLeft className="h-3.5 w-3.5" /> Back to site
        </Link>
      </div>
    </div>
  );
}

export default function Sidebar() {
  const [open, setOpen] = useState(false);
  const path = usePathname();
  useEffect(() => setOpen(false), [path]);

  return (
    <>
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-60 border-r border-line bg-white lg:block">
        <SidebarBody />
      </aside>

      <div className="sticky top-0 z-30 flex items-center justify-between border-b border-line bg-white/90 px-4 py-3 backdrop-blur lg:hidden">
        <Wordmark href="/app" />
        <button
          type="button"
          onClick={() => setOpen(true)}
          className="grid h-9 w-9 place-items-center rounded-full border border-line bg-white"
          aria-label="Open menu"
        >
          <Menu className="h-4 w-4 text-ink" />
        </button>
      </div>

      {open && (
        <div className="fixed inset-0 z-40 lg:hidden" role="dialog" aria-modal="true">
          <button className="absolute inset-0 bg-ink/20 backdrop-blur-[2px]" aria-label="Close menu" onClick={() => setOpen(false)} />
          <div className="absolute inset-y-0 left-0 w-72 max-w-[85vw] bg-white shadow-lift">
            <button
              type="button"
              onClick={() => setOpen(false)}
              className="absolute right-3 top-4 grid h-8 w-8 place-items-center rounded-full hover:bg-canvas"
              aria-label="Close menu"
            >
              <X className="h-4 w-4" />
            </button>
            <SidebarBody onNavigate={() => setOpen(false)} />
          </div>
        </div>
      )}
    </>
  );
}
