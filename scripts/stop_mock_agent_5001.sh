#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
PID_FILE="${ROOT_DIR}/.runtime/mock_agent_5001.pid"

if [[ ! -f "$PID_FILE" ]]; then
  echo "pid file missing, nothing to stop"
  exit 0
fi

pid="$(cat "$PID_FILE" || true)"
if [[ -n "$pid" ]] && kill -0 "$pid" 2>/dev/null; then
  kill "$pid" || true
  sleep 1
  if kill -0 "$pid" 2>/dev/null; then
    kill -9 "$pid" || true
  fi
  echo "stopped pid=$pid"
else
  echo "process already stopped"
fi

rm -f "$PID_FILE"
