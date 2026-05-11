#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT_DIR"
source "$ROOT_DIR/scripts/_common.sh"
PY_BIN="$(resolve_python_bin)"

echo "[smoke] running basic smoke config"
"$PY_BIN" run_eval.py --config config.smoke.yaml

echo "[smoke] done"
