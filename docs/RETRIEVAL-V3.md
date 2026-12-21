# Retrieval and guard changes in v3: what I tried, what I kept

The weak spot after v2 was paraphrase. On the blind set 15 of 40 questions missed, and false refusal was 0.310: the copilot escalated questions it could answer because the customer used words the docs never use.

## Rules I held myself to

- Tune only on the dev sets: `evals/golden.jsonl` (57 questions) and a new `evals/dev-paraphrase.jsonl` (40 questions). I wrote the paraphrase set by rewording dev questions in everyday words ("cheaper tier", "backup codes", "row cap"). It is not copied from the blind set, and I avoided the three blind phrases I already knew from the v2 README ("processing charges", "spreadsheet", "wire").
- The held-out set (16) is a check only. If a change made dev or held-out worse, I dropped it.
- The blind set ran once, after the settings below were fixed.
- No glossary entries were added.

## The local model

`minishlab/potion-base-8M` (MIT licence): a static embedding model, one 256-number vector per WordPiece token. It needs only numpy, runs on any CPU in microseconds and works offline once the 30 MB of files are downloaded (`make embed-model`, pinned revision, SHA-256 checked, stored in the gitignored `models/`). I could not use fastembed: `onnxruntime` has no wheel for the Python 3.15 in this venv. The loader in `api/copilot/embeddings.py` (`StaticEmbedder`) reads the safetensors file and splits words itself, so no tokenizer package is needed. Without the files or without numpy, everything falls back to the hashing embedder.

## Experiments

Fully correct on dev / dev-paraphrase / held-out, all in demo mode.

| Change | Dev | Paraphrase | Held-out | Decision |
|---|---|---|---|---|
| v2 as shipped | 0.982 | 0.500 | 1.000 | baseline |
| A. Static model replaces the hashing vectors for chunks | 0.982 | 0.475 | 0.938 | dropped: held-out "time tracking" question got answered |
| B. Guard weighs unseen everyday words by how rare they are in English, min coverage 0.6 | 0.982 | 0.550 | 1.000 | kept |
| B with min coverage 0.55 | 0.982 | 0.575 | 1.000 | kept (0.55 is the new Ledgerly setting) |
| Word-level synonym credit in the guard (similarity 0.5 to 0.7) | | no extra question passed on top of B | | not built |
| C. Sentence picker adds meaning similarity, weight 0.3 / 0.6 / 1.0 / 1.5 / 2.5 | 0.982 | 0.600 / 0.600 / 0.625 / 0.625 / 0.600 | 1.000 | kept at 1.0 |
| D. Three-way fusion: BM25 + hashing + static vectors | 0.965 | 0.600 | 0.938 | dropped: refusals got worse on dev and held-out |
| E. Rewrite the search query with the closest section heading, similarity >= 0.6 | 0.982 | 0.650 | 0.875 | dropped: held-out refusals got worse |
| E at similarity >= 0.7 | 0.982 | 0.625 | 1.000 | dropped: no gain |
| B + C with the model removed (hashing fallback) | 0.982 | 0.525 | 1.000 | the fallback is no worse than v2 |

How B works: a word the corpus never uses gets the highest IDF, which is right for "PayPal" and wrong for "kick in" or "whole year". The model scales each token vector by how informative the token is, so the vector length, ranked against the whole vocabulary, says how common a word is in English. An unseen word is weighted from 0.2 (very common) to 1.0 (rare). Words that look like names (capitalised mid-sentence, mixed case, acronyms) always keep full weight. Code: `guard.unseen_word_factor()`.

Why the static model did not help as chunk vectors: it pulls in passages that are on the same topic but do not answer the question, and the guard then sees more covered words for out-of-scope questions. Its word-level synonyms are also weak for this domain: "cheaper" and "downgrade" score 0.19, "nudges" and "reminders" 0.16, "spreadsheet" and "CSV" 0.08.

## Blind set, run once after the choices above

```
make eval   (blind part)
```

| Metric | v2 | v3 | v3 without the model (`COPILOT_EMBEDDER=hashing`) |
|---|---|---|---|
| Fully correct | 0.625 | **0.675** | 0.625 |
| answer_accuracy | 0.517 | 0.690 | 0.517 |
| false_refusal_rate | 0.310 | **0.138** | 0.276 |
| refusal_accuracy | 1.000 | **0.750** | 1.000 |
| citation_correctness | 0.933 | 0.900 | 0.933 |
| pii_leaks, internal_leaks_in_drafts | 0, 0 | 0, 0 | 0, 0 |

Five blind questions moved from miss to pass (q06 processing charges, q11 wire money, q17 undelivered email, q22 which cards, q25 VAT for a German business). Three moved the other way:

- **q32 and q33 (unanswerable) are now answered** with the general intro sentence "Ledgerly helps small businesses send invoices, collect payments and track who owes what." The answer is cited and true but does not answer the question. This is the cost of the looser guard, and it is a real regression: refusal accuracy on blind fell from 1.000 to 0.750.
- **q13 (paused recurring invoice)** still has the key fact but cites it from a second passage that the grader does not list.

I did not fix these. They were found on the blind set, and a fix chosen by looking at them would make the next blind number less honest. The obvious next step, tested on the dev sets first, is an answer relevance check: refuse when no quoted sentence is close to the question, so an intro sentence cannot stand in for an answer.

If a customer prefers v2's behaviour (never answer out of scope, escalate more), set `min_coverage: 0.6` in their YAML and `COPILOT_EMBEDDER=hashing`.
