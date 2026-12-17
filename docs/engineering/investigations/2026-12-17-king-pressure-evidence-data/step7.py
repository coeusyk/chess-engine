"""Step 7 of RULES.md: the outcome is the opponent score. Usage: step4.py <dir> <labels.tsv> <tsv:column> [horizon]"""
import sys
import numpy as np

W, LAB, BASE = sys.argv[1:4]
H = int(sys.argv[4]) if len(sys.argv) > 4 else 4
argv, sys.argv = sys.argv, [sys.argv[0], W, LAB, BASE]
src = open(W + "/families.py").read().split("e0 = heldout")[0]
exec(src)  # same data, scaling and trainer as step 3
ks = "RKTPMS"
w = train(design(ks), t)
cols = [i for k in ks for i in fam[k]]
m = len(cols)
G = np.loadtxt(W + "/out/ext_feat.tsv", skiprows=1)
meta = [l.rstrip("\n").split("\t") for l in open(W + "/out/ext_meta.tsv")]
P, Z = G[:, 0] / 24, G[:, 1:] / sd
side = np.array([int(r[3]) for r in meta])
corr = {}
for k in "RKTPMS":
    c = np.zeros(len(meta))
    for j, i in enumerate(cols):
        if names[1 + i][0] == k:
            c += Z[:, i] * (P * w[2 + j] + (1 - P) * w[2 + m + j])
    corr[k] = c * side
key = {(r[0], r[1], int(r[2])): i for i, r in enumerate(meta)}
now, later, tag, game = [], [], [], []
for i, r in enumerate(meta):
    j = key.get((r[0], r[1], int(r[2]) + 2 * H))
    if j is None or r[5] == "" or meta[j][7] == "" or r[9] == "1" or abs(int(r[5])) > 800:
        continue
    now.append(i); later.append(j); tag.append(r[0]); game.append(r[0] + r[1])
now, later, tag = np.array(now), np.array(later), np.array(tag)
S = np.array([int(r[5]) if r[5] else 0 for r in meta])
pr = lambda s: 1 / (1 + 10 ** (-np.clip(s, -3200, 3200) / 400))
O = np.array([int(r[7]) if r[7] else 0 for r in meta])
y, x = pr(-O[later]), S[now]
slope = np.log(10) / 400 * pr(x) * (1 - pr(x))
gi = np.unique(game, return_inverse=True)[1]


def fit(sel, fams):
    c22 = (tag[sel] == "c22k").astype(float)
    A = np.column_stack([np.ones(len(sel)), c22, pr(x[sel])] + [corr[k][now[sel]] * slope[sel] for k in fams])
    if c22.min() == c22.max():
        A = np.delete(A, 1, 1)
    return np.linalg.lstsq(A, y[sel], rcond=None)[0][-len(fams):]


idx = np.arange(len(now))
members = [idx[gi == g] for g in range(gi.max() + 1)]
rng = np.random.default_rng(22)
print(f"horizon {H} Vex moves: {len(idx)} positions, {len(members)} games")
bs = np.array([fit(np.concatenate([members[g] for g in rng.integers(0, len(members), len(members))]), "RKTPMS") for _ in range(1000)])
allc, a, b = fit(idx, "RKTPMS"), fit(idx[tag == "c22k"], "RKTPMS"), fit(idx[tag == "carb"], "RKTPMS")
for q, k in enumerate("RKTPMS"):
    lo, hi = np.percentile(bs[:, q], [2.5, 97.5])
    print(f"  {k}: coefficient {allc[q]:+.2f} [{lo:+.2f}, {hi:+.2f}]  chess22k {a[q]:+.2f}  Carballo {b[q]:+.2f}  sd of correction {corr[k][now].std():.0f} cp, mean vs chess22k {corr[k][now][tag=='c22k'].mean():+.0f}, Carballo {corr[k][now][tag=='carb'].mean():+.0f}")
