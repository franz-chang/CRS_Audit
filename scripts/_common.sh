#!/usr/bin/env bash

resolve_python_bin() {
  if [[ -n "${PYTHON_BIN:-}" ]]; then
    if [[ -x "${PYTHON_BIN}" ]]; then
      printf '%s\n' "${PYTHON_BIN}"
      return 0
    fi
    echo "[warn] PYTHON_BIN is set but not executable: ${PYTHON_BIN}" >&2
  fi

  if command -v python >/dev/null 2>&1; then
    command -v python
    return 0
  fi

  if command -v python3 >/dev/null 2>&1; then
    command -v python3
    return 0
  fi

  if [[ -x /root/miniconda3/bin/python ]]; then
    printf '%s\n' "/root/miniconda3/bin/python"
    return 0
  fi

  echo "[error] Python not found. Set PYTHON_BIN to a valid interpreter path." >&2
  return 1
}
