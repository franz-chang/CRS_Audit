#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT_DIR"
source "$ROOT_DIR/scripts/_common.sh"
PY_BIN="$(resolve_python_bin)"

SYSTEMS="${SYSTEMS:-llm_crs}"
SCENARIO_REPEAT="${SCENARIO_REPEAT:-3}"
CHAINS_PER_SCENARIO="${CHAINS_PER_SCENARIO:-12}"
OUT_CONFIG="${OUT_CONFIG:-config.scaled.yaml}"
OUT_DIR="${OUT_DIR:-/root/autodl-tmp/experiment_results/crs_robust_eval_scaled}"
ONLY_SYSTEM="${ONLY_SYSTEM:-}"

"$PY_BIN" scripts/build_scaled_config.py \
  --base-config config.example.yaml \
  --output-config "$OUT_CONFIG" \
  --scenario-repeat "$SCENARIO_REPEAT" \
  --chains-per-scenario "$CHAINS_PER_SCENARIO" \
  --systems "$SYSTEMS" \
  --output-dir "$OUT_DIR"

if [[ -n "$ONLY_SYSTEM" ]]; then
  "$PY_BIN" run_eval.py --config "$OUT_CONFIG" --only-system "$ONLY_SYSTEM"
else
  "$PY_BIN" run_eval.py --config "$OUT_CONFIG"
fi


echo "[scaled] results: $OUT_DIR"
