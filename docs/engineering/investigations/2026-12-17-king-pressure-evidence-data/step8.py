"""Step 8 of RULES.md. Usage: step8.py <dir> <labels.tsv> <tsv:column>"""
import sys
import numpy as np

W = sys.argv[1]
exec(open(W + "/families.py").read().split("e0 = heldout")[0])
ix = lambda ns: [i for i, n in enumerate(names[1:]) if n in ns]
tr, kc = ix(["K.multi", "K.ringHits", "K.weakRing"]), ix(["R.kcentre"])
w = train(np.hstack([v[:, None] / 100, stm[:, None], MG[:, tr], MG[:, kc], EG[:, kc]]), t)
print("weights per unit: trio mg", (w[2:5] / sd[tr]).round(1), "centre mg, eg", (w[5:7] / sd[kc[0]]).round(1))
G = np.loadtxt(W + "/out/ext_feat.tsv", skiprows=1)
meta = [l.rstrip("\n").split("\t") for l in open(W + "/out/ext_meta.tsv")]
P, Z = G[:, 0] / 24, G[:, 1:] / sd
side = np.array([int(r[3]) for r in meta])
C = np.column_stack([P * (Z[:, tr] @ w[2:5]), Z[:, kc[0]] * (P * w[5] + (1 - P) * w[6])]) * side[:, None]
key = {(r[0], r[1], int(r[2])): i for i, r in enumerate(meta)}
keep = [(i, key[r[0], r[1], int(r[2]) + 8]) for i, r in enumerate(meta) if (r[0], r[1], int(r[2]) + 8) in key
        and r[5] and meta[key[r[0], r[1], int(r[2]) + 8]][7] and r[9] != "1" and abs(int(r[5])) <= 800]
i, j = np.array(keep).T
pr = lambda s: 1 / (1 + 10 ** (-np.clip(s, -3200, 3200) / 400))
x = np.array([int(meta[k][5]) for k in i]); y = pr(-np.array([int(meta[k][7]) for k in j]))
tag = np.array([meta[k][0] for k in i]); gi = np.unique([meta[k][0] + meta[k][1] for k in i], return_inverse=True)[1]
slope = np.log(10) / 400 * pr(x) * (1 - pr(x))
A = np.column_stack([np.ones(len(i)), tag == "c22k", pr(x), C[i] * slope[:, None]]).astype(float)
fit = lambda s: np.linalg.lstsq(A[s], y[s], rcond=None)[0][-2:]
mem = [np.flatnonzero(gi == g) for g in range(gi.max() + 1)]
rng = np.random.default_rng(22)
bs = np.array([fit(np.concatenate([mem[g] for g in rng.integers(0, len(mem), len(mem))])) for _ in range(1000)])
al, a, b = fit(np.arange(len(i))), fit(np.flatnonzero(tag == "c22k")), fit(np.flatnonzero(tag == "carb"))
for q, n in enumerate(("king pressure trio", "king centralisation")):
    s = C[i][:, q].std()
    print(f"{n:20s} {al[q]:+.2f} [{np.percentile(bs[:, q], 2.5):+.2f}, {np.percentile(bs[:, q], 97.5):+.2f}]  chess22k {a[q]:+.2f}  Carballo {b[q]:+.2f}  spread {s:.1f} cp  effect {al[q]*s:+.1f} cp")
