#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
source "${ROOT_DIR}/scripts/_common.sh"
PY_BIN="$(resolve_python_bin)"
LOG_DIR="${ROOT_DIR}/.runtime"
PID_FILE="${LOG_DIR}/mock_agent_5001.pid"
LOG_FILE="${LOG_DIR}/mock_agent_5001.log"

mkdir -p "$LOG_DIR"

if [[ -f "$PID_FILE" ]]; then
  old_pid="$(cat "$PID_FILE" || true)"
  if [[ -n "$old_pid" ]] && kill -0 "$old_pid" 2>/dev/null; then
    echo "mock agent already running pid=$old_pid"
    exit 0
  fi
fi

nohup "$PY_BIN" "$ROOT_DIR/scripts/mock_moviebot_server.py" --host 127.0.0.1 --port 5001 >"$LOG_FILE" 2>&1 &
new_pid=$!
echo "$new_pid" > "$PID_FILE"

sleep 1
if curl -fsS --max-time 2 http://127.0.0.1:5001/ >/dev/null 2>&1; then
  echo "mock agent started pid=$new_pid"
else
  echo "failed to start mock agent, see $LOG_FILE"
  exit 1
fi
