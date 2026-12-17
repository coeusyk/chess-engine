"""Overlap of the king-pressure term with the existing king and mobility terms, on the features already dumped.
Usage: redundancy.py <dir>. White minus black, middlegame centipawns, weights of develop."""
import sys
import numpy as np

W = sys.argv[1]
names = open(W + "/out/feat.tsv").readline().split()
X = np.loadtxt(W + "/out/feat.tsv", skiprows=1)
f = {n: X[:, i] for i, n in enumerate(names)}
ph = f["phase"] / 24
parts = {"extra attackers": 12 * f["K.multi"], "ring hits": 5 * f["K.ringHits"], "weak ring": 3 * f["K.weakRing"]}
term = sum(parts.values())
old = {"attacker table": f["R.safety"], "shield (counts)": f["R.shield2"] + f["R.shield3"], "open and half-open files": f["R.kopen"] + f["R.khalf"],
       "knight mobility": f["R.mobN"], "bishop mobility": f["R.mobB"], "rook mobility": f["R.mobR"], "queen mobility": f["R.mobQ"],
       "queen in zone": f["K.queenZone"]}
use = ph > 0
c = lambda a, b: np.corrcoef(a[use], b[use])[0, 1]
for n, v in old.items():
    print(f"{n:26s} r with the term {c(term, v):+.2f}   " + "  ".join(f"{p} {c(x, v):+.2f}" for p, x in parts.items()))
A = np.column_stack([np.ones(use.sum())] + [v[use] for v in old.values()])
for n, y in [("whole term", term)] + list(parts.items()):
    y = y[use]
    r = y - A @ np.linalg.lstsq(A, y, rcond=None)[0]
    print(f"{n:26s} share explained by all of the above together {1 - r.var() / y.var():.2f}")
t, s = term[use], f["R.safety"][use]
print("same direction as the attacker table %.2f, opposite %.2f, table silent %.2f (of positions where the term is not 0)" % tuple(
    np.mean(m[t != 0]) for m in (t * s > 0, t * s < 0, s == 0)))
both = np.abs(t + s)
print("table plus term, untapered cp: 99th percentile %.0f, max %.0f; table alone %.0f, %.0f" % (
    np.percentile(both, 99), both.max(), np.percentile(np.abs(s), 99), np.abs(s).max()))
