"""Mates reported and mating moves played, each arm against develop at the same bound setting.
python3 lab/analyse.py RUN_DIR      (the downloaded artifacts of the run)"""
import glob
import json
import sys
from math import comb

CANDS = ["493", "494", "490", "593", "587", "hist", "razor"]


def load(pattern):
    return [json.loads(x) for p in glob.glob(f"{sys.argv[1]}/**/{pattern}", recursive=True) for x in open(p)]


def sign(gained, lost):
    n = gained + lost
    return 1.0 if n == 0 else min(1.0, 2 * sum(comb(n, k) for k in range(min(gained, lost) + 1)) / 2 ** n)


pos = {r["i"]: r for r in load("positions-*.jsonl")}
rows = {(x["a"], x["b"], x["e"], x["i"]): x for x in load("rows-*.jsonl")}
MEASURES = {"reported": lambda x: x["k"] == "mate" and x["v"] > 0, "played": lambda x: x["played"]}
SETS = {"screen": [i for i in pos if pos[i]["set"] == "screen"], "held": [i for i in pos if pos[i]["set"] == "held"],
        "all": list(pos)}
print("positions", len(pos), {k: len(v) for k, v in SETS.items()}, "rows", len(rows))


def compare(x, y, ids, measure):
    """x against y, both (arm, bound, evaluator)."""
    f = MEASURES[measure]
    a = [(f(rows[x + (i,)]), f(rows[y + (i,)])) for i in ids]
    g, lost = sum(1 for m, r in a if m and not r), sum(1 for m, r in a if r and not m)
    return sum(m for m, _ in a), sum(r for _, r in a), g, lost, sign(g, lost)


for e in ("classical", "nnue"):
    print(f"\n== {e}: develop alone")
    for measure in MEASURES:
        for name, ids in SETS.items():
            n, ref, g, lost, p = compare(("dev", 1, e), ("dev", 0, e), ids, measure)
            print(f"BASE {e} {measure} {name}: without bound {ref}, with bound {n}, gained {g} lost {lost} p {p:.2g}")
    for a in CANDS:
        if (a, 0, e, 0) not in rows:
            continue
        print(f"\n== {e}: {a}")
        for measure in MEASURES:
            for name, ids in SETS.items():
                cells = []
                for b in (0, 1):
                    n, ref, g, lost, p = compare((a, b, e), ("dev", b, e), ids, measure)
                    cells.append(f"bound={b} {n} vs {ref} (+{g} -{lost}, p {p:.2g})")
                print(f"MATE {e} {a} {measure} {name}: " + " | ".join(cells))
        for b in (0, 1):
            lost = [i for i in pos if pos[i]["mate"] <= 3 and rows[("dev", b, e, i)]["played"]
                    and not rows[(a, b, e, i)]["played"]]
            gained = sum(1 for i in pos if pos[i]["mate"] <= 3 and rows[(a, b, e, i)]["played"]
                         and not rows[("dev", b, e, i)]["played"])
            never = [i for i in lost if not rows[(a, b, e, i)].get("again_played")]
            listed = " ".join(f"{pos[i]['id']}(#{pos[i]['mate']}{'' if i not in never else ',not at 10M'})" for i in lost)
            print(f"SHORT {e} {a} bound={b}: mates in 3 or less newly missed on moves played {len(lost)}, newly played "
                  f"{gained}, still missed at 10M {len(never)}: {listed}")
        both = [i for i in pos if pos[i]["mate"] <= 3 and all(
            rows[("dev", b, e, i)]["played"] and not rows[(a, b, e, i)]["played"] for b in (0, 1))]
        print(f"SHORTBOTH {e} {a}: missed without and with the bound {len(both)}")
