#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT_DIR"

SYSTEMS="llm_crs"
SCENARIO_REPEAT="${SCENARIO_REPEAT:-3}"
CHAINS_PER_SCENARIO="${CHAINS_PER_SCENARIO:-12}"
OUT_DIR="${OUT_DIR:-/root/autodl-tmp/experiment_results/crs_robust_eval_scaled_llm_crs}"

SYSTEMS="$SYSTEMS" \
SCENARIO_REPEAT="$SCENARIO_REPEAT" \
CHAINS_PER_SCENARIO="$CHAINS_PER_SCENARIO" \
OUT_DIR="$OUT_DIR" \
ONLY_SYSTEM="llm_crs" \
  bash scripts/run_scaled_eval.sh
