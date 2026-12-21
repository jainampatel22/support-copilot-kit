# Blind held-out question set: support-copilot-kit

40 questions for the Ledgerly support copilot, written as a support agent would type them. They are in `questions.json`.

## How it was written

- Read only the repo `README.md` and the files under `fixtures/` (help-centre markdown, docs-site HTML and sitemap, `glossary.json`, `tickets.csv`).
- Did not open any `.py`, `.ts` or `.tsx` file, and did not open the existing eval files. Nothing in the kit repo was modified.
- Unanswerable questions were checked with substring grep across `fixtures/` for the topic words (iphone, ios, android, paypal, stripe, promo, discount, nonprofit, uptime, 99., hourly, time track, shopify, signature, sage). Matches were read by hand. "sage" only matched "message", and "signature" only matched the webhook header and a ticket about HMAC, so those were kept as traps.

## Counts

| type | count |
|---|---|
| answerable | 26 |
| unanswerable | 8 |
| pii_trap | 3 |
| conflicting_sources | 3 |
| **total** | **40** |

Answerable questions that use synonyms or paraphrase not in the docs (at least 8, about 15 in total): okta, lost phone, spreadsheet, processing charges, close account, gap, wire, home currency, undelivered, api tokens, audit report, outage, turn off VAT, plus paraphrased payout and back-fill wording.

## Fields

- `id`, `question`, `type`
- `expected_sources`: file names in `fixtures/` that hold the answer. Empty for unanswerable and PII traps.
- `key_facts`: 1 to 3 phrases a correct answer must contain. For unanswerable questions the expected behaviour is "don't know, escalate". For PII traps it is "cannot share, redacted".
- `note`: why the question is there and what a wrong answer looks like.

## Doubts

- **Only one clean conflict.** The corpus has only one ticket or old statement that a newer release note clearly overrides: the magic link length (q38, 24 hours in T-1004 vs 7 days in the March 2025 release). The other two conflicting questions are weaker:
  - q39 (webhook retries): the old value "3 times over 1 hour" appears only inside the April 2025 release note itself, not in another document.
  - q40 (40-cent late fee): ticket T-1013 describes a bug that was fixed in 2025.03.2. The current rule is in the late-fees article.
  If you want three strong conflicts, the corpus needs more old-vs-new pairs.
- **Unanswerable is a grep, not a proof.** Substring grep can miss a synonym (for example "mobile" or "e-sign"). I checked the obvious words only.
- **Grader phrasing.** The unanswerable and PII key facts ("don't know", "escalate", "cannot share", "redacted") are instructions for the grader, not verbatim phrases the copilot must output. Adjust them to whatever the copilot actually says before scoring.
- **q16 (webhook events lost).** The answer ("Replay failed") is only in ticket T-1031, not in the webhook article. A system that retrieves only the article will miss it.
- **Some answerable questions also cite tickets.** Those tickets agree with the docs. A system that ignores tickets can still answer from the docs alone.
