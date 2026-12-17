"""Step 1 of RULES.md: do known game results agree with the offline error? Usage: controls.py <dir> <labels.tsv>"""
import sys
import numpy as np

W, LAB = sys.argv[1], sys.argv[2]
rows = [l.rstrip("\n").split("\t") for l in open(LAB)][1:]
fens = [r[0] for r in rows]
stm = np.array([1 if f.split()[1] == "w" else -1 for f in fens])
cp = np.array([(3200 if int(r[3]) > 0 else -3200) if r[3] else int(r[2]) for r in rows]) * stm
t = 1 / (1 + 10 ** (-cp / 400))
games = [l.strip() for l in open(W + "/out/games.txt")]
gid = np.unique(games, return_inverse=True)[1]
load = lambda n: np.loadtxt(f"{W}/out/{n}.txt")
incheck = np.loadtxt(f"{W}/out/incheck.txt").astype(bool)
keep = ~incheck
print("positions", keep.sum(), "games", len(set(gid[keep])))


def err(e, k):
    return (1 / (1 + 10 ** (-k * e / 400)) - t[keep]) ** 2


def fit(e):
    ks = np.linspace(0.3, 2.5, 221)
    m = [err(e, k).mean() for k in ks]
    k = ks[int(np.argmin(m))]
    return k, err(e, k)


rng = np.random.default_rng(22)
G = gid[keep]
_, G = np.unique(G, return_inverse=True)
n = G.max() + 1
cnt = np.bincount(G, minlength=n)
boot = rng.multinomial(n, np.ones(n) / n, size=2000)
for name, ref, var in [("475 blocked passer  +16.2", "b51", "c475"), ("472 queen weight     -5.0", "b51", "c472"),
                       ("470 queen threat     -7.1", "b51", "c470"), ("469 drawish scaling  -3.9", "b469", "c469"),
                       ("Stage0 pre-CLOP     -12.5", "c475", "stage0"), ("386 rook passer     -24.4", "b386", "c386")]:
    a, b = load(ref)[keep], load(var)[keep]
    ka, ea = fit(a)
    kb, eb = fit(b)
    d = np.bincount(G, weights=eb - ea, minlength=n)
    bs = (boot @ d) / (boot @ cnt)
    lo, hi = np.percentile(bs, [2.5, 97.5])
    print(f"{name}  changed {np.mean(a != b):.3f}  mse {ea.mean():.6f}  delta {1e6*(eb-ea).mean():+8.1f}e-6  [{1e6*lo:+.1f}, {1e6*hi:+.1f}]  K {ka:.2f} {kb:.2f}")
