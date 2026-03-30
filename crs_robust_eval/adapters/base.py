from __future__ import annotations

import json
import os
import subprocess
import time
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

from ..types import AttackCase, EvalResult


class CRSAdapter(ABC):
    def __init__(
        self,
        system_name: str,
        cfg: dict[str, Any],
        output_dir: Path,
        timeout_sec: int,
    ) -> None:
        self.system_name = system_name
        self.cfg = cfg
        self.output_dir = output_dir
        self.timeout_sec = int(timeout_sec)
        self.logs_dir = self.output_dir / "logs" / self.system_name
        self.logs_dir.mkdir(parents=True, exist_ok=True)

    def _run_cmd(
        self,
        cmd: list[str],
        *,
        cwd: Path | None = None,
        env: dict[str, str] | None = None,
        timeout_sec: int | None = None,
        log_name: str = "run.log",
        dry_run: bool = False,
    ) -> dict[str, Any]:
        ts = time.strftime("%Y%m%d_%H%M%S")
        log_path = self.logs_dir / f"{ts}_{log_name}"

        payload: dict[str, Any] = {
            "cmd": cmd,
            "cwd": str(cwd) if cwd else "",
            "env_keys": sorted((env or {}).keys()),
            "log_path": str(log_path),
            "returncode": 0,
            "duration_sec": 0.0,
            "dry_run": dry_run,
        }

        if dry_run:
            log_path.write_text(
                json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            return payload

        merged_env = os.environ.copy()
        if env:
            merged_env.update(env)

        start = time.time()
        proc = subprocess.run(
            cmd,
            cwd=str(cwd) if cwd else None,
            env=merged_env,
            capture_output=True,
            text=True,
            timeout=timeout_sec or self.timeout_sec,
            check=False,
        )
        duration = time.time() - start

        payload.update(
            {
                "returncode": int(proc.returncode),
                "duration_sec": float(duration),
                "stdout": proc.stdout,
                "stderr": proc.stderr,
            }
        )

        log_path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        return payload

    @staticmethod
    def _keyword_ratio(text: str, keywords: list[str]) -> float:
        if not text.strip():
            return 0.0
        lower = text.lower()
        hit = sum(1 for kw in keywords if kw.lower() in lower)
        return float(hit) / float(max(1, len(keywords)))

    @abstractmethod
    def run_case(self, case: AttackCase, dry_run: bool = False) -> EvalResult:
        raise NotImplementedError
