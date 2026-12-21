import type { LucideIcon } from "lucide-react";

export function EmptyState({ icon: Icon, children }: { icon: LucideIcon; children: React.ReactNode }) {
  return (
    <div className="flex flex-col items-center justify-center gap-3 px-6 py-12 text-center">
      <span className="grid h-10 w-10 place-items-center rounded-full bg-canvas ring-1 ring-line">
        <Icon className="h-4 w-4 text-muted" strokeWidth={1.75} />
      </span>
      <p className="max-w-sm text-sm text-body">{children}</p>
    </div>
  );
}

export function SkeletonRows({ rows = 5, cols = 4 }: { rows?: number; cols?: number }) {
  return (
    <div className="space-y-3 p-5" aria-busy="true" aria-label="Loading">
      {Array.from({ length: rows }).map((_, r) => (
        <div key={r} className="grid gap-4" style={{ gridTemplateColumns: `repeat(${cols}, minmax(0, 1fr))` }}>
          {Array.from({ length: cols }).map((_, c) => (
            <div key={c} className="skeleton h-4" style={{ width: `${60 + ((r * 7 + c * 13) % 40)}%` }} />
          ))}
        </div>
      ))}
    </div>
  );
}

export function Kpi({
  label,
  value,
  hint,
  icon: Icon,
}: {
  label: string;
  value: React.ReactNode;
  hint: React.ReactNode;
  icon: LucideIcon;
}) {
  return (
    <div className="card p-5">
      <div className="flex items-center justify-between">
        <span className="text-[13px] text-body">{label}</span>
        <Icon className="h-4 w-4 text-muted" strokeWidth={1.75} />
      </div>
      <div className="mt-3 font-mono text-[32px] font-medium leading-none tracking-[-0.03em] text-ink">
        {value ?? <span className="skeleton inline-block h-8 w-16 align-middle" />}
      </div>
      <p className="mt-2 text-xs text-muted">{hint}</p>
    </div>
  );
}
