"""Proven correctness: python -I analyse_tb.py > tb.txt

600 five piece positions. A move is right if it keeps the table's value (win, or draw under the fifty move rule).
"""
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
RNG = np.random.default_rng(20261229)
truth = {}
for line in (HERE / "corpus/tb-moves.tsv").read_text().split("\n"):
    if line:
        i, root, moves = line.split("\t")
        truth[i] = int(root), dict((m, int(v)) for m, v in (x.split(":") for x in moves.split()))
ids = sorted(truth)
boot = RNG.integers(0, len(ids), (4000, len(ids)))
right = {}
for f in sorted((HERE / "runs/tb").glob("*.jsonl")):
    for line in f.open():
        r = json.loads(line)
        root, moves = truth[r["id"]]
        right.setdefault((f.stem, r["budget"]), {})[r["id"]] = moves[r["move"]] == root
arms = ["sf19-own", "sf19-emp1", "c22k-own", "c22k-emp1", "vex-dev-classical", "vex-dev-emp1", "vex-dev-sfnet", "vex-090-classical", "vex-090-emp1"]
v = {k: np.array([d[i] for i in ids], float) for k, d in right.items()}
print("A legal move at random keeps the value in", f"{np.mean([np.mean([x == t[0] for x in t[1].values()]) for t in truth.values()]):.1%}\n")
print("| Arm | 10,000 moves | 100,000 moves |\n|---|---|---|")
for a in arms:
    print(f"| {a} | " + " | ".join(f"{v[a, b].mean():.1%}" if (a, b) in v else "" for b in (10_000, 100_000)) + " |")
print("\nPaired differences in percentage points, 95% bootstrap over positions\n\n| Pair | 10,000 | 100,000 |\n|---|---|---|")
for a, b in (("sf19-own", "vex-dev-emp1"), ("sf19-emp1", "vex-dev-emp1"), ("sf19-own", "vex-dev-sfnet"), ("vex-dev-sfnet", "vex-dev-emp1"),
             ("vex-dev-classical", "vex-090-classical"), ("vex-dev-emp1", "vex-090-emp1"), ("vex-dev-classical", "c22k-own")):
    cells = []
    for n in (10_000, 100_000):
        if (a, n) not in v or (b, n) not in v:
            cells.append("")
            continue
        d = 100 * (v[a, n] - v[b, n])
        lo, hi = np.percentile(d[boot].mean(1), [2.5, 97.5])
        cells.append(f"{d.mean():+.1f} [{lo:+.1f}, {hi:+.1f}]")
    print(f"| {a} - {b} | " + " | ".join(cells) + " |")
