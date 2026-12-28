"""SPRT design comparison for a short candidate list. Standard library only, under one second.

The test is a Brownian motion with drift (e1-e0)(theta-mid)K and variance (e1-e0)^2 K per game.
Pass probability and expected length under a cap use the exact first passage series.
"""
import math

A = 2.944            # bound at alpha = beta = 0.05
NIGHT = 7500         # 5 hours at 1,500 games an hour
BUDGET = 20 * NIGHT
LIMIT_TOTAL = 600    # 3,000 games of measured total for each five accepted changes


def sprt(theta, e0, e1, cap, k):
    """(P accept H1, P accept H0, expected games) of a capped SPRT."""
    d = e1 - e0
    mu = d * (theta - (e0 + e1) / 2) * k
    if abs(mu) < 1e-12:
        mu = 1e-12
    s2 = d * d * k
    L = 2 * A
    pup_inf = 1 / (1 + math.exp(-2 * mu * A / s2))
    # Start from the uncapped values and subtract what happens after the cap, so that the series
    # converges exponentially. Exponents are added before exp() to avoid cancellation at large drift.
    pup, plo, games = pup_inf, 1 - pup_inf, A / mu * math.tanh(mu * A / s2)
    for n in range(1, 60, 2):  # even terms vanish for a start in the middle
        lam = mu * mu / (2 * s2) + s2 * n * n * math.pi ** 2 / (2 * L * L)
        base = s2 * math.pi / L ** 2 * n * math.sin(n * math.pi / 2)
        tu = base * math.exp(mu * A / s2 - lam * cap)
        tl = base * math.exp(-mu * A / s2 - lam * cap)
        pup -= tu / lam
        plo -= tl / lam
        games -= (tu + tl) / lam ** 2
    return pup, plo, games


GRID = [-25 + 0.5 * i for i in range(131)]  # -25 .. 40
CACHE = {}


def curve(e0, e1, cap, k):
    key = (e0, e1, cap, k)
    if key not in CACHE:
        CACHE[key] = [sprt(t, e0, e1, cap, k) for t in GRID]
    return CACHE[key]


def weights(mean, sd):
    w = [math.exp(-0.5 * ((t - mean) / sd) ** 2) for t in GRID]
    s = sum(w)
    return [x / s for x in w]


def candidate(mean, sd, design, k):
    """Expected (adopted true Elo, games, P adopt, P adopt with theta <= 0) of one test."""
    e0, e1, cap = design
    gain, check = curve(e0, e1, cap, k), curve(-10, 0, 8000, k)
    v = g = p = bad = 0.0
    for t, w, (p1, _, n), (_, c0, cn) in zip(GRID, weights(mean, sd), gain, check):
        adopt = p1 * (1 - c0)
        v += w * t * adopt
        p += w * adopt
        bad += w * adopt * (t <= 0)
        g += w * (n + p1 * cn)
    return v, g + p * LIMIT_TOTAL, p, bad


DESIGNS = [(0, 10, 8000), (0, 10, 16000), (0, 8, 12000), (0, 5, 10000), (0, 5, 16000), (0, 5, 20000)]


def name(d):
    return "[%d,%d] %dk" % (d[0], d[1], d[2] // 1000)


print("CHECK [0,10]8k pass at 3,5,8,10:", [round(sprt(t, 0, 10, 8000, 1.24e-5)[0], 3) for t in (3, 5, 8, 10)])
print("CHECK [0,10]8k no decision at 3,5,8:", [round(1 - sum(sprt(t, 0, 10, 8000, 1.24e-5)[:2]), 3) for t in (3, 5, 8)])
print("CHECK [-10,0]8k pass at -3,-5,0:", [round(sprt(t, -10, 0, 8000, 1.24e-5)[0], 3) for t in (-3, -5, 0)])
a, b = candidate(4, 7, (0, 10, 8000), 1.24e-5), candidate(4, 7, (0, 5, 10000), 1.24e-5)
ha, hb = (x[1] - x[2] * LIMIT_TOTAL for x in (a, b))
print("CHECK N(4,7) hours %.2f vs %.2f, Elo per hour ratio %.2f" % (ha / 1500, hb / 1500, (a[0] / ha) / (b[0] / hb)))

print("\nP(pass) / expected games by true Elo, K=1.24e-5")
for d in DESIGNS:
    print("%-11s" % name(d), "  ".join("%+d: %.2f/%.1fk" % (t, sprt(t, d[0], d[1], d[2], 1.24e-5)[0],
          sprt(t, d[0], d[1], d[2], 1.24e-5)[2] / 1000) for t in (-3, 0, 3, 5, 8, 10, 15, 25)))

for k in (1.24e-5, 1.59e-5):
    for label, (m, s) in (("generic N(4,7)", (4, 7)), ("sceptical N(2,5)", (2, 5)), ("optimistic N(8,8)", (8, 8))):
        print("\n%s K=%.2e | per candidate: Elo, kgames, P(adopt), P(adopt<=0) | total Elo for n candidates (tested)" % (label, k))
        for d in DESIGNS:
            v, g, p, bad = candidate(m, s, d, k)
            tot = []
            for n in (8, 12, 16, 24, 32):
                done = min(n, BUDGET / g)
                tot.append("n%d=%.0f(%.0f)" % (n, done * v, done))
            print("%-11s %.2f %5.2f %.2f %.3f | %s" % (name(d), v, g / 1000, p, bad, " ".join(tot)))

FEATURES = [("cont_hist_order", 12, 8), ("late_quiet_static", 10, 8), ("node_type_depth", 8, 8), ("history_lmr", 7, 7),
            ("history_pruning", 7, 5), ("see_quiet", 7, 7), ("capture_history", 4, 5), ("qs_table", 10, 8),
            ("multicut_negext", 5, 4), ("probcut", 4, 5), ("nonpawn_corr", 10, 10)]
K = 1.24e-5
for scale in (1.0, 0.5):
    print("\nnamed features, means x%.1f: Elo/test, kgames, Elo per night for [0,10]8k | same for [0,5]16k" % scale)
    rows = []
    for f, m, s in FEATURES:
        x = candidate(m * scale, s, (0, 10, 8000), K)
        y = candidate(m * scale, s, (0, 5, 16000), K)
        rows.append((x[0] / x[1] * NIGHT, f, x, y))
    tx, ty = [0, 0], [0, 0]
    for r, f, x, y in sorted(rows, reverse=True):
        print("%-18s %.2f %.1fk %.1f | %.2f %.1fk %.1f" % (f, x[0], x[1] / 1000, r, y[0], y[1] / 1000, y[0] / y[1] * NIGHT))
        for t, z in ((tx, x), (ty, y)):
            t[0] += z[0]
            t[1] += z[1]
    print("total [0,10]8k Elo %.0f nights %.1f | [0,5]16k Elo %.0f nights %.1f" % (tx[0], tx[1] / NIGHT, ty[0], ty[1] / NIGHT))

print("\ngroups of g iid features against one at a time: Elo per feature, kgames per feature")
for d in ((0, 10, 8000), (0, 5, 16000)):
    for m, s in ((4, 7), (2, 3), (7, 5)):
        out = []
        for g in (1, 2, 3, 4):
            v, n, p, _ = candidate(g * m, s * math.sqrt(g), d, K)
            out.append("g%d %.2f/%.1fk" % (g, v / g, n / g / 1000))
        print("%-11s N(%d,%d): %s" % (name(d), m, s, "  ".join(out)))
