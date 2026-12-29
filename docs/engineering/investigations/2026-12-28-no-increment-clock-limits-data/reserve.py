#!/usr/bin/env python3
"""A small fixed reserve on top of #603 (#601): what it costs in search time and what it buys in moves.

    python3 -I reserve.py > reserve.txt

Standard library only. It reads measurement-601/*.jsonl (the time that each move of each side took) and the clock rules of
frontier.py. Nothing here runs the engine.

The rule "reserve R". Where a floor of develop acted and the increment is below 50 ms, the limits are the ones that #603
gives a clock that is R ms lower. A soft limit that no floor raised stays, as the constraint of #601 asks. Everywhere else the
limits are develop's. So the side stops allocating R ms earlier and pays the shortest limits (1 ms soft, 5 ms hard) out of R.

Replay. A side's recorded moves are played again on the new limits. A move that used the share k of its recorded soft limit
uses the same share of the new one. A move at the shortest limits costs what it cost in the record. After the last
recorded move of a side its moves are drawn, in order and from the start again, from its own moves at the shortest limits, or
from those of all sides of the setting when it has fewer than 10. So this is a projection from recorded times, not a
measurement of a changed engine: another limit also changes the move that is played. The last two columns charge every
move at the shortest limits, recorded or not, a fixed 5 and 8 ms instead of its recorded time.
"""
import glob
import importlib.util
import json
import os
import re
import statistics as st

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("frontier", os.path.join(HERE, "frontier.py"))
f = importlib.util.module_from_spec(spec)
spec.loader.exec_module(f)
RESERVES = [0, 50, 100, 150, 200, 300, 400]
MOVES = f.GAME


def rule(reserve):
    def limits(clock, n):
        if not any(f.floors_acted(clock, 0, n)):
            return f.develop(clock, 0, n)
        soft, hard = f.floor_rule(max(clock - reserve, 1), 0, n, 5)
        raw = f.formula(clock, 0, n)[0]
        if raw >= 50:
            soft = raw
        return f.capped(clock, soft, max(soft, hard))
    return limits


def shortest(limit):
    return limit[0] <= 1


def replay(used, base, lag, reserve, tail, fixed=False):
    """(moves completed of 200, ms of the clock that went into the moves, clock left, moves whose soft limit changed)."""
    then, now, spent, changed, late = base, base, 0.0, 0, 0
    old, new = rule(0), rule(reserve)
    for n in range(MOVES):
        limit = new(int(now), n)
        if n < len(used) and then > 0:
            was = old(int(then), n)
            cost = used[n]
            if fixed and shortest(limit):
                cost = tail[0]
            elif not shortest(was) and limit[0] < was[0]:
                cost = used[n] * limit[0] / was[0] if not shortest(limit) else min(used[n], tail[late % len(tail)])
            then -= used[n] + lag
        elif shortest(limit):
            cost, late = tail[late % len(tail)], late + 1
        else:
            cost = limit[0]
        changed += limit[0] != rule(0)(int(now), n)[0]
        now -= cost + lag
        if now < 0:
            return n, spent, 0, changed
        spent += cost
    return MOVES, spent, now, changed


def main():
    print("Largest cost of a reserve in the model: limits of #603 against #603 with the reserve, no increment, move 40\n")
    print("clock   " + "".join(f"R={r:<8}" for r in RESERVES))
    for clock in (1650, 1400, 1200, 1100, 1000, 900, 800, 700, 600, 500, 400, 200):
        print(f"{clock:<8}" + "".join("{:<10}".format("%d/%d" % rule(r)(clock, 40)) for r in RESERVES))

    print("\nFrom a clock of 1,199 ms at move 60 to move 200, every move at its soft limit plus 2.3 ms (the measured cost), no lag\n")
    print("reserve  moves above the shortest limits  search time in the limits  clock left after move 200")
    for reserve in RESERVES:
        clock, moves, search, n = 1199.0, 0, 0, 60
        while n < MOVES and clock > 0:
            limit = rule(reserve)(int(clock), n)
            moves += not shortest(limit)
            search += limit[0]
            clock -= limit[0] + 2.3
            n += 1
        print(f"{reserve:<8} {moves:<31} {search:<26} {f'{clock:.0f} ms' if clock > 0 else f'out at move {n}'}")

    for path in sorted(glob.glob(os.path.join(HERE, "measurement-601", "*-lag*.jsonl"))):
        name = os.path.basename(path)[:-6]
        seconds, lag = map(int, re.search(r"-(\d+)s-lag(\d+)", name).groups())
        rows = [json.loads(line) for line in open(path, encoding="utf-8") if line.strip()]
        sides = [u for r in rows for u in r["used"]]
        tails = []
        for u in sides:
            clock, tail = seconds * 1000, []
            for n, ms in enumerate(u):
                if clock > 0 and shortest(rule(0)(int(clock), n)):
                    tail.append(ms)
                clock -= ms + lag
            tails.append(tail)
        pool = [ms for t in tails for ms in t]
        print(f"\n== {name}: {len(rows)} games, {len(sides)} sides")
        if not pool:
            print("no side reached the shortest limits")
            continue
        q = sorted(pool)
        print(f"moves at the shortest limits: {len(pool)}, mean {st.mean(pool):.1f} ms, median {st.median(pool):.1f}, "
              f"95 percent {q[int(0.95 * len(q))]:.1f}, largest {q[-1]:.1f}; "
              f"highest mean of a side with 10 or more: {max((st.mean(t) for t in tails if len(t) >= 10), default=float('nan')):.1f}")
        print("reserve  play 200 moves  first out at  median clock left  search time withheld, mean and most  "
              "moves with a shorter soft limit  play 200 at 5 ms  at 8 ms")
        base = [replay(u, seconds * 1000, lag, 0, t if len(t) >= 10 else pool) for u, t in zip(sides, tails)]
        for reserve in RESERVES:
            out = [replay(u, seconds * 1000, lag, reserve, t if len(t) >= 10 else pool) for u, t in zip(sides, tails)]
            both = [(b, o) for b, o in zip(base, out) if b[0] == o[0] == MOVES]
            lost = [max(0.0, b[1] - o[1]) for b, o in both]
            short = [o[0] + 1 for o in out if o[0] < MOVES]
            left = [o[2] for o in out if o[0] == MOVES]
            withheld = (f"{st.mean(lost):.0f} and {max(lost):.0f} ms, {100 * st.mean(lost) / (seconds * 1000):.2f} % of the clock"
                        if lost else "-")
            fixed = [sum(replay(u, seconds * 1000, lag, reserve, [x], True)[0] == MOVES for u in sides) for x in (5, 8)]
            print(f"{reserve:<8} {f'{len(out) - len(short)} of {len(out)}':<15} {f'move {min(short)}' if short else 'none':<13} "
                  f"{f'{st.median(left):.0f} ms' if left else '-':<18} {withheld:<36} {st.mean(o[3] for o in out):<32.0f} "
                  f"{fixed[0]:<17} {fixed[1]}")


if __name__ == "__main__":
    main()
