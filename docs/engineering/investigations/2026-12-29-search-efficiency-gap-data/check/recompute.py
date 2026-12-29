"""Headline figures again without numpy and without the analysis scripts: python -I check/recompute.py

Normal intervals instead of the bootstrap, statistics.linear_regression instead of polyfit.
"""
import csv
import json
import math
import statistics as st
from collections import defaultdict
from pathlib import Path

W = Path(__file__).resolve().parent.parent
ids = [r[0] for r in csv.reader((W / "corpus/quality.tsv").open(), delimiter="\t")]


def arm(name, budget):
    d = "quality" if name[0] in "sv" and not name.startswith("sf19-emp1-") else "putback" if name.startswith("but-") else "knock"
    return {r["id"]: r["move"] for r in map(json.loads, (W / f"runs/{d}/{name}.jsonl").open()) if r["budget"] == budget}


def judge(name):
    return {(r["id"], r["move"]): r["e"] for r in map(json.loads, (W / f"judge/{name}.jsonl").open())}


def line(label, d):
    m, se = st.mean(d), st.stdev(d) / math.sqrt(len(d))
    print(f"{label:58s} {1000 * m:+6.1f} [{1000 * (m - 1.96 * se):+6.1f}, {1000 * (m + 1.96 * se):+6.1f}] n {len(d)}")
    return m


for j in ("sf18", "sf19"):
    e = judge(j)
    for b in (100_000, 300_000):
        A = {a: arm(a, b) for a in ("sf19-own", "sf19-emp1", "vex-dev-sfnet", "vex-dev-emp1", "ko-all", "ko-shallow", "ko-lmrctx", "but-shallow", "but-lmrctx")}
        v = lambda a, i: e[i, A[a][i]]
        print(f"-- {j}, {b:,}")
        s = line("search part", [(v("sf19-own", i) - v("vex-dev-sfnet", i) + v("sf19-emp1", i) - v("vex-dev-emp1", i)) / 2 for i in ids])
        n = line("evaluator part", [(v("sf19-own", i) - v("sf19-emp1", i) + v("vex-dev-sfnet", i) - v("vex-dev-emp1", i)) / 2 for i in ids])
        print(f"{'evaluator part / search part':58s} {n / s:.2f}")
        for x, y in (("sf19-emp1", "vex-dev-emp1"), ("sf19-emp1", "ko-all"), ("vex-dev-emp1", "ko-all"), ("sf19-emp1", "ko-shallow"), ("sf19-emp1", "ko-lmrctx"),
                     ("but-shallow", "ko-all"), ("but-lmrctx", "ko-all"), ("but-shallow", "vex-dev-emp1")):
            line(f"{x} - {y}", [v(x, i) - v(y, i) for i in ids])

print("-- growth per ply, 300,000 to 6,000,000 moves, geometric mean")
for d, a in (("growth", "sf19-own"), ("growth", "sf19-emp1"), ("growth", "c22k-emp1"), ("growth", "vex-dev-emp1"), ("growth", "vex-dev-classical"), ("kgrowth", "ko-all"),
             ("kgrowth", "ko-lmrgate"), ("kgrowth", "ko-nmpvex"), ("kgrowth", "ko-shallow"), ("kgrowth", "ko-lmrctx")):
    p = defaultdict(dict)
    for r in map(json.loads, (W / f"runs/{d}/{a}.jsonl").open()):
        p[r["id"]][r["depth"]] = r["moves"]
    g = []
    for q in p.values():
        q = [(k, math.log(m)) for k, m in q.items() if 3e5 <= m <= 6e6]
        if len(q) >= 3:
            g.append(st.linear_regression(*zip(*q)).slope)
    print(f"{a:20s} {math.exp(st.mean(g)):.3f} n {len(g)}")

print("-- the 500 positions judged at 1,000,000 and 5,000,000 nodes, Stockfish 18")
lo, hi = judge("sf18"), judge("deep")
s, v = arm("sf19-emp1", 300_000), arm("vex-dev-emp1", 300_000)
k = [i for i in ids if (i, s[i]) in hi and (i, v[i]) in hi and s[i] != v[i]]
a, b = [lo[i, s[i]] - lo[i, v[i]] for i in k], [hi[i, s[i]] - hi[i, v[i]] for i in k]
line("1,000,000", a)
line("5,000,000", b)
print(f"correlation {st.correlation(a, b):.2f}, opposite sign beyond 0.01: {sum(x * y < 0 and min(abs(x), abs(y)) > 0.01 for x, y in zip(a, b)) / len(k):.1%}")
