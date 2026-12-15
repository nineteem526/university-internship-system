#!/usr/bin/env bash
# Shared runtime helpers for atomic symlink deployments, persistent state, health checks, and rollbacks.

APP_NAME="${APP_NAME:-university-internship-system}"
APP_DIR="${APP_DIR:-/home/developer/apps/${APP_NAME}}"
CONTAINER_NAME="${CONTAINER_NAME:-$APP_NAME}"
UVICORN_APP="${UVICORN_APP:-app.main:app}"
HEALTH_PATH="${HEALTH_PATH:-/api/health}"
DEFAULT_PORT="${DEFAULT_PORT:-8001}"

SHARED_DIR="$APP_DIR/shared"
DATA_DIR="$SHARED_DIR/data"
UPLOADS_DIR="$SHARED_DIR/uploads"
CONFIG_DIR="$SHARED_DIR/config"
BACKUPS_DIR="$SHARED_DIR/backups"
LOG_DIR="$SHARED_DIR/logs"
RUN_DIR="$SHARED_DIR/run"
VENV_DIR="$SHARED_DIR/venv"
PYLIBS_DIR="$SHARED_DIR/pylibs"
RELEASES_DIR="$APP_DIR/releases"
INCOMING_DIR="$APP_DIR/incoming"
BIN_DIR="$APP_DIR/bin"

ENV_FILE="$SHARED_DIR/.env"
CONFIG_FILE="$CONFIG_DIR/workload_config.yaml"
PID_FILE="$RUN_DIR/app.pid"
REQ_HASH_FILE="$RUN_DIR/requirements.sha256"
DEPLOY_LOG="$LOG_DIR/deploy.log"
APP_LOG="$LOG_DIR/app.log"
PIP_INDEX_URL="${PIP_INDEX_URL:-https://pypi.tuna.tsinghua.edu.cn/simple}"

ensure_base_dirs() {
  mkdir -p "$DATA_DIR" "$UPLOADS_DIR" "$CONFIG_DIR" "$BACKUPS_DIR" "$LOG_DIR" "$RUN_DIR" "$RELEASES_DIR" "$INCOMING_DIR" "$BIN_DIR"
}

log_deploy() {
  local msg="$1"
  local ts
  ts="$(date '+%Y-%m-%d %H:%M:%S %Z')"
  mkdir -p "$LOG_DIR"
  echo "[$ts] $msg" | tee -a "$DEPLOY_LOG"
}

resolve_port() {
  local p=""
  if [ -f "$ENV_FILE" ]; then
    p="$(grep -E '^PORT=' "$ENV_FILE" | tail -n 1 | cut -d'=' -f2- | tr -d '[:space:]\r' || true)"
  fi
  echo "${p:-$DEFAULT_PORT}"
}

detect_runtime_mode() {
  local requested="${DEPLOY_MODE:-auto}"
  if [ "$requested" = "docker" ]; then
    echo "docker"
    return 0
  fi
  if [ "$requested" = "venv" ]; then
    echo "venv"
    return 0
  fi
  if command -v docker >/dev/null 2>&1 \
     && docker info >/dev/null 2>&1 \
     && docker compose version >/dev/null 2>&1; then
    echo "docker"
  else
    echo "venv"
  fi
}

link_shared_state() {
  local release_dir="$1"
  if [ ! -f "$ENV_FILE" ]; then
    log_deploy "ERROR: Missing shared env file at $ENV_FILE"
    return 1
  fi

  mkdir -p "$release_dir/backend" "$release_dir/backend/config"
  rm -f "$release_dir/backend/.env"
  ln -sfn "$ENV_FILE" "$release_dir/backend/.env"

  rm -rf "$release_dir/backend/data"
  ln -sfn "$DATA_DIR" "$release_dir/backend/data"

  rm -rf "$release_dir/backend/uploads"
  ln -sfn "$UPLOADS_DIR" "$release_dir/backend/uploads"

  if [ ! -f "$CONFIG_FILE" ] && [ -f "$release_dir/backend/config/workload_config.yaml" ]; then
    cp "$release_dir/backend/config/workload_config.yaml" "$CONFIG_FILE"
    log_deploy "Initialized persistent workload_config.yaml at $CONFIG_FILE"
  fi
  if [ -f "$CONFIG_FILE" ]; then
    rm -f "$release_dir/backend/config/workload_config.yaml"
    ln -sfn "$CONFIG_FILE" "$release_dir/backend/config/workload_config.yaml"
  fi
}

sync_venv_deps() {
  local release_dir="$1"
  local req_file="$release_dir/backend/requirements.txt"
  if [ ! -f "$req_file" ]; then
    log_deploy "No backend/requirements.txt found; skipping dependency sync"
    return 0
  fi

  local new_hash old_hash=""
  new_hash="$(sha256sum "$req_file" | awk '{print $1}')"
  if [ -f "$REQ_HASH_FILE" ]; then
    old_hash="$(cat "$REQ_HASH_FILE" || true)"
  fi

  if [ ! -x "$VENV_DIR/bin/python" ] && [ ! -d "$PYLIBS_DIR" ]; then
    if python3 -m venv "$VENV_DIR" >> "$DEPLOY_LOG" 2>&1; then
      log_deploy "Created persistent virtualenv at $VENV_DIR"
      "$VENV_DIR/bin/python" -m pip install --upgrade pip --prefer-binary -i "$PIP_INDEX_URL" >> "$DEPLOY_LOG" 2>&1 || true
    else
      rm -rf "$VENV_DIR"
      mkdir -p "$PYLIBS_DIR"
      log_deploy "python3-venv ensurepip unavailable; using isolated target directory $PYLIBS_DIR"
    fi
  fi

  if [ -x "$VENV_DIR/bin/python" ]; then
    if [ "$new_hash" != "$old_hash" ]; then
      log_deploy "Installing/updating Python requirements in venv (${new_hash:0:12})"
      "$VENV_DIR/bin/python" -m pip install --prefer-binary -i "$PIP_INDEX_URL" -r "$req_file" >> "$DEPLOY_LOG" 2>&1
      echo "$new_hash" > "$REQ_HASH_FILE"
    else
      log_deploy "Python requirements unchanged (${new_hash:0:12}); reusing cached venv"
    fi
  else
    mkdir -p "$PYLIBS_DIR"
    if [ "$new_hash" != "$old_hash" ] || [ -z "$(ls -A "$PYLIBS_DIR" 2>/dev/null || true)" ]; then
      log_deploy "Installing/updating Python requirements in $PYLIBS_DIR (${new_hash:0:12})"
      python3 -m pip install --target "$PYLIBS_DIR" --break-system-packages --upgrade --prefer-binary -i "$PIP_INDEX_URL" -r "$req_file" >> "$DEPLOY_LOG" 2>&1
      echo "$new_hash" > "$REQ_HASH_FILE"
    else
      log_deploy "Python requirements unchanged (${new_hash:0:12}); reusing cached pylibs"
    fi
  fi
}

stop_runtime() {
  local port="$1"
  if [ -f "$PID_FILE" ]; then
    local old_pid
    old_pid="$(cat "$PID_FILE" 2>/dev/null || true)"
    if [ -n "$old_pid" ] && kill -0 "$old_pid" 2>/dev/null; then
      log_deploy "Stopping existing process PID=$old_pid"
      kill "$old_pid" 2>/dev/null || true
      for _ in $(seq 1 15); do
        if ! kill -0 "$old_pid" 2>/dev/null; then
          break
        fi
        sleep 1
      done
      if kill -0 "$old_pid" 2>/dev/null; then
        kill -9 "$old_pid" 2>/dev/null || true
      fi
    fi
    rm -f "$PID_FILE"
  fi

  local stray_pids
  stray_pids="$(pgrep -f "${UVICORN_APP}.*--port ${port}" 2>/dev/null || true)"
  if [ -n "$stray_pids" ]; then
    log_deploy "Cleaning up stray processes on port $port: $stray_pids"
    kill $stray_pids 2>/dev/null || true
    sleep 1
  fi

  if command -v docker >/dev/null 2>&1 && docker info >/dev/null 2>&1; then
    if docker ps -a --format '{{.Names}}' | grep -qx "$CONTAINER_NAME"; then
      local compose_file="$APP_DIR/current/docker-compose.yml"
      if [ -f "$compose_file" ]; then
        PORT="$port" SHARED_DATA_DIR="$DATA_DIR" SHARED_UPLOADS_DIR="$UPLOADS_DIR" SHARED_CONFIG_DIR="$CONFIG_DIR" SHARED_ENV_FILE="$ENV_FILE" \
          docker compose -f "$compose_file" down >> "$DEPLOY_LOG" 2>&1 || docker rm -f "$CONTAINER_NAME" >/dev/null 2>&1 || true
      else
        docker rm -f "$CONTAINER_NAME" >/dev/null 2>&1 || true
      fi
    fi
  fi
}

start_runtime() {
  local release_dir="$1"
  local port="$2"
  local mode
  mode="$(detect_runtime_mode)"
  log_deploy "Starting runtime mode=$mode release=$(basename "$release_dir") port=$port"

  if [ "$mode" = "docker" ]; then
    local compose_file="$release_dir/docker-compose.yml"
    PORT="$port" \
    SHARED_DATA_DIR="$DATA_DIR" \
    SHARED_UPLOADS_DIR="$UPLOADS_DIR" \
    SHARED_CONFIG_DIR="$CONFIG_DIR" \
    SHARED_ENV_FILE="$ENV_FILE" \
      docker compose -f "$compose_file" up -d --build >> "$DEPLOY_LOG" 2>&1
    return 0
  fi

  sync_venv_deps "$release_dir"
  cd "$release_dir/backend"

  set -a
  # shellcheck disable=SC1090
  source "$ENV_FILE"
  set +a

  export ENV_FILE="$ENV_FILE"
  export PORT="$port"
  export DATA_DIR="$DATA_DIR"
  export DB_PATH="$DATA_DIR/internship.db"
  export UPLOAD_ROOT="$UPLOADS_DIR"
  export WORKLOAD_CONFIG_PATH="$CONFIG_FILE"
  export FRONTEND_DIST_DIR="$release_dir/frontend/dist"

  if [ -x "$VENV_DIR/bin/python" ]; then
    setsid nohup "$VENV_DIR/bin/python" -m uvicorn "$UVICORN_APP" --host 0.0.0.0 --port "$port" \
      >> "$APP_LOG" 2>&1 </dev/null &
  else
    PYTHONPATH="$PYLIBS_DIR:${PYTHONPATH:-}" setsid nohup python3 -m uvicorn "$UVICORN_APP" --host 0.0.0.0 --port "$port" \
      >> "$APP_LOG" 2>&1 </dev/null &
  fi
  local new_pid=$!
  echo "$new_pid" > "$PID_FILE"
  log_deploy "Spawned detached uvicorn process PID=$new_pid"
}

wait_for_health() {
  local port="$1"
  local timeout_secs="${2:-25}"
  local url="http://127.0.0.1:${port}${HEALTH_PATH}"
  for i in $(seq 1 "$timeout_secs"); do
    local body=""
    body="$(curl -fsS --max-time 3 "$url" 2>/dev/null || true)"
    if [ -n "$body" ]; then
      log_deploy "Health check PASSED on attempt $i ($url): $body"
      return 0
    fi
    sleep 1
  done
  log_deploy "ERROR: Health check FAILED at $url after ${timeout_secs}s"
  if [ -f "$APP_LOG" ]; then
    tail -n 30 "$APP_LOG" >> "$DEPLOY_LOG" 2>/dev/null || true
  fi
  return 1
}

# Opt-in only: fail before stopping or changing the active release.
require_local_sqlite_backup() {
  if [ ! -d "$DATA_DIR" ] || [ ! -d "$UPLOADS_DIR" ] || [ ! -d "$CONFIG_DIR" ] || [ ! -d "$BACKUPS_DIR" ] || [ ! -d "$LOG_DIR" ] || [ ! -d "$RUN_DIR" ] || [ ! -d "$RELEASES_DIR" ] || [ ! -d "$INCOMING_DIR" ] || [ ! -d "$BIN_DIR" ] || [ "$(detect_runtime_mode)" != venv ] || [ ! -L "$APP_DIR/current" ] || [ ! -d "$APP_DIR/current" ] || [ ! -f "$ENV_FILE" ] || [ ! -f "$DATA_DIR/internship.db" ] || [ ! -f "$PID_FILE" ]; then
    echo "ERROR: unsupported or incomplete local SQLite deployment" >&2
    return 1
  fi
  if ! python3 "$SCRIPT_DIR/verify_local_sqlite.py" "$ENV_FILE" "$DATA_DIR/internship.db" "$PID_FILE"; then
    echo "ERROR: local SQLite configuration or running process could not be verified" >&2
    return 1
  fi
  if ! bash "$SCRIPT_DIR/backup.sh"; then
    echo "ERROR: required backup failed; release unchanged" >&2
    return 1
  fi
}
