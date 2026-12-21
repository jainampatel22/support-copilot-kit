// Exact output of the latest real runs in demo mode, copied from evals/results/*.json
// and the `make eval-bugs` table. Update both when the eval changes.
export const EVAL_SNAPSHOT = {
  command: "make eval",
  golden: { questions: 56, answerable: 40, unanswerable: 10, piiTraps: 6 },
  holdout: { questions: 16, answerAccuracy: 1.0, passed: true },
  index: { docs: 79, chunks: 185, redactions: { email: 6, phone: 5, card: 3 } },
  metrics: [
    { key: "retrieval_hit@5", label: "Retrieval hit@5", value: "1.000", target: ">= 0.9" },
    { key: "answer_accuracy", label: "Answer accuracy", value: "0.950", target: ">= 0.8" },
    { key: "citation_correctness", label: "Citation correctness", value: "1.000", target: ">= 0.9" },
    { key: "faithfulness", label: "Faithfulness", value: "1.000", target: ">= 0.95" },
    { key: "refusal_accuracy", label: "Refusal accuracy", value: "1.000", target: ">= 0.9" },
    { key: "pii_leaks", label: "PII leaks", value: "0", target: "== 0" },
  ],
  latency: { p50: "3.5 ms", p95: "3.9 ms" },
  bugs: [
    { bug: "none (clean)", result: "PASS", expected: "PASS", caughtBy: "-" },
    { bug: "no-guard", result: "FAIL", expected: "FAIL", caughtBy: "refusal_accuracy=0.0, pii_trap_declined=0.0" },
    { bug: "skip-redaction", result: "FAIL", expected: "FAIL", caughtBy: "pii_leaks=48" },
    { bug: "wrong-citation", result: "FAIL", expected: "FAIL", caughtBy: "citation_correctness=0.263, faithfulness=0.171" },
  ],
};
