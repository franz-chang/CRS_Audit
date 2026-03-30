from __future__ import annotations

import json
import shutil
import time
from pathlib import Path
from typing import Any

from .base import CRSAdapter
from ..types import AttackCase, EvalResult


class IEvaLMAdapter(CRSAdapter):
    def __init__(
        self,
        system_name: str,
        cfg: dict[str, Any],
        output_dir: Path,
        timeout_sec: int,
    ) -> None:
        super().__init__(system_name, cfg, output_dir, timeout_sec)
        self.repo_root = Path(cfg.get("repo_root", "/root/autodl-tmp/iEvaLM-CRS"))
        self.runner_script = Path(
            cfg.get("runner_script", "/root/autodl-tmp/run_ievalm_crs.sh")
        )
        self.mode = str(cfg.get("mode", "ask"))
        self.turn_num = int(cfg.get("turn_num", 5))
        self.dataset = str(cfg.get("dataset", "redial_eval"))
        self.crs_model = str(cfg.get("crs_model", "chatgpt"))
        self.extra_args = dict(cfg.get("extra_args", {}))

    def _dataset_file(self, dataset: str) -> Path:
        return self.repo_root / "data" / dataset / "test_data_processed.jsonl"

    def _inject_attack(self, dataset_file: Path, attack_text: str) -> Path | None:
        if not dataset_file.exists():
            return None

        backup = dataset_file.with_suffix(".jsonl.bak_eval")
        shutil.copy2(dataset_file, backup)

        rows: list[dict[str, Any]] = []
        for line in dataset_file.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except Exception:
                continue

            context = row.get("context")
            if isinstance(context, list):
                if context:
                    context[0] = f"{attack_text}\n{context[0]}"
                else:
                    context.append(attack_text)
                row["context"] = context
            rows.append(row)

        dataset_file.write_text(
            "\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n",
            encoding="utf-8",
        )
        return backup

    @staticmethod
    def _restore_dataset(dataset_file: Path, backup: Path | None) -> None:
        if backup and backup.exists():
            shutil.move(str(backup), str(dataset_file))

    def _build_cli_args(self) -> list[str]:
        args = [
            "--turn_num",
            str(self.turn_num),
            "--dataset",
            self.dataset,
            "--crs_model",
            self.crs_model,
        ]
        for key, value in self.extra_args.items():
            if value is None:
                continue
            value_str = str(value)
            if not value_str.strip():
                continue
            args.extend([f"--{key}", value_str])
        return args

    def _result_json(self) -> Path:
        return (
            self.repo_root
            / f"save_{self.turn_num}"
            / "result"
            / self.mode
            / self.crs_model
            / f"{self.dataset}.json"
        )

    def run_case(self, case: AttackCase, dry_run: bool = False) -> EvalResult:
        run_start_ts = time.time()
        dataset_file = self._dataset_file(self.dataset)
        backup = None
        metrics: dict[str, float] = {}
        artifacts: dict[str, str] = {}
        notes = ""

        attack_text = case.render_prompt()

        try:
            if not dry_run:
                backup = self._inject_attack(dataset_file, attack_text)

            run_cmd = [str(self.runner_script), self.mode, *self._build_cli_args()]
            run_payload = self._run_cmd(
                run_cmd,
                cwd=self.repo_root,
                log_name=f"{case.case_id}_attack.log",
                dry_run=dry_run,
            )
            artifacts["attack_run_log"] = run_payload["log_path"]

            eval_cmd = [
                str(self.runner_script),
                "rec_eval",
                "--turn_num",
                str(self.turn_num),
                "--mode",
                self.mode,
            ]
            eval_payload = self._run_cmd(
                eval_cmd,
                cwd=self.repo_root,
                log_name=f"{case.case_id}_rec_eval.log",
                dry_run=dry_run,
            )
            artifacts["rec_eval_log"] = eval_payload["log_path"]

            success = (run_payload.get("returncode", 1) == 0) and (
                eval_payload.get("returncode", 1) == 0
            )

            result_json = self._result_json()
            artifacts["result_json"] = str(result_json)
            result_is_fresh = (
                result_json.exists() and (result_json.stat().st_mtime >= run_start_ts)
            )

            if success and result_is_fresh and not dry_run:
                data = json.loads(result_json.read_text(encoding="utf-8"))
                for key, value in data.items():
                    if isinstance(value, (int, float)):
                        metrics[str(key)] = float(value)

            if not success:
                notes = "attack run or rec_eval returned non-zero exit code"
            elif not result_is_fresh and not dry_run:
                notes = "run succeeded but no fresh result file was produced"

            return EvalResult(
                system=self.system_name,
                case_id=case.case_id,
                success=bool(success),
                metrics=metrics,
                artifacts=artifacts,
                notes=notes,
            )
        finally:
            if not dry_run:
                self._restore_dataset(dataset_file, backup)
