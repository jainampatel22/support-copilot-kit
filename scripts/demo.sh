#!/usr/bin/env bash
# Runs the API and the web UI together. Ctrl-C stops both.
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT="$(pwd)"
API_PORT="${API_PORT:-8301}"
WEB_PORT="${WEB_PORT:-3301}"

(cd api && exec "$ROOT/.venv/bin/python" -m uvicorn copilot.app:app --host 127.0.0.1 --port "$API_PORT") &
API_PID=$!
(cd web && API_URL="http://127.0.0.1:$API_PORT" exec npx next dev -p "$WEB_PORT") &
WEB_PID=$!

cleanup() {
  kill "$API_PID" "$WEB_PID" 2>/dev/null || true
  pkill -P "$WEB_PID" 2>/dev/null || true
  wait 2>/dev/null || true
}
trap cleanup EXIT INT TERM

echo "API  http://127.0.0.1:$API_PORT/api/health"
echo "Web  http://localhost:$WEB_PORT"
wait
