"""same.py SET-NODES JAR_A JAR_B NET : are the recorded searches of two builds equal in move, score, depth and nodes? Exit 1 when not."""
import json
import sys

import rcset

where, a, b, net = sys.argv[1:]
x, y = ({r["fen"]: r for r in map(json.loads, (rcset.D / f"runs/{where}/{j}-{net}.jsonl").open())} for j in (a, b))
keys = ("move", "score_kind", "score", "depth", "nodes")
assert x.keys() == y.keys(), (len(x), len(y))
d = [f for f in y if [x[f][k] for k in keys] != [y[f][k] for k in keys]]
print(where, a, "against", b, net, "searches", len(y), "different", len(d), "other move", sum(x[f]["move"] != y[f]["move"] for f in d), "| found:", a, sum(r["kept"] for r in x.values()), b, sum(r["kept"] for r in y.values()))
sys.exit(bool(d))
