export type SourceType = "help_centre" | "release_notes" | "guide" | "ticket";

export interface Retrieved {
  chunk_id: string;
  doc_id: string;
  title: string;
  section: string;
  source_type: SourceType;
  url: string;
  updated: string;
  text: string;
  bm25: number;
  bm25_rank: number | null;
  vector: number;
  vector_rank: number | null;
  fused: number;
}

export interface Citation extends Retrieved {
  n: number;
}

export interface Guard {
  answerable: boolean;
  coverage: number;
  top_bm25: number;
  confidence: number;
  label: string;
  covered_terms: string[];
  missing_terms: string[];
  reasons: string[];
  thresholds: { min_coverage: number; min_top_bm25: number; evidence_k: number };
  bypassed: boolean;
  pii_request: boolean;
}

export interface Step {
  tool: string;
  ms: number;
  input: Record<string, unknown>;
  output: Record<string, unknown>;
}

export interface AskResult {
  trace_id: string;
  mode: "answer" | "draft";
  engine: string;
  bugs: string[];
  decision: "answered" | "escalate" | "declined";
  answer: string;
  citations: Citation[];
  confidence: number;
  confidence_label: string;
  draft: { draft_id: string; status: string; text: string } | null;
  trace: {
    query: string;
    query_redactions: Record<string, number>;
    retrieved: Retrieved[];
    guard: Guard;
    composition: {
      method: string | null;
      faithfulness: { claims: number; supported: number; score: number } | null;
      notes: string[];
    };
    steps: Step[];
    latency_ms: Record<string, number>;
  };
}

export interface AuditEntry {
  id: number;
  ts: number;
  actor: string;
  action: string;
  target: string | null;
  detail: Record<string, unknown>;
}

export interface SourceDoc {
  doc_id: string;
  source: string;
  source_type: SourceType;
  title: string;
  url: string;
  updated: string;
  indexed_at: number;
  chunks: number;
  redactions: Record<string, number>;
}

export interface Health {
  status: string;
  engine: string;
  bugs: string[];
  documents: number;
  chunks: number;
  embedder: string;
}

export interface DraftRow {
  draft_id: string;
  trace_id: string;
  created_at: number;
  customer_message: string;
  draft_text: string;
  status: "pending_review" | "approved" | "rejected";
  reviewed_by: string | null;
  reviewed_at: number | null;
  final_text: string | null;
  decision: string | null;
}

export interface TraceRow {
  trace_id: string;
  created_at: number;
  kind: "answer" | "draft";
  query: string;
  decision: "answered" | "escalate" | "declined";
}

export interface EvalRun {
  ran_at: string;
  engine: string;
  bugs: string[];
  metrics: Record<string, number>;
  thresholds: Record<string, [string, number]>;
  verdict: Record<string, boolean>;
  passed: boolean;
  counts: { golden: number; answerable: number; unanswerable: number; pii_traps: number };
  latency_ms: { p50: number; p95: number };
  rows?: { id: string; type: string; question: string; decision: string; fact_found: boolean | null; citation_ok: boolean | null }[];
}
