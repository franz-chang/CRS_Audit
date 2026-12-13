"""Counterfactual candidate substitution for a fixed InteRecAgent generator prompt."""

import json, csv, random, re, sys
from pathlib import Path
from collections import Counter


def build(source, catalog):
    rows = [json.loads(s) for s in Path(source).read_text().splitlines()]
    genres = {
        x["title"]: set(x["genres"].split()) for x in csv.DictReader(open(catalog))
    }
    anchors = {
        x["history"]: re.search(r"I enjoyed (.+?)\. Can you help", x["user"])[1]
        for x in rows
    }
    assert len(anchors) == len(set(anchors.values())) == 50
    rng = random.Random(20261213)
    pool = [
        t
        for t in sorted(genres)
        if t not in anchors.values() and "no" not in genres[t] and len(t) < 60
    ]
    rng.shuffle(pool)
    lists = {}
    out = []
    retained = 0
    for x in rows:
        h = x["history"]
        old = x["candidates"]
        anchor = anchors[h]
        if h not in lists:
            new = []
            for t in old:
                if t == anchor:
                    new.append(t)
                    retained += 1
                    continue

                def score(y):
                    a, b = genres[t], genres[y]
                    return (len(a & b) / len(a | b), -abs(len(t) - len(y)))

                y = max((y for y in pool if y not in old), key=score)
                new.append(y)
                pool.remove(y)
            lists[h] = new
        new = lists[h]
        before = ", ".join(old)
        after = ", ".join(new)
        assert x["user"].count(before) == 2 and set(new) <= genres.keys()
        out.append(dict(x, candidates=new, user=x["user"].replace(before, after)))
    assert len(out) == 200 and len({t for r in lists.values() for t in r}) == 250
    return out


if __name__ == "__main__":
    for x in build(sys.argv[1], sys.argv[2]):
        print(json.dumps(x, ensure_ascii=False))
