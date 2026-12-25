#!/usr/bin/env python3
"""POST HOC, written after the registered results were read. It changes no registered reading.

Question: is comparison 1 only a difference in how often the two verdicts switch? Switching to Vex loses on average,
so a verdict that switches less looks better without knowing more. Here both switch equally often: the aimed side
takes the k disputes where its own difference dV is largest, k being the switch count of the ordinary rule. No
threshold is fitted. Standard library only, under a minute, runs no engine.
"""
import contextlib
import sys
from pathlib import Path

sys.dont_write_bytecode = True

import analyse
import run

HERE = Path(__file__).resolve().parent
run.ROOTS = HERE.parent / "2026-12-25-external-research-review-data/disagreement/roots.tsv"
run.OUT, run.NET = HERE / "records", HERE / "network"
GRADERS = analyse.PRIMARY


def main():
    rows, base, ordinary = run.roots(), run.load("base"), run.load("ordinary")
    aimed, forced = run.load("aimed"), run.load("forced")
    grades = {g: {k: 1 - run.value(r["score"]) for k, r in run.load(g).items()} for g in GRADERS}
    ids = sorted(rows)
    b = {i: base[i]["move"] for i in ids}
    n = {i: rows[i]["N400_move"] for i in ids}
    o = {i: ordinary[i]["move"] if i in ordinary else n[i] for i in ids}
    moved = {i: rows[i]["N100_move"] != n[i] for i in ids}
    disputed = [i for i in ids if b[i] != n[i]]

    def child(i, m):
        if aimed[i, m]["score"]:
            return 1 - run.value(aimed[i, m]["score"])
        after = forced[i, m]  # every unscored child in this data is a forced reply
        return run.value(after["score"]) if after["plies"] % 2 == 0 else 1 - run.value(after["score"])

    def gain(g, i, m):
        return 0.0 if m == n[i] else grades[g][i, m] - grades[g][i, n[i]]

    dv = {i: child(i, b[i]) - child(i, n[i]) for i in disputed}
    ranked = sorted(disputed, key=lambda i: (-dv[i], i))
    rules = {
        "ordinary, both": {i: o[i] if o[i] == b[i] and moved[i] else n[i] for i in ids},
        "ordinary, netmoved": {i: o[i] if moved[i] else n[i] for i in ids},
        "ordinary, confirmed": {i: o[i] if o[i] == b[i] else n[i] for i in ids},
        "ordinary, always": o,
    }

    print("Same number of switches: aimed (top k by dV) minus the ordinary rule, gain per position, 95% bootstrap")
    for name, picked in rules.items():
        k = sum(picked[i] != n[i] for i in ids)
        top = set(ranked[:k])
        cells = []
        for g in GRADERS:
            diffs = [(gain(g, i, b[i]) if i in top else 0) - gain(g, i, picked[i]) for i in ids]
            cells.append(f"{g} {analyse.interval(diffs)}")
        print(f"  {name:<22} k={k:3d} | " + " | ".join(cells))

    zero = {i: b[i] if i in dv and dv[i] > 0 else n[i] for i in ids}
    k0, k1 = sum(zero[i] != n[i] for i in ids), sum(o[i] != n[i] for i in ids)
    print(f"\nComparison 1 with the ordinary verdict thinned at random from {k1} to {k0} switches (expected value)")
    for g in GRADERS:
        diffs = [gain(g, i, zero[i]) - gain(g, i, o[i]) * k0 / k1 for i in ids]
        print(f"  {g} {analyse.interval(diffs)}")

    strong = [i for i in disputed
              if min(gain(g, i, b[i]) for g in GRADERS) > .02 or max(gain(g, i, b[i]) for g in GRADERS) < -.02]
    two = [i for i in strong if o[i] in (b[i], n[i])]
    vex = [i for i in two if gain("sf19", i, b[i]) > 0]
    net = [i for i in two if i not in set(vex)]
    print(f"\nStrongly graded disputes with a two-way ordinary verdict: {len(two)}, Vex better {len(vex)}, "
          f"network better {len(net)}. Always siding with the network is right in {len(net)}.")
    for name, says_vex in (("aimed", lambda i: dv[i] > 0), ("ordinary", lambda i: o[i] == b[i])):
        hit, keep = sum(says_vex(i) for i in vex), sum(not says_vex(i) for i in net)
        print(f"  {name:<9} finds Vex's better move {hit} of {len(vex)}, keeps the network's {keep} of {len(net)}, "
              f"mean of the two shares {(hit / len(vex) + keep / len(net)) / 2:.3f}")
    all_vex = [i for i in strong if gain("sf19", i, b[i]) > 0]
    all_net = [i for i in strong if i not in set(all_vex)]
    auc = sum((dv[x] > dv[y]) + .5 * (dv[x] == dv[y]) for x in all_vex for y in all_net) / len(all_vex) / len(all_net)
    print(f"\nRanking by dV over all {len(strong)} strongly graded disputes: area under the curve {auc:.3f} "
          "(0.5 is no information)")


if __name__ == "__main__":
    with open(HERE / "posthoc.txt", "w") as out, contextlib.redirect_stdout(out):
        main()
