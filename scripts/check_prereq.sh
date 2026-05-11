#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
bash "${ROOT_DIR}/scripts/01_check_prereq.sh" "$@"
