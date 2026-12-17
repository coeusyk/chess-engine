"""The proposed term with fixed weights, nothing refitted except the one scale K. Usage: frozen.py <dir> <labels.tsv> <base>"""
import sys
import numpy as np

exec(open(sys.argv[1] + "/families.py").read().split("e0 = heldout")[0])
c = {n: names[1:].index("K." + n) for n in ("multi", "ringHits", "weakRing")}
term = (12 * F[:, c["multi"]] + 5 * F[:, c["ringHits"]] + 3 * F[:, c["weakRing"]]) * ph[:, 0]


def err(s):
    f = lambda k: (1 / (1 + 10 ** (-k * s / 400)) - t) ** 2
    return f(min(np.linspace(0.3, 2.5, 221), key=lambda k: f(k).mean()))


d = err(v + term) - err(v)
lo, hi = ci(d)
print(f"{BASE}: fixed 12/5/3, middlegame only: delta {1e6*d.mean():+.1f}e-6 [{lo:+.1f}, {hi:+.1f}]")
a = np.abs(term)
print("size of the term in cp: median %.0f, 90th %.0f, 99th %.0f, max %.0f" % tuple(np.percentile(a, [50, 90, 99, 100])))
