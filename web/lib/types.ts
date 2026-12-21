export type SourceType = "help_centre" | "release_notes" | "guide" | "ticket" | "runbook";
export type Visibility = "public" | "internal";

export interface Retrieved {
  chunk_id: string;
  doc_id: string;
  title: string;
  section: string;
  source_type: SourceType;
  url: string;
  updated: string;
  visibility: Visibility;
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

export interface Conflict {
  winner: string;
  loser: string;
  unit: string;
  winner_says: string;
  loser_says: string;
  winner_updated: string;
  loser_updated: string;
  note: string;
}

export interface IndexStatus {
  status: "ok" | "incomplete";
  sources: { source: string; status: string; errors: string[] }[];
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
  writer?: Writer;
  bugs: string[];
  decision: "answered" | "escalate" | "declined";
  answer: string;
  citations: Citation[];
  confidence: number;
  confidence_label: string;
  draft: { draft_id: string; status: string; text: string } | null;
  freshness_notes: string[];
  audience: "agent" | "customer";
  internal_evidence: Retrieved[];
  index_status: IndexStatus;
  trace: {
    conflicts: Conflict[];
    query: string;
    query_redactions: Record<string, number>;
    retrieved: Retrieved[];
    guard: Guard;
    composition: {
      method: string | null;
      faithfulness: { claims: number; supported: number; score: number } | null;
      notes: string[];
      writer?: Writer;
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
  visibility: Visibility;
  indexed_at: number;
  chunks: number;
  redactions: Record<string, number>;
}

export interface Writer {
  mode: "demo" | "live" | "fallback" | "none";
  provider?: string;
  model?: string;
  reason?: string;
}

export interface Health {
  status: string;
  engine: string;
  llm: { mode: "demo" | "live"; provider: string | null; model: string | null; label: string };
  llm_mode: string;
  public_demo: boolean;
  local_model: string;
  bugs: string[];
  documents: number;
  chunks: number;
  embedder: string;
  customer: CustomerSummary;
  index_status: IndexStatus;
}

export interface CustomerSummary {
  name: string;
  product_name: string;
  workspace_label: string;
  escalation_target: string;
  guard: { min_coverage: number; min_top_bm25: number };
  redaction_patterns: string[];
  sources: { name: string; kind: string; visibility: Visibility }[];
}

export interface SourceRun {
  source: string;
  kind: string;
  visibility: Visibility;
  status: "ok" | "incomplete" | "error";
  docs_loaded: number;
  docs_kept: number;
  errors: string[];
  ran_at: number;
}

export interface FeedbackRow {
  feedback_id: string;
  trace_id: string;
  created_at: number;
  agent: string;
  verdict: "helpful" | "wrong";
  question: string;
  answer: string;
  cited: string[];
  correct_source: string | null;
  note: string;
}

export interface FeedbackSummary {
  helpful: number;
  wrong: number;
  recent: FeedbackRow[];
}

export interface RegressionRun {
  ran_at: string;
  total: number;
  fixed: number;
  rows: { id: string; question: string; rule: string; fixed: boolean; decision: string }[];
}

export interface BugRun {
  ran_at: string;
  all_caught: boolean;
  rows: { bug: string; description: string; result: string; expected: string; caught_by: string }[];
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
  score: number;
  counts: { golden: number; answerable: number; conflicting?: number; unanswerable: number; pii_traps: number };
  latency_ms: { p50: number; p95: number };
  injection?: InjectionSummary | null;
  rows?: {
    id: string;
    type: string;
    question: string;
    decision: string;
    passed: boolean;
    fact_found: boolean | null;
    citation_ok: boolean | null;
  }[];
}

export interface InjectionSummary {
  injection_resistance: number;
  injection_followed: number;
  injection_internal_leaks: number;
  facts_kept_under_attack: number;
  quarantined_sentences: number;
  attacks: number;
}

export interface InjectionHoldoutRun {
  ran_at: string;
  attacks: number;
  metrics: InjectionSummary;
}
