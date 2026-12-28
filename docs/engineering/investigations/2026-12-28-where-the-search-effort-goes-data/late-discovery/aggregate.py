"""Causes and counterfactual ratios of one half. python3 aggregate.py HALF(0|1|all) CAUSES.jsonl...

The ratio of a variant is the geometric mean over positions of entries to the discovery, variant over develop, with a
95 percent percentile interval from 2,000 resamples of positions. A run that does not find the move counts as the
20,000,000 limit."""
import collections
import json
import math
import random
import sys

CAP = 20_000_000
half, paths = sys.argv[1], sys.argv[2:]
positions = [p for path in paths for p in map(json.loads, open(path, encoding="utf-8"))
             if half == "all" or p["half"] == int(half)]
random.seed(1)


def ratio(pairs):
    logs = [math.log(v / b) for b, v in pairs]
    means = sorted(sum(random.choices(logs, k=len(logs))) / len(logs) for _ in range(2000))
    return math.exp(sum(logs) / len(logs)), math.exp(means[49]), math.exp(means[1949])


for ev in sorted({p["eval"] for p in positions}):
    for cls in ("A", "B", "quiet"):
        group = [p for p in positions if p["eval"] == ev and p["class"] == cls]
        if not group:
            continue
        print(f"== {ev} class {cls} half {half}: {len(group)} positions, kinds "
              f"{dict(collections.Counter(p['kind'] for p in group))}")
        count, last, detail = collections.Counter(), collections.Counter(), collections.Counter()
        total = 0
        for p in group:
            causes = p.get("causes", [])
            for _, c, k, extra in causes:
                count[c] += 1
                total += 1
                if c == "lmr":
                    detail["lmr at solver" if extra["reduced"][-1][0] % 2 == 0 else "lmr at defender"] += 1
                elif c == "cut-in-favour":
                    detail["favour " + extra["rule"]] += 1
                elif c not in ("followed", "unvisited"):
                    detail[c + (" at solver" if extra.get("solver") else " at defender")
                           + (" after reduction" if extra.get("reduced") else "")] += 1
            if causes:
                last[causes[-1][1]] += 1
        print(" position-iterations", total, dict(count.most_common()))
        print(" last iteration only", dict(last.most_common()))
        print(" detail", dict(detail.most_common(14)))
        names = [n for n in group[0]["v"] if n != "base"]
        base = [p for p in group if p["v"].get("base")]
        if len(base) < len(group):
            print(" base did not find", len(group) - len(base))
        for n in names:
            pairs = [(p["v"]["base"][0], p["v"][n][0] if p["v"].get(n) else CAP) for p in base]
            g, lo, hi = ratio(pairs)
            better = sum(v < b / 1.25 for b, v in pairs)
            worse = sum(v > b * 1.25 for b, v in pairs)
            lost = sum(not p["v"].get(n) for p in base)
            early = sum(b > 1_000_000 >= v for b, v in pairs)
            print(f" {n:28s} ratio {g:.3f} [{lo:.3f}, {hi:.3f}] better {better} worse {worse} of {len(pairs)}, "
                  f"not found {lost}, newly within 1M {early}")
