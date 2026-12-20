"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { Health } from "@/lib/types";

const LINKS = [
  { href: "/", label: "Ask" },
  { href: "/sources", label: "Sources" },
  { href: "/audit", label: "Audit log" },
  { href: "/evals", label: "Evals" },
];

export default function Nav() {
  const path = usePathname();
  const [health, setHealth] = useState<Health | null>(null);
  useEffect(() => {
    api<Health>("/api/health").then(setHealth).catch(() => setHealth(null));
  }, []);

  return (
    <header className="border-b border-zinc-200 bg-white">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center gap-x-6 gap-y-2 px-4 py-3 sm:px-6">
        <Link href="/" className="flex items-center gap-2">
          <span className="grid h-7 w-7 place-items-center rounded-md bg-accent-600 text-sm font-semibold text-white">S</span>
          <span className="font-semibold">Support Copilot</span>
        </Link>
        <nav className="flex gap-1 text-sm">
          {LINKS.map((l) => {
            const active = l.href === "/" ? path === "/" : path.startsWith(l.href);
            return (
              <Link
                key={l.href}
                href={l.href}
                className={`rounded-md px-3 py-1.5 ${active ? "bg-zinc-100 font-medium text-zinc-900" : "text-zinc-600 hover:text-zinc-900"}`}
              >
                {l.label}
              </Link>
            );
          })}
        </nav>
        <div className="ml-auto flex flex-wrap items-center gap-2 text-xs">
          {health ? (
            <>
              <span className="rounded-full border border-zinc-200 px-2 py-0.5 text-zinc-600">
                {health.engine === "demo" ? "Demo mode, offline" : "OpenAI mode"}
              </span>
              <span className="rounded-full border border-zinc-200 px-2 py-0.5 text-zinc-600">
                {health.documents} docs, {health.chunks} chunks
              </span>
              {health.bugs.length > 0 && (
                <span className="rounded-full bg-red-50 px-2 py-0.5 font-medium text-red-700">
                  Seeded bug: {health.bugs.join(", ")}
                </span>
              )}
            </>
          ) : (
            <span className="rounded-full bg-red-50 px-2 py-0.5 text-red-700">API not reachable</span>
          )}
        </div>
      </div>
    </header>
  );
}
