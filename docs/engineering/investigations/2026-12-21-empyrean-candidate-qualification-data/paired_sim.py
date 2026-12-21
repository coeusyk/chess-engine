"""The SPRT of the plan on colour-reversed pairs, and what wrong adjudications do to its verdict. usage: paired_sim.py

sprt_sim.py draws independent games. Here both games of a pair share an opening whose advantage b ~ N(14, sd) Elo helps NEW in one
game and hurts it in the other, the LLR is Cute Chess's own formula, and the bounds are checked after every pair. Draw rate 0.41.
"ratio" is the variance of the pair mean relative to independent games. Archived 5+0.05 matches gave 0.90 to 0.98.
Wrong adjudications turn a drawn game into a win: a share fN of all games for NEW, fO for OLD.
"""
from multiprocessing import Pool

import numpy as np

DRAW, ALPHA, CAP, RUNS = 0.41, 0.025, 10_000, 10_000
HI, HI2 = np.log((1 - ALPHA) / ALPHA), np.log((1 - 2 * ALPHA) / (2 * ALPHA))


def llr(w, l, d, e0=0.0, e1=10.0):
    w, l, d = w + .5, l + .5, d + .5
    n = w + l + d
    de = 200 * np.log10((n - l) / l * (n - w) / w)
    x = 10 ** (-de / 400)
    scale = 4 * x / (1 + x) ** 2

    def probs(e):
        pw, pl = 1 / (1 + 10 ** ((de - e / scale) / 400)), 1 / (1 + 10 ** ((de + e / scale) / 400))
        return pw, pl, 1 - pw - pl
    (a0, b0, c0), (a1, b1, c1) = probs(e0), probs(e1)
    return w * np.log(a1 / a0) + l * np.log(b1 / b0) + d * np.log(c1 / c0)


def sim(job):
    theta, sd, f_new, f_old = job
    rng = np.random.default_rng(20261221)
    rec, cor = np.zeros((3, RUNS)), np.zeros((3, RUNS))  # wins, losses, draws of NEW
    live, out, games = np.ones(RUNS, bool), np.zeros((4, RUNS), bool), np.full(RUNS, CAP)
    pair_sum = np.zeros(3)
    for pair in range(1, CAP // 2 + 1):
        b = rng.normal(14, sd, RUNS) if sd is not None else np.zeros(RUNS)
        total = np.zeros(RUNS)
        for sign in (1, -1):
            s = 1 / (1 + 10 ** (-(theta + sign * b) / 400))
            u, v = rng.random(RUNS), rng.random(RUNS)
            win = u < np.clip(s - DRAW / 2, 0, 1 - DRAW)
            draw = u >= 1 - DRAW
            gift_new, gift_old = draw & (v < f_new / DRAW), draw & (v > 1 - f_old / DRAW)
            cor += np.stack([win, ~win & ~draw, draw])
            rec += np.stack([win | gift_new, (~win & ~draw) | gift_old, draw & ~gift_new & ~gift_old])
            total += win + draw / 2
            pair_sum[2] += ((win + draw / 2 - .5) ** 2).sum()
        pair_sum[0] += total.sum() / 2
        pair_sum[1] += ((total / 2 - .5) ** 2).sum()
        x = llr(*rec)
        end = live & (np.abs(x) >= HI)
        if end.any():
            y = llr(*cor)
            out[0] |= end & (x > 0)
            out[1] |= end & (x < 0)
            out[2] |= end & (x > 0) & (y >= HI2)
            out[3] |= end & (x > 0) & (y >= HI)
            games[end] = 2 * pair
            live &= ~end
            if not live.any():
                break
    n = pair * RUNS
    mean = pair_sum[0] / n - .5
    ratio = 2 * (pair_sum[1] / n - mean ** 2) / (pair_sum[2] / (2 * n) - mean ** 2)
    return job, ratio, out.mean(axis=1), live.mean(), games.mean()


if __name__ == "__main__":
    pairing = [(t, sd, 0, 0) for sd in (None, 60, 85) for t in (0, 5, 10)]
    errors = [(t, 60, a, b) for a, b in ((.003, .003), (.01, 0), (.02, 0)) for t in (0, 10)]
    with Pool(12) as pool:
        for (t, sd, a, b), ratio, (acc, rej, kept, strict), live, games in pool.imap(sim, pairing + errors, 1):
            print(f"theta {t:>2} ratio {ratio:.2f} wrong wins NEW {a:.3f} OLD {b:.3f}: accepted as recorded {acc:.4f}  rejected {rej:.4f}  undecided {live:.4f}  "
                  f"mean games {games:.0f} | accepted after correction: at the bound for 2 alpha {kept:.4f}, at the same bound {strict:.4f}", flush=True)
