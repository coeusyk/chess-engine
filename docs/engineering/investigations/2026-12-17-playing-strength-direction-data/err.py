"""Sigmoid-fit error against the Stockfish 19 labels, K refitted per evaluator. Usage: err.py LABELS BASE NAME=PREFIX ...

Same error as the king-pressure check: t = 1/(1+10^(-cp/400)), mate 3200 cp. Rows in check are not dropped here (no move generator), all evaluators see the same rows.
"""
import glob
import sys

import numpy as np

lab = [l.rstrip("\n").split("\t") for l in open(sys.argv[1])][1:]
cp = np.array([float(r[2]) if r[2] else (3200 if not r[3].startswith("-") else -3200) for r in lab])
stm = np.array([1 if r[0].split()[1] == "w" else -1 for r in lab])
pieces = np.array([sum(c.isalpha() for c in r[0].split()[0]) for r in lab])
VAL = dict(p=100, n=320, b=330, r=500, q=900, k=0)
mat = np.array([sum(VAL[c.lower()] * (1 if c.isupper() else -1) for c in r[0].split()[0] if c.isalpha()) for r in lab])


def load(prefix):
    a = np.full(len(lab), np.nan)
    for f in glob.glob(prefix + ".[0-9]*"):
        for l in open(f):
            i, v = l.split("\t")
            if v.strip() != "None":
                a[int(i)] = max(-3200, min(3200, int(v)))
    return a


S = {n: load(p) for n, p in (x.split("=") for x in sys.argv[3:])}
ok = np.all([~np.isnan(a) for a in S.values()], axis=0)
# Label perspective decided by the data: the labels follow material from the perspective they are written in.
persp = {"white": cp, "mover": cp * stm}
who = max(persp, key=lambda k: np.corrcoef(persp[k][ok], mat[ok])[0, 1])
white_cp = persp[who]
print("rows", int(ok.sum()), "label perspective", who, {k: round(float(np.corrcoef(v[ok], mat[ok])[0, 1]), 3) for k, v in persp.items()})
t = 1 / (1 + 10 ** (-white_cp / 400))
sq = {}
for n, a in S.items():
    w = a * stm
    best = min(((np.mean((1 / (1 + 10 ** (-k * w[ok] / 400)) - t[ok]) ** 2), k) for k in np.arange(0.1, 6.0, 0.02)))
    sq[n] = (1 / (1 + 10 ** (-best[1] * w / 400)) - t) ** 2
    near = ok & (np.abs(white_cp) <= 300)
    rk = lambda x: np.argsort(np.argsort(x))
    rho = np.corrcoef(rk(w[near]), rk(white_cp[near]))[0, 1]
    ph = " ".join(f"{lo}-{hi}:{1e6 * sq[n][ok & (pieces >= lo) & (pieces <= hi)].mean():.0f}" for lo, hi in ((2, 11), (12, 19), (20, 27), (28, 32)))
    print(f"{n:12s} K {best[1]:.2f} error {1e6 * best[0]:.0f} millionths, spearman within 300 cp {rho:.3f}, by pieces {ph}")
b = sys.argv[2]
rng = np.random.default_rng(1)
idx = np.flatnonzero(ok)
blocks = np.array_split(idx, 400)
for n in S:
    if n != b:
        d = [1e6 * (sq[n][x] - sq[b][x]).mean() for x in blocks]
        m = [np.mean(rng.choice(d, len(d))) for _ in range(2000)]
        print(f"{n} minus {b}: {np.mean(d):+.0f} ({np.percentile(m, 2.5):+.0f} to {np.percentile(m, 97.5):+.0f}) millionths")
