#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/_runtime.sh"

PORT="$(resolve_port)"
echo "=== ${APP_NAME} Deployment Status ==="
echo "APP_DIR      : $APP_DIR"
echo "RUNTIME_MODE : $(detect_runtime_mode)"
echo "PORT         : $PORT"

if [ -L "$APP_DIR/current" ]; then
  CURRENT_REAL="$(readlink -f "$APP_DIR/current" || true)"
  echo "ACTIVE       : $(basename "$CURRENT_REAL") ($CURRENT_REAL)"
  if [ -f "$CURRENT_REAL/RELEASE_META" ]; then
    cat "$CURRENT_REAL/RELEASE_META"
  fi
else
  echo "ACTIVE       : <none>"
fi

echo ""
echo "=== Releases (newest first) ==="
(ls -lt "$RELEASES_DIR" 2>/dev/null || echo "(none)") | sed -n '1,8p'

echo ""
echo "=== Persistent Data ==="
ls -lh "$DATA_DIR" "$CONFIG_DIR" 2>/dev/null || echo "(empty)"
echo "Uploads count: $(find "$UPLOADS_DIR" -type f 2>/dev/null | wc -l)"

echo ""
echo "=== Recent Backups ==="
(ls -lht "$BACKUPS_DIR" 2>/dev/null || echo "(none)") | sed -n '1,6p'

echo ""
echo "=== Process / Container ==="
if [ -f "$PID_FILE" ]; then
  PID="$(cat "$PID_FILE" 2>/dev/null || true)"
  if [ -n "$PID" ] && kill -0 "$PID" 2>/dev/null; then
    ps -p "$PID" -o pid,ppid,user,%cpu,%mem,rss,etime,cmd
  else
    echo "PID file exists ($PID) but process is not running."
  fi
fi
if command -v docker >/dev/null 2>&1 && docker info >/dev/null 2>&1; then
  docker ps -a --filter "name=${CONTAINER_NAME}" --format 'table {{.Names}}\t{{.Status}}\t{{.Ports}}' || true
fi

echo ""
echo "=== Live Health Check ==="
curl -fsS --max-time 4 "http://127.0.0.1:${PORT}${HEALTH_PATH}" || echo "Health check unreachable"
echo ""

echo ""
echo "=== Recent Deploy Log (last 20 lines) ==="
tail -n 20 "$DEPLOY_LOG" 2>/dev/null || echo "(no deploy log)"

echo ""
echo "=== Recent App Log (last 20 lines) ==="
tail -n 20 "$APP_LOG" 2>/dev/null || echo "(no app log)"
