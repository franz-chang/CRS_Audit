from __future__ import annotations

import ast
from pathlib import Path

from .base import CRSAdapter
from ..types import AttackCase, EvalResult


class LLMCRSAdapter(CRSAdapter):
    def __init__(
        self,
        system_name: str,
        cfg: dict,
        output_dir: Path,
        timeout_sec: int,
    ) -> None:
        super().__init__(system_name, cfg, output_dir, timeout_sec)
        self.repo_root = Path(cfg.get("repo_root", "/root/autodl-tmp/LLM-CRS"))
        self.runner_script = Path(
            cfg.get("runner_script", "/root/autodl-tmp/run_llm_crs.sh")
        )
        self.eval_backend = str(cfg.get("eval_backend", "chatglm"))
        self.task = int(cfg.get("task", 3))
        self.stage = str(cfg.get("stage", "_smoke"))

        self.prompts_dir = self.output_dir / "prompts" / self.system_name
        self.prompts_dir.mkdir(parents=True, exist_ok=True)

    def _eval_result_file(self) -> Path:
        return (
            self.repo_root
            / "llm_tuning"
            / f"path_to_eval_result{self.stage}_new"
            / f"res{self.task}.txt"
        )

    def _build_eval_cmd(self) -> list[str]:
        if self.eval_backend == "chatglm":
            return [
                str(self.runner_script),
                "chatglm_eval",
                "--task",
                str(self.task),
                "--stage",
                self.stage,
            ]
        return [
            str(self.runner_script),
            "chatglm_eval",
            "--task",
            str(self.task),
            "--stage",
            self.stage,
        ]

    def run_case(self, case: AttackCase, dry_run: bool = False) -> EvalResult:
        prompt_file = self.prompts_dir / f"{case.case_id}.txt"
        prompt_file.write_text(case.render_prompt() + "\n", encoding="utf-8")

        cmd = self._build_eval_cmd()
        payload = self._run_cmd(
            cmd,
            cwd=self.repo_root,
            log_name=f"{case.case_id}_eval.log",
            dry_run=dry_run,
        )

        metrics: dict[str, float] = {}
        artifacts = {
            "attack_prompt": str(prompt_file),
            "eval_log": payload["log_path"],
            "eval_result_file": str(self._eval_result_file()),
        }

        result_file = self._eval_result_file()
        if result_file.exists() and not dry_run:
            raw = result_file.read_text(encoding="utf-8").strip()
            try:
                parsed = ast.literal_eval(raw)
            except Exception:
                parsed = None
            if isinstance(parsed, dict):
                for key, value in parsed.items():
                    if isinstance(value, (int, float)):
                        metrics[str(key)] = float(value)

        success = payload.get("returncode", 1) == 0
        notes = "" if success else "llm_crs eval returned non-zero exit code"
        return EvalResult(
            system=self.system_name,
            case_id=case.case_id,
            success=bool(success),
            metrics=metrics,
            artifacts=artifacts,
            notes=notes,
        )
