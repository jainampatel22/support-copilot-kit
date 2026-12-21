# How it works

One page to learn the code. We follow one request, an agent typing a question in the Ask page, from the browser to SQLite and back. Then the two other paths: ingest and feedback.

```
browser /app/ask
   | POST /api/ask  (Next.js rewrite to :8301)
   v
api/copilot/app.py  ask()
   v
api/copilot/service.py  Copilot.ask()
   |-- redact.redact()             question -> [EMAIL], [ACCOUNT_ID] ...
   |-- retrieval.HybridIndex.search()   BM25 + vectors, fused (RRF)
   |-- (draft) search(public_only=True)  only public chunks may reach a customer
   |-- guard.check()               enough evidence? asks for personal data?
   |-- freshness.resolve()         older or weaker source that disagrees is set aside
   |-- compose.compose_extractive()   pick and cite sentences
   |-- redact.redact()             second pass on the answer
   |-- store.save_trace() + store.audit()  -> SQLite
   v
JSON: answer, citations (with dates), freshness_notes, internal_evidence, trace
```

## 0. Startup: the customer config

`api/copilot/app.py` runs `customer.current()` at import time. That reads `config/customers/<COPILOT_CUSTOMER>.yaml` (default `ledgerly`) and validates it with the pydantic models in `api/copilot/customer.py` (`CustomerConfig`, `SourceConfig`, `RedactionConfig`, `GuardConfig`, `EscalationConfig`). A bad file (missing file, unknown source kind, a regex that does not compile, a duplicate source name) raises `ConfigError` and the API does not start. A source folder that is missing is not a config error: it is reported per source at ingest (section 4). Everything that differs per customer comes from this object: product name, sources and their visibility, extra redaction patterns such as an account id, guard thresholds, escalation target, glossary, and the database file (`data/<customer>.db`).

`copilot()` in `app.py` opens SQLite with `store.connect()` (creates tables, runs small migrations) and builds one `Copilot` (`service.py`). If the index is empty it ingests once.

## 1. The browser

`web/app/app/ask/page.tsx` posts `{question, mode, source_types, agent_name}` with `api()` from `web/lib/api.ts`. `web/next.config.ts` rewrites `/api/*` to `http://127.0.0.1:8301`, so the browser never talks to the API port directly. Types for the response are in `web/lib/types.ts`.

## 2. The route

`ask()` in `app.py` validates the body with `AskIn` and calls `copilot().ask(...)`. Nothing else happens in the route.

## 3. `Copilot.ask()` in `api/copilot/service.py`

This is the whole pipeline. Each step is wrapped in `Tracer.call()`, which times it and records a typed input and output (models in `api/copilot/tools.py`). That list becomes the Trace tab.

1. **Redact the question.** `redact.redact()` replaces emails, phone numbers, card numbers (Luhn checked) and the customer's own patterns from the YAML (for Ledgerly `LDG-123456` becomes `[ACCOUNT_ID]`). Placeholders are then removed from the search text, so `[EMAIL]` is not searched for.
2. **Search.** `HybridIndex.search()` in `retrieval.py`. The query is expanded with the customer glossary (`glossary.expand()`, matching on stemmed tokens, so "okta" also searches "SSO"). Each chunk gets a BM25 score and a cosine score from the embedder (`embeddings.py`: a hashing embedder offline, OpenAI with a key). The two rankings are merged with reciprocal rank fusion. The chunks live in memory, loaded from SQLite when `Copilot` starts.
3. **Draft mode: public only.** If the agent asked for a customer draft, a second search runs with `public_only=True`. Only those chunks can be quoted. Internal hits (tickets, runbooks) are kept aside as `internal_evidence` for the agent to read.
4. **Guard.** `guard.check()` decides before any answer is written. It measures how much of the question the top chunks cover (IDF weighted, so a missing rare word like "PayPal" counts a lot), how strong the best BM25 score is, and whether the question asks for someone's email, phone or card (`asks_for_personal_data()`). Thresholds come from the customer YAML. Not covered means "I don't know, escalate". If only internal sources cover a draft question, the reply says so (`internal_only_text()`) instead of quoting them.
5. **Freshness.** `freshness.resolve()` looks at the retrieved passages for the same subject with different numbers ("300 requests per minute" vs "600 requests per minute"). It keeps the stronger one: an official source (help centre, guide, release note) beats a ticket, and a newer date beats an older one. Sentences that describe the past ("Previously", "At the time") are ignored. The losing passage is removed from what the composer sees, and `Conflict.note()` writes "Newer source overrides older ticket: ..." for the answer and the trace.
6. **Compose.** `Copilot._compose()` calls `compose.compose_extractive()` in demo mode: score each sentence of the top passages (and other sections of the best document, `_siblings()`) against the question, pick up to three, cite each one. With `OPENAI_API_KEY` the model writes from numbered passages and `compose.py` checks every claim against its cited passage; if any claim fails, the extractive answer is used.
7. **Output redaction.** The answer and every citation text go through `redact()` again.
8. **Draft.** In draft mode `_create_draft()` wraps the answer in a greeting and sign-off and stores it as `pending_review`. There is no send endpoint anywhere.
9. **Save.** `store.save_trace()` writes the whole response to the `traces` table and `store.audit()` writes one line to the `audit` table. The JSON goes back to the browser.

The Ask page shows the answer, each citation with its "Updated" date (`components/SourceBadges.tsx`), the freshness notes, internal evidence, and the Helpful / Wrong buttons (`components/AskExtras.tsx`).

## 4. Ingest: how chunks get into SQLite

`Copilot.reindex()` calls `connectors.build_connectors(cfg)` (one connector per source in the YAML) and then `ingest.ingest()`.

- Connectors (`connectors.py`): `MarkdownFolderConnector`, `SitemapConnector` (reads a sitemap, fetches each page, keeps the main text with `html_to_doc_text()`), `TicketsCsvConnector` (only resolved tickets, drops the email and phone columns). Each yields `RawDoc` with a date and a visibility.
- A whole source that cannot be read (missing folder, missing sitemap) raises `SourceError`. A single bad item (a CSV row without an id, a page that does not load) is recorded in the connector's `errors` list.
- `ingest()` redacts each document, hashes it, and re-chunks only documents whose hash changed (`chunking.chunk_document()`: never across a heading). For each source it writes a row in `source_runs` with status `ok`, `incomplete` or `error` and the errors. If a source errored, returned nothing, or was incomplete, its existing documents are kept. Nothing is deleted on a bad run.
- The Sources page reads `GET /api/sources/status` and shows that status and the error text per source.

## 5. Feedback and the regression set

The Helpful / Wrong buttons post to `POST /api/feedback`, which calls `Copilot.feedback()`. It checks the trace exists and the optional "correct source" is a real document, then inserts a row in `feedback` and an audit line. The Overview page reads `GET /api/feedback` (counts plus the latest items).

`make export-feedback` (`copilot.cli export-feedback`) appends every "wrong" item to `evals/regressions.jsonl`, which is committed. `make eval` runs `evals/run_eval.py --regressions`: each item is asked again and counts as fixed only if the answer changed and now cites the correct source.

## 6. Evals

`evals/run_eval.py` builds a fresh in-memory index from the fixtures, asks every question in a JSONL set and scores retrieval hit, key facts, citations, faithfulness, refusals, PII leaks and internal leaks in drafts. `make eval` runs the dev set, the held-out set, the blind set (report only, but still hard-fails on any leak) and the regression set. `evals/seeded_bugs.py` (`make eval-bugs`) re-runs the dev set with each `COPILOT_BUG` switched on and checks that every broken build fails. `web/scripts/eval-snapshot.mjs` turns the result files into `web/lib/evalSnapshot.ts`, which the landing page reads, so the numbers there are never typed by hand.

## Where the data lives

| Table | Written by | Holds |
|---|---|---|
| `documents`, `chunks` | `ingest.ingest()` | redacted text, hash, date, source type, visibility, vectors |
| `source_runs` | `ingest._source_run()` | last status and errors per source |
| `traces` | `store.save_trace()` | full response of every question |
| `drafts` | `Copilot._create_draft()`, `review_draft()` | draft text and review state |
| `feedback` | `Copilot.feedback()` | helpful / wrong, correct source |
| `audit` | `store.audit()` | who did what, when |
