-include .env
export

PY ?= python3
VENV := .venv
VPY := $(CURDIR)/$(VENV)/bin/python
API_PORT ?= 8301
WEB_PORT ?= 3301

.PHONY: setup embed-model deploy-local smoke backup restore db-check ingest api web demo eval eval-live eval-bugs test mcp mcp-test screenshots export-feedback check-config clean

$(VPY):
	$(PY) -m venv $(VENV)
	$(VPY) -m pip install -q --upgrade pip
	$(VPY) -m pip install -q -r api/requirements-dev.txt
	-$(VPY) -m pip install -q -r api/requirements-embed.txt

# The small local embedding model (30 MB, once, checksum-pinned). Without it the copilot
# falls back to the hashing embedder and still runs.
embed-model: $(VPY)
	-$(VPY) scripts/fetch_model.py

web/node_modules:
	cd web && npm install --no-audit --no-fund

setup: $(VPY) web/node_modules embed-model

# A broken source prints its error but does not stop the demo: the Sources page shows it too.
ingest: $(VPY)
	-cd api && $(VPY) -m copilot.cli ingest $(if $(ALLOW_REMOVALS),--allow-removals,)

api: $(VPY)
	cd api && $(VPY) -m uvicorn copilot.app:app --host 127.0.0.1 --port $(API_PORT)

web: web/node_modules
	cd web && API_URL=http://127.0.0.1:$(API_PORT) npx next dev -p $(WEB_PORT)

demo: setup ingest
	API_PORT=$(API_PORT) WEB_PORT=$(WEB_PORT) ./scripts/demo.sh

eval: $(VPY)
	COPILOT_MODE=demo $(VPY) evals/run_eval.py --injection
	@echo
	COPILOT_MODE=demo $(VPY) evals/run_eval.py --golden evals/dev-paraphrase.jsonl --out evals/results/dev-paraphrase.json --report-only
	@echo
	COPILOT_MODE=demo $(VPY) evals/run_eval.py --golden evals/holdout.jsonl --out evals/results/holdout.json
	@echo
	COPILOT_MODE=demo $(VPY) evals/run_eval.py --golden evals/blind.jsonl --out evals/results/blind.json --report-only
	@echo
	COPILOT_MODE=demo $(VPY) evals/run_eval.py --injection-holdout
	@echo
	COPILOT_MODE=demo $(VPY) evals/run_eval.py --regressions
	@node web/scripts/eval-snapshot.mjs

eval-live: $(VPY)
	$(VPY) evals/live_eval.py

eval-bugs: $(VPY)
	COPILOT_MODE=demo $(VPY) evals/seeded_bugs.py
	@node web/scripts/eval-snapshot.mjs

export-feedback: $(VPY)
	cd api && $(VPY) -m copilot.cli export-feedback

check-config: $(VPY)
	cd api && $(VPY) -m copilot.cli check-config

test: $(VPY)
	cd api && $(VPY) -m pytest -q

screenshots: web/node_modules
	cd web && WEB_URL=http://localhost:$(WEB_PORT) node scripts/screenshots.mjs

# Production setup on this machine (no Docker): standalone web build, uvicorn without reload,
# env from deploy/copilot.env.template, database in var/deploy-local/. Runs the smoke test, then stays up.
deploy-local:
	API_PORT=$(API_PORT) WEB_PORT=$(WEB_PORT) bash deploy/run-local.sh

# Smoke test any running deployment (make demo or make deploy-local).
smoke:
	API_PORT=$(API_PORT) WEB_PORT=$(WEB_PORT) bash deploy/smoke.sh

# SQLite backups (online, safe while the API runs). Restore needs the API stopped.
backup: $(VPY)
	cd api && $(VPY) -m copilot.backup create $(if $(COPILOT_DB),--db $(COPILOT_DB)) $(if $(BACKUP_DIR),--dir $(BACKUP_DIR))

restore: $(VPY)
	cd api && $(VPY) -m copilot.backup restore $(abspath $(FILE)) $(if $(COPILOT_DB),--db $(COPILOT_DB))

db-check: $(VPY)
	cd api && $(VPY) -m copilot.backup check $(if $(COPILOT_DB),--db $(COPILOT_DB))

# MCP server over stdio for any MCP client (read-only: search_docs, answer_with_citations, get_source).
# Needs the API running (make api or make deploy-local). COPILOT_MCP_TOKEN opens internal sources.
mcp: $(VPY)
	$(VPY) mcp/copilot_mcp.py

# Starts the MCP server over stdio and calls every tool, with and without the internal token.
mcp-test: $(VPY)
	cd api && $(VPY) -m pytest -q tests/test_mcp.py

clean:
	rm -rf data var web/.next
