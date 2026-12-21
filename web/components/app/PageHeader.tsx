"use client";

import Link from "next/link";
import { ChevronRight } from "lucide-react";
import { useApp } from "./AppContext";

function initials(name: string) {
  return name
    .replace(/\(.*\)/, "")
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((p) => p[0]?.toUpperCase() ?? "")
    .join("");
}

export default function PageHeader({
  title,
  description,
  action,
}: {
  title: string;
  description?: React.ReactNode;
  action?: React.ReactNode;
}) {
  const { agent } = useApp();
  return (
    <header className="mb-8 flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
      <div className="min-w-0">
        <nav aria-label="Breadcrumb" className="flex items-center gap-1 text-xs text-muted">
          <Link href="/app" className="hover:text-ink">
            Ledgerly support
          </Link>
          <ChevronRight className="h-3 w-3" />
          <span className="text-body">{title}</span>
        </nav>
        <h1 className="mt-2 text-[28px] font-medium leading-tight tracking-[-0.03em]">{title}</h1>
        {description && <p className="mt-1.5 max-w-2xl text-sm leading-6 text-body">{description}</p>}
      </div>
      <div className="flex shrink-0 items-center gap-3">
        <span className="hidden items-center gap-2 rounded-full border border-line bg-white py-1 pl-1 pr-3 text-[13px] text-ink sm:inline-flex">
          <span className="grid h-7 w-7 place-items-center rounded-full bg-gradient-to-br from-amber to-sky text-[11px] font-semibold text-white">
            {initials(agent) || "A"}
          </span>
          {agent}
        </span>
        {action}
      </div>
    </header>
  );
}
