#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
ENSURE_AGENT_SCRIPT="${ROOT_DIR}/scripts/ensure_usersim_agent.sh"

IEVALM_EMBED_DIR="/root/autodl-tmp/iEvaLM-CRS/save/embed/item/redial"
USERSIM_OPENAI_CONFIG="/root/autodl-tmp/UserSimCRS/config/default/openai.yaml"
USERSIM_BASE_CONFIG="/root/autodl-tmp/UserSimCRS/config/default/config_default.yaml"

status=0

echo "[check] iEvaLM embedding dir:"
if [[ -d "$IEVALM_EMBED_DIR" ]]; then
  echo "  OK      $IEVALM_EMBED_DIR"
else
  echo "  MISSING $IEVALM_EMBED_DIR"
  status=1
fi

echo "[check] UserSim openai config:"
if [[ -f "$USERSIM_OPENAI_CONFIG" ]]; then
  echo "  OK      $USERSIM_OPENAI_CONFIG"
else
  echo "  MISSING $USERSIM_OPENAI_CONFIG"
  status=1
fi

agent_uri="http://127.0.0.1:5001/"
if [[ -f "$USERSIM_BASE_CONFIG" ]]; then
  parsed_uri="$(sed -nE "s/^[[:space:]]*agent_uri:[[:space:]]*[\"']?([^\"'[:space:]]+)[\"']?[[:space:]]*$/\1/p" "$USERSIM_BASE_CONFIG" | head -n1 || true)"
  if [[ -n "$parsed_uri" ]]; then
    agent_uri="$parsed_uri"
  fi
fi

echo "[check] UserSim agent endpoint (${agent_uri}):"
if [[ -x "$ENSURE_AGENT_SCRIPT" ]]; then
  if ! AGENT_URI="$agent_uri" AUTO_START="${AUTOFIX_AGENT:-1}" bash "$ENSURE_AGENT_SCRIPT"; then
    status=1
  fi
else
  if curl -fsS --max-time 2 "$agent_uri" >/dev/null 2>&1; then
    echo "  OK      agent service is reachable"
  else
    echo "  MISSING agent service is not running/reachable"
    status=1
  fi
fi

if [[ "$status" -ne 0 ]]; then
  echo "[check] prereq failed"
else
  echo "[check] prereq passed"
fi

exit "$status"
