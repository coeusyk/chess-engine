"""Step 3 of RULES.md. Usage: families.py <dir> <labels.tsv> <static | tsv:column>
Held-out error of nested models in win-probability space, 5 folds by game, one ridge value for every family."""
import sys
import numpy as np

W, LAB, BASE = sys.argv[1:4]
rows = [l.rstrip("\n").split("\t") for l in open(LAB)][1:]
stm = np.array([1 if r[0].split()[1] == "w" else -1 for r in rows])
cp = np.array([(3200 if int(r[3]) > 0 else -3200) if r[3] else int(r[2]) for r in rows]) * stm
t = 1 / (1 + 10 ** (-cp / 400))
gid = np.unique([l.strip() for l in open(W + "/out/games.txt")], return_inverse=True)[1]
names = open(W + "/out/feat.tsv").readline().split()
X = np.loadtxt(W + "/out/feat.tsv", skiprows=1)
if BASE == "static":
    idx, v = np.arange(len(t)), np.loadtxt(W + "/out/dev.txt")
else:
    f, c = BASE.rsplit(":", 1)
    d = np.loadtxt(f)
    idx, v = d[:, 0].astype(int), np.clip(d[:, int(c)], -3200, 3200)
ph = X[idx, 0:1] / 24
F = X[idx, 1:]
t, gid, stm = t[idx], np.unique(gid[idx], return_inverse=True)[1], stm[idx]
fam = {k: [i for i, n in enumerate(names[1:]) if n[0] == k] for k in "RKTPMS"}
sd = F.std(0) + 1e-9
MG, EG = F / sd * ph, F / sd * (1 - ph)
L10 = np.log(10) / 400


def design(ks):
    cols = [i for k in ks for i in fam[k]]
    return np.hstack([v[:, None] / 100, stm[:, None]] + ([MG[:, cols], EG[:, cols]] if cols else []))


def train(A, y, lam=20.0):
    w = np.zeros(A.shape[1]); w[0] = 100.0
    reg = np.full(A.shape[1], lam * 1e-6 * len(y) / 1000); reg[:2] = 0
    for _ in range(12):
        p = 1 / (1 + np.exp(-L10 * (A @ w)))
        J = A * (L10 * p * (1 - p))[:, None]
        w += np.linalg.solve(J.T @ J + np.diag(reg), J.T @ (y - p) - reg * w)
    return w


fold = np.random.default_rng(7).integers(0, 5, gid.max() + 1)[gid]


def heldout(ks):
    A = design(ks); e = np.zeros(len(t))
    for f in range(5):
        w = train(A[fold != f], t[fold != f])
        e[fold == f] = (1 / (1 + np.exp(-L10 * (A[fold == f] @ w))) - t[fold == f]) ** 2
    return e


n = gid.max() + 1
cnt = np.bincount(gid, minlength=n)
boot = np.random.default_rng(22).multinomial(n, np.ones(n) / n, size=2000)


def ci(d):
    b = (boot @ np.bincount(gid, weights=d, minlength=n)) / (boot @ cnt)
    return np.percentile(b, [2.5, 97.5]) * 1e6


e0 = heldout(""); eR = heldout("R"); full = heldout("RKTPMS")
print(f"base {BASE}: positions {len(t)}, games {n}, base mse {e0.mean():.6f}, with R {eR.mean():.6f}, with everything {full.mean():.6f}")
show = lambda s, d: print(f"  {s:34s} gain {1e6*d.mean():+7.1f}e-6  [{ci(d)[0]:+.1f}, {ci(d)[1]:+.1f}]  {100*d.mean()/e0.mean():+.2f}% of base error")
show("R refit of existing terms", e0 - eR)
for k in "KTPMS":
    show(f"{k} beyond R", eR - heldout("R" + k))
for k in "KTPMS":
    show(f"{k} alone, no refit", e0 - heldout(k))
show("all new families beyond R", eR - full)
w = train(design("RKTPMS"), t)
c = [i for k in "RKTPMS" for i in fam[k]]
m = len(c)
print("weights cp per unit, MG/EG, new families:")
print("  " + "  ".join(f"{names[1+i]} {w[2+j]/sd[i]:+.0f}/{w[2+m+j]/sd[i]:+.0f}" for j, i in enumerate(c) if names[1 + i][0] != "R"))
