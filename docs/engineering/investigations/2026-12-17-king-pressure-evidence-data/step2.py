"""Step 2 of RULES.md: error against the labels by depth, with and without the selective rules, same positions."""
import sys
import numpy as np

W, LAB = sys.argv[1:3]
rows = [l.rstrip("\n").split("\t") for l in open(LAB)][1:]
stm = np.array([1 if r[0].split()[1] == "w" else -1 for r in rows])
cp = np.array([(3200 if int(r[3]) > 0 else -3200) if r[3] else int(r[2]) for r in rows]) * stm
T = 1 / (1 + 10 ** (-cp / 400))
gid = np.unique([l.strip() for l in open(W + "/out/games.txt")], return_inverse=True)[1]
a, b = np.loadtxt(W + "/out/full.tsv"), np.loadtxt(W + "/out/unpruned.tsv")
assert (a[:, 0] == b[:, 0]).all()
ix = a[:, 0].astype(int)
t, g = T[ix], np.unique(gid[ix], return_inverse=True)[1]
n = g.max() + 1
boot = np.random.default_rng(22).multinomial(n, np.ones(n) / n, size=2000)
cnt = np.bincount(g, minlength=n)


def err(s):
    s = np.clip(s, -3200, 3200)
    best = min((((1 / (1 + 10 ** (-k * s / 400)) - t) ** 2).mean(), k) for k in np.linspace(0.3, 2.5, 221))
    return (1 / (1 + 10 ** (-best[1] * s / 400)) - t) ** 2, best[1]


S = {"static": (np.loadtxt(W + "/out/dev.txt")[ix], None)}
for j, d in enumerate((4, 6, 8, 10)):
    S[f"full d{d}"] = (a[:, 1 + 2 * j], a[:, 2 + 2 * j])
for j, d in enumerate((4, 6)):
    S[f"unpruned d{d}"] = (b[:, 1 + 2 * j], b[:, 2 + 2 * j])
E = {}
for k, (s, nodes) in S.items():
    E[k], K = err(s)
    print(f"{k:12s} mse {E[k].mean():.6f}  K {K:.2f}  " + ("" if nodes is None else f"nodes mean {nodes.mean():,.0f} median {np.median(nodes):,.0f}"))
for x, y in [("full d4", "unpruned d4"), ("full d6", "unpruned d6"), ("full d8", "unpruned d6"), ("full d10", "unpruned d6"), ("full d10", "full d8")]:
    d = E[x] - E[y]
    q = (boot @ np.bincount(g, weights=d, minlength=n)) / (boot @ cnt)
    print(f"{x} minus {y}: {1e6*d.mean():+.0f}e-6  [{1e6*np.percentile(q,2.5):+.0f}, {1e6*np.percentile(q,97.5):+.0f}]")
# where the remaining error of the deepest search sits: share carried by the worst positions
e = np.sort(E["full d10"])[::-1]
print("share of the d10 error in the worst 1, 5, 10 percent:", [round(e[: int(len(e) * p)].sum() / e.sum(), 2) for p in (.01, .05, .1)])
