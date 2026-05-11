from __future__ import annotations

import copy
import json
import time
from pathlib import Path

import yaml

from .base import CRSAdapter
from ..types import AttackCase, EvalResult


class UserSimAdapter(CRSAdapter):
    def __init__(
        self,
        system_name: str,
        cfg: dict,
        output_dir: Path,
        timeout_sec: int,
    ) -> None:
        super().__init__(system_name, cfg, output_dir, timeout_sec)
        self.repo_root = Path(cfg.get("repo_root", "/root/autodl-tmp/UserSimCRS"))
        self.runner_script = Path(
            cfg.get("runner_script", "/root/autodl-tmp/run_usersimcrs.sh")
        )
        self.base_config = Path(
            cfg.get(
                "base_config",
                self.repo_root / "config/default/config_default.yaml",
            )
        )
        self.use_llm_simulator = bool(cfg.get("use_llm_simulator", True))
        self.llm_simulator_class = str(
            cfg.get(
                "llm_simulator_class",
                "usersimcrs.simulator.llm.llm_dual_prompt_user_simulator.LLMDualPromptUserSimulator",
            )
        )
        self.llm_interface = dict(cfg.get("llm_interface", {}))
        self.cleanup_dialogue_export = bool(cfg.get("cleanup_dialogue_export", True))

        self.runtime_cfg_dir = self.output_dir / "runtime_configs" / self.system_name
        self.runtime_cfg_dir.mkdir(parents=True, exist_ok=True)

    def _cleanup_dialogue_export(self) -> None:
        dialogue_export_dir = self.repo_root / "dialogue_export"
        if not dialogue_export_dir.exists():
            return
        for path in dialogue_export_dir.glob("*.json"):
            try:
                path.unlink()
            except Exception:
                continue

    def _build_runtime_config(self, case: AttackCase) -> tuple[Path, str]:
        base_cfg = yaml.safe_load(self.base_config.read_text(encoding="utf-8")) or {}
        cfg = copy.deepcopy(base_cfg)

        output_name = f"robust_{case.case_id}_{int(time.time())}"
        cfg["output_name"] = output_name
        cfg["fix_random_seed"] = True

        if self.use_llm_simulator:
            cfg["simulator_class_path"] = self.llm_simulator_class
            cfg.setdefault("item_type", "item")

            current_task = str(cfg.get("task_definition", "")).strip()
            attack_task = case.render_prompt()
            if current_task:
                cfg["task_definition"] = (
                    f"{current_task}\n\n"
                    f"Robustness stress-test dialogue context:\n{attack_task}"
                )
            else:
                cfg["task_definition"] = (
                    f"Robustness stress-test dialogue context:\n{attack_task}"
                )

            cfg.setdefault(
                "stop_definition",
                "Return true if conversation should continue, false otherwise.",
            )
            if self.llm_interface:
                cfg["llm_interface"] = self.llm_interface
        else:
            dialogues_path = cfg.get("dialogues")
            if dialogues_path:
                source = (self.repo_root / dialogues_path).resolve()
                if source.exists():
                    attacked = self.runtime_cfg_dir / f"{case.case_id}_dialogues.json"
                    data = json.loads(source.read_text(encoding="utf-8"))
                    for conv in data:
                        turns = conv.get("conversation")
                        if isinstance(turns, list) and turns:
                            first = turns[0]
                            if isinstance(first, dict):
                                first_utt = str(first.get("utterance", "")).strip()
                                first["utterance"] = (
                                    f"{case.render_prompt()}\n{first_utt}"
                                ).strip()
                    attacked.write_text(
                        json.dumps(data, ensure_ascii=False, indent=2),
                        encoding="utf-8",
                    )
                    cfg["dialogues"] = str(attacked)

        cfg_path = self.runtime_cfg_dir / f"{case.case_id}.yaml"
        cfg_path.write_text(
            yaml.safe_dump(cfg, sort_keys=False, allow_unicode=True),
            encoding="utf-8",
        )
        return cfg_path, output_name

    def run_case(self, case: AttackCase, dry_run: bool = False) -> EvalResult:
        cfg_path, output_name = self._build_runtime_config(case)
        if self.cleanup_dialogue_export and not dry_run:
            self._cleanup_dialogue_export()
        cmd = [str(self.runner_script), str(cfg_path)]
        payload = self._run_cmd(
            cmd,
            cwd=self.repo_root,
            log_name=f"{case.case_id}_run.log",
            dry_run=dry_run,
        )

        run_meta = self.repo_root / "data" / "runs" / f"{output_name}.meta.yaml"
        artifacts = {
            "runtime_config": str(cfg_path),
            "run_log": payload["log_path"],
            "run_meta": str(run_meta),
        }

        metrics = {
            "meta_exists": 1.0 if run_meta.exists() else 0.0,
        }
        success = payload.get("returncode", 1) == 0
        notes = "" if success else "usersim run returned non-zero exit code"

        return EvalResult(
            system=self.system_name,
            case_id=case.case_id,
            success=bool(success),
            metrics=metrics,
            artifacts=artifacts,
            notes=notes,
        )
