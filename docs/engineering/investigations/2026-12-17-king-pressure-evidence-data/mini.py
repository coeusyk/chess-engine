"""Description only: the smallest king-pressure set. Usage: mini.py <dir> <labels.tsv> <base>"""
import sys

src = open(sys.argv[1] + "/families.py").read().split("e0 = heldout")[0]
exec(src)
ix = lambda ns: [i for i, n in enumerate(names[1:]) if n in ns]
base = [v[:, None] / 100, stm[:, None]]


def run(label, mg, eg=(), over=()):
    """Held-out gain of middlegame columns mg and endgame columns eg, on top of the columns in over (both phases)."""
    def A(m, e):
        o = ix(over)
        return np.hstack(base + [MG[:, o], EG[:, o], MG[:, ix(m)], EG[:, ix(e)]])
    def ho(D):
        e = np.zeros(len(t))
        for f in range(5):
            w = train(D[fold != f], t[fold != f]); e[fold == f] = (1 / (1 + np.exp(-L10 * (D[fold == f] @ w))) - t[fold == f]) ** 2
        return e
    a, D = ho(A((), ())), A(mg, eg)
    d = a - ho(D); lo, hi = ci(d); w = train(D, t); k = 2 + 2 * len(ix(over))
    print(f"{label:44s} {1e6*d.mean():+7.1f}e-6 [{lo:+.0f}, {hi:+.0f}]  " + " ".join(f"{names[1+i][2:]} {w[k+j]/sd[i]:+.1f}" for j, i in enumerate(ix(mg))))


trio = ["K.multi", "K.ringHits", "K.weakRing"]
R = [n for n in names if n.startswith("R.")]
run("extra attackers, mg", ["K.multi"])
run("ring hits, mg", ["K.ringHits"])
run("weak ring, mg", ["K.weakRing"])
run("trio, mg", trio)
run("trio, mg and eg", trio, trio)
run("trio, mg, beyond R", trio, (), R)
run("trio, mg, beyond the safety table value", trio, (), ["R.safety"])
run("trio and checks, mg", trio + ["K.checkN", "K.checkB", "K.checkR", "K.checkQ"])
run("queen in zone only, mg (as #472)", ["K.queenZone"])
run("king centre, mg and eg", ["R.kcentre"], ["R.kcentre"])
run("king centre, beyond trio", ["R.kcentre"], ["R.kcentre"], trio)
# where the trio matters: error by king pressure in the position
p = np.abs(F[:, ix(["K.ringHits"])[0]])
D0, D1 = np.hstack(base), np.hstack(base + [MG[:, ix(trio)]])
q = lambda D: (1 / (1 + np.exp(-L10 * (D @ train(D, t)))) - t) ** 2
a, b = q(D0), q(D1)
for lo_, hi_ in ((0, 0), (1, 1), (2, 2), (3, 99)):
    s = (p >= lo_) & (p <= hi_)
    print(f"ring-hit imbalance {lo_}-{hi_}: {s.mean():.2f} of positions, error {a[s].mean():.5f} -> {b[s].mean():.5f} ({100*(b[s].mean()/a[s].mean()-1):+.1f}%)")
