"""Re-analysis of saved records for prereg.md. Standard library, no engine, no network.

Usage: python3 -I saved_records.py <investigations folder>
"""
import csv
import json
import math
import sys

root = sys.argv[1].rstrip("/") + "/"
R = root + "2026-12-25-external-research-review-data/disagreement/roots.tsv"
A = root + "2026-12-26-aimed-verification-of-disagreements-data/records/"

rows = list(csv.DictReader(open(R), delimiter="\t"))
N = len(rows)


def value(kind, number):
    cp = int(number)
    if kind == "mate":
        cp = 3200 if cp > 0 else -3200
    return 1 - 1 / (1 + 10 ** (-max(-3200, min(3200, cp)) / 400))


def rv(row, arm, grader):
    return value(*row[f"{arm}_{grader}"].split(":"))


def diff(row, a, b, grader):
    return 0.0 if row[a + "_move"] == row[b + "_move"] else rv(row, a, grader) - rv(row, b, grader)


def ci(v):
    m = sum(v) / len(v)
    se = math.sqrt(sum((x - m) ** 2 for x in v) / (len(v) - 1) / len(v))
    return f"{m:+.4f} [{m - 1.96 * se:+.4f}, {m + 1.96 * se:+.4f}]"


print("positions", N)

print("\nA. room(P,Q): one grader picks, the other scores; gain over P per position")
rooms = {}
for p, q in (("N400", "B1M"), ("N400", "B256"), ("N400", "N100"), ("B1M", "B256")):
    for pick, score in (("sf19", "sf12"), ("sf12", "sf19")):
        v = [diff(r, q, p, score) if diff(r, q, p, pick) > 0.02 else 0.0 for r in rows]
        rooms[p, q, score] = v
        differ = sum(r[p + "_move"] != r[q + "_move"] for r in rows)
        picked = sum(diff(r, q, p, pick) > 0.02 for r in rows)
        print(f"  {p:5} {q:5} scored by {score}: {ci(v)}  differ {differ}, picked {picked}, "
              f"per disagreement {sum(v) / differ:+.4f}")
for score in ("sf19", "sf12"):
    v = [a - b for a, b in zip(rooms["N400", "B1M", score], rooms["N400", "N100", score])]
    print(f"  room(N400,B1M) minus room(N400,N100), {score}: {ci(v)}")

print("\nB and D. gain of first arm over second, per position")
for a, b in (("N400", "N100"), ("B1M", "B256"), ("N400", "B1M"), ("D100", "B256"), ("D400", "B256"),
             ("D100", "B1M"), ("D400", "B1M"), ("D400", "N400")):
    print(f"  {a:5} over {b:5}: " + " | ".join(f"{g} {ci([diff(r, a, b, g) for r in rows])}" for g in ("sf19", "sf12")))


def load(name):
    with open(A + name) as f:
        return {(tuple(k) if isinstance(k := d["key"], list) else k): d for d in map(json.loads, f)}


base, alone, mpv = load("base_all.jsonl"), load("alone_all.jsonl"), load("mpv_all.jsonl")
g19, g11 = load("sf19_all.jsonl"), load("sf11_all.jsonl")
ids = [int(r["id"]) for r in rows]
assert all(base[i]["move"] == r["B256_move"] for i, r in zip(ids, rows)), "base move differs from B256"


def gap(i):
    lines = mpv[i].get("lines") or []
    if len(lines) < 2:
        return math.inf
    cp = lambda s: (3200 if s[1] > 0 else -3200) if s[0] == "mate" else s[1]
    return cp(lines[0][1]) - cp(lines[1][1])


by_gap = sorted(range(N), key=lambda n: (gap(ids[n]), ids[n]))


def graded(table, i, move):
    return value(*table[(i, move)]["score"])


deeper = {"B1M, sf19": [diff(r, "B1M", "B256", "sf19") for r in rows],
          "B1M, sf12": [diff(r, "B1M", "B256", "sf12") for r in rows]}
for name, table in (("512k, sf19", g19), ("512k, sf11", g11)):
    v, missing = [], 0
    for i in ids:
        a, b = alone[i]["move"], base[i]["move"]
        if a == b:
            v.append(0.0)
        elif (i, a) in table and (i, b) in table:
            v.append(graded(table, i, a) - graded(table, i, b))
        else:
            v.append(0.0)
            missing += 1
    print(f"\n{name}: moves without a grade, counted as zero: {missing}")
    deeper[name] = v

print("\nC. value of computation collected by a trigger, per position of all 962")
net = [r["B256_move"] != r["N400_move"] for r in rows]
net100 = [r["B256_move"] != r["N100_move"] for r in rows]
k, k100 = sum(net), sum(net100)
gapk = set(by_gap[:k])
ingap = [n in gapk for n in range(N)]
print(f"  k {k}, k100 {k100}, positions in both net and gap {sum(a and b for a, b in zip(net, ingap))}")
for name, v in deeper.items():
    print(f"  deeper = {name}: all positions {ci(v)}")
    for label, mask in (("net", net), ("net100", net100), ("gap", ingap)):
        sel = [x if m else 0.0 for x, m in zip(v, mask)]
        changed = sum(1 for x, m in zip(v, mask) if m and x != 0.0)
        print(f"    {label:7} {ci(sel)}  graded changes {changed}, mean |v| on selected "
              f"{sum(abs(x) for x in sel) / sum(mask):.4f}")
    rand = sum(v) * k / N / N
    print(f"    random  {rand:+.4f}")
    print(f"    net minus gap    {ci([x * (a - b) for x, a, b in zip(v, net, ingap)])}")
    print(f"    net minus random {ci([x * (a - k / N) for x, a in zip(v, net)])}")
