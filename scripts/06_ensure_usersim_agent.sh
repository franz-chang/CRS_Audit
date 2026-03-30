#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
START_SCRIPT="${ROOT_DIR}/scripts/start_mock_agent_5001.sh"

AGENT_URI="${AGENT_URI:-http://127.0.0.1:5001/}"
AUTO_START="${AUTO_START:-1}"

check_reachable() {
  curl -fsS --max-time 2 "$AGENT_URI" >/dev/null 2>&1
}

is_local_5001() {
  [[ "$AGENT_URI" =~ ^https?://127\.0\.0\.1:5001/?$ ]] || [[ "$AGENT_URI" =~ ^https?://localhost:5001/?$ ]]
}

if check_reachable; then
  echo "  OK      agent service is reachable at $AGENT_URI"
  exit 0
fi

echo "  MISSING agent service is not reachable at $AGENT_URI"

if [[ "$AUTO_START" != "1" ]]; then
  echo "  HINT    set AUTO_START=1 to auto-start local mock agent"
  exit 1
fi

if ! is_local_5001; then
  echo "  HINT    auto-start supports only local 5001 endpoint"
  exit 1
fi

if [[ ! -x "$START_SCRIPT" ]]; then
  echo "  HINT    start script missing or not executable: $START_SCRIPT"
  exit 1
fi

echo "  FIXING  trying to start local mock agent via $START_SCRIPT"
bash "$START_SCRIPT"

if check_reachable; then
  echo "  OK      agent service is reachable after auto-start"
  exit 0
fi

echo "  ERROR   agent service still unreachable at $AGENT_URI"
exit 1
