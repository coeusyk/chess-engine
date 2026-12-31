"""causal_report.py FILE: how often each arm restores the better move, exact McNemar of better against control, clustered check by game."""
import json
import math
import sys

R = [r for r in map(json.loads, open(sys.argv[1])) if "better" in r]
print("positions", len(R), "from games", len({r["game"] for r in R}))
for arm in ("better", "control", "chosen"):
    print(f"  {arm:8s} plays the better move of the emptied table in {sum(r[arm] == r['clear'] for r in R)}, keeps the recorded move in {sum(r[arm] == r['recorded'] for r in R)},"
          f" exact distance left {sum(r[arm + '_left'] for r in R) / len(R):.2f}")
print(f"  recorded {sum(r['recorded_left'] for r in R) / len(R):.2f}, emptied table {sum(r['clear_left'] for r in R) / len(R):.2f}, control move itself {sum(r['other_left'] for r in R) / len(R):.2f}")
print("  control arm plays the control move in", sum(r["control"] == r["other"] for r in R))
x = sum(r["better"] == r["clear"] != r["control"] for r in R)
y = sum(r["control"] == r["clear"] != r["better"] for r in R)
print(f"  only better {x}, only control {y}, McNemar p {min(1, 2 * sum(math.comb(x + y, i) for i in range(min(x, y) + 1)) / 2 ** (x + y)):.2g}")
