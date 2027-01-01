#!/usr/bin/env python3
"""Descriptive figures from results/final.json. Written after the freeze and after the result was known. It decides nothing.

The rule compares the heads on the confirmation sets with intervals from the positions alone. This adds what those intervals leave out: how much a
single run varies on each set, with the calculation of the noise check (4 x 2 table, heads and blocks removed, 3 degrees of freedom). It also gives the
largest score that the weights could produce in theory.   usage: python3 describe.py   (standard library only)
"""
import json
import math
import pathlib

HEADS, T3 = ("c1", "c8", "s1", "s8"), 3.182446


def name(h, b):
    return "s512_base" if h + b == "c1a" else f"h512_{h}_{b}"


def table(errors):
    return [[100 * (errors[name(h, b)] / errors[name("c1", b)] - 1) for b in "ab"] for h in HEADS]


def run_sd(t):
    row, col = [sum(r) / 2 for r in t], [sum(r[k] for r in t) / 4 for k in (0, 1)]
    return math.sqrt(sum((t[i][k] - row[i] - col[k] + sum(row) / 4) ** 2 for i in range(4) for k in (0, 1)) / 3)


def main():
    j = json.loads((pathlib.Path(__file__).parent / "results/final.json").read_text())
    errors = {"holdout": {n: r["holdout_error"] for n, r in j["networks"].items()}, **j["confirmation_errors"]}
    tables = {s: table(e) for s, e in errors.items()}
    tables["both confirmation sets"] = [[(x + y) / 2 for x, y in zip(a, b)] for a, b in zip(tables["h512-general"], tables["h512-games"])]
    print("d against the control of the block, in percent: block A, block B, mean (interval from the seeds, 3 degrees of freedom)")
    for s, t in tables.items():
        sd = run_sd(t)
        print(f"{s}: a run varies by {sd:.2f}")
        for h, r in list(zip(HEADS, t))[1:]:
            m = sum(r) / 2
            print(f"  {h}  {r[0]:+.2f}  {r[1]:+.2f}  {m:+.2f} ({m - T3 * sd:+.2f} to {m + T3 * sd:+.2f})")
    for s in ("h512-general", "h512-games"):
        print(f"{s}: the control of block B is {100 * (errors[s]['h512_c1_b'] / errors[s]['s512_base'] - 1):+.2f} percent from s512_base")
    acc = [[j["endgame_percent"][name(h, b)] for b in "ab"] for h in HEADS]
    print(f"endgame classification: a run varies by {run_sd(acc):.2f} points. Classes in which a head is below its control in both blocks:")
    for c, v in j["endgame_percent_by_class"].items():
        for h in HEADS[1:]:
            d = [v[name(h, b)] - v[name("c1", b)] for b in "ab"]
            if max(d) < 0:
                print(f"  {c} {h}: {d[0]:+.1f}, {d[1]:+.1f}")
    print("largest score in cp: seen on the holdout, and a bound that no position needs to reach (every neuron of both halves at its maximum)")
    for n, r in j["networks"].items():
        den = 255 * 64 * (255 if r["act"] == "screlu" else 1)
        print(f"  {n}: {r['largest_score_on_holdout_cp']:.0f}, below {2 * r['int32']['share_of_int32'] * (2**31 - 1) * r['scale'] / den:.0f} without the bias")


if __name__ == "__main__":
    main()
