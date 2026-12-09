#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/_runtime.sh"

ensure_base_dirs
PORT="$(resolve_port)"

TARGET_SHA=""
RESTORE_BACKUP=""

while [ $# -gt 0 ]; do
  case "$1" in
    --restore-backup)
      RESTORE_BACKUP="${2:-}"
      shift 2
      ;;
    *)
      if [ -z "$TARGET_SHA" ]; then
        TARGET_SHA="$1"
      fi
      shift
      ;;
  esac
done

CURRENT_REAL=""
CURRENT_SCHEMA="unknown"
if [ -L "$APP_DIR/current" ]; then
  CURRENT_REAL="$(readlink -f "$APP_DIR/current" || true)"
  if [ -f "$CURRENT_REAL/RELEASE_META" ]; then
    CURRENT_SCHEMA="$(grep -E '^schema_version=' "$CURRENT_REAL/RELEASE_META" | cut -d'=' -f2- || echo "unknown")"
  fi
fi

TARGET_DIR=""
if [ -n "$TARGET_SHA" ]; then
  TARGET_DIR="$RELEASES_DIR/$TARGET_SHA"
  if [ ! -d "$TARGET_DIR" ]; then
    echo "Target release not found: $TARGET_DIR" >&2
    echo "Available releases:" >&2
    ls -1dt "$RELEASES_DIR"/*/ 2>/dev/null || true
    exit 1
  fi
else
  while IFS= read -r dir; do
    clean="${dir%/}"
    if [ -n "$clean" ] && [ "$clean" != "$CURRENT_REAL" ]; then
      TARGET_DIR="$clean"
      break
    fi
  done < <(ls -1dt "$RELEASES_DIR"/*/ 2>/dev/null || true)
fi

if [ -z "$TARGET_DIR" ] || [ ! -d "$TARGET_DIR" ]; then
  echo "No previous release found under $RELEASES_DIR" >&2
  exit 1
fi

TARGET_SCHEMA="unknown"
if [ -f "$TARGET_DIR/RELEASE_META" ]; then
  TARGET_SCHEMA="$(grep -E '^schema_version=' "$TARGET_DIR/RELEASE_META" | cut -d'=' -f2- || echo "unknown")"
fi

log_deploy "=== Rollback requested: $(basename "${CURRENT_REAL:-none}") (schema=$CURRENT_SCHEMA) -> $(basename "$TARGET_DIR") (schema=$TARGET_SCHEMA) ==="

if [ "$CURRENT_SCHEMA" != "$TARGET_SCHEMA" ] && [ -z "$RESTORE_BACKUP" ]; then
  log_deploy "WARNING: schema_version differs ($CURRENT_SCHEMA -> $TARGET_SCHEMA). Pass --restore-backup <backup.tar.gz> if database schema restoration is also needed."
fi

if [ -f "$DATA_DIR/internship.db" ]; then
  "$SCRIPT_DIR/backup.sh" >/dev/null || true
fi

stop_runtime "$PORT"

if [ -n "$RESTORE_BACKUP" ]; then
  if [ ! -f "$RESTORE_BACKUP" ]; then
    log_deploy "ERROR: Backup archive not found at $RESTORE_BACKUP"
    exit 1
  fi
  TMP_RESTORE="$(mktemp -d)"
  tar -xzf "$RESTORE_BACKUP" -C "$TMP_RESTORE"
  if [ -f "$TMP_RESTORE/internship.db" ]; then
    cp -f "$TMP_RESTORE/internship.db" "$DATA_DIR/internship.db"
  fi
  if [ -d "$TMP_RESTORE/uploads" ]; then
    rm -rf "$UPLOADS_DIR"/*
    cp -a "$TMP_RESTORE/uploads/." "$UPLOADS_DIR/" 2>/dev/null || true
  fi
  if [ -f "$TMP_RESTORE/config/workload_config.yaml" ]; then
    cp -f "$TMP_RESTORE/config/workload_config.yaml" "$CONFIG_FILE"
  fi
  rm -rf "$TMP_RESTORE"
  log_deploy "Restored persistent data from backup: $RESTORE_BACKUP"
fi

link_shared_state "$TARGET_DIR"
ln -sfn "$TARGET_DIR" "$APP_DIR/current"
start_runtime "$TARGET_DIR" "$PORT"

if ! wait_for_health "$PORT" 25; then
  log_deploy "ERROR: Rollback health check failed for $(basename "$TARGET_DIR")"
  exit 1
fi

log_deploy "=== Rollback SUCCEEDED active_release=$(basename "$TARGET_DIR") ==="
