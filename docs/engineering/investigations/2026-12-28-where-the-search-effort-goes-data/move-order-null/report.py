"""Summary of the downloaded shard files. python3 -I report.py RUNDIR [CAP]
Screen rows: label evaluator index id known fd fv fe fn last_depth last_kind last_value last_entries.
Pinned rows: label position seed fd fv first_entries two_entries max_entries."""
import glob
import math
import random
import sys

RUN = sys.argv[1]
CAP = int(sys.argv[2]) if len(sys.argv) > 2 else 6_000_000
FLOOR = 20_000
NULLS = ["t1", "t2", "t3", "t4"]
PAIRS = [(v, "base") for v in NULLS + ["nt", "lq", "ntall"]] + [("ntt1", "t1"), ("ntt2", "t2")]

rows = {}
for f in glob.glob(RUN + "/**/screen-*.tsv", recursive=True):
    for line in open(f):
        c = line.rstrip("\n").split("\t")
        rows.setdefault((c[0], c[1]), {})[int(c[2])] = int(c[7]) if c[7] else None


def pair(v, r, ev, keep):
    """(log2 ratios of jointly found, up4, up8, down4, down8, lost, won, neither, n)"""
    a, b = rows[(r, ev)], rows[(v, ev)]
    lr, up, down, lost, won, neither, n = [], [0, 0], [0, 0], 0, 0, 0, 0
    for k in sorted(set(a) & set(b)):
        if not keep(k):
            continue
        n += 1
        x, y = a[k], b[k]
        if x is None and y is None:
            neither += 1
            continue
        lost += y is None
        won += x is None
        if x is not None and y is not None:
            lr.append(math.log2(y / x))
        if max(x or CAP, y or CAP) < FLOOR:
            continue
        ratio = (y or CAP) / (x or CAP)
        for i, t in enumerate((4, 8)):
            # a missing side is a bound: the true ratio is at least this far out
            up[i] += ratio >= t and x is not None
            down[i] += ratio <= 1 / t and y is not None
    return lr, up, down, lost, won, neither, n


def boot(lr, reps=600):
    rnd = random.Random(1)
    means = sorted(sum(rnd.choices(lr, k=len(lr))) / len(lr) for _ in range(reps))
    return 2 ** means[int(.025 * reps)], 2 ** means[int(.975 * reps)]


if rows:
    print("rows per (label, evaluator):", {f"{k[0]}-{k[1]}": len(v) for k, v in sorted(rows.items())})
    for ev in ("classical", "nnue"):
        for (label, _), d in sorted(rows.items()):
            if _ == ev:
                found = [x for x in d.values() if x is not None]
                print(f"{ev:9} {label:6} found<=cap {len(found)} found<=1M {sum(x <= 1_000_000 for x in found)}"
                      f" <20k {sum(x < 20_000 for x in found)} 100k..1M {sum(1e5 <= x <= 1e6 for x in found)}")
    for half, keep in (("all", lambda k: True), ("even", lambda k: k % 2 == 0), ("odd", lambda k: k % 2 == 1)):
        print(f"\n== {half}: variant/ref | n | G [95%] | sd log2 | U4 D4 | U8 D8 | lost won neither")
        for ev in ("classical", "nnue"):
            for v, r in PAIRS:
                if (v, ev) not in rows or (r, ev) not in rows:
                    continue
                lr, up, down, lost, won, neither, n = pair(v, r, ev, keep)
                m = sum(lr) / len(lr)
                sd = (sum((x - m) ** 2 for x in lr) / len(lr)) ** .5
                lo, hi = boot(lr) if half != "even" else (0, 0)
                print(f"{ev:9} {v + '/' + r:11} {n} | {2 ** m:.3f} [{lo:.3f},{hi:.3f}] | {sd:.2f} | {up[0]} {down[0]} |"
                      f" {up[1]} {down[1]} | {lost} {won} {neither}")
    print("\n== what passes the screen unseen: found by both within 1M entries, ratio >= 4 / >= 10")
    for ev in ("classical", "nnue"):
        for v, r in PAIRS:
            if (v, ev) not in rows:
                continue
            a, b = rows[(r, ev)], rows[(v, ev)]
            both = [(a[k], b[k]) for k in a if k in b and a[k] and b[k] and a[k] <= 1e6 and b[k] <= 1e6]
            print(f"{ev:9} {v + '/' + r:11} both {len(both)} >=4x {sum(y >= 4 * x and y >= FLOOR for x, y in both)}"
                  f" >=10x {sum(y >= 10 * x and y >= FLOOR for x, y in both)}")

pinned = {}
for f in glob.glob(RUN + "/**/pinned-*.tsv", recursive=True):
    for line in open(f):
        c = line.rstrip("\n").split("\t")
        pinned.setdefault((c[1], c[0]), {})[int(c[2])] = (int(c[5]) if c[5] else None, int(c[6]) if c[6] else None,
                                                        int(c[3]) if c[3] else None, c[4])
if pinned:
    for what, i in (("entries to first mate", 0), ("entries to first mate depth + 2", 1)):
        print(f"\n== pinned, {what}: ratio to develop without permutation; n over seeds; unreached counts as censored")
        for (pid, label), d in sorted(pinned.items()):
            ref = pinned[(pid, "base")][0][i]
            vals = sorted((d[s][i] / ref) if d[s][i] else math.inf for s in d)
            q = lambda p: vals[min(len(vals) - 1, int(p * len(vals)))]
            paired = sorted((d[s][i] or math.inf) / pinned[(pid, "base")][s][i] for s in d if pinned[(pid, "base")][s][i])
            print(f"{pid} {label:6} seeds {len(vals)} seed0 {d[0][i]} depth0 {d[0][2]} | min {vals[0]:.2f} q25 {q(.25):.2f}"
                  f" med {q(.5):.2f} q75 {q(.75):.2f} max {vals[-1]:.2f} | >3x {sum(v > 3 for v in vals)}"
                  f" >5x {sum(v > 5 for v in vals)} | paired med {paired[len(paired) // 2]:.2f}")
