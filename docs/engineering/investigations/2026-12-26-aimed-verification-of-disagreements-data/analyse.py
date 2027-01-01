#!/usr/bin/env python3
"""Arms, thresholds, statistics of registration.md. usage: analyse.py [selftest]   Standard library only."""
import contextlib
import hashlib
import io
import json
import math
import random
import statistics
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True  # a compiled cache would embed the local path

import run
from run import ALONE_NODES, BASE_NODES, CHILD_NODES, ORDINARY_NODES, load, network, other_trigger, roots, value

INF = math.inf
GRID_V = [0, .01, .02, .03, .05, .075, .1, .15, .2, .3, INF]
GRID_N = [-INF, -.1, -.05, -.03, -.02, -.01, 0, .01, .02, .03, .05, .1, INF]
PRIMARY = ("sf19", "sf11")  # sf12 is read from saved grades and only where every move has one
ORDINARY = ("never", "both", "confirmed", "netmoved", "always")  # fewest switches first


def half(fen):
    return int(hashlib.sha256(" ".join(fen.split()[:4]).encode()).hexdigest(), 16) % 2


def cross_fit(ids, halves, options, pick, score):
    """Choose one option on each half and apply it to the other. Ties keep the earlier option in the list.
    pick(option, id) -> move; score(id, move) -> objective."""
    moves, chosen = {}, []
    for h in (0, 1):
        train = [i for i in ids if halves[i] != h]
        option = max(options, key=lambda o: sum(score(i, pick(o, i)) for i in train))
        chosen.append(option)
        moves.update({i: pick(option, i) for i in ids if halves[i] == h})
    return moves, chosen


def bounds(diffs, rounds=4000, seed=581):
    """Mean and the ends of the 95 percent paired bootstrap interval."""
    rng, n = random.Random(seed), len(diffs)
    means = sorted(sum(rng.choices(diffs, k=n)) / n for _ in range(rounds))
    return sum(diffs) / n, means[int(.025 * rounds)], means[int(.975 * rounds)]


def interval(diffs, **kw):
    mean, low, high = bounds(diffs, **kw)
    return f"{mean:+.4f} [{low:+.4f}, {high:+.4f}]"


def detectable(diffs):
    """Smallest true mean that a two-sided 5 percent paired test would find with 80 percent power, from the observed
    spread: (1.960 + 0.842) standard errors."""
    return 2.8016 * statistics.stdev(diffs) / math.sqrt(len(diffs))


def reading(by_grader):
    """The words for comparison 1, from {grader: (mean, low, high)} over the primary graders."""
    if all(low > 0 for _, low, _ in by_grader.values()):
        return "aimed computation resolves better on these positions"
    if all(high < .0015 for _, _, high in by_grader.values()):
        return "aiming is not better"
    return "not demonstrated, the sample cannot exclude a useful effect"


def sign_test(wins, losses):
    n = wins + losses
    return min(1.0, 2 * sum(math.comb(n, k) for k in range(min(wins, losses) + 1)) / 2 ** n) if n else 1.0


def main():
    rows, base, alone, ordinary, mpv, aimed = roots(), load("base"), load("alone"), load("ordinary"), load("mpv"), load("aimed")
    net, saved = network(), {}
    ids = sorted(rows)
    halves = {i: half(rows[i]["fen"]) for i in ids}
    for i, r in rows.items():
        for arm in ("B256", "B1M", "N100", "N400", "D100", "D400"):
            if r[arm + "_sf12"]:  # empty where every saved arm played the same move
                saved[i, r[arm + "_move"]] = load_grade(r[arm + "_sf12"])
    grades = {g: {k: 1 - value(rec["score"]) for k, rec in load(g).items()} for g in PRIMARY}
    grades["sf12"] = {k: 1 - value(s) for k, s in saved.items()}

    b = {i: base[i]["move"] for i in ids}
    n = {i: rows[i]["N400_move"] for i in ids}
    a = {i: alone[i]["move"] for i in ids}
    o = {i: ordinary[i]["move"] if i in ordinary else n[i] for i in ids}
    moved = {i: rows[i]["N100_move"] != n[i] for i in ids}
    disputed = [i for i in ids if b[i] != n[i]]
    candidate = other_trigger(rows, base, mpv, value)

    forced = load("forced")

    def child(i, move):  # value of a move for the mover, by Vex's own search of the position after it
        score = aimed[i, move]["score"]
        if score:
            return 1 - value(score)
        if (i, move) in forced:  # one legal reply, so Vex moved without searching (see forced.py)
            after = forced[i, move]
            return value(after["score"]) if after["plies"] % 2 == 0 else 1 - value(after["score"])
        return grades["sf19"][i, move]  # no score and not forced: the position is terminal

    def delta_vex(i, move):
        return child(i, move) - child(i, n[i])

    def delta_net(i, move):  # the network's saved root values; None when it never visited the move
        q = net[i][1]
        return (q[move] - q[n[i]]) / 2 if move in q and n[i] in q else None

    def gain(g, i, move):
        return 0.0 if move == n[i] else grades[g][i, move] - grades[g][i, n[i]]

    def objective(i, move):
        return sum(gain(g, i, move) for g in PRIMARY) / 2

    def switch(move, test):
        return lambda t, i: move(i) if move(i) != n[i] and test(t, i, move(i)) else n[i]

    def with_v(t, i, m):
        return delta_vex(i, m) > t

    def with_vn(t, i, m):
        return delta_net(i, m) is not None and (delta_vex(i, m) + delta_net(i, m)) / 2 > t

    def with_n(t, i, m):
        return delta_net(i, m) is not None and delta_net(i, m) > t

    def family(rule, i):
        keep = {"never": False, "always": True, "confirmed": o[i] == b[i], "netmoved": moved[i],
                "both": o[i] == b[i] and moved[i]}[rule]
        return o[i] if keep else n[i]

    arms = {
        "network 400 (comparator)": n,
        "Vex 256k base": b,
        "Vex alone 512k": a,
        "static 1, 512k confirms 256k": {i: a[i] if a[i] == b[i] else n[i] for i in ids},
        "static 2, network moved": {i: a[i] if moved[i] else n[i] for i in ids},
        "static 3, both": {i: a[i] if a[i] == b[i] and moved[i] else n[i] for i in ids},
        "saved hybrid D400 (base budget only)": {i: rows[i]["D400_move"] for i in ids},
    }
    fitted = {}
    for name, options, pick in (
            ("static, network values only", GRID_N, switch(b.get, with_n)),
            ("ordinary, best rule", ORDINARY, family),
            ("ordinary with network values", GRID_N, switch(o.get, with_n)),
            ("AIMED Vex only", GRID_V, switch(b.get, with_v)),
            ("AIMED Vex and network values", GRID_N, switch(b.get, with_vn)),
            ("other trigger, Vex only", GRID_V, switch(lambda i: candidate.get(i, n[i]), with_v)),
            ("other trigger, Vex and network values", GRID_N, switch(lambda i: candidate.get(i, n[i]), with_vn))):
        arms[name], fitted[name] = cross_fit(ids, halves, options[::-1] if options is not ORDINARY else options,
                                             pick, objective)
    for rule in ORDINARY[1:]:
        arms[f"ordinary, {rule} (unfitted)"] = {i: family(rule, i) for i in ids}
    arms["AIMED Vex only, threshold 0 (unfitted)"] = {i: switch(b.get, with_v)(0, i) for i in ids}

    graders = list(PRIMARY) + ["sf12"]

    def gains(g, moves):
        if any(m != n[i] and ((i, m) not in grades[g] or (i, n[i]) not in grades[g]) for i, m in moves.items()):
            return None
        return [gain(g, i, moves[i]) for i in ids]

    def show(label, first, second=None):
        cells = []
        for g in graders:
            x, y = gains(g, first), gains(g, second or n)
            cells.append(f"{g} " + ("n/a" if x is None or y is None else interval([p - q for p, q in zip(x, y)])))
        print(f"  {label:<52} " + " | ".join(cells))

    print("positions", len(ids), "disputes", len(disputed), "halves", sum(halves.values()), len(ids) - sum(halves.values()))
    print("Vex 256k equals saved B256 in", sum(b[i] == rows[i]["B256_move"] for i in ids))
    print("\nGain over the network's own move, win probability per position, 95% bootstrap")
    for label, moves in arms.items():
        show(f"{label} ({sum(moves[i] != n[i] for i in ids)} switched)", moves)
    print("\nfitted options per half:", fitted)

    def diffs(g, first, second):
        return [p - q for p, q in zip(gains(g, first), gains(g, second))]

    print("\nRandom switch with as many switches among the disputes (expected value)")
    against_random = {}
    for name in ("AIMED Vex only", "AIMED Vex and network values"):
        k = sum(arms[name][i] != n[i] for i in disputed)
        for g in graders:
            mine = gains(g, arms[name])
            if mine is not None and gains(g, b) is not None:
                rnd = [gain(g, i, b[i]) * k / len(disputed) if b[i] != n[i] else 0 for i in ids]
                over = [p - q for p, q in zip(mine, rnd)]
                against_random[name, g] = sum(over) / len(over)
                print(f"  {name} minus random, {g}: {interval(over)}")

    print("\nPrimary comparison 1, parameter free, equal visits")
    aim0 = arms["AIMED Vex only, threshold 0 (unfitted)"]
    show("aimed threshold 0 minus ordinary always", aim0, o)
    print("  reading:", reading({g: bounds(diffs(g, aim0, o)) for g in PRIMARY}))
    print("  smallest detectable effect at 80% power:",
          ", ".join(f"{g} {detectable(diffs(g, aim0, o)):.4f}" for g in PRIMARY))
    strong = [i for i in disputed
              if min(gain(g, i, b[i]) for g in PRIMARY) > .02 or max(gain(g, i, b[i]) for g in PRIMARY) < -.02]
    two_way = [i for i in strong if o[i] in (b[i], n[i])]
    right = {i: (delta_vex(i, b[i]) > 0) == (gain("sf19", i, b[i]) > 0) for i in two_way}
    base_right = {i: (o[i] == b[i]) == (gain("sf19", i, b[i]) > 0) for i in two_way}
    wins = sum(right[i] and not base_right[i] for i in two_way)
    losses = sum(base_right[i] and not right[i] for i in two_way)
    print(f"  disputes where both graders differ by more than 0.02: {len(strong)} "
          f"(Vex better {sum(gain('sf19', i, b[i]) > 0 for i in strong)}); ordinary chose a third move in "
          f"{len(strong) - len(two_way)}")
    print(f"  right verdict on the other {len(two_way)}: aimed {sum(right.values())}, ordinary {sum(base_right.values())}; "
          f"only aimed right {wins}, only ordinary right {losses}, exact paired sign test p={sign_test(wins, losses):.3f}")

    print("\nComparisons against every arm (positive means the first is better)")
    for first in ("AIMED Vex only", "AIMED Vex and network values"):
        for other in arms:
            if not other.startswith(("AIMED", "network")):
                show(f"{first} minus {other}", arms[first], arms[other])

    print("\nComparison 2 and the stop for no aim, each resolver on its own")
    controls = [k for k in arms if not k.startswith(("AIMED", "network"))]
    for name, match in (("AIMED Vex only", "ordinary, best rule"),
                        ("AIMED Vex and network values", "ordinary with network values")):
        over_network = {g: bounds(diffs(g, arms[name], n)) for g in PRIMARY}
        large = all(over_network[g][0] >= .0015 for g in PRIMARY)
        matched = all(sum(diffs(g, arms[name], arms[match])) > 0 for g in PRIMARY)
        lost = [k for k in controls if not all(sum(diffs(g, arms[name], arms[k])) > 0 for g in PRIMARY)]
        if not all(against_random.get((name, g), 0) > 0 for g in PRIMARY):
            lost.append("random switch")
        print(f"  {name}: gain over the network " +
              ", ".join(f"{g} {over_network[g][0]:+.4f}" for g in PRIMARY) +
              f"; at least 0.0015 under both: {large}; positive against its matched ordinary arm: {matched}; "
              f"no positive estimate against: {lost or 'none'}; "
              + ("PASSES (a reason for a held-out test, not a conclusion)" if large and matched and not lost
                 else "does not pass"))
        print("    smallest detectable gain over the network at 80% power: " +
              ", ".join(f"{g} {detectable(diffs(g, arms[name], n)):.4f}" for g in PRIMARY) +
              "; against the matched arm: " +
              ", ".join(f"{g} {detectable(diffs(g, arms[name], arms[match])):.4f}" for g in PRIMARY))

    print("\nRoom: one grader chooses between the two moves, the other scores")
    for label, moves in (("Vex 256k or network", b), ("Vex 512k or network", a)):
        for chooser, scorer in (("sf19", "sf11"), ("sf11", "sf19")):
            picked = [gain(scorer, i, moves[i]) if gain(chooser, i, moves[i]) > .02 else 0 for i in ids]
            print(f"  {label}: {chooser} chooses, {scorer} scores {interval(picked)}")

    saved19 = [(1 - value(load_grade(rows[i][arm + "_sf19"])), grades["sf19"][i, rows[i][arm + "_move"]])
               for i in ids for arm in ("N400", "D400")
               if rows[i][arm + "_sf19"] and (i, rows[i][arm + "_move"]) in grades["sf19"]]
    print(f"\nLocal sf19 against saved sf19 on {len(saved19)} moves: equal within 0.005 in "
          f"{sum(abs(x - y) <= .005 for x, y in saved19)}, mean absolute difference "
          f"{sum(abs(x - y) for x, y in saved19) / len(saved19):.4f}")

    print("\nResources: charged Vex visits per position (node limits); network evaluations are 400 in every arm")
    share = len(disputed) / len(ids)
    print(f"  base {BASE_NODES}; extra: aimed {2 * CHILD_NODES * share:.0f}, ordinary "
          f"{(ORDINARY_NODES - BASE_NODES) * share:.0f}, alone {ALONE_NODES - BASE_NODES}, other trigger "
          f"{BASE_NODES + CHILD_NODES * (2 * len(candidate)) / len(ids):.0f} (multipv search plus two child searches per chosen position)")


def load_grade(text):
    kind, number = text.split(":")
    return [kind, int(number)]


def selftest():
    halves = {1: 0, 2: 1, 3: 0, 4: 1}
    good = {1: 1.0, 2: 1.0, 3: -1.0, 4: -1.0}
    evidence = {1: .2, 2: .2, 3: .05, 4: .05}
    moves, chosen = cross_fit([1, 2, 3, 4], halves, [INF, .1, 0],
                              lambda t, i: "s" if evidence[i] > t else "k",
                              lambda i, m: good[i] if m == "s" else 0)
    assert chosen == [.1, .1] and moves == {1: "s", 2: "s", 3: "k", 4: "k"}
    assert sign_test(0, 0) == 1.0 and abs(sign_test(5, 0) - .0625) < 1e-9
    assert interval([1.0] * 5, rounds=40).startswith("+1.0000")
    assert abs(detectable([1.0, -1.0] * 50) - 2.8016 * (100 / 99) ** .5 / 10) < 1e-9
    assert reading({"a": (.001, .0001, .002), "b": (.001, .0002, .002)}).startswith("aimed computation resolves")
    assert reading({"a": (0, -.001, .0014), "b": (0, -.001, .001)}) == "aiming is not better"
    assert reading({"a": (0, -.001, .0016), "b": (0, -.001, .001)}).startswith("not demonstrated")
    dry_run()
    print("selftest ok")


def dry_run():
    """Every phase's job list and the whole analysis on invented searches and grades, without bootstraps."""
    global bounds
    rng, rows, keep = random.Random(1), roots(), (run.OUT, bounds)
    score = lambda: ["cp", rng.randint(-200, 200)]
    with tempfile.TemporaryDirectory() as tmp:
        run.OUT, bounds = Path(tmp), lambda diffs, **_: (sum(diffs) / len(diffs),) * 3

        def dump(phase, records):
            (run.OUT / f"{phase}_0.jsonl").write_text("".join(json.dumps(r) + "\n" for r in records))

        dump("base", [{"key": i, "move": r["B256_move"], "nodes": 1} for i, r in rows.items()])
        dump("alone", [{"key": i, "move": r["B1M_move"], "nodes": 1} for i, r in rows.items()])
        dump("mpv", [{"key": i, "nodes": 1, "lines": [[r["B256_move"], score()], [
            r["D100_move"] if r["D100_move"] != r["B256_move"] else "none", score()]]} for i, r in rows.items()])
        dump("ordinary", [{"key": i, "move": rows[i]["B1M_move"], "nodes": 1}
                          for i, *_ in run.jobs("ordinary", rows)])
        for phase in ("aimed", "sf19", "sf11"):
            dump(phase, [{"key": k, "score": score(), "nodes": 1} for k, *_ in run.jobs(phase, rows)])
        with contextlib.redirect_stdout(io.StringIO()) as text:
            main()
        assert "Primary comparison 1" in text.getvalue() and "n/a" in text.getvalue()
        assert text.getvalue().count("smallest detectable gain over the network") == 2
    run.OUT, bounds = keep


if __name__ == "__main__":
    selftest() if sys.argv[1:] == ["selftest"] else main()
