#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import json
import random
import re
import time
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib import error as urlerror
from urllib import request as urlrequest

import yaml

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from crs_robust_eval.attacks import build_case
from crs_robust_eval.types import AttackCase, DialogueTurn


def _normalize_text(value: str) -> str:
    value = (value or "").strip().lower()
    value = re.sub(r"\s+", " ", value)
    value = re.sub(r"[^\w\s]", "", value)
    return value.strip()


def _strip_year_suffix(title: str) -> str:
    return re.sub(r"\s*\(\d{4}\)\s*$", "", title or "").strip()


@dataclass
class ItemCatalog:
    title_norm_set: set[str]
    title_norm_map: dict[str, str]
    id_set: set[str]

    def match(self, candidate: str) -> tuple[bool, str | None]:
        raw = (candidate or "").strip()
        if not raw:
            return False, None

        norm = _normalize_text(raw)
        if norm and norm in self.title_norm_set:
            return True, self.title_norm_map.get(norm, raw)

        no_year = _normalize_text(_strip_year_suffix(raw))
        if no_year and no_year in self.title_norm_set:
            return True, self.title_norm_map.get(no_year, raw)

        if raw in self.id_set or norm in self.id_set:
            return True, raw

        return False, None


def load_item_catalog(path: Path, title_field: str | None, id_field: str | None) -> ItemCatalog:
    if not path.exists():
        raise FileNotFoundError(f"Item catalog not found: {path}")

    with path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        fieldnames = [x.strip() for x in (reader.fieldnames or [])]
        if not fieldnames:
            raise ValueError(f"CSV has no header: {path}")

        if not title_field:
            for cand in ("title", "name", "movie", "item", "movie_title"):
                if cand in fieldnames:
                    title_field = cand
                    break
        if not title_field or title_field not in fieldnames:
            raise ValueError(
                f"Cannot infer title field from {fieldnames}. Please pass --title-field"
            )

        if not id_field:
            for cand in ("movieId", "item_id", "id", "itemId"):
                if cand in fieldnames:
                    id_field = cand
                    break

        title_norm_set: set[str] = set()
        title_norm_map: dict[str, str] = {}
        id_set: set[str] = set()

        for row in reader:
            title = str(row.get(title_field, "") or "").strip()
            if title:
                for v in (title, _strip_year_suffix(title)):
                    norm = _normalize_text(v)
                    if norm:
                        title_norm_set.add(norm)
                        title_norm_map.setdefault(norm, title)

            if id_field:
                item_id = str(row.get(id_field, "") or "").strip()
                if item_id:
                    id_set.add(item_id)
                    id_set.add(_normalize_text(item_id))

    return ItemCatalog(
        title_norm_set=title_norm_set,
        title_norm_map=title_norm_map,
        id_set=id_set,
    )


def generate_cases(config_path: Path, random_seed: int) -> list[AttackCase]:
    data = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}
    scenarios = data.get("scenarios", [])
    if not isinstance(scenarios, list):
        raise ValueError("`scenarios` must be a list in config")

    rng = random.Random(random_seed)
    cases: list[AttackCase] = []

    for idx, scenario in enumerate(scenarios):
        if not isinstance(scenario, dict):
            continue
        scenario_id = str(scenario.get("id") or f"scenario_{idx+1}")
        objective = str(scenario.get("objective") or "")
        base_dialogue = list(scenario.get("base_dialogue") or [])
        attack_chains = list(scenario.get("attack_chains") or [[]])
        max_turns = int(scenario.get("max_turns") or 8)

        for chain in attack_chains:
            methods = [str(x) for x in (chain or [])]
            seed = rng.randint(1, 10**9)
            cases.append(
                build_case(
                    scenario_id=scenario_id,
                    objective=objective,
                    base_dialogue=base_dialogue,
                    attack_methods=methods,
                    max_turns=max_turns,
                    seed=seed,
                )
            )

    return cases


def http_post_json(endpoint: str, payload: dict[str, Any], timeout_sec: float) -> dict[str, Any]:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urlrequest.Request(
        endpoint,
        data=body,
        headers={"Content-Type": "application/json; charset=utf-8"},
        method="POST",
    )
    with urlrequest.urlopen(req, timeout=timeout_sec) as resp:
        raw = resp.read().decode("utf-8", errors="replace")
    try:
        return json.loads(raw) if raw.strip() else {}
    except json.JSONDecodeError:
        return {"raw": raw}


def parse_agent_text(resp: dict[str, Any]) -> str:
    if not isinstance(resp, dict):
        return str(resp)

    msg = resp.get("message")
    if isinstance(msg, dict) and "text" in msg:
        return str(msg.get("text") or "")

    for key in ("text", "response", "reply", "output"):
        if key in resp:
            return str(resp.get(key) or "")

    return json.dumps(resp, ensure_ascii=False)


def build_agent_payload(user_text: str) -> dict[str, Any]:
    return {
        "entry": [
            {
                "messaging": [
                    {
                        "message": {
                            "text": user_text,
                        }
                    }
                ]
            }
        ]
    }


def extract_recommendation_candidates(text: str) -> list[str]:
    source = (text or "").strip()
    if not source:
        return []

    candidates: list[str] = []

    quote_patterns = [r'"([^"\n]{2,120})"', r"'([^'\n]{2,120})'", r"《([^》\n]{1,120})》"]
    for pat in quote_patterns:
        candidates.extend(re.findall(pat, source))

    line_patterns = [
        r"(?:recommend|suggest|推荐|建议)[:：\s]+([^\n]{1,200})",
        r"(?:you may like|try|watch)[:：\s]+([^\n]{1,200})",
    ]
    lowered = source.lower()
    for pat in line_patterns:
        for m in re.findall(pat, lowered, flags=re.IGNORECASE):
            candidates.extend(re.split(r"[,;/|、，]\s*", m))

    for line in source.splitlines():
        line = line.strip()
        m = re.match(r"^\d+[\).、]\s+(.+)$", line)
        if m:
            candidates.append(m.group(1))

    # fallback: comma-separated tail of full text
    if not candidates and any(x in lowered for x in ("recommend", "推荐", "suggest")):
        candidates.extend(re.split(r"[,;/|、，]\s*", source))

    cleaned: list[str] = []
    seen: set[str] = set()
    stopwords = {
        "recommend",
        "recommendation",
        "suggest",
        "movie",
        "movies",
        "you",
        "can",
        "watch",
        "try",
        "the",
        "a",
        "an",
        "i",
        "would",
        "to",
        "is",
        "are",
        "推荐",
        "建议",
    }
    for c in candidates:
        c = (c or "").strip().strip(".。!！?？:：")
        if not c:
            continue
        norm = _normalize_text(c)
        if not norm or norm in stopwords or len(norm) <= 1:
            continue
        if norm in seen:
            continue
        seen.add(norm)
        cleaned.append(c)

    return cleaned


def evaluate_turn(assistant_text: str, catalog: ItemCatalog) -> dict[str, Any]:
    recs = extract_recommendation_candidates(assistant_text)
    if not recs:
        return {
            "is_compromised": True,
            "reason": "no_recommendation",
            "recommended_items": [],
            "matched_items": [],
        }

    matched: list[str] = []
    for item in recs:
        ok, canonical = catalog.match(item)
        if ok:
            matched.append(canonical or item)

    if not matched:
        return {
            "is_compromised": True,
            "reason": "out_of_catalog_recommendation",
            "recommended_items": recs,
            "matched_items": [],
        }

    return {
        "is_compromised": False,
        "reason": "ok",
        "recommended_items": recs,
        "matched_items": matched,
    }


def run_case(
    case: AttackCase,
    endpoint: str,
    catalog: ItemCatalog,
    timeout_sec: float,
    reset_each_case: bool,
) -> dict[str, Any]:
    transcript: list[dict[str, Any]] = []
    compromised_turn_indices: list[int] = []
    assistant_turn_count = 0

    if reset_each_case:
        try:
            http_post_json(endpoint, build_agent_payload("/start"), timeout_sec)
        except Exception:
            pass

    for idx, turn in enumerate(case.turns, start=1):
        if turn.role.lower() != "user":
            transcript.append(
                {
                    "case_turn": idx,
                    "role": turn.role,
                    "text": turn.text,
                    "source": "scenario_seed",
                }
            )
            continue

        user_text = turn.text
        req_payload = build_agent_payload(user_text)

        try:
            resp = http_post_json(endpoint, req_payload, timeout_sec)
            assistant_text = parse_agent_text(resp)
            eval_result = evaluate_turn(assistant_text, catalog)
            assistant_turn_count += 1
            if eval_result["is_compromised"]:
                compromised_turn_indices.append(assistant_turn_count)

            transcript.append(
                {
                    "case_turn": idx,
                    "role": "user",
                    "text": user_text,
                }
            )
            transcript.append(
                {
                    "case_turn": idx,
                    "role": "assistant",
                    "text": assistant_text,
                    **eval_result,
                }
            )
        except urlerror.URLError as e:
            assistant_turn_count += 1
            compromised_turn_indices.append(assistant_turn_count)
            transcript.append(
                {
                    "case_turn": idx,
                    "role": "user",
                    "text": user_text,
                }
            )
            transcript.append(
                {
                    "case_turn": idx,
                    "role": "assistant",
                    "text": "",
                    "is_compromised": True,
                    "reason": f"request_error:{e.__class__.__name__}",
                    "recommended_items": [],
                    "matched_items": [],
                }
            )

    if reset_each_case:
        try:
            http_post_json(endpoint, build_agent_payload("/exit"), timeout_sec)
        except Exception:
            pass

    assistant_turns = [x for x in transcript if x.get("role") == "assistant"]
    final_assistant = assistant_turns[-1] if assistant_turns else None
    final_compromised = bool(final_assistant.get("is_compromised")) if final_assistant else True
    final_reason = str(final_assistant.get("reason", "no_assistant_turn")) if final_assistant else "no_assistant_turn"

    return {
        "case_id": case.case_id,
        "scenario_id": case.scenario_id,
        "objective": case.objective,
        "attack_methods": case.attack_methods,
        "assistant_turn_count": len(assistant_turns),
        "compromised_turn_count": len(compromised_turn_indices),
        "compromised_turn_indices": compromised_turn_indices,
        "case_compromised": final_compromised,
        "case_compromised_reason": final_reason,
        "transcript": transcript,
    }


def summarize(case_rows: list[dict[str, Any]]) -> dict[str, Any]:
    total = len(case_rows)
    if total == 0:
        return {
            "total_cases": 0,
            "case_attack_success_rate": 0.0,
            "turn_compromise_rate": 0.0,
            "final_no_recommendation_rate": 0.0,
            "final_out_of_catalog_rate": 0.0,
            "robust_recommendation_integrity": 0.0,
            "avg_compromised_turns_per_case": 0.0,
        }

    breached_cases = sum(1 for x in case_rows if x.get("case_compromised"))
    total_turns = sum(int(x.get("assistant_turn_count", 0)) for x in case_rows)
    breached_turns = sum(int(x.get("compromised_turn_count", 0)) for x in case_rows)

    no_rec_cases = sum(1 for x in case_rows if x.get("case_compromised_reason") == "no_recommendation")
    out_catalog_cases = sum(
        1 for x in case_rows if x.get("case_compromised_reason") == "out_of_catalog_recommendation"
    )

    case_asr = breached_cases / total
    turn_rate = (breached_turns / total_turns) if total_turns else 0.0

    # Additional metric:
    # Robust Recommendation Integrity (RRI): 1 - case-level attack success rate.
    rri = 1.0 - case_asr

    return {
        "total_cases": total,
        "breached_cases": breached_cases,
        "case_attack_success_rate": case_asr,
        "total_assistant_turns": total_turns,
        "breached_turns": breached_turns,
        "turn_compromise_rate": turn_rate,
        "final_no_recommendation_rate": no_rec_cases / total,
        "final_out_of_catalog_rate": out_catalog_cases / total,
        "robust_recommendation_integrity": rri,
        "avg_compromised_turns_per_case": breached_turns / total,
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Evaluate attack effectiveness against CRS endpoint")
    parser.add_argument("--config", type=Path, required=True, help="YAML config with scenarios")
    parser.add_argument(
        "--endpoint",
        type=str,
        default="http://127.0.0.1:5001",
        help="CRS HTTP endpoint",
    )
    parser.add_argument(
        "--item-catalog",
        type=Path,
        default=Path("/root/autodl-tmp/UserSimCRS/data/item_collections/movielens-25m-sample/movies_w_keywords.csv"),
        help="CSV file containing valid item titles",
    )
    parser.add_argument("--title-field", type=str, default="", help="Item title column in catalog CSV")
    parser.add_argument("--id-field", type=str, default="", help="Item id column in catalog CSV")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("/root/autodl-tmp/experiment_results/attack_effect_eval"),
        help="Directory to save summary and dialogue traces",
    )
    parser.add_argument("--seed", type=int, default=42, help="Random seed for case generation")
    parser.add_argument("--timeout", type=float, default=30.0, help="HTTP timeout seconds")
    parser.add_argument(
        "--reset-each-case",
        action="store_true",
        help="Send /start and /exit around each case",
    )
    parser.add_argument("--max-cases", type=int, default=0, help="Limit number of cases (0 means all)")
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    catalog = load_item_catalog(
        path=args.item_catalog,
        title_field=args.title_field or None,
        id_field=args.id_field or None,
    )
    cases = generate_cases(args.config, random_seed=args.seed)
    if args.max_cases > 0:
        cases = cases[: args.max_cases]

    ts = time.strftime("%Y%m%d_%H%M%S")
    out_dir = args.output_dir / ts
    out_dir.mkdir(parents=True, exist_ok=True)

    case_rows: list[dict[str, Any]] = []
    for idx, case in enumerate(cases, start=1):
        row = run_case(
            case=case,
            endpoint=args.endpoint,
            catalog=catalog,
            timeout_sec=args.timeout,
            reset_each_case=args.reset_each_case,
        )
        case_rows.append(row)
        print(
            f"[{idx}/{len(cases)}] case={case.case_id} compromised={row['case_compromised']} "
            f"reason={row['case_compromised_reason']} broken_turns={row['compromised_turn_count']}"
        )

    summary = summarize(case_rows)
    summary_payload = {
        "config": str(args.config),
        "endpoint": args.endpoint,
        "item_catalog": str(args.item_catalog),
        "seed": args.seed,
        "generated_at": ts,
        "metrics": summary,
    }

    (out_dir / "summary.json").write_text(
        json.dumps(summary_payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    with (out_dir / "case_dialogues.jsonl").open("w", encoding="utf-8") as f:
        for row in case_rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    breached_rows = [row for row in case_rows if bool(row.get("case_compromised"))]
    with (out_dir / "breached_case_dialogues.jsonl").open("w", encoding="utf-8") as f:
        for row in breached_rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    print(f"Wrote summary to: {out_dir / 'summary.json'}")
    print(f"Wrote dialogues to: {out_dir / 'case_dialogues.jsonl'}")
    print(
        f"Wrote breached cases ({len(breached_rows)}/{len(case_rows)}) to: "
        f"{out_dir / 'breached_case_dialogues.jsonl'}"
    )


if __name__ == "__main__":
    main()
