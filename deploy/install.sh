#!/usr/bin/env bash
# Install or upgrade support-copilot-kit on a fresh Ubuntu VM (22.04 or 24.04). Run as root from a checkout:
#
#   sudo bash deploy/install.sh            install, or upgrade to this checkout
#   sudo bash deploy/install.sh rollback   switch back to the previous release
#
# Layout:
#   /opt/support-copilot/releases/<time>-<commit>   code, .venv, local model and web build for one release
#   /opt/support-copilot/current                    symlink to the live release
#   /etc/support-copilot/copilot.env                settings and secrets (never overwritten)
#   /var/lib/support-copilot/<customer>.db          SQLite: index, traces, drafts, feedback, audit; backups/ next to it
#
# An upgrade backs up the database first, switches the symlink, restarts, and checks
# /api/ready. If the check fails it switches back to the previous release on its own.
set -euo pipefail

APP=/opt/support-copilot
ETC=/etc/support-copilot
DATA=/var/lib/support-copilot
SRC="$(cd "$(dirname "$0")/.." && pwd)"

log() { echo "[copilot-install] $*"; }
die() { echo "[copilot-install] ERROR: $*" >&2; exit 1; }
[ "$(id -u)" = 0 ] || die "run as root (sudo)"

env_value() { grep -E "^$1=" "$ETC/copilot.env" | tail -n 1 | cut -d= -f2- || true; }

wait_ready() {
  local port; port="$(env_value API_PORT)"; port="${port:-8301}"
  for _ in $(seq 1 60); do
    curl -fsS "http://127.0.0.1:$port/api/ready" >/dev/null 2>&1 && return 0
    sleep 1
  done
  return 1
}

restart() {
  systemctl daemon-reload
  systemctl restart copilot-api copilot-web
}

previous_release() {
  local cur; cur="$(readlink -f "$APP/current" || true)"
  ls -1d "$APP"/releases/* 2>/dev/null | grep -v -x "$cur" | tail -n 1
}

rollback() {
  local prev; prev="$(previous_release)"
  [ -n "$prev" ] || die "no previous release to roll back to"
  log "rolling back to $prev"
  ln -sfn "$prev" "$APP/current"
  restart
  wait_ready && log "rollback ok" || die "rolled back but /api/ready still fails: journalctl -u copilot-api -n 50"
}

install_packages() {
  log "installing packages"
  apt-get update -q
  apt-get install -y -q python3 python3-venv python3-pip nginx curl ca-certificates git
  if ! command -v node >/dev/null || [ "$(node -p 'process.versions.node.split(".")[0]')" -lt 22 ]; then
    curl -fsSL https://deb.nodesource.com/setup_22.x | bash -
    apt-get install -y -q nodejs
  fi
  python3 -c 'import sys; sys.exit(sys.version_info < (3, 11))' || die "need Python 3.11 or newer"
}

setup_user_and_dirs() {
  id copilot >/dev/null 2>&1 || useradd --system --home "$DATA" --shell /usr/sbin/nologin copilot
  install -d -o copilot -g copilot -m 750 "$DATA" "$DATA/backups" /var/log/support-copilot
  install -d -m 755 "$APP/releases"
  install -d -m 750 -g copilot "$ETC"
  if [ ! -f "$ETC/copilot.env" ]; then
    install -m 640 -g copilot "$SRC/deploy/copilot.env.template" "$ETC/copilot.env"
    log "wrote $ETC/copilot.env from the template; review it (customer, key, internal token)"
  fi
}

build_release() {
  local rev; rev="$(git -C "$SRC" rev-parse --short HEAD 2>/dev/null || echo nogit)"
  REL="$APP/releases/$(date -u +%Y%m%dT%H%M%SZ)-$rev"
  log "building $REL"
  mkdir -p "$REL"
  tar -C "$SRC" --exclude=.git --exclude=.venv --exclude=var --exclude=data --exclude=web/node_modules \
    --exclude=web/.next -cf - . | tar -C "$REL" -xf -
  python3 -m venv "$REL/.venv"
  "$REL/.venv/bin/pip" install -q -r "$REL/api/requirements.txt"
  "$REL/.venv/bin/pip" install -q -r "$REL/api/requirements-embed.txt" || log "numpy not installed: hashing embedder only"
  "$REL/.venv/bin/pip" install -q -r "$REL/mcp/requirements.txt" || log "mcp SDK not installed: MCP server unavailable, API unaffected"
  # Reuse the model from the live release (no download on upgrade), else fetch it once, checksum-pinned.
  if [ -d "$APP/current/models" ]; then cp -r "$APP/current/models" "$REL/models"; fi
  "$REL/.venv/bin/python" "$REL/scripts/fetch_model.py" || log "model not downloaded: hashing embedder only"
  local port; port="$(env_value API_PORT)"
  (cd "$REL/web" && npm ci --no-audit --no-fund && API_URL="http://127.0.0.1:${port:-8301}" NEXT_TELEMETRY_DISABLED=1 npm run build)
  cp -r "$REL/web/.next/static" "$REL/web/.next/standalone/.next/static"
  cp -r "$REL/web/public" "$REL/web/.next/standalone/public"
  chown -R root:copilot "$REL"
}

install_units() {
  install -m 644 "$SRC/deploy/systemd/copilot-api.service" /etc/systemd/system/copilot-api.service
  install -m 644 "$SRC/deploy/systemd/copilot-web.service" /etc/systemd/system/copilot-web.service
  install -m 644 "$SRC/deploy/nginx/support-copilot.conf" /etc/nginx/sites-available/support-copilot
  ln -sfn /etc/nginx/sites-available/support-copilot /etc/nginx/sites-enabled/support-copilot
  rm -f /etc/nginx/sites-enabled/default
  install -m 644 "$SRC/deploy/cron/support-copilot" /etc/cron.d/support-copilot
  nginx -t
  systemctl daemon-reload
  systemctl enable copilot-api copilot-web nginx
}

backup_before_upgrade() {
  local db; db="$(env_value COPILOT_DB)"
  [ -n "$db" ] && [ -f "$db" ] || return 0
  log "backing up the database before the upgrade"
  (cd "$APP/current/api" && sudo -u copilot "$APP/current/.venv/bin/python" -m copilot.backup create \
    --db "$db" --dir "$DATA/backups" --keep 14)
}

case "${1:-install}" in
  rollback) rollback; exit 0 ;;
  install) ;;
  *) die "usage: install.sh [install|rollback]" ;;
esac

install_packages
setup_user_and_dirs
build_release
install_units
[ -L "$APP/current" ] && backup_before_upgrade
ln -sfn "$REL" "$APP/current"
restart
systemctl reload nginx
if wait_ready; then
  log "release $REL is live. Health: curl -s http://127.0.0.1/api/health"
  ls -1d "$APP"/releases/* | head -n -5 | xargs -r rm -rf   # keep the last 5 releases
else
  log "/api/ready failed on the new release; rolling back"
  journalctl -u copilot-api -n 30 --no-pager || true
  rollback
  exit 1
fi
