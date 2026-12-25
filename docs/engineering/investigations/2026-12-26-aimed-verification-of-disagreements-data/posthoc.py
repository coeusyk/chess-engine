#!/usr/bin/env python3
"""POST HOC, written after the registered results were read. It changes no registered reading.

Question: is comparison 1 only a difference in how often the two verdicts switch? Switching to Vex loses on average,
so a verdict that switches less looks better without knowing more. Here both switch equally often: the aimed side
takes the k disputes where its own difference dV is largest, k being the switch count of the ordinary rule. No
threshold is fitted. After the independent review it also prints what makes those rows unequal (third moves, forced
switches) and the node counter of Vex's info lines. Standard library only, under a minute, runs no engine.
"""
import contextlib
import statistics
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

    positive = sum(dv[i] > 0 for i in disputed)
    print("Same number of switches: aimed (top k by dV) minus the ordinary rule, gain per position, 95% bootstrap")
    print(f"'forced' counts aimed switches where dV <= 0: only {positive} disputes have dV > 0")
    for name, picked in rules.items():
        k = sum(picked[i] != n[i] for i in ids)
        top = set(ranked[:k])
        cells = []
        for g in GRADERS:
            diffs = [(gain(g, i, b[i]) if i in top else 0) - gain(g, i, picked[i]) for i in ids]
            cells.append(f"{g} {analyse.interval(diffs)}")
        third_in = sum(picked[i] not in (b[i], n[i]) for i in ids)
        print(f"  {name:<22} k={k:3d} forced={max(0, k - positive):3d} third={third_in:2d} | " + " | ".join(cells))

    third = [i for i in disputed if o[i] not in (b[i], n[i])]
    print(f"\nDisputes where the deeper search chose a third move: {len(third)}")
    for g in GRADERS:
        theirs, base_move = sum(gain(g, i, o[i]) for i in third), sum(gain(g, i, b[i]) for i in third)
        print(f"  {g}: summed gain over the network's move on them: third move {theirs:+.3f}, Vex's base move "
              f"{base_move:+.3f}; the difference is {(theirs - base_move) / len(ids):+.4f} per position over all {len(ids)}")

    mpv, alone = run.load("mpv"), run.load("alone")
    candidate = run.other_trigger(rows, base, mpv, run.value)
    groups = {
        "base": [r["nodes"] for r in base.values()],
        "Vex alone": [r["nodes"] for r in alone.values()],
        "ordinary on disputes": [r["nodes"] for r in ordinary.values()],
        "aimed, two child searches per dispute": [aimed[i, b[i]]["nodes"] + aimed[i, n[i]]["nodes"] for i in disputed],
        "other trigger, MultiPV search": [r["nodes"] for r in mpv.values()],
        "other trigger, two child searches": [aimed[i, c]["nodes"] + aimed[i, n[i]]["nodes"]
                                              for i, c in candidate.items()],
    }
    print("\nNode count on Vex's info lines, a smaller counter than the visit limit: count, minimum, median, maximum")
    for name, counts in groups.items():
        print(f"  {name:<40} {len(counts):4d} {min(counts):7d} {int(statistics.median(counts)):7d} {max(counts):7d}")
    print(f"  summed over the disputes: the two child searches {sum(groups['aimed, two child searches per dispute'])}, "
          f"the ordinary search beyond the base search {sum(ordinary[i]['nodes'] - base[i]['nodes'] for i in disputed)}")
    searches = [r for phase in (base, alone, ordinary, mpv, aimed) for r in phase.values()]
    print(f"  deepest completed depth {max(r['depth'] or 0 for r in searches)}, searches with a mate score "
          f"{sum(bool(r['score']) and r['score'][0] == 'mate' for r in searches)}, without a score "
          f"{sum(not r['score'] for r in searches)} (all forced replies)")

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
