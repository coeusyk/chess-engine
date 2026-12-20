"""Offline gate against Classical on the yardstick. Usage: gate.py LABELS.tsv GAMES.txt CLASSICAL_PREFIX NETWORK_PREFIX SHARDS

Error = mean squared error of 1/(1+10^(-K cp/400)) against the Stockfish 19 label, K fitted per evaluator, in millionths. The 95 percent interval
resamples whole source games (GAMES.txt, one game number per row) and refits both K in every replicate. Every row needs exactly one score
from each evaluator in files PREFIX.0 to PREFIX.(SHARDS-1), otherwise nothing is computed. Labels and scores are side to move relative.
"""
import sys

import numpy as np

REPLICATES = 2000
KS = np.arange(0.1, 6.0, 0.02)


def scores(prefix, shards, n):
    a = np.full(n, np.nan)
    for k in range(shards):
        for line in open(f"{prefix}.{k}"):
            i, v = line.split("\t")
            assert 0 <= int(i) < n and np.isnan(a[int(i)]), f"{prefix}.{k}: row {i} twice or out of range"
            a[int(i)] = max(-3200, min(3200, int(v)))  # a missing score ("None") stops here
    assert not np.isnan(a).any(), f"{prefix}: {int(np.isnan(a).sum())} rows without a score"
    return a


def per_game(a, t, game, n):
    """Sum of squared errors per game, for every K."""
    return np.array([np.bincount(game, (1 / (1 + 10 ** (-k * a / 400)) - t) ** 2, n) for k in KS])


def compare(base, net, t, game, seed=1):
    n = game.max() + 1
    size, b, c = np.bincount(game, minlength=n), per_game(base, t, game, n), per_game(net, t, game, n)
    best = lambda m, w: 1e6 * (m @ w).min(0) / (size @ w)
    rng, one = np.random.default_rng(seed), np.ones(n)
    d = np.concatenate([best(c, w) - best(b, w) for w in (rng.multinomial(n, one / n, 100).T.astype(float) for _ in range(REPLICATES // 100))])
    k = [KS[(m @ one).argmin()] for m in (b, c)]
    return best(b, one), best(c, one), k, np.percentile(d, 2.5), np.percentile(d, 97.5)


def main():
    rows = [l.rstrip("\n").split("\t") for l in open(sys.argv[1])][1:]
    cp = np.array([float(r[2]) if r[2] else (-3200 if r[3].startswith("-") else 3200) for r in rows])
    t = 1 / (1 + 10 ** (-cp / 400))
    ids = open(sys.argv[2]).read().split("\n")[:-1]
    assert len(ids) == len(rows) and not any(i.startswith("?") for i in ids)
    game = np.unique(ids, return_inverse=True)[1]
    b, c = (scores(p, int(sys.argv[5]), len(rows)) for p in sys.argv[3:5])
    eb, ec, k, lo, hi = compare(b, c, t, game)
    print(f"rows {len(rows)} games {game.max() + 1}  classical {eb:.0f} (K {k[0]:.2f})  network {ec:.0f} (K {k[1]:.2f})  difference {ec - eb:+.0f} ({lo:+.0f} to {hi:+.0f})  {'PASS' if hi < 0 else 'FAIL'}")


def selftest():
    """A better evaluator passes, an equal one and a worse one do not, and clustered rows widen the interval."""
    rng = np.random.default_rng(0)
    cp = rng.normal(0, 300, 4000)
    t, game = 1 / (1 + 10 ** (-cp / 400)), np.arange(4000) // 8
    noisy = lambda s: np.round(cp + rng.normal(0, s, 4000))
    base = noisy(200)
    assert compare(base, noisy(100), t, game)[4] < 0 < compare(base, noisy(300), t, game)[3]
    lo, hi = compare(base, noisy(200), t, game)[3:]
    assert lo < 0 < hi
    err = np.repeat(rng.normal(0, 200, 500), 8)  # one error per game
    w = [np.subtract(*compare(base, np.round(cp + err), t, g)[:2:-1]) for g in (game, np.arange(4000))]
    assert w[0] > 1.3 * w[1], w
    print("selftest ok")


if __name__ == "__main__":
    selftest() if sys.argv[1:] == ["selftest"] else main()
