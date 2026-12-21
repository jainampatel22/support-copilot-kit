# Interview questions

Twelve questions an FDE interviewer would ask about this project, with short answers grounded in the code.

**1. Walk me through what happens when an agent asks a question.**
The question is redacted (`redact.redact()`), searched with BM25 plus vectors fused by reciprocal rank (`HybridIndex.search()`), checked by the answerability guard (`guard.check()`), cleaned of conflicting older passages (`freshness.resolve()`), composed into cited sentences (`compose.compose_extractive()`), redacted again, and saved as a trace with an audit line. All of it is in `Copilot.ask()` in `api/copilot/service.py`. `docs/HOW-IT-WORKS.md` has the step-by-step.

**2. Why a guard before the answer instead of asking the model "are you sure"?**
The guard decides from the evidence alone: how much of the question the top passages cover, weighted by IDF, and how strong the best match is. A fluent model cannot talk past it. The cost is that it is lexical. On the blind set it still refuses 31% of answerable questions (false refusal 0.310), mostly paraphrases like "processing charges" for "fees". That is the main weakness and I say so in the README.

**3. Your dev score is 0.982 and the blind score is 0.625. Which one should I believe?**
The blind one. The dev set was written with the code, so it measures my own wording. The blind set was written by someone who only read the README and the fixtures. Its first run scored 0.475. After general fixes (stemmed glossary matching, sibling sections as evidence, a stronger ticket penalty, judging drafts on the question sentences) it is 0.625. Those fixes were chosen after looking at blind misses, so even 0.625 is optimistic. On real customer data I would expect lower until the glossary and thresholds are tuned with their support leads.

**4. How do you stop internal notes from reaching a customer?**
Every source has a visibility in the customer YAML. In draft mode `Copilot.ask()` runs a second search with `public_only=True` and only those chunks can be composed into the draft. Internal hits are returned separately as `internal_evidence`, labelled for the agent. The eval counts any internal-only sentence that appears in a draft (`internal_leaks_in_drafts`, must be 0), and the seeded bug `draft-cites-internal` removes the filter to prove the metric catches it (13 leaks, build fails).

**5. Two sources disagree. What does the copilot say?**
`freshness.find_conflicts()` looks for passages about the same subject with different numbers and units. An official source beats a ticket, and then the newer date wins. Sentences about the past ("Previously", "At the time") are ignored. The losing passage is removed before composing, and the answer carries a note such as "Newer source overrides older ticket: T-1043 (updated 2025-02-12) says 300 requests per minute, API rate limits (updated 2025-04-15) says 600". It only detects numeric conflicts. Two sources that disagree in words ("allowed" vs "not allowed") are not caught.

**6. What happens when a customer's source breaks?**
A folder that is missing or a sitemap that cannot be read raises `SourceError` and that source is marked `error`. A bad CSV row or a page that fails to load is recorded per item and the source is `incomplete`. In both cases the documents already indexed from that source are kept, and the Sources page shows the status and the error text. The index is never wiped by a bad run. Tests are in `api/tests/test_source_failures.py`.

**7. How do you onboard a second customer?**
Write `config/customers/<name>.yaml`: product name, sources with visibility, extra redaction patterns (for example an account id regex), guard thresholds, escalation target. It is validated at startup with pydantic and the API refuses to start if it is wrong. `parcelpilot.yaml` is a second fictional customer with its own tiny corpus, and `api/tests/test_customer_config.py` indexes and answers for it with no code change.

**8. How does the system get better over time?**
Agents mark answers helpful or wrong, optionally with the correct source. `make export-feedback` turns wrong answers into `evals/regressions.jsonl`, and `make eval` re-asks them. One is open right now: "What happens to our data after we cancel the subscription?" still answers with how to cancel instead of the 90-day deletion. It stays listed as open until a general fix makes it pass.

**9. How would you know the evals are not just passing by accident?**
`make eval-bugs` runs the dev set with four deliberate bugs: no guard, no redaction, wrong citations, drafts that quote internal sources. Each one must make the eval fail and the clean build must pass. If a metric could not catch its bug, the check fails.

**10. How does it scale?**
Today all chunks are held in memory and BM25 is computed in Python, with SQLite as the store. That is fine for a few thousand documents (82 docs, 192 chunks here, p95 under 5 ms per question in demo mode). For hundreds of thousands I would move to Postgres with full-text search and pgvector, run ingest as a scheduled job, and keep the same interfaces (`search()`, `check()`, `resolve()`).

**11. What would you change for a bank or a hospital?**
Zero egress by default: demo mode or a model endpoint inside their account via `OPENAI_BASE_URL`. Named-entity redaction for names, addresses and record numbers, since today only emails, phones, cards and configured regexes are caught. Real sign-in and roles (today the agent name is a dropdown), with internal sources visible only to some roles. Encrypted volume for SQLite, a retention policy for traces, and an audit export for compliance. A longer shadow period with their own reviewed golden set before any agent relies on it.

**12. What does it cost to run?**
In demo mode, nothing beyond one small container: no model calls. With a key, each question costs one embedding call for the query and, if the answer is model-written, one completion over at most a few short passages, so the cost per question is small and scales with traffic. Ingest embeds only changed documents because each document is hashed. The bigger cost is people: writing the golden set with their support leads and reviewing escalations during the shadow week.
