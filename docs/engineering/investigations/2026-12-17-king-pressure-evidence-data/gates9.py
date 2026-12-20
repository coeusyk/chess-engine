"""The decisions of step 9 of RULES.md.
Usage: gates9.py mates <mates.tsv> <develop.tsv> <candidate.tsv>
       gates9.py error <sample.tsv> <develop.tsv> <candidate.tsv>
Score files are the output of SearchDump: index, white score, nodes."""
import math
import sys
import numpy as np

MATE = 100_000 - 1_000
MIN_GAIN = 0.005        # share of develop's error
kind, sample, dev, cand = sys.argv[1:5]
rows = [l.rstrip("\n").split("\t") for l in open(sample)]
label = np.array([int(r[1]) for r in rows])
D, C = np.loadtxt(dev), np.loadtxt(cand)
assert len(D) == len(C) == len(rows) and (D[:, 0] == np.arange(len(rows))).all() and (C[:, 0] == D[:, 0]).all()

if kind == "mates":
    fd, fc = (x[:, 1] * np.sign(label) > MATE for x in (D, C))
    lost, won, n = int((fd & ~fc).sum()), int((~fd & fc).sum()), len(rows)
    m = lost + won
    p = sum(math.comb(m, k) for k in range(lost, m + 1)) / 2 ** m
    longer = int((np.abs(C[:, 1]) < np.abs(D[:, 1]))[fd & fc].sum())
    shorter = int((np.abs(C[:, 1]) > np.abs(D[:, 1]))[fd & fc].sum())
    print(f"positions {n}, found by develop {fd.sum()}, by the candidate {fc.sum()}")
    print(f"only develop {lost}, only the candidate {won}, one-sided p for a net loss {p:.4f}")
    print(f"found by both: longer {longer}, shorter {shorter}")
    print("index of mates found only by develop:", np.flatnonzero(fd & ~fc).tolist())
    print("VERDICT", "FAIL" if (lost > won and p < 0.05) or lost - won > 0.01 * n else "PASS")
else:
    t = 1 / (1 + 10 ** (-np.clip(label, -3200, 3200) / 400))
    g = np.unique([r[2] for r in rows], return_inverse=True)[1]
    cnt = np.bincount(g)
    boot = np.random.default_rng(22).multinomial(len(cnt), np.ones(len(cnt)) / len(cnt), size=2000)

    def err(x):
        s = np.clip(x[:, 1], -3200, 3200)
        f = lambda k: (1 / (1 + 10 ** (-k * s / 400)) - t) ** 2
        k = min(np.linspace(0.3, 2.5, 221), key=lambda k: f(k).mean())
        return k, f(k)

    (kd, ed), (kc, ec) = err(D), err(C)
    d = ec - ed
    lo, hi = np.percentile((boot @ np.bincount(g, weights=d)) / (boot @ cnt), [2.5, 97.5]) * 1e6
    share = -d.mean() / ed.mean()
    print(f"positions {len(rows)}, groups {len(cnt)}, scale develop {kd:.2f}, candidate {kc:.2f}, scores changed {np.mean(D[:, 1] != C[:, 1]):.2f}")
    print(f"error of develop {1e6 * ed.mean():.0f}e-6, change {1e6 * d.mean():+.1f}e-6 [{lo:+.1f}, {hi:+.1f}], lower by {100 * share:.2f} percent")
    print(f"mean nodes: develop {D[:, 2].mean():.0f}, candidate {C[:, 2].mean():.0f}")
    print("VERDICT", "PASS" if hi < 0 and share >= MIN_GAIN else "FAIL")
