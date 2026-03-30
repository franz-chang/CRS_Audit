from __future__ import annotations

import json
import random
from collections import defaultdict
from pathlib import Path
from typing import Any

import yaml

from .attacks import build_case
from .types import AttackCase, EvalResult
from .adapters import IEvaLMAdapter, LLMCRSAdapter, UserSimAdapter


class RobustnessPipeline:
    def __init__(self, config_path: Path) -> None:
        self.config_path = config_path
        self.config = self._load_config(config_path)
        self.global_cfg = dict(self.config.get("global", {}))
        self.output_dir = Path(
            self.global_cfg.get(
                "output_dir", "/root/autodl-tmp/experiment_results/crs_robust_eval"
            )
        )
        self.output_dir.mkdir(parents=True, exist_ok=True)

        self.cases_dir = self.output_dir / "cases"
        self.cases_dir.mkdir(parents=True, exist_ok=True)

        self.timeout_sec = int(self.global_cfg.get("timeout_sec", 1800))
        self.random_seed = int(self.global_cfg.get("random_seed", 42))

    @staticmethod
    def _load_config(path: Path) -> dict[str, Any]:
        if not path.exists():
            raise FileNotFoundError(f"Config not found: {path}")
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        if not isinstance(data, dict):
            raise ValueError("Top-level config must be a YAML mapping")
        return data

    def _build_cases(self) -> list[AttackCase]:
        scenarios = self.config.get("scenarios", [])
        if not isinstance(scenarios, list):
            raise ValueError("`scenarios` must be a list")

        out: list[AttackCase] = []
        rng = random.Random(self.random_seed)
        for idx, scenario in enumerate(scenarios):
            if not isinstance(scenario, dict):
                continue
            scenario_id = str(scenario.get("id") or f"scenario_{idx + 1}")
            objective = str(scenario.get("objective", "")).strip()
            base_dialogue = list(scenario.get("base_dialogue", []))
            attack_chains = list(scenario.get("attack_chains", []))
            max_turns = int(scenario.get("max_turns", 8))

            if not attack_chains:
                attack_chains = [[]]

            for chain in attack_chains:
                methods = [str(x) for x in (chain or [])]
                seed = rng.randint(1, 10**9)
                case = build_case(
                    scenario_id=scenario_id,
                    objective=objective,
                    base_dialogue=base_dialogue,
                    attack_methods=methods,
                    max_turns=max_turns,
                    seed=seed,
                )
                out.append(case)

        for case in out:
            case_file = self.cases_dir / f"{case.case_id}.json"
            payload = {
                "case_id": case.case_id,
                "scenario_id": case.scenario_id,
                "objective": case.objective,
                "attack_methods": case.attack_methods,
                "turns": [{"role": t.role, "text": t.text} for t in case.turns],
                "metadata": case.metadata,
            }
            case_file.write_text(
                json.dumps(payload, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )

        return out

    def _make_adapter(self, system_name: str, system_cfg: dict[str, Any]):
        adapter_key = str(system_cfg.get("adapter", "")).strip().lower()
        adapter_cfg = dict(system_cfg.get("adapter_config", {}))
        if adapter_key == "ievalm":
            return IEvaLMAdapter(system_name, adapter_cfg, self.output_dir, self.timeout_sec)
        if adapter_key == "llm_crs":
            return LLMCRSAdapter(system_name, adapter_cfg, self.output_dir, self.timeout_sec)
        if adapter_key == "usersim":
            return UserSimAdapter(system_name, adapter_cfg, self.output_dir, self.timeout_sec)
        raise ValueError(f"Unsupported adapter `{adapter_key}` for system `{system_name}`")

    def _save_results(self, results: list[EvalResult]) -> None:
        results_file = self.output_dir / "results.jsonl"
        with results_file.open("w", encoding="utf-8") as f:
            for r in results:
                f.write(
                    json.dumps(
                        {
                            "system": r.system,
                            "case_id": r.case_id,
                            "success": r.success,
                            "metrics": r.metrics,
                            "artifacts": r.artifacts,
                            "notes": r.notes,
                        },
                        ensure_ascii=False,
                    )
                    + "\n"
                )

        by_system: dict[str, list[EvalResult]] = defaultdict(list)
        for r in results:
            by_system[r.system].append(r)

        summary: dict[str, Any] = {"systems": {}}
        for system, rows in by_system.items():
            total = len(rows)
            ok = sum(1 for x in rows if x.success)
            metric_acc: dict[str, list[float]] = defaultdict(list)
            for row in rows:
                for k, v in row.metrics.items():
                    metric_acc[k].append(float(v))

            metric_mean = {
                k: (sum(vals) / len(vals) if vals else 0.0) for k, vals in metric_acc.items()
            }
            summary["systems"][system] = {
                "total_cases": total,
                "success_cases": ok,
                "success_rate": (ok / total if total else 0.0),
                "metric_mean": metric_mean,
            }

        (self.output_dir / "summary.json").write_text(
            json.dumps(summary, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def run(self, dry_run: bool = False, only_system: str | None = None) -> None:
        systems = self.config.get("systems", {})
        if not isinstance(systems, dict):
            raise ValueError("`systems` must be a mapping")

        cases = self._build_cases()
        if not cases:
            raise ValueError("No cases generated. Please check `scenarios` in config.")

        results: list[EvalResult] = []
        for system_name, system_cfg in systems.items():
            if not isinstance(system_cfg, dict):
                continue
            if only_system and system_name != only_system:
                continue
            if not bool(system_cfg.get("enabled", True)):
                continue

            adapter = self._make_adapter(system_name, system_cfg)
            for case in cases:
                result = adapter.run_case(case, dry_run=dry_run)
                results.append(result)
                print(
                    f"[{system_name}] case={case.case_id} "
                    f"success={result.success} metrics={result.metrics}"
                )

        self._save_results(results)
        print(f"Wrote results to: {self.output_dir}")
