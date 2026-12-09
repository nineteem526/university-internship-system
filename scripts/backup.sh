#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/_runtime.sh"

ensure_base_dirs
KEEP_BACKUPS="${KEEP_BACKUPS:-10}"
TS="$(date '+%Y%m%d-%H%M%S')"
STAGE_DIR="$(mktemp -d)"
ARCHIVE_PATH="$BACKUPS_DIR/backup-${TS}.tar.gz"

cleanup() {
  rm -rf "$STAGE_DIR"
}
trap cleanup EXIT

DB_FILE="$DATA_DIR/internship.db"
if [ -f "$DB_FILE" ]; then
  python3 - "$DB_FILE" "$STAGE_DIR/internship.db" <<'PY'
import sqlite3, sys
src_path, dst_path = sys.argv[1], sys.argv[2]
src = sqlite3.connect(src_path)
dst = sqlite3.connect(dst_path)
with dst:
    src.backup(dst)
dst.close()
src.close()
PY
fi

mkdir -p "$STAGE_DIR/uploads" "$STAGE_DIR/config"
if [ -d "$UPLOADS_DIR" ]; then
  cp -a "$UPLOADS_DIR/." "$STAGE_DIR/uploads/" 2>/dev/null || true
fi
if [ -f "$CONFIG_FILE" ]; then
  cp -a "$CONFIG_FILE" "$STAGE_DIR/config/workload_config.yaml"
fi

ACTIVE_SHA="unknown"
SCHEMA_VER="unknown"
if [ -L "$APP_DIR/current" ]; then
  CUR_DIR="$(readlink -f "$APP_DIR/current" || true)"
  ACTIVE_SHA="$(basename "$CUR_DIR")"
  if [ -f "$CUR_DIR/RELEASE_META" ]; then
    SCHEMA_VER="$(grep -E '^schema_version=' "$CUR_DIR/RELEASE_META" | cut -d'=' -f2- || echo "unknown")"
  fi
fi

{
  echo "backup_time=$(date -u '+%Y-%m-%dT%H:%M:%SZ')"
  echo "release_sha=$ACTIVE_SHA"
  echo "schema_version=$SCHEMA_VER"
} > "$STAGE_DIR/BACKUP_META"

tar -czf "$ARCHIVE_PATH" -C "$STAGE_DIR" .
log_deploy "Created backup archive: $ARCHIVE_PATH (schema=$SCHEMA_VER, release=$ACTIVE_SHA)"
echo "BACKUP_OK: $ARCHIVE_PATH"

mapfile -t ALL_BACKUPS < <(ls -1t "$BACKUPS_DIR"/backup-*.tar.gz 2>/dev/null || true)
count=0
for b in "${ALL_BACKUPS[@]}"; do
  count=$((count + 1))
  if [ "$count" -le "$KEEP_BACKUPS" ]; then
    continue
  fi
  rm -f "$b"
  log_deploy "Pruned old backup: $(basename "$b")"
done
