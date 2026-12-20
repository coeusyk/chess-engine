#!/usr/bin/env python3
"""Compute median paired time ratios, round ranges, and 95% percentile bootstrap CI on log ratios.

Supports pooling across one or more independent runs.json files (preregistered method: 10,000 resamples).
Usage: python3 bootstrap_ci.py --reference ref --runs file1.json [file2.json ...]
"""
import argparse
import json
import math
import random
import statistics


def load_ratios(paths, reference):
    by_cand = {}
    for p_idx, path in enumerate(paths):
        data = json.loads(open(path, encoding="utf-8").read())
        rows = data if isinstance(data, list) else data.get("runs", data)
        by_round = {}
        for r in rows:
            rnd = r.get("pair", r.get("round"))
            by_round.setdefault(rnd, {})[r["variant"]] = r
        for rnd, variants in sorted(by_round.items()):
            ref = variants.get(reference)
            if not ref:
                continue
            for name, rec in variants.items():
                if name == reference:
                    continue
                ratio = rec["time_ms"] / ref["time_ms"]
                same_nodes = rec["nodes"] == ref["nodes"]
                by_cand.setdefault(name, []).append((p_idx, rnd, ratio, same_nodes, ref["time_ms"], rec["time_ms"]))
    return by_cand


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reference", default="ref")
    ap.add_argument("--runs", nargs="+", required=True)
    ap.add_argument("--resamples", type=int, default=10000)
    ap.add_argument("--seed", type=int, default=20261220)
    args = ap.parse_args()

    by_cand = load_ratios(args.runs, args.reference)
    rng = random.Random(args.seed)
    print(f"sessions={len(args.runs)} reference={args.reference} resamples={args.resamples}")
    print(f"{'candidate':<18} {'n':>3} {'median':>8} {'min':>8} {'max':>8} {'ci95_lo':>8} {'ci95_hi':>8} {'time_chg':>9} {'thrpt_chg':>10} {'same_nodes':>10}")
    for name in sorted(by_cand):
        items = by_cand[name]
        ratios = [x[2] for x in items]
        logs = [math.log(r) for r in ratios]
        same = all(x[3] for x in items)
        n = len(logs)
        boots = []
        for _ in range(args.resamples):
            sample = [logs[rng.randrange(n)] for _ in range(n)]
            boots.append(math.exp(statistics.fmean(sample)))
        boots.sort()
        lo = boots[int(0.025 * args.resamples)]
        hi = boots[int(0.975 * args.resamples)]
        med = statistics.median(ratios)
        time_chg = (med - 1.0) * 100.0
        thrpt_chg = ((1.0 / med) - 1.0) * 100.0 if same else float("nan")
        print(f"{name:<18} {n:>3} {med:>8.4f} {min(ratios):>8.4f} {max(ratios):>8.4f} {lo:>8.4f} {hi:>8.4f} {time_chg:>+8.2f}% {thrpt_chg:>+9.2f}% {str(same):>10}")


if __name__ == "__main__":
    main()
