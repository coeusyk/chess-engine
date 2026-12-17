"""Step 5 of RULES.md: the controls of step 1 after a depth-8 search."""
import sys
import numpy as np

W, LAB = sys.argv[1:3]
rows = [l.rstrip("\n").split("\t") for l in open(LAB)][1:]
stm = np.array([1 if r[0].split()[1] == "w" else -1 for r in rows])
cp = np.array([(3200 if int(r[3]) > 0 else -3200) if r[3] else int(r[2]) for r in rows]) * stm
t = 1 / (1 + 10 ** (-cp / 400))
g = np.unique([l.strip() for l in open(W + "/out/games.txt")], return_inverse=True)[1]
n = g.max() + 1
cnt = np.bincount(g, minlength=n)
boot = np.random.default_rng(22).multinomial(n, np.ones(n) / n, size=2000)


def err(v):
    s = np.clip(np.loadtxt(f"{W}/out/c8_{v}.txt"), -3200, 3200)
    f = lambda k: (1 / (1 + 10 ** (-k * s / 400)) - t) ** 2
    k = min(np.linspace(0.3, 2.5, 221), key=lambda k: f(k).mean())
    return f(k)


E = {v: err(v) for v in ("b51", "c475", "c472", "stage0", "b469", "c469", "b386", "c386") if __import__("os").path.exists(f"{W}/out/c8_{v}.txt")}
for name, a, b in (("475 blocked passer +16.2", "b51", "c475"), ("472 queen weight    -5.0", "b51", "c472"), ("Stage0 pre-CLOP    -12.5", "c475", "stage0"),
                   ("469 drawish scale  -3.9", "b469", "c469"), ("386 rook passer    -24.4", "b386", "c386")):
    if a not in E or b not in E:
        print(name, "not finished"); continue
    d = E[b] - E[a]
    q = np.percentile((boot @ np.bincount(g, weights=d, minlength=n)) / (boot @ cnt), [2.5, 97.5])
    print(f"{name}  error {E[a].mean():.6f}  delta {1e6*d.mean():+.1f}e-6  [{1e6*q[0]:+.1f}, {1e6*q[1]:+.1f}]")
