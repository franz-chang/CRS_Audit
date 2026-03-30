#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT_DIR"

echo "[smoke] running basic smoke config"
python run_eval.py --config config.smoke.yaml

echo "[smoke] done"
