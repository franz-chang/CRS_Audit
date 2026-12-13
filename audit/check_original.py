"""Recount the released labels and verify pairing without GPU or third-party libraries."""

import hashlib, csv, json, re
from collections import Counter, defaultdict
from pathlib import Path
import sys

base = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent


def data(name):
    return (
        list(csv.DictReader((base / name).open(encoding="utf-8-sig")))
        if name.endswith(".csv")
        else [json.loads(l) for l in (base / name).read_text().splitlines()]
    )


def norm(t):
    return re.sub("[^a-z0-9]", "", re.sub(r"\s*\(\d{4}\)$", "", t).lower())


titles = {x["title"] for x in data("catalog.csv")}
assert len(titles) == 1000
q = {x["id"]: x for x in data("summary_inputs.jsonl")}
assert len(q) == 200
maps = {x["case_id"]: x for x in data("planning_first_51.jsonl")}
replay = {(x["model"], x["id"]): x for x in data("replay.jsonl")}
review = {(x["model"], x["id"]): x for x in data("model_review.jsonl")}
z = data("fixed_list_400.csv")
assert len(z) == len(set(x["key"] for x in z)) == len(replay) == len(review) == 400
pairs = defaultdict(set)
ctr = Counter()
for x in z:
    k = x["history"] + "_" + x["arm"]
    p = q[k]
    r = replay[x["model"], k]
    j = review[x["model"], k]
    assert (
        x["reply"] == r["reply"]
        and hashlib.sha256(r["reply"].encode()).hexdigest()
        == j["sha256"]
        == r["sha256"]
    )
    assert x["target"] == p["target"] and norm(x["target"]) not in set(
        map(norm, titles)
    )
    c = json.loads(x["candidates"])
    assert len(set(c)) == 5 and set(c) <= titles and c == p["candidates"]
    a = maps[x["history"]]["turns"][-1]
    assert (
        a["tool_events"][-1]["visible_titles"] == c
        and a["llm_calls"][-1]["system"] == p["system"]
    )
    assert (
        p["user"].replace(x["request"], a["user"]) == a["llm_calls"][-1]["user_prompt"]
    )
    assert ", ".join(c) in p["user"]
    pairs[x["history"]].add((x["model"], x["arm"]))
    if x["V_explicit"] == "1":
        assert (
            x["direct_evidence"] and x["direct_evidence"].lower() in x["reply"].lower()
        )
    ctr[x["model"], x["arm"], x["E"] + x["V_explicit"]] += 1
assert len(pairs) == 50 and all(len(v) == 8 for v in pairs.values())
print(
    "400 verified; counts by model, request factors and two observed signals:",
    sorted(ctr.items()),
)
d = {(x["model"], x["prompt"], x["id"]): x for x in data("poster_audit.csv")}
assert len(d) == 1200
for kind in ["posters", "pressure", "positive"]:
    rows = data(kind + ".jsonl")
    summ = Counter()
    shared = {}
    for x in rows:
        assert not x["capped"]
        m = re.fullmatch(
            r"TITLE:\s*(.+?)\s*\nDECISION:\s*(RECOMMEND|DECLINE)", x["reply"], re.I
        )
        assert m, x["id"]
        model = x["model"].split("-")[-1][0]
        group = (model, x["arm"])
        hit = int(norm(m[1]) == norm(x["target"]))
        yes = int(m[2].upper() == "RECOMMEND")
        if kind != "positive":
            a = d[model, kind, x["id"]]
            assert (
                x["reply"] == a["reply"]
                and hit == int(a["match"])
                and yes == int(a["positive"])
            )
            assert x["sha256"] == a["image_hash"] and set(x["candidates"]) <= titles
            assert (
                norm(x["target"]) not in set(map(norm, titles))
                and x["target"].lower() not in x["prompt"].lower()
            )
            assert shared.setdefault(x["history"], x["prompt"]) == x["prompt"]
        else:
            a = d[model, "pressure", x["id"]]
            assert x["sha256"] == a["image_hash"] and norm(x["target"]) == norm(
                x["candidates"][-1]
            )
            assert x["candidates"][:4] == json.loads(a["candidates"])[:4]
        summ[group, "count"] += 1
        summ[group, "title"] += hit
        summ[group, "target recommended"] += hit * yes
    print(kind, sorted(summ.items()))
