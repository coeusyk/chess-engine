"""The figures of the shallow reverse futility experiment (revision 5, slice S), from its records.

    python -I analyze.py STEP1.py RECORDS_DIR

RECORDS_DIR holds new-C.jsonl, new-S2.jsonl, new-A.jsonl, new-K63.jsonl (the new positions at 1,000,000 nodes) and
diag-new-S2-10m.jsonl (S2's losses searched again at 10,000,000 nodes, a diagnostic made after the rule was applied).
Positions are the independent unit. The paired comparison with C is an exact two-sided sign test on the positions
where exactly one side finds the mate.
"""
import importlib.util
import json
import math
import sys

spec = importlib.util.spec_from_file_location("step1", sys.argv[1])
step1 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(step1)
D = sys.argv[2]


def load(name):
    return {r["id"]: r for r in map(json.loads, open(f"{D}/{name}")) if r.get("mate")}


def sign_test(k, n):
    if n == 0:
        return 1.0
    tail = sum(math.comb(n, j) for j in range(0, min(k, n - k) + 1)) / 2 ** n
    return min(1.0, 2 * tail)


arms = {k: load(f"new-{k}.jsonl") for k in ("C", "S2", "A", "K63")}
ids = sorted(set.intersection(*map(set, arms.values())))
found = {k: sum(step1.found(v[i]) for i in ids) for k, v in arms.items()}
print("known mates", len(ids), "found at 1,000,000 nodes", found)
C = arms["C"]
for k in ("S2", "K63", "A"):
    X = arms[k]
    lost = [i for i in ids if step1.found(C[i]) and not step1.found(X[i])]
    gained = [i for i in ids if step1.found(X[i]) and not step1.found(C[i])]
    short = [i for i in lost if C[i]["mate"] <= 3]
    print(f"{k} against C: gained {len(gained)}, lost {len(lost)}, net {len(gained) - len(lost)}, "
          f"two-sided sign test p {sign_test(len(lost), len(lost) + len(gained)):.4f}, "
          f"mates in 3 or less lost {len(short)} {sorted(short)}")
    print(f"   lost by mate distance {sorted(C[i]['mate'] for i in lost)}; "
          f"gained by mate distance {sorted(X[i]['mate'] for i in gained)}")
    print(f"   reported nodes over all positions: C {sum(C[i]['nodes'] or 0 for i in ids)}, {k} {sum(X[i]['nodes'] or 0 for i in ids)}")

S2 = arms["S2"]
lost3 = [i for i in ids if step1.found(C[i]) and not step1.found(S2[i]) and C[i]["mate"] <= 3]
print("rule: S2 finds at least as many as C:", found["S2"] >= found["C"], "| no mate in 3 or less lost:", not lost3)
diag = [json.loads(l) for l in open(f"{D}/diag-new-S2-10m.jsonl")]
print("diagnostic: S2's", len(diag), "losses searched again at 10,000,000 nodes, found", sum(step1.found(r) for r in diag))
