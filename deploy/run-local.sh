#!/usr/bin/env bash
# make deploy-local: build and run the production setup on this machine, without Docker.
# Same processes as the VM (uvicorn with no reload and no access log, Next.js standalone
# server.js), same env template, its own database under var/deploy-local/.
# Runs the smoke test once both are up, then stays in the foreground. Ctrl-C stops both.
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT="$(pwd)"

API_PORT="${API_PORT:-8301}"
WEB_PORT="${WEB_PORT:-3301}"
DATA="${COPILOT_DATA_DIR:-$ROOT/var/deploy-local}"

for port in "$API_PORT" "$WEB_PORT"; do
  if lsof -nP -iTCP:"$port" -sTCP:LISTEN >/dev/null 2>&1; then
    echo "port $port is already in use. Stop that process or pick others: make deploy-local API_PORT=... WEB_PORT=..." >&2
    exit 1
  fi
done

echo "== build: python deps and the local model"
[ -x .venv/bin/python ] || python3 -m venv .venv
.venv/bin/pip install -q -r api/requirements.txt
.venv/bin/pip install -q -r api/requirements-embed.txt || echo "numpy not installed: hashing embedder only"
.venv/bin/python scripts/fetch_model.py >/dev/null 2>&1 || echo "model not downloaded: hashing embedder only"

echo "== build: web (standalone, /api proxied to http://127.0.0.1:$API_PORT)"
(cd web && { [ -d node_modules ] || npm ci --no-audit --no-fund; })
(cd web && API_URL="http://127.0.0.1:$API_PORT" NEXT_TELEMETRY_DISABLED=1 npm run build >/dev/null)
rm -rf web/.next/standalone/.next/static web/.next/standalone/public
cp -r web/.next/static web/.next/standalone/.next/static
cp -r web/public web/.next/standalone/public

echo "== env: deploy/copilot.env.template with local paths and ports; anything you set yourself wins"
mkdir -p "$DATA/backups"
while IFS='=' read -r key value; do
  case "$key" in ''|\#*) continue ;; esac
  [ -n "${!key+x}" ] || export "$key=$value"
done < deploy/copilot.env.template
export API_PORT WEB_PORT COPILOT_DB="$DATA/${COPILOT_CUSTOMER:-ledgerly}.db" COPILOT_BACKUP_DIR="$DATA/backups" \
  COPILOT_CORS_ORIGINS="http://localhost:$WEB_PORT,http://127.0.0.1:$WEB_PORT"

if [ -f "$COPILOT_DB" ]; then
  echo "== upgrade: backing up the existing database first"
  (cd api && "$ROOT/.venv/bin/python" -m copilot.backup create --db "$COPILOT_DB" --dir "$COPILOT_BACKUP_DIR")
fi

echo "== start: API on 127.0.0.1:$API_PORT, web on 127.0.0.1:$WEB_PORT (logs in $DATA/*.log)"
(cd api && exec "$ROOT/.venv/bin/python" -m uvicorn copilot.app:app --host 127.0.0.1 --port "$API_PORT" \
  --no-access-log --proxy-headers >>"$DATA/api.log" 2>&1) &
API_PID=$!
(cd web/.next/standalone && PORT="$WEB_PORT" HOSTNAME=127.0.0.1 NODE_ENV=production exec node server.js \
  >>"$DATA/web.log" 2>&1) &
WEB_PID=$!
stop() { kill $API_PID $WEB_PID 2>/dev/null || true; wait 2>/dev/null || true; echo "stopped"; }
trap stop EXIT
trap 'exit 0' INT TERM

API_PORT="$API_PORT" WEB_PORT="$WEB_PORT" bash deploy/smoke.sh
echo "running: dashboard http://127.0.0.1:$WEB_PORT/app  API http://127.0.0.1:$API_PORT/api/health (Ctrl-C stops)"
wait
