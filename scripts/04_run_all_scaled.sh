#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT_DIR"

SYSTEMS="llm_crs,ievalm,usersim"
SCENARIO_REPEAT="${SCENARIO_REPEAT:-2}"
CHAINS_PER_SCENARIO="${CHAINS_PER_SCENARIO:-8}"
OUT_DIR="${OUT_DIR:-/root/autodl-tmp/experiment_results/crs_robust_eval_scaled_all}"

SYSTEMS="$SYSTEMS" \
SCENARIO_REPEAT="$SCENARIO_REPEAT" \
CHAINS_PER_SCENARIO="$CHAINS_PER_SCENARIO" \
OUT_DIR="$OUT_DIR" \
  bash scripts/run_scaled_eval.sh
