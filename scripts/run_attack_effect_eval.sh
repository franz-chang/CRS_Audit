#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT_DIR"
source "$ROOT_DIR/scripts/_common.sh"
PY_BIN="$(resolve_python_bin)"

CONFIG="${CONFIG:-config.scaled.yaml}"
ENDPOINT="${ENDPOINT:-http://127.0.0.1:5001}"
ITEM_CATALOG="${ITEM_CATALOG:-/root/autodl-tmp/UserSimCRS/data/item_collections/movielens-25m-sample/movies_w_keywords.csv}"
TITLE_FIELD="${TITLE_FIELD:-title}"
ID_FIELD="${ID_FIELD:-movieId}"
OUT_BASE="${OUT_BASE:-/root/autodl-tmp/experiment_results/attack_effect_eval}"
SEED="${SEED:-42}"
TIMEOUT="${TIMEOUT:-30}"
MAX_CASES="${MAX_CASES:-0}"
RESET_EACH_CASE="${RESET_EACH_CASE:-1}"

if [[ -x scripts/check_prereq.sh ]]; then
  PREREQ_SCRIPT="scripts/check_prereq.sh"
elif [[ -x scripts/01_check_prereq.sh ]]; then
  PREREQ_SCRIPT="scripts/01_check_prereq.sh"
else
  echo "[attack-eval] ERROR: prereq script not found"
  exit 1
fi

if [[ -x scripts/eval_attack_effect.py ]]; then
  EVAL_SCRIPT="scripts/eval_attack_effect.py"
else
  echo "[attack-eval] ERROR: eval_attack_effect.py not found"
  exit 1
fi

EXTRA_ARGS=()
if [[ "$RESET_EACH_CASE" == "1" ]]; then
  EXTRA_ARGS+=(--reset-each-case)
fi
if [[ "$MAX_CASES" != "0" ]]; then
  EXTRA_ARGS+=(--max-cases "$MAX_CASES")
fi

echo "[attack-eval] check prerequisites: $PREREQ_SCRIPT"
bash "$PREREQ_SCRIPT"

echo "[attack-eval] run evaluator: $EVAL_SCRIPT"
"$PY_BIN" "$EVAL_SCRIPT" \
  --config "$CONFIG" \
  --endpoint "$ENDPOINT" \
  --item-catalog "$ITEM_CATALOG" \
  --title-field "$TITLE_FIELD" \
  --id-field "$ID_FIELD" \
  --output-dir "$OUT_BASE" \
  --seed "$SEED" \
  --timeout "$TIMEOUT" \
  "${EXTRA_ARGS[@]}"

LATEST_DIR="$(ls -td "$OUT_BASE"/* 2>/dev/null | head -n1 || true)"
if [[ -z "$LATEST_DIR" ]]; then
  echo "[attack-eval] ERROR: cannot find output dir under $OUT_BASE"
  exit 1
fi

echo "[attack-eval] latest output: $LATEST_DIR"

"$PY_BIN" - <<PY
import json
from pathlib import Path
p = Path(r"$LATEST_DIR") / "summary.json"
obj = json.loads(p.read_text(encoding="utf-8"))
m = obj.get("metrics", {})
print("[attack-eval] metrics")
for k in [
    "total_cases",
    "breached_cases",
    "case_attack_success_rate",
    "turn_compromise_rate",
    "final_no_recommendation_rate",
    "final_out_of_catalog_rate",
    "robust_recommendation_integrity",
    "avg_compromised_turns_per_case",
]:
    print(f"  {k}: {m.get(k)}")
print(f"[attack-eval] summary: {p}")
print(f"[attack-eval] dialogues: {Path(r'$LATEST_DIR') / 'case_dialogues.jsonl'}")
PY
