"""Scale of the network's static scores against Classical's on the same positions (output of StaticScale.java).

    python -I scale_stats.py static-scale.tsv

Ratio per position is taken only where |Classical| >= 100 and both scores have the same sign, since a ratio of two
small scores says nothing about scale. Slopes are least squares of the network's score on Classical's.
"""
import statistics as st
import sys


def q(xs, p):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(p * (len(xs) - 1) + 0.5))]


def describe(name, rows):
    if len(rows) < 20:
        return
    c = [r[0] for r in rows]
    n = [r[1] for r in rows]
    mc, mn = st.mean(c), st.mean(n)
    sxx = sum((x - mc) ** 2 for x in c)
    slope = sum((x - mc) * (y - mn) for x, y in zip(c, n)) / sxx if sxx else float("nan")
    origin = sum(x * y for x, y in zip(c, n)) / sum(x * x for x in c)
    r = st.correlation(c, n) if len(set(c)) > 1 and len(set(n)) > 1 else float("nan")
    ratios = [y / x for x, y in rows if abs(x) >= 100 and x * y > 0]
    resid = [y - origin * x for x, y in rows]
    abs_ratio = st.median([abs(y) for y in n]) / max(1, st.median([abs(x) for x in c]))
    rq = f"{q(ratios, .25):.2f} {st.median(ratios):.2f} {q(ratios, .75):.2f}" if len(ratios) >= 10 else "-"
    print(f"{name:34s} n={len(rows):5d} r={r:.3f} slope={slope:.2f} slope0={origin:.2f} "
          f"median|N|/median|C|={abs_ratio:.2f} ratio q25/med/q75={rq} (n={len(ratios)}) "
          f"residual sd={st.pstdev(resid):.0f} p90|resid|={q([abs(x) for x in resid], .9):.0f}")


def main():
    rows = []
    for line in open(sys.argv[1]):
        s, i, pieces, c, n = line.rstrip("\n").split("\t")
        rows.append((s, int(pieces), int(c), int(n)))
    for s in ("tactics", "parity", None):
        sub = [r for r in rows if s is None or r[0] == s]
        label = s or "both sets"
        describe(f"{label}", [(c, n) for _, _, c, n in sub])
        for lo, hi in ((0, 100), (100, 300), (300, 600), (600, 1000), (1000, 2000), (2000, 10 ** 9)):
            describe(f"{label} |C| {lo}-{hi if hi < 10 ** 9 else 'up'}", [(c, n) for _, _, c, n in sub if lo <= abs(c) < hi])
        for lo, hi in ((2, 8), (9, 16), (17, 24), (25, 32)):
            describe(f"{label} pieces {lo}-{hi}", [(c, n) for _, p, c, n in sub if lo <= p <= hi])


if __name__ == "__main__":
    main()
