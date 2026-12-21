type Tone = "plain" | "amber" | "sky" | "navy";

const FILL: Record<Tone, { fill: string; stroke: string; text: string; sub: string }> = {
  plain: { fill: "#FFFFFF", stroke: "#E7E9EE", text: "#14161F", sub: "#8A90A0" },
  amber: { fill: "#FDF2DC", stroke: "#F5B544", text: "#14161F", sub: "#8A5A0B" },
  sky: { fill: "#E8F3FD", stroke: "#6EB6F2", text: "#14161F", sub: "#1D5F99" },
  navy: { fill: "#1B1E3A", stroke: "#1B1E3A", text: "#FFFFFF", sub: "#B8BCD6" },
};

function Box({ x, y, w = 160, h = 56, title, sub, tone = "plain" }: { x: number; y: number; w?: number; h?: number; title: string; sub?: string; tone?: Tone }) {
  const c = FILL[tone];
  return (
    <g>
      <rect x={x} y={y} width={w} height={h} rx={12} fill={c.fill} stroke={c.stroke} />
      <text x={x + w / 2} y={sub ? y + h / 2 - 4 : y + h / 2 + 4} textAnchor="middle" fontSize={13} fontWeight={500} fill={c.text}>
        {title}
      </text>
      {sub && (
        <text x={x + w / 2} y={y + h / 2 + 13} textAnchor="middle" fontSize={11} fill={c.sub}>
          {sub}
        </text>
      )}
    </g>
  );
}

function Arrow({ d, label, lx, ly, dashed }: { d: string; label?: string; lx?: number; ly?: number; dashed?: boolean }) {
  return (
    <g>
      <path d={d} fill="none" stroke="#9AA0AF" strokeWidth={1.4} markerEnd="url(#arrow)" strokeDasharray={dashed ? "4 4" : undefined} />
      {label && (
        <text x={lx} y={ly} fontSize={11} fill="#5B6070" textAnchor="middle">
          {label}
        </text>
      )}
    </g>
  );
}

export default function Architecture() {
  return (
    <svg viewBox="0 0 1180 470" className="h-auto w-full min-w-[860px]" role="img" aria-labelledby="arch-title" fontFamily="inherit">
      <title id="arch-title">
        Ingest: three connectors, redaction, chunking and embedding into SQLite. Query: redact, hybrid search, answerability guard,
        cited answer with a faithfulness check, then a person approves the draft. Escalations and reviews go to the audit log.
      </title>
      <defs>
        <marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
          <path d="M0,0 L10,5 L0,10 z" fill="#9AA0AF" />
        </marker>
      </defs>

      <text x={20} y={14} fontSize={11} letterSpacing="2.2" fill="#8A90A0">INGEST (READ-ONLY SOURCES)</text>
      <Box x={20} y={28} h={40} title="Help centre · markdown" />
      <Box x={20} y={78} h={40} title="Docs site · sitemap crawl" />
      <Box x={20} y={128} h={40} title="Ticket export · CSV" />
      <Arrow d="M180,48 C200,48 200,98 218,98" />
      <Arrow d="M180,98 L218,98" />
      <Arrow d="M180,148 C200,148 200,98 218,98" />
      <Box x={220} y={70} title="Redact PII" sub="email · phone · card" tone="sky" />
      <Arrow d="M380,98 L418,98" />
      <Box x={420} y={70} title="Chunk by section" sub="content hash per doc" />
      <Arrow d="M580,98 L618,98" />
      <Box x={620} y={70} title="Embed" sub="OpenAI or hashing, offline" />
      <Arrow d="M780,98 L838,98" />
      <Box x={840} y={50} w={320} h={96} title="SQLite, one file" sub="chunks · vectors · traces · drafts · audit" tone="navy" />

      <text x={20} y={232} fontSize={11} letterSpacing="2.2" fill="#8A90A0">ANSWER</text>
      <Box x={20} y={246} title="Agent question" sub="or customer message" />
      <Arrow d="M180,274 L218,274" />
      <Box x={220} y={246} title="Redact" sub="before search and logs" tone="sky" />
      <Arrow d="M380,274 L418,274" />
      <Box x={420} y={246} title="Hybrid search" sub="BM25 + vectors, RRF" />
      <Arrow d="M1000,146 L1000,196 L500,196 L500,244" dashed />
      <Arrow d="M580,274 L618,274" />
      <Box x={620} y={246} title="Answerability guard" sub="coverage + BM25 floor" tone="amber" />
      <Arrow d="M780,274 L838,274" label="covered" lx={809} ly={266} />
      <Box x={840} y={246} title="Cited answer" sub="faithfulness check" />
      <Arrow d="M1000,274 L1018,274" />
      <Box x={1020} y={246} w={140} title="Draft reply" sub="no send endpoint" />

      <Arrow d="M700,302 L700,368" label="weak evidence" lx={752} ly={340} />
      <Box x={620} y={370} title="I don't know, escalate" sub="or decline PII requests" tone="amber" />
      <Arrow d="M1090,302 L1090,368" label="human review" lx={1140} ly={340} />
      <Box x={1020} y={370} w={140} title="Agent approves" sub="then sends by hand" tone="sky" />
      <Arrow d="M780,398 L838,398" />
      <Arrow d="M1018,398 L1002,398" />
      <Box x={840} y={370} title="Audit log" sub="who, what, which trace" tone="navy" />
    </svg>
  );
}
