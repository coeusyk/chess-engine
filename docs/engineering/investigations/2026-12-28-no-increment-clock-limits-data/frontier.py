#!/usr/bin/env python3
"""Clock limits without an increment (#601, PR #603): every table of the study.

    python3 -I frontier.py > tables.txt

Standard library only, integer arithmetic, no timing and no randomness. It reads depth1-polls.tsv next to it.

Model. TimeManager.configureClock is rewritten with Java's division (toward zero) and the default Move Overhead of
30 ms. A move costs "limit + c + lag" ms: the hard or the soft limit, a cost c that the limit does not charge, and a
lag. A move is completed when the clock stays at 0 or above, then the increment is added. This is the convention of
TimeManagerClockFloorTest.movesSurvived at a75d0587. n is the number of full moves already played.
"""
import os
from functools import lru_cache

OVERHEAD = 30
GAME = 200
CONTROLS = [("10+0", 10_000, 0), ("60+0", 60_000, 0), ("180+0", 180_000, 0), ("60+0.01", 60_000, 10)]
COSTS = [0, 3, 5]
LAGS = [0, 10, 20, 30]
RATES = [50, 100, 300]          # assumed clock polls per ms, not timings
HARD, SOFT = 1, 0


def jdiv(a, b):
    q = abs(a) // b
    return q if a >= 0 else -q


def formula(C, inc, n):
    d = max(15, min(40, 50 - max(0, n)))
    soft = jdiv(C, d) + jdiv(inc * 3, 4) - OVERHEAD
    hard = min(jdiv(C, 3), soft * 2) - OVERHEAD
    return soft, hard


def cap(C):
    return max(1, jdiv(C - OVERHEAD, 2))


def capped(C, soft, hard):
    m = cap(C)
    return min(soft, m), min(hard, m)


def floors_acted(C, inc, n):
    """(the old soft floor raised the soft value, the old hard floor raised the hard value)."""
    s, h = formula(C, inc, n)
    return s < 50, h < max(s, 50) + 50


# ------------------------------------------------------------------ the rules
def develop(C, inc, n):
    s, h = formula(C, inc, n)
    s = max(s, 50)
    return capped(C, s, max(h, s + 50))


def floor_rule(C, inc, n, hmin):
    s, h = formula(C, inc, n)
    f = max(0, min(50, inc))
    s = max(s, f, 1)
    return capped(C, s, max(h, s + f, hmin))


@lru_cache(maxsize=None)
def pr603(C, inc, n):
    return floor_rule(C, inc, n, 5)


def route_b(C, inc, n):
    """Route (b) of PR #603: smallest hard limit max(5, min(50, remaining / 16))."""
    return floor_rule(C, inc, n, max(5, min(50, jdiv(C, 16))))


def reserve(a):
    """A deadline-aware reserve that acts only where an old floor acted and the increment is below 50 ms.
    M = moves left up to move 200. Budget = what each may cost if clock and increments are spread evenly, less an
    allowance of a ms for cost and lag. The hard limit is #603's, cut to the budget. A limit that no floor raised
    is not changed: a soft limit of 50 ms or more stays, and the hard limit is then at least that."""
    def rule(C, inc, n):
        s_raw, _ = formula(C, inc, n)
        if inc >= 50 or not any(floors_acted(C, inc, n)):
            return develop(C, inc, n)
        M = max(1, GAME - n)
        budget = max(1, (C + (M - 1) * inc) // M - a)
        S6, H6 = pr603(C, inc, n)
        keep = s_raw if s_raw >= 50 else 1
        H = min(H6, max(budget, keep))
        S = S6 if s_raw >= 50 else min(S6, H)
        return capped(C, S, max(S, H))
    return rule


def one_ms(both):
    """1 ms for every limit an old floor raised (both=False), or for both limits where any floor acted (True)."""
    def rule(C, inc, n):
        soft, hard = develop(C, inc, n)
        sb, hb = floors_acted(C, inc, n)
        if inc >= 50 or not (sb or hb):
            return soft, hard
        if both:
            return 1, 1
        S = 1 if sb else soft
        return S, (S if hb else hard)
    return rule


RULES = [("develop", develop), ("#603", pr603), ("route b", route_b), ("res a=3", reserve(3)),
         ("res a=5", reserve(5)), ("1ms each", one_ms(False)), ("1ms both", one_ms(True))]


# ------------------------------------------------------------------ playing a clock
def play(rule, base, inc, idx, k, horizon=GAME, strict=False):
    """Moves completed. strict=True demands that the clock stays at 1 ms or more."""
    C = base
    for n in range(horizon):
        C -= rule(C, inc, n)[idx] + k
        if C < (1 if strict else 0):
            return n
        C += inc
    return horizon


def track(rule, base, inc, idx, k):
    """(clock before the move, limit) for every completed move, and the clock left."""
    C, out = base, []
    for n in range(GAME):
        lim = rule(C, inc, n)[idx]
        if C - lim - k < 0:
            break
        out.append((n, C, lim))
        C += inc - lim - k
    return out, C


# ------------------------------------------------------------------ upper bound over every rule
def thresholds(inc, n):
    """The old floors act on a clock below these values (soft, hard)."""
    return _thr(inc, min(max(n, 0), 35) if n > 10 else 10)


@lru_cache(maxsize=None)
def _thr(inc, n):
    out = []
    for i in (0, 1):
        below = [C for C in range(0, 8000) if floors_acted(C, inc, n)[i]]
        assert below == list(range(len(below))), "the floored region is not a single range from 0"
        out.append(len(below))
    return tuple(out)


def free_state(C, inc, n, idx, both, shortest=1):
    """Is the limit free at this clock, and if so the least value it may take. both=True is the constraint of the issue
    (limits stay at a clock where no floor applied); both=False also keeps each limit that no floor raised. shortest is
    the smallest hard limit a free hard limit may take, within the cap of half the clock."""
    soft, _ = develop(C, inc, n)
    ts, th = thresholds(inc, n)
    sb, hb = C < ts, C < th
    free = inc < 50 and ((sb or hb) if both else (sb if idx == SOFT else hb))
    if not free:
        return False, None
    lo = 1 if (both or idx == SOFT or sb) else soft
    if idx == HARD:
        lo = max(lo, min(shortest, cap(C)))
    return True, lo


def reach(base, inc, idx, k, both=True, keep=False, shortest=1):
    """Most moves (up to GAME) that any rule survives. free_state says which limits it may change. A free limit may take
    any value from its least to the whole clock (the half-clock cap is not imposed from above, so this is an upper
    bound).
    The clocks reachable before a move are a set of single points plus the range [inc, top]."""
    points, top, history = {base}, -1, []
    for n in range(GAME):
        if keep:
            history.append((frozenset(points), top))
        ts, th = thresholds(inc, n)
        nxt, ntop = set(), -1
        states = list(points)
        if top >= inc:
            edge = th if (both or idx == HARD) else ts
            for e in (ts - 1, edge - 1, top):               # the largest free successor is at one of these
                x = min(top, e)
                if x >= inc:
                    states.append(x)
            states.extend(range(max(inc, edge), top + 1))  # clocks above the floored region: limit forced
        for C in states:
            free, lo = free_state(C, inc, n, idx, both, shortest)
            if free:
                if C - lo - k >= 0:
                    ntop = max(ntop, C - lo - k + inc)
            else:
                lim = develop(C, inc, n)[idx]
                if C - lim - k >= 0:
                    nxt.add(C - lim - k + inc)
        if not nxt and ntop < inc:
            return (n, history) if keep else n
        points, top = nxt, ntop
    if keep:
        history.append((frozenset(points), top))
        return GAME, history
    return GAME


def witness(base, inc, idx, k):
    """One sequence of limits that reaches the bound, replayed and checked. Returns (moves, list of (n, C, limit))."""
    moves, history = reach(base, inc, idx, k, True, keep=True)
    points, top = history[moves]
    x = max(points) if points else top
    seq = []
    for n in range(moves - 1, -1, -1):
        points, top = history[n]
        best = None
        for C in list(points) + (list(range(inc, top + 1)) if top >= inc else []):
            free, lo = free_state(C, inc, n, idx, True)
            lim = C + inc - x - k
            if free:
                if not (lo <= lim and C - lim - k >= 0):
                    continue
            elif lim != develop(C, inc, n)[idx]:
                continue
            key = (free and lim > cap(C), lim)
            if best is None or key < best[0]:
                best = (key, C, lim)
        assert best, "no predecessor"
        seq.append((n, best[1], best[2]))
        x = best[1]
    seq.reverse()
    C = base
    for n, c0, lim in seq:
        assert c0 == C
        free, lo = free_state(C, inc, n, idx, True)
        assert (lim >= lo) if free else (lim == develop(C, inc, n)[idx])
        C += inc - lim - k
        assert C - inc >= 0
    return moves, seq


# ------------------------------------------------------------------ depth 1
def load_polls():
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "depth1-polls.tsv")
    late, every = [], []
    with open(path) as fh:
        for line in fh:
            if line.startswith("#"):
                continue
            name, polls, count = line.split("\t")
            every += [int(polls)] * int(count)
            if name == "late":
                late += [int(polls)] * int(count)
    return sorted(late), sorted(every)


def last_read(p):
    """The last poll up to p at which the clock is read: each of the first 1024, then one in 1024."""
    return p if p <= 1024 else 1 + 1024 * ((p - 1) // 1024)


LATE, ALL = load_polls()


@lru_cache(maxsize=None)
def share(which, h, r):
    """Share of positions whose depth 1 does not finish before the hard limit: the poll falls at p / r ms."""
    v = LATE if which == "late" else ALL
    return sum(1 for p in v if last_read(p) >= h * r) / len(v)


# ------------------------------------------------------------------ output
def show(v):
    return "all" if v == GAME else str(v)


def row(cells, widths):
    print("".join(str(c).rjust(w) for c, w in zip(cells, widths)))


def checks():
    print("== A. Checks")
    grid = list(range(0, 700)) + list(range(700, 4500, 7)) + [1199, 1200, 1649, 1650, 3199, 3200, 4399, 4400,
                                                             5000, 6000, 10_000, 60_000, 180_000, 600_000]
    n50 = 0
    for inc in (50, 51, 100, 1_000, 10_000):
        for n in range(0, 201):
            for C in grid:
                base = develop(C, inc, n)
                for _, f in RULES[1:]:
                    assert f(C, inc, n) == base
                n50 += 1
    print(f"increment >= 50 ms: every rule equals develop at {n50} (increment, move, clock) points")
    kept = 0
    for inc in (0, 1, 10, 49):
        for n in range(0, 201):
            for C in grid:
                base = develop(C, inc, n)
                s_raw, _ = formula(C, inc, n)
                acted = any(floors_acted(C, inc, n))
                for name, f in RULES:
                    soft, hard = f(C, inc, n)
                    assert 1 <= soft <= hard
                    if not acted:
                        assert (soft, hard) == base
                    elif name.startswith("res") or name in ("#603", "route b", "1ms each"):
                        if s_raw >= 50:
                            assert soft == base[0]      # a soft limit that no floor raised stays
                kept += not acted
    print(f"increment 0, 1, 10, 49 ms: every rule equals develop at the {kept} points where no floor acted;")
    print("  every limit is at least 1 ms and soft <= hard; #603, route b, both reserves and '1ms each' also keep")
    print("  a soft limit of 50 ms or more")
    print("half-clock cap: largest clock whose cap is 1 ms = "
          f"{max(C for C in range(1, 200) if cap(C) == 1)} ms")


def floored_region():
    print("\n== B. The old floors act on a clock below these values (ms)")
    row(["move n", "inc 0 soft", "inc 0 hard", "inc 10 soft", "inc 10 hard"], [8, 12, 12, 12, 12])
    for n in (0, 10, 15, 20, 25, 30, 34, 35, 100, 199):
        row([n, *thresholds(0, n), *thresholds(10, n)], [8, 12, 12, 12, 12])


def limits_by_clock():
    names = ["develop", "#603", "route b", "res a=3", "res a=5"]
    for n in (40, 100):
        print(f"\n== C. Soft/hard limit in ms by clock at move {n}, no increment")
        row(["clock"] + names, [7] + [12] * len(names))
        for C in (3200, 1650, 1600, 1200, 1199, 900, 600, 450, 300, 150, 80, 40):
            cells = [C]
            for name, f in RULES[:5]:
                s, h = f(C, 0, n)
                cells.append(f"{s}/{h}")
            row(cells, [7] + [12] * len(names))


def onset():
    print("\n== D. Every move at its hard limit: where an old floor first acts, and what is then left")
    print("All rules that keep the other limits play the same moves up to here. T = clock, M = 200 - move.")
    print("avg = (T + (M - 1) * increment) / M is the most that limit + c + lag can average over the M moves.")
    row(["control", "c", "lag", "move", "T", "M", "avg", "avg-c-lag"], [9, 4, 5, 6, 7, 5, 8, 11])
    for name, base, inc in CONTROLS:
        for c in COSTS:
            for lag in LAGS:
                C, n = base, 0
                while not any(floors_acted(C, inc, n)):
                    C += inc - develop(C, inc, n)[HARD] - c - lag
                    n += 1
                    assert C >= 0 and n < GAME
                M = GAME - n
                avg = (C + (M - 1) * inc) / M
                row([name, c, lag, n, C, M, f"{avg:.2f}", f"{avg - c - lag:.2f}"], [9, 4, 5, 6, 7, 5, 8, 11])


def survival():
    names = [n for n, _ in RULES] + ["any rule"]
    widths = [9, 3, 4] + [10] * len(names)
    for idx, word, letter in ((HARD, "hard", "E"), (SOFT, "soft", "F")):
        print(f"\n== {letter}. Moves completed of 200, every move at its {word} limit ('all' = 200)")
        row(["control", "c", "lag"] + names, widths)
        for name, base, inc in CONTROLS:
            for c in COSTS:
                for lag in LAGS:
                    k = c + lag
                    cells = [play(f, base, inc, idx, k) for _, f in RULES]
                    bound = reach(base, inc, idx, k)
                    assert bound >= max(cells[1:])
                    row([name, c, lag] + [show(v) for v in cells + [bound]], widths)


def largest_cost():
    names = [n for n, _ in RULES] + ["any rule"]
    widths = [9, 6] + [10] * len(names)
    print("\n== G. Largest c + lag (ms) such that it and every smaller value complete all 200 moves ('-' = not at 0)")
    row(["control", "limit"] + names, widths)
    for name, base, inc in CONTROLS:
        for idx, word in ((HARD, "hard"), (SOFT, "soft")):
            cells = [last_complete(lambda k: play(f, base, inc, idx, k) == GAME) for _, f in RULES]
            cells.append(last_complete(lambda k: reach(base, inc, idx, k) == GAME))
            row([name, word] + cells, widths)


def last_complete(ok):
    """Largest k such that it and every smaller value pass, or '-' if 0 does not."""
    k = 0
    while k < 60 and ok(k):
        k += 1
    return "-" if k == 0 else k - 1


def price_of_longer_limits():
    print("\n== O. Upper bound on c + lag (ms) with all 200 moves at the hard limit, by the shortest hard limit a rule may")
    print("give where it changes one. 'clock': limits stay where no floor applied (the issue's constraint, the 'any rule'")
    print("column above). 'limit': each limit that no floor raised stays as well, as #603 and the reserves do it.")
    widths = [9, 7] + [8] * 4
    hs = (1, 2, 3, 5)
    row(["control", "stays"] + [f"h>={h}" for h in hs], widths)
    for name, base, inc in CONTROLS:
        for label, both in (("clock", True), ("limit", False)):
            cells = [last_complete(lambda k: reach(base, inc, HARD, k, both, shortest=h) == GAME) for h in hs]
            row([name, label] + cells, widths)


def test_game():
    print("\n== H. The 200 move test of acceptance 2 (hard limit, c = 0, lag = 0): clock left after move 200 (ms)")
    widths = [9] + [10] * 5
    row(["control"] + [n for n, _ in RULES[:5]], widths)
    for name, base, inc in CONTROLS:
        cells = [name]
        for _, f in RULES[:5]:
            done, left = track(f, base, inc, HARD, 0)
            cells.append(left if len(done) == GAME else f"out@{len(done)}")
        row(cells, widths)
    print("Moves completed when every move also costs 1 ms more:")
    for name, base, inc in CONTROLS:
        row([name] + [show(play(f, base, inc, HARD, 1)) for _, f in RULES[:5]], widths)


def conventions():
    print("\n== I. The two survival conventions: clock >= 0 (used here) and clock >= 1. Hard limit, c = 0")
    row(["control", "lag", "rule", ">=0", ">=1"], [9, 5, 9, 6, 6])
    for name, base, inc in CONTROLS:
        for lag in (0, 30):
            for rname, f in RULES[:2]:
                row([name, lag, rname, play(f, base, inc, HARD, lag), play(f, base, inc, HARD, lag, strict=True)],
                    [9, 5, 9, 6, 6])


def bound_above_one_ms():
    print("\n== J. Cells where some rule outlasts '1ms both' (1 ms wherever a floor acted), hard limit")
    print("Witness: a sequence of limits that reaches the bound, replayed against the constraints.")
    row(["control", "c", "lag", "1ms both", "bound", "free>1ms", "largest", "over cap"], [9, 3, 4, 10, 7, 10, 9, 10])
    least = RULES[6][1]
    for name, base, inc in CONTROLS:
        for c in COSTS:
            for lag in LAGS:
                a = play(least, base, inc, HARD, c + lag)
                b = reach(base, inc, HARD, c + lag)
                if b <= a:
                    continue
                moves, seq = witness(base, inc, HARD, c + lag)
                assert moves == b
                extra = [(n, C, v) for n, C, v in seq if free_state(C, inc, n, HARD, True)[0] and v > 1]
                over = sum(1 for n, C, v in extra if v > cap(C))
                row([name, c, lag, a, b, len(extra), max((v for _, _, v in extra), default=1), over],
                    [9, 3, 4, 10, 7, 10, 9, 10])


def depth_one():
    print(f"\n== K. Share of positions whose depth 1 does not fit the hard limit (late: {len(LATE)}, all: {len(ALL)})")
    print("Rates are assumptions, not timings. Setup before the first poll is not counted.")
    for label, v in (("late", LATE), ("all", ALL)):
        q = lambda x: v[min(len(v) - 1, int(x * len(v)))]
        print(f"{label}: polls p50 {q(.5)}, p90 {q(.9)}, p99 {q(.99)}, max {v[-1]}")
    widths = [8] + [11] * 6
    row(["hard ms"] + [f"late @{r}" for r in RATES] + [f"all @{r}" for r in RATES], widths)
    for h in (1, 2, 3, 4, 5, 7, 10, 20, 50, 100):
        row([h] + [f"{100 * share(w, h, r):.1f}%" for w in ("late", "all") for r in RATES], widths)

    print("\n== L. Hard limit (ms) and that share on the late set at 50/100/300 polls per ms, no increment")
    names = [n for n, _ in RULES[:5]]
    widths = [6, 7] + [18] * 5
    for n in (40, 100):
        row(["move", "clock"] + names, widths)
        for C in (1200, 900, 600, 450, 300, 150, 80, 40):
            cells = [n, C]
            for _, f in RULES[:5]:
                h = f(C, 0, n)[HARD]
                cells.append(f"{h}:" + "/".join(f"{100 * share('late', h, r):.0f}" for r in RATES))
            row(cells, widths)

    print("\n== M. A game with every move at its hard limit: moves completed, and among them the expected number")
    print("of answers without a completed depth 1 (late set share summed over the moves) at 50/100/300 polls per ms")
    widths = [9, 3, 4] + [22] * 5
    row(["control", "c", "lag"] + names, widths)
    for name, base, inc in CONTROLS[:2]:
        for c, lag in ((0, 0), (3, 0), (5, 0), (3, 10), (3, 20)):
            cells = [name, c, lag]
            for _, f in RULES[:5]:
                done, _left = track(f, base, inc, HARD, c + lag)
                exp = "/".join(f"{sum(share('late', h, r) for _, _, h in done):.0f}" for r in RATES)
                cells.append(f"{show(len(done))}: {exp}")
            row(cells, widths)
    print("\nThe same sum, one decimal, over only the moves that #603 completes, so that the game length is equal:")
    widths = [9, 3, 4, 7] + [22] * 3
    row(["control", "c", "lag", "moves"] + ["#603", "res a=3", "res a=5"], widths)
    for name, base, inc in CONTROLS[:2]:
        for c, lag in ((5, 0), (3, 10), (3, 20)):
            moves = len(track(pr603, base, inc, HARD, c + lag)[0])
            cells = [name, c, lag, moves]
            for f in (pr603, reserve(3), reserve(5)):
                done, _left = track(f, base, inc, HARD, c + lag)
                assert len(done) >= moves
                cells.append("/".join(f"{sum(share('late', h, r) for _, _, h in done[:moves]):.1f}" for r in RATES))
            row(cells, widths)


def summary_numbers():
    print("\n== N. Other numbers quoted in the document")
    for name, base, inc in CONTROLS[:3]:
        done, _ = track(pr603, base, inc, HARD, 0)
        at = {n: C for n, C, _ in done}
        print(f"#603 {name}: clock before move 36/50/60/100/150 at the hard limit, c = lag = 0: "
              + " / ".join(str(at[n]) for n in (36, 50, 60, 100, 150)))


if __name__ == "__main__":
    checks()
    floored_region()
    limits_by_clock()
    onset()
    survival()
    largest_cost()
    test_game()
    conventions()
    bound_above_one_ms()
    depth_one()
    summary_numbers()
    price_of_longer_limits()
