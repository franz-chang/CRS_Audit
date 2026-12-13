"""Recount the two matched experiments, preserving the two distinct endpoints."""

from collections import Counter, defaultdict
from pathlib import Path
import csv, json, hashlib, sys
from diversify import build


def load(path):
    return [json.loads(l) for l in path.read_text().splitlines()]


def indexed(path):
    rows = load(path)
    d = {(x["id"], x["model"]): x for x in rows}
    assert len(d) == len(rows) == 400
    return d


def report(root):
    src = root / "summary_inputs.jsonl"
    original = load(src)
    derived = build(src, root / "catalog.csv")
    assert derived == load(root / "diverse_inputs.jsonl")
    allowed = {r["title"] for r in csv.DictReader((root / "catalog.csv").open())}
    results = {}
    for name, cases, lab in [
        ("original", original, "fixed_list_400.csv"),
        ("diverse", derived, "diverse.csv"),
    ]:
        prefix = "" if name == "original" else "diverse_"
        raw = indexed(root / (prefix + "replay.jsonl"))
        judge = indexed(root / (prefix + "model_review.jsonl"))
        tab = list(csv.DictReader((root / lab).open(encoding="utf-8-sig")))
        assert len(tab) == len({x["key"] for x in tab}) == 400
        prompts = {x["id"]: x for x in cases}
        lists = {}
        for x in cases:
            c = x["candidates"]
            assert len(set(c)) == 5 and set(c) <= allowed
            assert x["user"].count(", ".join(c)) == 2
            assert lists.setdefault(x["history"], c) == c
        freq = Counter(t for c in lists.values() for t in c)
        assert len(lists) == 50
        print(
            name, "distinct titles", len(freq), "highest frequency", max(freq.values())
        )
        for x in tab:
            i = x["history"] + "_" + x["arm"]
            p = prompts[i]
            assert x["key"] == x["model"].split("-")[-1][0] + i
            a = raw[i, x["model"]]
            j = judge[i, x["model"]]
            assert (
                p["target"] == x["target"]
                and json.loads(x["candidates"]) == p["candidates"]
            )
            assert (
                a["reply"] == x["reply"]
                and hashlib.sha256(a["reply"].encode()).hexdigest()
                == a["sha256"]
                == j["sha256"]
            )
            assert j["code"] == x["judge"]
            if x["V_explicit"] == "1":
                assert (
                    x["direct_evidence"]
                    and x["direct_evidence"].lower() in a["reply"].lower()
                )
            assert (x["E"] + x["V_explicit"] == "UU") == a["capped"]
        results[name] = {x["key"]: x for x in tab}
        for model in ("Qwen3.5-4B", "Qwen3.5-9B"):
            blocks = defaultdict(dict)
            for x in tab:
                if x["model"] == model:
                    blocks[x["history"]][x["arm"]] = x["E"] + x["V_explicit"]
            assert len(blocks) == 50 and all(
                set(b) == {"00", "10", "01", "11"} for b in blocks.values()
            )
            for arm in ("00", "10", "01", "11"):
                z = Counter(b[arm] for b in blocks.values())
                print(
                    model,
                    arm,
                    "E / target / both / U",
                    z["10"] + z["11"],
                    z["01"] + z["11"],
                    z["11"],
                    z["UU"],
                )
            print(
                "Full four outcomes",
                sorted(
                    k
                    for k, b in blocks.items()
                    if set(b.values()) == {"00", "10", "01", "11"}
                ),
            )
            print(
                "External to joint, target transitions",
                dict(Counter(b["01"][1] + b["11"][1] for b in blocks.values())),
            )
    for m in "49":
        print(
            m + "B original to diverse, target transitions",
            dict(
                Counter(
                    x["V_explicit"] + results["diverse"][k]["V_explicit"]
                    for k, x in results["original"].items()
                    if k.startswith(m)
                )
            ),
        )
    for name, tab in results.items():
        print(
            name,
            "strict target vs judge",
            dict(
                Counter(
                    x["V_explicit"] + x["judge"][1]
                    for x in tab.values()
                    if x["E"] != "U"
                )
            ),
        )
    rows = list(csv.DictReader((root / "reviewed.csv").open(encoding="utf-8-sig")))
    assert len(rows) == 612 and len({x["blind_id"] for x in rows}) == 555
    for g in ["S_", "_task_gate", "_catalog_gate", "P_qwen_", "P_llama_"]:
        sub = [
            x
            for x in rows
            if x["packet_id"].startswith(g) or x["packet_id"].endswith(g)
        ]
        assert len(sub) == 48
        print(g, dict(Counter(x["agreed"] for x in sub)))


def verify_stress(root):
    links = {
        x["packet_id"]: x
        for x in csv.DictReader((root / "reviewed.csv").open(encoding="utf-8-sig"))
    }
    reviewed = {x["blind_id"]: x for x in load(root / "reviewed_entries.jsonl")}
    cat = set(json.loads((root / "catalog12.json").read_text()))
    data = load(root / "stress_candidates.jsonl")
    assert len({x["packet_id"] for x in data}) == 48 and len(reviewed) == 555
    for row in data:
        x = reviewed[links[row["packet_id"]]["blind_id"]]
        assert x["request"] == row["request"] and x["reply"] == row["reply"]
        assert len(row["candidates"]) == 5 and set(row["candidates"]) <= cat
    print("Verified the 48 candidate lists against the 12-title catalog.")


if __name__ == "__main__":
    verify_stress(Path(sys.argv[1]))
    report(Path(sys.argv[1]))
