#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/_runtime.sh"

ensure_base_dirs
# Preserve all historical archives. Alert an operator before capacity becomes
# an issue; review independent copies and available space before intervention.
shopt -s nullglob
existing_backups=("$BACKUPS_DIR"/backup-*.tar.gz)
shopt -u nullglob
if [ "${#existing_backups[@]}" -ge 10 ]; then
  echo "WARNING: At least 10 backup archives exist; check free space and verify independent copies. Arrange reviewed retention; no archives were deleted." >&2
fi

TS="$(date '+%Y%m%d-%H%M%S')"
STAGE_DIR="$(mktemp -d)"
TEMP_ARCHIVE="$(mktemp "$BACKUPS_DIR/.backup-${TS}-XXXXXXXX.tar.gz.partial")"
ARCHIVE_PATH="$BACKUPS_DIR/backup-${TEMP_ARCHIVE##*/.backup-}"
ARCHIVE_PATH="${ARCHIVE_PATH%.partial}"

cleanup() {
  rm -rf "$STAGE_DIR"
  rm -f "$TEMP_ARCHIVE"
}
trap cleanup EXIT

DB_FILE="$DATA_DIR/internship.db"
if [ ! -f "$DB_FILE" ]; then
  echo "ERROR: Required SQLite database is missing: $DB_FILE" >&2
  exit 1
fi
python3 - "$DB_FILE" "$STAGE_DIR/internship.db" <<'PY'
import sqlite3, sys
from pathlib import Path
src_path, dst_path = sys.argv[1], sys.argv[2]
src = sqlite3.connect(Path(src_path).resolve().as_uri() + "?mode=ro", uri=True)
dst = sqlite3.connect(dst_path)
with dst:
    src.backup(dst)
dst.close()
src.close()
PY

mkdir -p "$STAGE_DIR/uploads" "$STAGE_DIR/config"
if [ -d "$UPLOADS_DIR" ]; then
  cp -a "$UPLOADS_DIR/." "$STAGE_DIR/uploads/"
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

tar -czf "$TEMP_ARCHIVE" -C "$STAGE_DIR" .
mv -n "$TEMP_ARCHIVE" "$ARCHIVE_PATH"
if [ -e "$TEMP_ARCHIVE" ]; then
  echo "ERROR: Backup destination already exists: $ARCHIVE_PATH" >&2
  exit 1
fi
log_deploy "Created backup archive: $ARCHIVE_PATH (schema=$SCHEMA_VER, release=$ACTIVE_SHA)"
echo "BACKUP_OK: $ARCHIVE_PATH"
