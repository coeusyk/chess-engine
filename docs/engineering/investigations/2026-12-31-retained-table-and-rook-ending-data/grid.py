"""grid.py [NAME ...]: saving moves found per configuration of tt/rook/keep-*.jsonl, and paired differences with 95 percent intervals.

A difference is A minus B in percentage points over the same positions. The interval is the one of a paired difference of proportions
(normal approximation), p the exact sign test over the positions on which the two disagree.
"""
import json
import math
import sys
from pathlib import Path

D = Path("tt/rook")


def load(name):
    return {r["fen"]: r["kept"] for r in map(json.loads, (D / f"keep-{name}.jsonl").open())}


def pair(a, b, fens=None):
    fens = [f for f in a if f in b and (fens is None or f in fens)]
    x = sum(a[f] and not b[f] for f in fens)
    y = sum(b[f] and not a[f] for f in fens)
    n = len(fens)
    d, s = (x - y) / n, math.sqrt(max(x + y - (x - y) ** 2 / n, 0)) / n
    k, m = min(x, y), x + y
    p = min(1, 2 * sum(math.comb(m, i) for i in range(k + 1)) / 2 ** m) if m else 1
    return n, x, y, 100 * d, 100 * (d - 1.96 * s), 100 * (d + 1.96 * s), p


def line(a, b):
    n, x, y, d, lo, hi, p = pair(load(a), load(b))
    return f"{a:14s} - {b:14s} n {n} only first {x} only second {y} disagree {100 * (x + y) / n:4.1f}% | {d:+5.1f} points [{lo:+.1f}, {hi:+.1f}] p {p:.3f}"


if __name__ == "__main__":
    for f in sorted(D.glob("keep-*.jsonl")):
        v = load(f.stem[5:])
        print(f"{f.stem[5:]:14s} {sum(v.values())} of {len(v)} ({100 * sum(v.values()) / len(v):.1f}%)")
    for i in range(1, len(sys.argv) - 1, 2):
        print(line(sys.argv[i], sys.argv[i + 1]))
