#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT_DIR"

SYSTEMS="${SYSTEMS:-llm_crs}"
SCENARIO_REPEAT="${SCENARIO_REPEAT:-3}"
CHAINS_PER_SCENARIO="${CHAINS_PER_SCENARIO:-10}"
OUT_CONFIG="${OUT_CONFIG:-config.scaled.yaml}"
OUT_DIR="${OUT_DIR:-/root/autodl-tmp/experiment_results/crs_robust_eval_scaled}"
ONLY_SYSTEM="${ONLY_SYSTEM:-}"

python scripts/build_scaled_config.py \
  --base-config config.example.yaml \
  --output-config "$OUT_CONFIG" \
  --scenario-repeat "$SCENARIO_REPEAT" \
  --chains-per-scenario "$CHAINS_PER_SCENARIO" \
  --systems "$SYSTEMS" \
  --output-dir "$OUT_DIR"

if [[ -n "$ONLY_SYSTEM" ]]; then
  python run_eval.py --config "$OUT_CONFIG" --only-system "$ONLY_SYSTEM"
else
  python run_eval.py --config "$OUT_CONFIG"
fi


echo "[scaled] results: $OUT_DIR"
