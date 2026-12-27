"""Order-robust statistics. python3 -I separate.py RUNDIR
1. Screen: a position is separated at factor k when every one of three candidate move orders costs at least k times every
   one of two develop orders (slower), or the reverse (faster). The null takes all 10 three-against-two splits of the five
   develop orders. A missed mate counts as the cap, so a separation through it is a lower bound.
2. Overshoot: the geometric mean ratio by how far past the mate length develop had to search.
3. The screen's own lost and gained counts at 1,000,000 entries, for every order.
4. Pinned positions: how often the same three-against-two rule, and a median rule, fire over random orders."""
import glob
import itertools
import math
import random
import sys

RUN, CAP = sys.argv[1], 6_000_000
screen, depth, known = {}, {}, {}
for f in glob.glob(RUN + "/**/screen-*.tsv", recursive=True):
    for line in open(f):
        c = line.rstrip("\n").split("\t")
        k = int(c[2])
        screen.setdefault((c[0], c[1]), {})[k] = int(c[7]) if c[7] else CAP
        known[k] = int(c[4])
        if c[0] == "base":
            depth[(c[1], k)] = int(c[5]) if c[5] else None
DEV = ["base", "t1", "t2", "t3", "t4"]


def separated(ev, cand, ref, k, keep):
    up, down = [], []
    for i in screen[("base", ev)]:
        if not keep(i):
            continue
        a = [screen[(v, ev)][i] for v in cand]
        b = [screen[(v, ev)][i] for v in ref]
        if max(a + b) < 20_000:
            continue
        if min(a) >= k * max(b):
            up.append(i)
        if max(a) * k <= min(b):
            down.append(i)
    return up, down


print("== separated positions, three orders against two: slower / faster")
for k in (1.5, 2, 3, 4):
    for half, keep in (("even", lambda i: i % 2 == 0), ("odd", lambda i: i % 2 == 1), ("all", lambda i: True)):
        for ev in ("classical", "nnue"):
            cand = [separated(ev, ["nt", "ntt1", "ntt2"], list(r), k, keep) for r in itertools.combinations(DEV, 2)]
            null = []
            for r in itertools.combinations(DEV, 2):
                null.append(separated(ev, [d for d in DEV if d not in r], list(r), k, keep))
            m = lambda xs, j: sum(len(x[j]) for x in xs) / len(xs)
            print(f"k={k} {half:4} {ev:9} nt {m(cand, 0):.1f} / {m(cand, 1):.1f}   null {m(null, 0):.2f} / {m(null, 1):.2f}"
                  f"   null max slower {max(len(x[0]) for x in null)}")

print("\n== geometric mean ratio to develop by develop's depth overshoot (first mate depth - (2 * known - 1))")
for ev in ("classical", "nnue"):
    for v, r in (("t1", "base"), ("t2", "base"), ("nt", "base"), ("ntt1", "t1"), ("ntt2", "t2"), ("lq", "base"), ("ntall", "base")):
        out = []
        for name, lo, hi in (("<=0", -99, 0), ("1..2", 1, 2), ("3..4", 3, 4), (">=5", 5, 99)):
            lr = [math.log2(screen[(v, ev)][i] / screen[(r, ev)][i]) for i in screen[("base", ev)]
                  if depth[(ev, i)] is not None and lo <= depth[(ev, i)] - (2 * known[i] - 1) <= hi
                  and max(screen[(v, ev)][i], screen[(r, ev)][i]) >= 20_000]
            out.append(f"{name}: {2 ** (sum(lr) / len(lr)):.2f} (n={len(lr)})" if lr else f"{name}: -")
        print(f"{ev:9} {v + '/' + r:10} " + " | ".join(out))

print("\n== the screen's own counts at 1,000,000 entries: found, lost and gained against develop without permutation")
for ev in ("classical", "nnue"):
    base = {i for i, n in screen[("base", ev)].items() if n <= 1_000_000}
    for v in ("t1", "t2", "t3", "t4", "nt", "ntt1", "ntt2", "lq", "ntall"):
        got = {i for i, n in screen[(v, ev)].items() if n <= 1_000_000}
        print(f"{ev:9} {v:6} found {len(got)} lost {len(base - got)} gained {len(got - base)}")

pinned = {}
for f in glob.glob(RUN + "/**/pinned-*.tsv", recursive=True):
    for line in open(f):
        c = line.rstrip("\n").split("\t")
        pinned.setdefault((c[1], c[0]), {})[int(c[2])] = (int(c[5]) if c[5] else 600_000_000,
                                                          int(c[6]) if c[6] else 600_000_000)
rnd = random.Random(1)
print("\n== pinned: share of 20,000 random draws of orders in which the rule fires")
for pid in ("p1", "p2"):
    for i, what in ((0, "first mate"), (1, "depth + 2")):
        dev = [x[i] for x in pinned[(pid, "base")].values()]
        for label in ("base", "lq", "nt", "ntall"):
            cand = [x[i] for x in pinned[(pid, label)].values()]
            shares = []
            for m, k in ((3, 2), (3, 3)):
                hit = 0
                for _ in range(20_000):
                    if label == "base":
                        draw = rnd.sample(dev, m + 2)
                        a, b = draw[:m], draw[m:]
                    else:
                        a, b = rnd.sample(cand, m), rnd.sample(dev, 2)
                    hit += min(a) >= k * max(b)
                shares.append(f"3v2 k={k}: {hit / 20_000:.3f}")
            for m in (5, 9):
                hit = 0
                for _ in range(20_000):
                    if label == "base":
                        draw = rnd.sample(dev, 2 * m)
                        a, b = draw[:m], draw[m:]
                    else:
                        a, b = rnd.sample(cand, m), rnd.sample(dev, m)
                    hit += sorted(a)[m // 2] >= 3 * sorted(b)[m // 2]
                shares.append(f"median of {m} >=3x: {hit / 20_000:.3f}")
            single = sum(c > 3 * pinned[(pid, "base")][0][i] for c in cand) / len(cand)
            print(f"{pid} {what:10} {label:6} {' | '.join(shares)} | one order > 3x develop's unpermuted: {single:.2f}")
