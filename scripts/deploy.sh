#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/_runtime.sh"

# Guard before any persistent directory, release, launcher or runtime changes.
if [ "${REQUIRE_LOCAL_SQLITE_BACKUP:-0}" = 1 ]; then
  require_local_sqlite_backup
fi
ensure_base_dirs
PORT="$(resolve_port)"
KEEP_RELEASES="${KEEP_RELEASES:-5}"

# Mode A: deploy.sh <release_sha> <tarball_path>
# Mode B: deploy.sh (no args) -> restart/refresh currently active release safely
if [ $# -ge 2 ]; then
  RELEASE_SHA="$1"
  TARBALL_PATH="$2"
  if [ ! -f "$TARBALL_PATH" ]; then
    log_deploy "ERROR: Tarball not found at $TARBALL_PATH"
    exit 1
  fi

  RELEASE_DIR="$RELEASES_DIR/$RELEASE_SHA"
  PREV_TARGET=""
  if [ -L "$APP_DIR/current" ]; then
    PREV_TARGET="$(readlink -f "$APP_DIR/current" || true)"
  fi

  if [ "${REQUIRE_LOCAL_SQLITE_BACKUP:-0}" != 1 ] && [ -f "$DATA_DIR/internship.db" ]; then
    "$SCRIPT_DIR/backup.sh" >/dev/null || true
  fi

  log_deploy "=== Starting deployment sha=$RELEASE_SHA tarball=$(basename "$TARBALL_PATH") ==="
  rm -rf "$RELEASE_DIR"
  mkdir -p "$RELEASE_DIR"
  tar -xzf "$TARBALL_PATH" -C "$RELEASE_DIR"
  rm -f "$TARBALL_PATH"

  if [ -d "$RELEASE_DIR/scripts" ]; then
    find "$RELEASE_DIR/scripts" -type f -name '*.sh' -exec sed -i 's/\r$//' {} \; 2>/dev/null || true
  fi

  if [ -f "$RELEASE_DIR/backend/app/settings.py" ]; then
    SCHEMA_VER="$(grep -E '^SCHEMA_VERSION\s*=' "$RELEASE_DIR/backend/app/settings.py" | head -n 1 | cut -d'"' -f2 || true)"
    if [ -n "$SCHEMA_VER" ] && [ -f "$RELEASE_DIR/RELEASE_META" ] && ! grep -q '^schema_version=' "$RELEASE_DIR/RELEASE_META"; then
      echo "schema_version=$SCHEMA_VER" >> "$RELEASE_DIR/RELEASE_META"
    fi
  fi

  link_shared_state "$RELEASE_DIR"
  stop_runtime "$PORT"

  ln -sfn "$RELEASE_DIR" "$APP_DIR/current"
  start_runtime "$RELEASE_DIR" "$PORT"

  if ! wait_for_health "$PORT" 25; then
    log_deploy "Attempting automatic rollback to previous release..."
    if [ -n "$PREV_TARGET" ] && [ -d "$PREV_TARGET" ] && [ "$PREV_TARGET" != "$RELEASE_DIR" ]; then
      stop_runtime "$PORT"
      ln -sfn "$PREV_TARGET" "$APP_DIR/current"
      link_shared_state "$PREV_TARGET"
      start_runtime "$PREV_TARGET" "$PORT" || true
      if wait_for_health "$PORT" 20; then
        log_deploy "Automatic rollback SUCCEEDED to $(basename "$PREV_TARGET")"
      else
        log_deploy "CRITICAL: Automatic rollback health check also failed"
      fi
    else
      log_deploy "No valid previous release available for rollback"
    fi
    exit 1
  fi

  CURRENT_REAL="$(readlink -f "$APP_DIR/current")"
  mapfile -t ALL_RELEASES < <(ls -1dt "$RELEASES_DIR"/*/ 2>/dev/null || true)
  count=0
  for dir in "${ALL_RELEASES[@]}"; do
    dir_clean="${dir%/}"
    count=$((count + 1))
    if [ "$count" -le "$KEEP_RELEASES" ] || [ "$dir_clean" = "$CURRENT_REAL" ]; then
      continue
    fi
    rm -rf "$dir_clean"
    log_deploy "Pruned old release: $(basename "$dir_clean")"
  done

  log_deploy "=== Deployment SUCCEEDED active_release=$RELEASE_SHA ==="
elif [ $# -eq 0 ]; then
  if [ ! -L "$APP_DIR/current" ]; then
    echo "Usage: $0 <release_sha> <tarball_path>" >&2
    exit 2
  fi
  CURRENT_REAL="$(readlink -f "$APP_DIR/current")"
  if [ "${REQUIRE_LOCAL_SQLITE_BACKUP:-0}" != 1 ] && [ -f "$DATA_DIR/internship.db" ]; then
    "$SCRIPT_DIR/backup.sh" >/dev/null || true
  fi
  log_deploy "=== Restarting/refreshing active release $(basename "$CURRENT_REAL") ==="
  link_shared_state "$CURRENT_REAL"
  stop_runtime "$PORT"
  start_runtime "$CURRENT_REAL" "$PORT"
  wait_for_health "$PORT" 25
  log_deploy "=== Restart SUCCEEDED active_release=$(basename "$CURRENT_REAL") ==="
else
  echo "Usage: $0 [<release_sha> <tarball_path>]" >&2
  exit 2
fi
