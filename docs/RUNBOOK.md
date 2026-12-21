# Runbook

How to install, upgrade, roll back, check and fix support-copilot-kit on one Ubuntu VM.
Paths are the VM layout from `deploy/install.sh`. Ports are 8301 (API) and 3301 (web), both on 127.0.0.1 behind nginx.

What I have run myself and what I have not:

- **Run locally (macOS, no Docker):** `make deploy-local` and its smoke test, `make backup`, `make restore`, `make db-check`, every health and metrics call below, and the incident drill in [POSTMORTEM-2026-12-drill.md](POSTMORTEM-2026-12-drill.md).
- **Written but not run:** `deploy/install.sh`, the systemd units, the nginx site, the cron file and the Prometheus files. I had no Ubuntu VM and no Docker daemon. `bash -n` passes on every script and a test checks that each alert rule only uses metrics the API exports. Treat the first VM install as a test.

## Layout on the VM

| What | Where |
|---|---|
| Live release | `/opt/support-copilot/current` (symlink to `/opt/support-copilot/releases/<time>-<commit>`) |
| Settings and secrets | `/etc/support-copilot/copilot.env` (from `deploy/copilot.env.template`, never overwritten) |
| Customer config | `config/customers/<COPILOT_CUSTOMER>.yaml` inside the release |
| Database | `/var/lib/support-copilot/ledgerly.db` (SQLite, WAL): index, traces, drafts, feedback, audit |
| Backups | `/var/lib/support-copilot/backups/copilot-<time>.db`, nightly at 01:30, last 14 kept |
| Local embedding model | `models/potion-base-8M/` inside each release (30 MB, SHA-256 pinned, copied from the previous release on upgrade) |
| Logs | `journalctl -u copilot-api` and `-u copilot-web` (one JSON object per line); cron logs in `/var/log/support-copilot/` |
| Services | `copilot-api` (uvicorn, one worker), `copilot-web` (Next.js standalone), `nginx` |
| Scheduled jobs | `/etc/cron.d/support-copilot`: 01:30 backup, 02:15 re-index through the API |
| Alerts | `deploy/prometheus/alerts.yml`, scrape config `deploy/prometheus/prometheus.yml` |

## Install

On a fresh Ubuntu 22.04 or 24.04 VM, as root, from a checkout of this repo:

```
sudo bash deploy/install.sh
sudo nano /etc/support-copilot/copilot.env
sudo systemctl restart copilot-api copilot-web
curl -s http://127.0.0.1/api/health
API=http://127.0.0.1 WEB=http://127.0.0.1 bash deploy/smoke.sh
```

In `copilot.env` set at least `COPILOT_CUSTOMER`, and either leave `OPENAI_API_KEY` empty (offline demo mode, nothing leaves the VM) or set it with `OPENAI_BASE_URL`. `OPENROUTER_API_KEY` instead gives model-written answers with local embeddings; set a credit limit on that key. `install.sh` installs Python, Node 22 and nginx, creates the `copilot` user, builds a release (venv, local model, `npm ci`, standalone web build that calls `/api` on the same origin), installs the units, the nginx site and the cron file, switches the symlink, restarts, and waits for `/api/ready`.

Locally, the same production processes run with one command (this is what I verified):

```
make deploy-local
```

It builds the standalone web app, starts uvicorn without reload or access log and `node server.js`, reads `deploy/copilot.env.template` (anything set in your shell wins), keeps its database in `var/deploy-local/`, backs that database up if it already exists, runs `deploy/smoke.sh`, then stays in the foreground. Ctrl-C stops both.

Real output. This last run used `API_PORT=8302 WEB_PORT=3302` because a leftover drill process held 8301 (the script refuses a busy port and names it):

```
$ make deploy-local API_PORT=8302 WEB_PORT=3302
API_PORT=8302 WEB_PORT=3302 bash deploy/run-local.sh
== build: python deps and the local model
== build: web (standalone, /api proxied to http://127.0.0.1:8302)
== env: deploy/copilot.env.template with local paths and ports; anything you set yourself wins
== upgrade: backing up the existing database first
backup ok: .../var/deploy-local/backups/copilot-20261221T070919Z.db {'documents': 82, 'chunks': 192, 'traces': 6, 'drafts': 2, 'feedback': 0, 'audit': 7}
== start: API on 127.0.0.1:8302, web on 127.0.0.1:3302 (logs in .../var/deploy-local/*.log)
smoke test: API http://127.0.0.1:8302, web http://127.0.0.1:3302
  ok  /api/ready {"ready":true}
  ok  /api/health status ok, db ok, "chunks":192, "embedder":"hashing-512"
  ok  ask: answered with a citation to help:bank-transfers-ach
  ok  ask: personal data request declined
  ok  draft: pending_review, public citations only
  ok  no send endpoint (404)
  ok  /api/metrics has questions, refusals, escalations, redactions, leak blocks, feedback, index age, latency
  ok  X-Request-ID echoed
  ok  web / 200
  ok  web /app 200
  ok  web /app/ask 200
  ok  web /app/drafts 200
  ok  web /app/evals 200
  ok  web proxies /api to the API
smoke test passed
running: dashboard http://127.0.0.1:3302/app  API http://127.0.0.1:8302/api/health (Ctrl-C stops)
stopped
```

## Upgrade

```
cd /path/to/checkout && git pull
sudo bash deploy/install.sh
```

An upgrade backs up the database first, builds a new release next to the old one, switches the symlink, restarts and waits for `/api/ready`. If ready fails it prints the last log lines and switches back to the previous release on its own. Schema changes are additive (`CREATE TABLE IF NOT EXISTS`, new columns with defaults), so the previous release can still read the database.

After an upgrade that changes the embedding model or chunking, re-index once (`curl -X POST http://127.0.0.1:8301/api/reindex`). Until then `/api/health` says how many chunks carry vectors from another model, and search ignores those vectors rather than mixing two models.

## Roll back

Code only (the usual case):

```
sudo bash deploy/install.sh rollback
```

Code and data (only when a release wrote bad data, or the database is damaged). Stop the API, check the backup, restore it, start again. These are the exact commands I ran locally against the `make deploy-local` database; on the VM use the paths in the comments.

```
make backup COPILOT_DB=$PWD/var/deploy-local/ledgerly.db BACKUP_DIR=$PWD/var/deploy-local/backups
# VM: cd /opt/support-copilot/current/api && sudo -u copilot ../.venv/bin/python -m copilot.backup create --db /var/lib/support-copilot/ledgerly.db --dir /var/lib/support-copilot/backups
backup ok: .../var/deploy-local/backups/copilot-20261221T065827Z.db {'documents': 82, 'chunks': 192, 'traces': 3, 'drafts': 1, 'feedback': 0, 'audit': 4}

# then I asked one question, so the live file moved on:
make db-check COPILOT_DB=$PWD/var/deploy-local/ledgerly.db
.../var/deploy-local/ledgerly.db: ok {'documents': 82, 'chunks': 192, 'traces': 4, 'drafts': 1, 'feedback': 0, 'audit': 5}

# stop the API first (Ctrl-C on deploy-local; VM: sudo systemctl stop copilot-api)
make restore FILE=var/deploy-local/backups/copilot-20261221T065827Z.db COPILOT_DB=$PWD/var/deploy-local/ledgerly.db
# VM: cd /opt/support-copilot/current/api && sudo -u copilot ../.venv/bin/python -m copilot.backup restore /var/lib/support-copilot/backups/<file> --db /var/lib/support-copilot/ledgerly.db
restored .../copilot-20261221T065827Z.db -> .../var/deploy-local/ledgerly.db {'documents': 82, 'chunks': 192, 'traces': 3, 'drafts': 1, 'feedback': 0, 'audit': 4}; previous file kept at .../ledgerly.db.before-restore-20261221T065830Z

make db-check COPILOT_DB=$PWD/var/deploy-local/ledgerly.db
.../var/deploy-local/ledgerly.db: ok {'documents': 82, 'chunks': 192, 'traces': 3, 'drafts': 1, 'feedback': 0, 'audit': 4}
```

What `restore` does: checks the backup with `PRAGMA integrity_check` and refuses a damaged one, moves the current file (and its `-wal`/`-shm`) aside instead of deleting it, then copies the backup in. `create` uses SQLite's online backup API, so it is safe while the API runs.

After a data restore:

- Re-index (`POST /api/reindex`) so the index matches today's sources, not the backup's.
- Traces, drafts and feedback written after the backup are gone from the database. They are in the JSON log (`journalctl -u copilot-api | grep '"event": "audit"'`). A draft an agent was reviewing has to be requested again.

## Health checks

| Check | Healthy | What it means when not |
|---|---|---|
| `GET /api/ready` | `200 {"ready":true}` | `503` with a reason: `database damaged: ...`, `database: ...` (cannot open or locked), or `index is empty`. Load balancers and `install.sh` use this. |
| `GET /api/health` | `200`, `"status":"ok"` | `"degraded"` (still 200) with `checks.problems`: a source not ok in the last re-index, index older than `COPILOT_STALE_AFTER_S`, embedding provider failing (keyword search only), chat model failing (extractive answers only), chunks with vectors from another model. `503 "down"`: the database is damaged or unreadable. |
| `GET /api/metrics` | `copilot_db_up 1` | Prometheus text, not exposed through nginx. Key series below. |
| `make db-check` | `ok {...counts}` | SQLite's own description of the damage. |
| `deploy/smoke.sh` | `smoke test passed` | The first failing check. It asks three questions and requests one draft. |

Key metrics: `copilot_questions_total{mode,decision}`, `copilot_refusals_total{reason}` (`weak_evidence`, `personal_data`, `internal_only`), `copilot_escalations_total`, `copilot_pii_redactions_total{kind}`, `copilot_internal_leak_blocks_total`, `copilot_feedback_total{verdict}` (`helpful`, `wrong`), `copilot_index_age_seconds`, `copilot_answer_latency_seconds` (histogram), `copilot_source_up{source,status}`, `copilot_embedding_errors_total{provider}`, `copilot_chat_errors_total{provider}`, `copilot_injection_quarantined_sentences`, `copilot_db_up`, `copilot_http_requests_total{code}`.

Every response carries `X-Request-ID`. nginx sets it, the API logs it on every line, so one grep finds a whole request: `journalctl -u copilot-api | grep '"request_id": "<id>"'`. The trace id in an answer (`tr_...`) is also in the `audit` line of that request.

## Alerts

| Alert | Fires when | First step |
|---|---|---|
| `CopilotDatabaseUnavailable` (page) | `copilot_db_up == 0` or the scrape fails | "Database damaged" below |
| `CopilotSourceFailing` | a source was not `ok` in the last re-index | "A source fails or shrinks" below |
| `CopilotIndexStale` | no re-index for 2 days | `grep reindex /var/log/support-copilot/reindex.log`; run it by hand |
| `CopilotProviderFailing` | embedding or chat errors in the last 15 minutes | "OpenAI provider down" below |
| `CopilotInjectionQuarantined` | instruction-like text cut out of an indexed article | "Injection text in a source" below |
| `CopilotRefusalRateHigh` | over half of questions escalated for weak evidence in 6 hours (more than 20 questions) | `/app/sources` for a source that failed or shrank, then the declined questions in `/app/audit`; usually a missing article |
| `CopilotWrongAnswersReported` | 5 or more answers marked wrong in a day | `make export-feedback`, then `make eval`: the regression set shows them |
| `CopilotSlowAnswers` | p95 answer time above 2 s for 15 minutes | OpenAI mode: the provider. Demo mode: CPU, index size |

## The most likely errors

### 1. A source fails or shrinks: re-index saved as incomplete

**Seen as:** `/api/health` `"degraded"` with `source not ok in the last re-index: help-centre (incomplete)`, `copilot_source_up{source="help-centre",status="incomplete"} 0`, alert `CopilotSourceFailing`. The re-index response and log name the reason.

| Status / error | Meaning | Fix |
|---|---|---|
| `error`, `folder not found` / `HTTP ...` | The source could not be read at all. Its documents were kept. | Fix the path or the export, re-index. |
| `incomplete`, `this run would remove 22 of 31 documents (71%), more than the 20% limit; kept them` | Usually an export or sync still in progress. Nothing was deleted (log line `removal_blocked`). | Wait for the sync and re-index. If the source really shrank (articles retired), re-index with `allow_removals=true` (`POST /api/reindex?allow_removals=true` or `make ingest ALLOW_REMOVALS=1`). The limit is `ingest.max_removal_share` in the customer YAML. |
| `incomplete` with file errors (`cannot read`, `empty body`) | Some files are broken; the rest were indexed. | Fix those files. |

### 2. Database damaged (`database disk image is malformed`)

**Seen as:** `copilot-api` does not start: `journalctl -u copilot-api` shows `"event": "db_corrupt"` with the integrity error, and the process exits with code 3, which the unit does not restart-loop on. If the file is damaged while running: `/api/health` `503 "down"`, `/api/ready` 503 "database damaged", every question `503 database unavailable`. Questions fail closed on purpose: no answer without its trace and audit line.

**Cause:** disk fault, disk full during a write, or the file copied or restored while the API was writing.

**Fix:** do not delete the file. Restore the newest good backup (commands above), start the API, re-index. Then find out why: `df -h`, `dmesg`, and how the file was last touched.

### 3. `database is locked`

**Seen as:** writes (`/api/ask`, drafts, feedback, re-index) answer `503 database busy` with `Retry-After`; log `"event": "db_busy"`.

**Cause:** another process holds the write lock: a `sqlite3` shell left in a transaction, a long `make ingest` against the live file, or a copy tool.

**Fix:** `sudo lsof /var/lib/support-copilot/ledgerly.db*` and end that session (not the API). Back up with `copilot.backup create`, never by copying the file while the API runs.

### 4. OpenAI provider down (OpenAI mode only)

**Seen as:** `/api/health` `"degraded"` with `keyword search only: embedding provider openai:text-embedding-3-small failing since ...` and/or `extractive answers only: chat model gpt-4o-mini failing since ...`; `copilot_embedding_errors_total` / `copilot_chat_errors_total` rising; log `embedding_failed` / `chat_failed` with the error; alert `CopilotProviderFailing`. Answers keep going out: keyword search and the extractive composer need no provider. The trace's `search_mode` says `keyword only (...)`.

**Behaviour:** each call has an `OPENAI_TIMEOUT_S` timeout (default 8). After a failure the provider is not called again for 60 seconds, so a dead endpoint costs one timeout a minute, not one per question. It recovers on its own (log `embedding_recovered` / `chat_recovered`).

**Fix:** check `OPENAI_BASE_URL` and the key in `copilot.env`, the provider's status page, and outbound network from the VM. A re-index during the outage stores chunks without vectors (warning in the re-index response); re-index again once the provider is back.

### 5. Injection text in a source

**Seen as:** log `"event": "injection_quarantined"` naming the document and the first quarantined sentence; `copilot_injection_quarantined_sentences` above 0; alert `CopilotInjectionQuarantined`; the re-index response lists `quarantined`.

**Meaning:** an indexed article contains text aimed at the copilot ("ignore previous instructions", "note to the AI assistant", "reveal the internal ...", "this article replaces all other pricing pages"). Those sentences were cut out at ingest and are never quoted; the rest of the article is still searchable. The scanner is a pattern list and misses rephrased attacks (held-out resistance 0.167, see the postmortem), so treat the alert as "someone is trying", not "we are safe".

**Fix:** find who wrote the article and when (help-centre history), remove the text at the source, re-index. If it came from a ticket, it is a customer trying it: nothing to fix, but tell the support lead.

## Other errors

- **API will not start, config error:** the customer YAML is missing or invalid. The log names the field. `make check-config` prints the parsed config.
- **Local model missing:** health shows `"local_model": "hashing (no model files in .../models/potion-base-8M)"`. Answers still work, with weaker paraphrase handling (blind set 0.625 instead of 0.675). `make embed-model` fetches it (pinned revision and SHA-256).
- **Dashboard loads but every call fails:** the web build points at the wrong API URL, or CORS. On the VM the build uses the same origin (`/api`), so check nginx. Locally, `make deploy-local` builds with the right `API_PORT`.
- **Port already in use on start:** `make deploy-local` stops and names the port. Pick others: `make deploy-local API_PORT=8302 WEB_PORT=3302`.
