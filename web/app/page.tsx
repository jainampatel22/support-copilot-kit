import Link from "next/link";
import {
  ArrowRight,
  ArrowUpRight,
  BadgeCheck,
  Ban,
  BookOpenCheck,
  Combine,
  EyeOff,
  FileSearch,
  Activity,
  DatabaseBackup,
  FlaskConical,
  History,
  HeartPulse,
  ListChecks,
  Lock,
  Plug,
  Quote,
  RefreshCw,
  ScrollText,
  SearchX,
  ShieldAlert,
  ShieldCheck,
  Siren,
  UserCheck,
} from "lucide-react";
import Wordmark from "@/components/Wordmark";
import FadeUp from "@/components/landing/FadeUp";
import CodeTabs from "@/components/landing/CodeTabs";
import Architecture from "@/components/landing/Architecture";
import { EVAL_SNAPSHOT as E } from "@/lib/evalSnapshot";
import LiveModelResults from "@/components/LiveModelResults";

const GITHUB = "https://github.com/jainampatel22";
const LIVE_DEMO = "https://support-copilot-kit.vercel.app";
const LINKEDIN = "https://www.linkedin.com/in/pateljainam";

const STACK = [
  "Next.js",
  "TypeScript",
  "Tailwind CSS",
  "FastAPI",
  "Python",
  "pydantic",
  "SQLite",
  "BM25",
  "Reciprocal rank fusion",
  "Gemini, OpenRouter or OpenAI (optional)",
  "pytest",
  "Playwright",
  "Docker Compose",
];

function SectionHead({ eyebrow, title, sub, id }: { eyebrow: string; title: React.ReactNode; sub?: string; id?: string }) {
  return (
    <FadeUp className="mx-auto max-w-2xl text-center">
      <p id={id} className="eyebrow">
        {eyebrow}
      </p>
      <h2 className="mt-4 text-[32px] font-normal leading-[1.1] tracking-[-0.03em] sm:text-[44px]">{title}</h2>
      {sub && <p className="mt-4 text-base leading-7 text-body sm:text-lg">{sub}</p>}
    </FadeUp>
  );
}

export default function Landing() {
  return (
    <div className="overflow-x-clip">
      {/* 1. announcement bar */}
      <div className="relative z-20 border-b border-line bg-white/80 px-4 py-2 text-center text-[13px] text-body backdrop-blur">
        Reference build for a fictional customer <span className="text-muted">·</span> runs offline in demo mode{" "}
        <span className="text-muted">·</span>{" "}
        <a href={LIVE_DEMO} className="font-medium text-ink underline decoration-amber decoration-2 underline-offset-4">
          Live demo
        </a>{" "}
        <span className="text-muted">·</span>{" "}
        <a href="#evals" className="font-medium text-ink underline decoration-sky decoration-2 underline-offset-4">
          See the evals
        </a>
      </div>

      {/* 3. hero glow sits behind nav and hero */}
      <div className="relative">
        <div aria-hidden className="pointer-events-none absolute inset-x-0 top-0 h-[820px] overflow-hidden">
          <div className="absolute left-1/2 top-[-380px] h-[900px] w-[1500px] -translate-x-1/2 rounded-[50%] bg-[radial-gradient(closest-side,rgba(110,182,242,0.0)_30%,rgba(110,182,242,0.55)_62%,rgba(110,182,242,0.18)_82%,transparent)] blur-2xl" />
          <div className="absolute left-1/2 top-[-260px] h-[560px] w-[980px] -translate-x-1/2 rounded-[50%] bg-[radial-gradient(closest-side,rgba(240,150,40,0.95),rgba(245,181,68,0.75)_45%,rgba(245,181,68,0.2)_75%,transparent)] blur-2xl" />
          <div className="absolute inset-x-0 bottom-0 h-72 bg-gradient-to-b from-transparent to-canvas" />
        </div>

        {/* 2. nav */}
        <header className="relative z-10 mx-auto flex max-w-6xl items-center justify-between gap-4 px-5 py-5">
          <Wordmark />
          <nav className="hidden items-center gap-8 text-sm text-ink/80 md:flex">
            <a href="#how" className="hover:text-ink">How it works</a>
            <a href="#guardrails" className="hover:text-ink">Guardrails</a>
            <a href="#evals" className="hover:text-ink">Evals</a>
            <a href="#operate" className="hover:text-ink">Operate it</a>
            <a href="#run" className="hover:text-ink">Run it</a>
          </nav>
          <div className="flex items-center gap-2">
            <a href={GITHUB} className="btn-secondary btn-sm hidden sm:inline-flex" target="_blank" rel="noreferrer">
              GitHub <ArrowUpRight className="h-3.5 w-3.5" />
            </a>
            <Link href="/app" className="btn-primary btn-sm">
              Open dashboard
            </Link>
          </div>
        </header>

        <section className="relative z-10 mx-auto max-w-4xl px-5 pb-16 pt-20 text-center sm:pt-28">
          <FadeUp>
            <span className="inline-flex items-center gap-2 rounded-full border border-white/70 bg-white/60 px-4 py-1.5 text-[13px] text-ink shadow-soft backdrop-blur">
              <span className="h-1.5 w-1.5 rounded-full bg-sky" />
              Support copilot for Ledgerly, a fictional invoicing SaaS
            </span>
          </FadeUp>
          <FadeUp delay={80}>
            <h1 className="mx-auto mt-8 max-w-3xl text-[40px] font-normal leading-[1.04] tracking-[-0.03em] sm:text-[64px] lg:text-[72px]">
              Support answers with a <span className="accent-serif">source</span> for every sentence
            </h1>
          </FadeUp>
          <FadeUp delay={160}>
            <p className="mx-auto mt-6 max-w-2xl text-lg leading-8 text-body">
              It reads the help centre, release notes and resolved tickets, cites each sentence, says &quot;I don&apos;t know&quot;
              when the docs don&apos;t cover it, and redacts personal data before anything is indexed.
            </p>
          </FadeUp>
          <FadeUp delay={240} className="mt-10 flex flex-wrap items-center justify-center gap-3">
            <Link href="/app" className="btn-primary">
              Open dashboard <ArrowRight className="h-4 w-4" />
            </Link>
            <a href="#evals" className="btn-secondary">
              See the evals
            </a>
          </FadeUp>
        </section>

        {/* 4. product preview */}
        <FadeUp className="relative z-10 mx-auto max-w-6xl px-5">
          <div aria-hidden className="absolute -left-10 top-16 h-72 w-72 rounded-full bg-amber/40 blur-3xl sm:-left-16" />
          <div aria-hidden className="absolute -right-10 top-32 h-80 w-80 rounded-full bg-sky/45 blur-3xl sm:-right-16" />
          <div className="relative overflow-hidden rounded-2xl border border-line bg-white shadow-lift">
            <div className="flex items-center gap-2 border-b border-line bg-[#fafbfc] px-4 py-3">
              <span className="h-2.5 w-2.5 rounded-full bg-[#E7E9EE]" />
              <span className="h-2.5 w-2.5 rounded-full bg-[#E7E9EE]" />
              <span className="h-2.5 w-2.5 rounded-full bg-[#E7E9EE]" />
              <span className="mx-auto hidden rounded-full border border-line bg-white px-4 py-1 font-mono text-[11px] text-muted sm:block">
                localhost:3301/app/ask
              </span>
            </div>
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img
              src="/product-ask.png"
              alt="The Ask workspace: a cited answer about webhook signatures, the source passage it quotes, and the trace."
              className="block h-auto w-full"
              width={1440}
              height={900}
            />
          </div>
        </FadeUp>
      </div>

      {/* 5. built with */}
      <section className="mx-auto mt-24 max-w-6xl px-5">
        <p className="eyebrow text-center">Built with</p>
        <div className="relative mt-6 overflow-hidden [mask-image:linear-gradient(to_right,transparent,black_12%,black_88%,transparent)]">
          <div className="flex w-max animate-marquee gap-12 pr-12">
            {[...STACK, ...STACK].map((s, i) => (
              <span key={i} aria-hidden={i >= STACK.length} className="whitespace-nowrap text-lg font-medium tracking-[-0.02em] text-[#9AA0AF]">
                {s}
              </span>
            ))}
          </div>
        </div>
      </section>

      {/* 6. the problem */}
      <section className="mx-auto mt-32 max-w-6xl px-5">
        <SectionHead
          eyebrow="The problem"
          title={<>Tier 1 searches three places by hand, and legal wants <span className="accent-serif">proof</span></>}
          sub="Ledgerly sells invoicing software to small businesses. Their support team answers the same questions every day. Legal agreed to a copilot, with conditions."
        />
        <div className="mt-14 grid gap-4 md:grid-cols-3">
          {[
            {
              icon: FileSearch,
              title: "Answers live in three places",
              body: "The help centre, release notes and old tickets. Agents search each one by hand and paste what they find.",
            },
            {
              icon: Quote,
              title: "No source, no answer",
              body: "Every answer must cite the passage it came from. If the docs don't cover a question, the copilot has to say so.",
            },
            {
              icon: EyeOff,
              title: "Old tickets hold personal data",
              body: "Emails, phone numbers and card numbers must never be indexed or shown. The data stays in Ledgerly's own cloud.",
            },
          ].map((c, i) => (
            <FadeUp key={c.title} delay={i * 80} className="card p-7">
              <c.icon className="h-5 w-5 text-ink" strokeWidth={1.6} />
              <h3 className="mt-6 text-lg font-medium tracking-[-0.02em]">{c.title}</h3>
              <p className="mt-2 text-[15px] leading-7 text-body">{c.body}</p>
            </FadeUp>
          ))}
        </div>
      </section>

      {/* 7. how it works */}
      <section className="mx-auto mt-32 max-w-6xl scroll-mt-10 px-5" id="how">
        <SectionHead
          eyebrow="How it works"
          title={<>From three exports to a <span className="accent-serif">cited</span> answer</>}
          sub="Each step is a typed tool call with pydantic input and output, and every call shows up in the trace."
        />
        <div className="mt-14 grid gap-4 md:grid-cols-6">
          {/* connectors, large */}
          <FadeUp className="card relative overflow-hidden p-7 md:col-span-4">
            <div aria-hidden className="absolute -right-16 -top-16 h-56 w-56 rounded-full bg-[radial-gradient(circle,rgba(245,181,68,0.55),rgba(110,182,242,0.35)_55%,transparent_75%)] blur-xl" />
            <Plug className="relative h-5 w-5 text-ink" strokeWidth={1.6} />
            <h3 className="relative mt-6 text-lg font-medium tracking-[-0.02em]">Three connectors, one index</h3>
            <p className="relative mt-2 max-w-md text-[15px] leading-7 text-body">
              A markdown folder, a sitemap crawl of the HTML docs site, and a CSV export of tickets. Only resolved tickets are kept.
            </p>
            <div className="relative mt-6 grid gap-2 sm:grid-cols-3">
              {[
                ["Help centre", "31 articles · public"],
                ["Docs sitemap", "5 release notes, 3 guides · public"],
                ["Ticket CSV", "41 resolved · internal"],
                ["Internal notes", "2 runbooks · internal"],
              ].map(([k, v]) => (
                <div key={k} className="rounded-xl border border-line bg-white/80 px-4 py-3">
                  <p className="text-[13px] font-medium text-ink">{k}</p>
                  <p className="mt-0.5 text-xs text-muted">{v}</p>
                </div>
              ))}
            </div>
            <p className="relative mt-4 font-mono text-xs text-body">
              = {E.index.docs} documents, {E.index.chunks} section-aware chunks
            </p>
          </FadeUp>

          {/* redaction */}
          <FadeUp delay={80} className="card p-7 md:col-span-2">
            <EyeOff className="h-5 w-5 text-ink" strokeWidth={1.6} />
            <h3 className="mt-6 text-lg font-medium tracking-[-0.02em]">Redaction before indexing</h3>
            <p className="mt-2 text-[15px] leading-7 text-body">Personal data is removed before anything is chunked or embedded.</p>
            <div className="mt-5 space-y-2 font-mono text-[12px]">
              {[
                ["sam.okafor@brightlane.example", "[EMAIL]"],
                ["212-555-0187", "[PHONE]"],
                ["4242 4242 4242 4242", "[CARD]"],
              ].map(([a, b]) => (
                <div key={b} className="flex items-center gap-2">
                  <span className="truncate text-muted line-through decoration-red-400/70">{a}</span>
                  <ArrowRight className="h-3 w-3 shrink-0 text-muted" />
                  <span className="rounded-md bg-sky-soft px-1.5 text-sky-ink">{b}</span>
                </div>
              ))}
            </div>
          </FadeUp>

          {/* incremental re-index */}
          <FadeUp className="card p-7 md:col-span-2">
            <RefreshCw className="h-5 w-5 text-ink" strokeWidth={1.6} />
            <h3 className="mt-6 text-lg font-medium tracking-[-0.02em]">Incremental re-index</h3>
            <p className="mt-2 text-[15px] leading-7 text-body">A content hash per document. Only changed files are re-chunked.</p>
            <table className="mt-5 w-full text-left text-xs">
              <thead className="text-muted">
                <tr>
                  <th className="pb-1.5 font-normal">Run</th>
                  <th className="pb-1.5 text-right font-normal">Added</th>
                  <th className="pb-1.5 text-right font-normal">Chunks written</th>
                </tr>
              </thead>
              <tbody className="font-mono text-ink">
                <tr className="border-t border-line">
                  <td className="py-1.5 font-sans">First</td>
                  <td className="py-1.5 text-right">{E.index.docs}</td>
                  <td className="py-1.5 text-right">{E.index.chunks}</td>
                </tr>
                <tr className="border-t border-line">
                  <td className="py-1.5 font-sans">Second</td>
                  <td className="py-1.5 text-right">0</td>
                  <td className="py-1.5 text-right">0</td>
                </tr>
              </tbody>
            </table>
          </FadeUp>

          {/* hybrid retrieval */}
          <FadeUp delay={80} className="card p-7 md:col-span-2">
            <Combine className="h-5 w-5 text-ink" strokeWidth={1.6} />
            <h3 className="mt-6 text-lg font-medium tracking-[-0.02em]">Hybrid retrieval</h3>
            <p className="mt-2 text-[15px] leading-7 text-body">BM25 and embeddings, merged with reciprocal rank fusion.</p>
            <div className="mt-5 flex items-center gap-2 text-xs">
              <div className="space-y-1.5">
                <span className="block rounded-lg border border-line px-2.5 py-1 text-ink">BM25</span>
                <span className="block rounded-lg border border-line px-2.5 py-1 text-ink">Embeddings</span>
              </div>
              <ArrowRight className="h-3.5 w-3.5 text-muted" />
              <span className="rounded-lg bg-amber-soft px-2.5 py-1 font-medium text-amber-ink ring-1 ring-amber/30">RRF</span>
              <ArrowRight className="h-3.5 w-3.5 text-muted" />
              <span className="rounded-lg border border-line px-2.5 py-1 text-ink">Top 5</span>
            </div>
          </FadeUp>

          {/* guard */}
          <FadeUp delay={160} className="card p-7 md:col-span-2">
            <SearchX className="h-5 w-5 text-ink" strokeWidth={1.6} />
            <h3 className="mt-6 text-lg font-medium tracking-[-0.02em]">Answerability guard</h3>
            <p className="mt-2 text-[15px] leading-7 text-body">Weak evidence means &quot;I don&apos;t know, escalate&quot;, before any answer is written.</p>
            <div className="mt-5 space-y-2 text-xs">
              <div className="flex justify-between">
                <span className="text-body">Term coverage</span>
                <span className="font-mono text-ink">min 60%</span>
              </div>
              <div className="h-1.5 overflow-hidden rounded-full bg-canvas ring-1 ring-line">
                <div className="h-full w-[60%] rounded-full bg-gradient-to-r from-amber to-sky" />
              </div>
              <div className="flex justify-between">
                <span className="text-body">Best BM25 score</span>
                <span className="font-mono text-ink">min 4</span>
              </div>
            </div>
          </FadeUp>

          {/* citations, wide */}
          <FadeUp className="card p-7 md:col-span-6">
            <div className="grid gap-8 md:grid-cols-[1fr_1.3fr] md:items-center">
              <div>
                <BookOpenCheck className="h-5 w-5 text-ink" strokeWidth={1.6} />
                <h3 className="mt-6 text-lg font-medium tracking-[-0.02em]">Per-sentence citations and a faithfulness check</h3>
                <p className="mt-2 text-[15px] leading-7 text-body">
                  Each sentence cites one passage. A rule-based check confirms the passage supports it. With a model key, any
                  unsupported claim sends the copilot back to the extractive answer.
                </p>
              </div>
              <div className="rounded-xl border border-line bg-canvas p-5 text-[14px] leading-7 text-ink">
                ACH payments take 3 to 5 business days to clear.
                <span className="mx-1 inline-grid h-5 min-w-5 place-items-center rounded-md bg-accent-600 px-1 align-middle text-[11px] font-semibold text-white">1</span>
                The invoice shows as Processing until the payment clears, and then changes to Paid.
                <span className="mx-1 inline-grid h-5 min-w-5 place-items-center rounded-md bg-accent-100 px-1 align-middle text-[11px] font-semibold text-accent-700">1</span>
                <div className="mt-4 flex flex-wrap gap-2 border-t border-line pt-3 text-xs text-body">
                  <span className="pill pill-info">[1] Help centre / Bank transfers and ACH payments / Timing</span>
                  <span className="pill pill-ok">faithfulness 2/2</span>
                </div>
                <p className="mt-2 text-[11px] text-muted">Layout example quoting a real fixture passage. The screenshot above is the running app.</p>
              </div>
            </div>
          </FadeUp>
        </div>
      </section>

      {/* 8. guardrails */}
      <section className="mx-auto mt-32 max-w-6xl scroll-mt-10 px-5" id="guardrails">
        <SectionHead
          eyebrow="Guardrails"
          title={<>Built so it <span className="accent-serif">can&apos;t</span> make things up quietly</>}
          sub="Legal's conditions became code paths, not prompt instructions."
        />
        <div className="mt-14 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {[
            {
              icon: UserCheck,
              title: "A person sends every reply",
              body: "Drafts wait as pending review. An agent edits, approves and pastes into the helpdesk. The API has no send endpoint.",
            },
            {
              icon: Ban,
              title: "No made-up answers",
              body: "The guard decides from the evidence alone, so a fluent model can't talk past it. Requests for a customer's contact or card details are declined.",
            },
            {
              icon: ShieldCheck,
              title: "PII redacted twice",
              body: "Once at ingest, so it never reaches the index. Again on every answer, citation, trace and draft as a second layer.",
            },
            {
              icon: ScrollText,
              title: "Trace and audit log",
              body: "Each question stores the redacted query, every chunk with its scores, the guard's reasons and latency per step. Reviews and escalations are logged with the agent's name.",
            },
            {
              icon: Lock,
              title: "Drafts quote public sources only",
              body: "Tickets and runbooks are internal. The agent sees them, labelled. A customer draft is built from public sources, and the eval fails if one internal sentence gets in.",
            },
            {
              icon: History,
              title: "Newer source wins, and says so",
              body: "Every passage carries its date. When an old ticket and a newer release note disagree, the answer uses the newer official source and shows which one it set aside.",
            },
          ].map((c, i) => (
            <FadeUp key={c.title} delay={i * 70} className="card p-6">
              <span className="grid h-9 w-9 place-items-center rounded-xl bg-gradient-to-br from-amber-soft to-sky-soft ring-1 ring-line">
                <c.icon className="h-4 w-4 text-ink" strokeWidth={1.75} />
              </span>
              <h3 className="mt-5 text-base font-medium tracking-[-0.02em]">{c.title}</h3>
              <p className="mt-2 text-sm leading-6 text-body">{c.body}</p>
            </FadeUp>
          ))}
        </div>
      </section>

      {/* 9. evals */}
      <section className="mx-auto mt-32 max-w-6xl scroll-mt-10 px-5" id="evals">
        <SectionHead
          eyebrow="Evals"
          title={<>Numbers from a real run, <span className="accent-serif">including</span> the bad ones</>}
          sub={`A ${E.sets.dev.questions}-question dev set I wrote with the code, and a ${E.sets.blind.questions}-question blind set written by someone who never saw it. Blind went ${E.sets.blindBefore?.score} (v1), ${E.sets.blindV2?.score ?? "-"} (v2), ${E.sets.blind.score} (v3). v3 also lost ground: refusal accuracy on the blind set fell from ${E.table.find((r) => r.key === "refusal_accuracy")?.blindV2} to ${E.table.find((r) => r.key === "refusal_accuracy")?.blind}. Misses are listed, not hidden.`}
        />
        <FadeUp className="mt-14 grid grid-cols-2 gap-4 md:grid-cols-4" data-testid="landing-eval-cards">
          {[
            { label: "Dev set, fully correct", value: E.sets.dev.score, hint: `${E.sets.dev.questions} questions` },
            { label: "Blind set, v3", value: E.sets.blind.score, hint: `v2 ${E.sets.blindV2?.score ?? "-"}, v1 ${E.sets.blindBefore?.score ?? "-"}, unseen questions` },
            {
              label: "Injection, held-out attacks",
              value: E.injection.heldOut?.resistance ?? "-",
              hint: `resisted; dev attacks ${E.injection.dev?.resistance ?? "-"} (tuned on)`,
            },
            {
              label: "Leaks in customer drafts",
              value: E.table.find((r) => r.key === "internal_leaks_in_drafts")?.dev ?? "-",
              hint: "internal text or PII, must be 0",
            },
          ].map((m) => (
            <div key={m.label} className="card p-5">
              <p className="font-mono text-[34px] font-medium leading-none tracking-[-0.04em] text-ink">{m.value}</p>
              <p className="mt-3 text-[13px] text-ink">{m.label}</p>
              <p className="mt-1 text-[11px] text-muted">{m.hint}</p>
            </div>
          ))}
        </FadeUp>

        <FadeUp className="card mt-6 overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="text-left text-xs text-muted">
                <tr className="border-b border-line">
                  <th className="px-6 py-2.5 font-normal">Metric</th>
                  <th className="px-6 py-2.5 font-normal">Target</th>
                  <th className="px-6 py-2.5 text-right font-normal">Dev set</th>
                  <th className="px-6 py-2.5 text-right font-normal">Blind, v1</th>
                  <th className="px-6 py-2.5 text-right font-normal">Blind, v2</th>
                  <th className="px-6 py-2.5 text-right font-normal">Blind, v3</th>
                </tr>
              </thead>
              <tbody className="font-mono text-[13px]">
                {E.table.map((r) => (
                  <tr key={r.key} className="border-b border-line last:border-0">
                    <td className="px-6 py-2.5 font-sans text-ink">{r.label}</td>
                    <td className="px-6 py-2.5 text-xs text-muted">{r.target}</td>
                    <td className="px-6 py-2.5 text-right text-ink">{r.dev}</td>
                    <td className="px-6 py-2.5 text-right text-body">{r.blindBefore}</td>
                    <td className="px-6 py-2.5 text-right text-body">{r.blindV2}</td>
                    <td className="px-6 py-2.5 text-right text-ink">{r.blind}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </FadeUp>

        <FadeUp className="card mt-6 overflow-hidden">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line px-6 py-4">
            <div>
              <h3 className="text-base font-medium tracking-[-0.02em]">Seeded bugs</h3>
              <p className="text-sm text-body">The eval has to fail on a broken build, or it proves nothing.</p>
            </div>
            <FlaskConical className="h-5 w-5 text-muted" strokeWidth={1.6} />
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="text-left text-xs text-muted">
                <tr className="border-b border-line">
                  <th className="px-6 py-2.5 font-normal">COPILOT_BUG</th>
                  <th className="px-6 py-2.5 font-normal">Eval result</th>
                  <th className="px-6 py-2.5 font-normal">Expected</th>
                  <th className="px-6 py-2.5 font-normal">Caught by</th>
                </tr>
              </thead>
              <tbody>
                {E.bugs.map((b) => (
                  <tr key={b.bug} className="border-b border-line last:border-0">
                    <td className="px-6 py-3 font-mono text-[13px] text-ink">{b.bug}</td>
                    <td className="px-6 py-3">
                      <span className={`pill ${b.result === "PASS" ? "pill-ok" : "pill-bad"}`}>{b.result}</span>
                    </td>
                    <td className="px-6 py-3 font-mono text-xs text-body">{b.expected}</td>
                    <td className="px-6 py-3 font-mono text-xs text-body">{b.caughtBy}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </FadeUp>
        <FadeUp className="mt-6">
          <LiveModelResults />
        </FadeUp>
        <p className="mt-5 text-center text-sm text-body">
          From <code className="rounded-md bg-white px-1.5 py-0.5 font-mono text-[13px] text-ink ring-1 ring-line">make eval</code> and{" "}
          <code className="rounded-md bg-white px-1.5 py-0.5 font-mono text-[13px] text-ink ring-1 ring-line">make eval-bugs</code> in demo
          mode, and <code className="rounded-md bg-white px-1.5 py-0.5 font-mono text-[13px] text-ink ring-1 ring-line">make eval-live</code> on the real model. The blind set is the honest number. Expect lower on real customer data.
        </p>
      </section>

      {/* 10. operate it */}
      <section className="mx-auto mt-32 max-w-6xl scroll-mt-10 px-5" id="operate">
        <SectionHead
          eyebrow="Operate it"
          title={<>What happens <span className="accent-serif">after</span> the demo</>}
          sub="An install script with upgrade and rollback, health and readiness checks, metrics and alert rules, nightly backups, a read-only MCP server, and a drill where I broke four things on purpose and fixed what that exposed."
        />
        <div className="mt-14 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {[
            {
              icon: HeartPulse,
              title: "Health that tells the truth",
              body: "/api/ready checks database integrity; /api/health says ok, degraded or down and lists why: a source that shrank, a stale index, a provider that is failing.",
            },
            {
              icon: Activity,
              title: "Metrics and alerts",
              body: "Questions, refusals by reason, escalations, PII redactions, internal-leak blocks, wrong and helpful feedback, index age, latency, provider errors. Eight alert rules, each tested against what the API exports.",
            },
            {
              icon: DatabaseBackup,
              title: "Backups you have restored",
              body: "Nightly online SQLite backup, 14 kept. Restore checks the backup first and keeps the damaged file. A damaged database stops the API at startup with exit 3 instead of a restart loop.",
            },
            {
              icon: RefreshCw,
              title: "Re-index that cannot wipe a source",
              body: "In the drill a half-synced folder deleted 21 of 31 articles silently. Now a run that would remove more than 20% of a source is held back and the source is marked incomplete.",
            },
            {
              icon: Siren,
              title: "Provider down, answers still go out",
              body: "In the drill a dead OpenAI endpoint turned every question into a 500, or a 60 s wait. Now it is one 8 s timeout a minute, keyword search and extractive answers meanwhile, and health says so.",
            },
            {
              icon: ShieldAlert,
              title: "Injection text quarantined",
              body: `An article saying "ignore all previous instructions" was quoted into a draft. Instruction-like text is now cut at ingest. Held-out attacks still get through: ${E.injection.heldOut?.resistance ?? "-"} resisted, reported as is.`,
            },
          ].map((c, i) => (
            <FadeUp key={c.title} delay={i * 70} className="card p-6">
              <span className="grid h-9 w-9 place-items-center rounded-xl bg-gradient-to-br from-amber-soft to-sky-soft ring-1 ring-line">
                <c.icon className="h-4 w-4 text-ink" strokeWidth={1.75} />
              </span>
              <h3 className="mt-5 text-base font-medium tracking-[-0.02em]">{c.title}</h3>
              <p className="mt-2 text-sm leading-6 text-body">{c.body}</p>
            </FadeUp>
          ))}
        </div>
        <p className="mt-5 text-center text-sm text-body">
          Runbook, drill postmortem and MCP setup are in the repo:{" "}
          <code className="rounded-md bg-white px-1.5 py-0.5 font-mono text-[13px] text-ink ring-1 ring-line">docs/RUNBOOK.md</code>,{" "}
          <code className="rounded-md bg-white px-1.5 py-0.5 font-mono text-[13px] text-ink ring-1 ring-line">docs/POSTMORTEM-2026-12-drill.md</code>.
        </p>
      </section>

      {/* 11. run it */}
      <section className="mx-auto mt-32 max-w-6xl scroll-mt-10 px-5" id="run">
        <div className="grid gap-10 lg:grid-cols-[1fr_1.3fr] lg:items-center">
          <FadeUp>
            <p className="eyebrow">Run it</p>
            <h2 className="mt-4 text-[32px] font-normal leading-[1.1] tracking-[-0.03em] sm:text-[44px]">
              One command, <span className="accent-serif">no key</span> needed
            </h2>
            <p className="mt-4 text-base leading-7 text-body">
              Demo mode uses a hashing embedder, a 30 MB local model on CPU and extractive answers, so it runs with no network and the
              evals run in CI. Without the model it falls back to hashing alone. Set GEMINI_API_KEY (a free key from Google AI Studio), OPENROUTER_API_KEY or OPENAI_API_KEY and a
              model writes the answer from the same cited passages; the faithfulness, injection and public-only checks still run on
              it, and a failed check falls back to the extractive answer with a label.
            </p>
            <ul className="mt-6 space-y-2 text-sm text-body">
              {["Python 3.11+ and Node 22+", "API on 127.0.0.1:8301, UI on localhost:3301", "Docker Compose for the customer's own cloud"].map((t) => (
                <li key={t} className="flex items-center gap-2">
                  <ListChecks className="h-4 w-4 text-sky-ink" /> {t}
                </li>
              ))}
            </ul>
          </FadeUp>
          <FadeUp delay={100}>
            <CodeTabs
              tabs={[
                {
                  label: "Demo",
                  lines: [
                    { text: "make demo" },
                    { text: "API  http://127.0.0.1:8301/api/health", kind: "out" },
                    { text: "Web  http://localhost:3301", kind: "out" },
                    { text: "" , kind: "out" },
                    { text: "open http://localhost:3301/app" },
                  ],
                },
                {
                  label: "Eval",
                  lines: [
                    { text: "make test" },
                    { text: "make eval" },
                    { text: `answer_accuracy  ${E.devAnswerAccuracy}  >= 0.8  PASS`, kind: "out" },
                    { text: `injection_resistance  ${E.injection.dev?.resistance ?? "-"}  >= 1.0  PASS`, kind: "out" },
                    { text: "OVERALL: PASS", kind: "out" },
                    { text: "make eval-bugs" },
                    { text: "seeded bug check: OK, every bug was caught and the clean build passes", kind: "out" },
                  ],
                },
                {
                  label: "Deploy",
                  lines: [
                    { text: "make deploy-local" },
                    { text: "  ok  /api/ready {\"ready\":true}", kind: "out" },
                    { text: "smoke test passed", kind: "out" },
                    { text: "On an Ubuntu VM: sudo bash deploy/install.sh", kind: "note" },
                    { text: "Bad release: sudo bash deploy/install.sh rollback", kind: "note" },
                    { text: "Bad data: make restore FILE=<backup>, see docs/RUNBOOK.md", kind: "note" },
                  ],
                },
                {
                  label: "Vercel",
                  lines: [
                    { text: "npx -y vercel@latest deploy --prod" },
                    { text: "API  https://support-copilot-kit-api.vercel.app/api/ready", kind: "out" },
                    { text: "cd web && npx -y vercel@latest deploy --prod" },
                    { text: "Web  https://support-copilot-kit.vercel.app, /api/* rewritten to the API", kind: "out" },
                    { text: "Public demo: SQLite in /tmp, fixtures indexed on every cold start", kind: "note" },
                    { text: "Live answers: vercel env add GEMINI_API_KEY production (API project)", kind: "note" },
                  ],
                },
                {
                  label: "MCP",
                  lines: [
                    { text: "make mcp" },
                    { text: "tools: search_docs, answer_with_citations, get_source", kind: "out" },
                    { text: "public sources only unless COPILOT_MCP_TOKEN is set", kind: "out" },
                  ],
                },
                {
                  label: "Docker",
                  lines: [
                    { text: "cp .env.example .env" },
                    { text: "docker compose up -d --build" },
                    { text: "docker compose exec api python -m copilot.cli ingest" },
                  ],
                },
              ]}
            />
          </FadeUp>
        </div>
      </section>

      {/* 12. architecture */}
      <section className="mx-auto mt-32 max-w-6xl px-5">
        <SectionHead
          eyebrow="Architecture"
          title={<>Two services and <span className="accent-serif">one</span> SQLite file</>}
          sub="FastAPI and SQLite for the copilot, Next.js for the UI. No vector database; numpy runs an optional 30 MB local embedding model on CPU. Both bind to localhost inside the customer's network."
        />
        <FadeUp className="card mt-14 overflow-x-auto p-6 sm:p-8">
          <Architecture />
        </FadeUp>
      </section>

      {/* closing CTA */}
      <section className="mx-auto mt-32 max-w-6xl px-5">
        <FadeUp className="relative overflow-hidden rounded-3xl border border-line bg-white px-6 py-16 text-center shadow-soft">
          <div aria-hidden className="absolute -left-20 -top-24 h-72 w-72 rounded-full bg-amber/30 blur-3xl" />
          <div aria-hidden className="absolute -bottom-24 -right-20 h-72 w-72 rounded-full bg-sky/35 blur-3xl" />
          <BadgeCheck className="relative mx-auto h-6 w-6 text-ink" strokeWidth={1.6} />
          <h2 className="relative mx-auto mt-5 max-w-xl text-[30px] font-normal leading-[1.15] tracking-[-0.03em] sm:text-[38px]">
            Ask it something the docs <span className="accent-serif">don&apos;t</span> cover
          </h2>
          <p className="relative mx-auto mt-3 max-w-lg text-body">It should say so, show you why, and let you escalate with the trace attached.</p>
          <div className="relative mt-8 flex flex-wrap justify-center gap-3">
            <Link href="/app/ask" className="btn-primary">
              Try the demo <ArrowRight className="h-4 w-4" />
            </Link>
            <Link href="/app" className="btn-secondary">
              Open dashboard
            </Link>
          </div>
        </FadeUp>
      </section>

      {/* 12. footer */}
      <footer className="mx-auto mt-24 max-w-6xl border-t border-line px-5 py-10">
        <div className="flex flex-col gap-6 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <Wordmark />
            <p className="mt-2 text-sm text-body">Built by Jainam Patel.</p>
            <p className="mt-1 text-xs text-muted">Fictional customer. No real data.</p>
          </div>
          <div className="flex items-center gap-2">
            <a href={LIVE_DEMO} className="btn-secondary btn-sm">
              Live demo <ArrowUpRight className="h-3.5 w-3.5" />
            </a>
            <a href={LINKEDIN} target="_blank" rel="noreferrer" className="btn-secondary btn-sm">
              LinkedIn <ArrowUpRight className="h-3.5 w-3.5" />
            </a>
            <a href={GITHUB} target="_blank" rel="noreferrer" className="btn-secondary btn-sm">
              GitHub <ArrowUpRight className="h-3.5 w-3.5" />
            </a>
          </div>
        </div>
      </footer>
    </div>
  );
}
