#!/usr/bin/env python3
"""How the holdout part of the selection rule behaves. Draws the holdout error of all 8 runs and calls the rule of evaluate_h512.py.

log(error(head, block)) = log(1 + effect/100) + block + run noise, independent for each run, the control included. So the control is noisy, its
noise is shared by the three d of its block, and d(control) is 0 only because the table is divided by it. The confirmation sets, the endgame set
and the integer range are given as passed: how they agree with the holdout is not known. Block B is drawn in every repetition and used only when
block A lets the experiment go on.

usage: uv run --offline --with numpy python rule_sim.py [REPETITIONS]
"""
import collections
import sys

import numpy as np

import evaluate_h512 as e

OPEN = {h: {s: {w: (-1.0, -2.0, 0.0) for w in ("mean", "a", "b")} for s in e.CONFIRM} for h in e.NEW}
LEVEL, FITS = {(h, b): 0.0 for h in e.HEADS for b in e.BLOCKS}, {(h, b): True for h in e.HEADS for b in e.BLOCKS}
CASES = [("none", (0, 0, 0)), ("as at H=256", (-1.8, -2.7, -4.1)), ("half of that", (-.9, -1.35, -2.05)), ("only SCReLU helps", (0, -2, -2)),
         ("one head worth exactly 1.0", (0, -1, 0)), ("just below the limit", (-.5, -.5, -.8))]


def main():
    n, rng = int(sys.argv[1]) if len(sys.argv) > 1 else 20_000, np.random.default_rng(20261222)
    cells = [(h, b) for h in e.HEADS for b in e.BLOCKS]
    print("true effect (c8, s1, s8) | sd of a run | rms of run_sd | block B trained | noise check stops | something nominated | first: c8 s1 s8 | 95 % interval holds the main effect of SCReLU: always, when a head was nominated")
    for name, true in CASES:
        effect = dict(zip(e.HEADS, (0, *true)))
        main_effect = (effect["s1"] + effect["s8"] - effect["c1"] - effect["c8"]) / 2
        for sd in (0.15, 0.30):
            noise, block, count, first, square = rng.normal(0, sd / 100, (n, 8)), rng.normal(0, 0.02, (n, 2)), collections.Counter(), collections.Counter(), 0
            for r in range(n):
                error = {(h, b): 0.0067 * (1 + effect[h] / 100) * np.exp(block[r, int(b == "b")] + noise[r, i]) for i, (h, b) in enumerate(cells)}
                d = e.d_table(error)
                got, x = e.judge(d, OPEN, LEVEL, FITS), e.effects(d)["SCReLU, main effect"]
                square += got["run_sd"] ** 2
                holds = x["low"] <= main_effect <= x["high"]
                count["holds"] += holds
                count["on"] += e.goes_on(d)
                count["noisy"] += e.goes_on(d) and got["run_sd"] > e.NOISE_MAX
                if got["nominated_heads"]:
                    first[got["nominated_heads"][0]] += 1
                    count["nominated"] += 1
                    count["holds if nominated"] += holds
            pct = lambda k: f"{100 * k / n:.1f}"
            after = f"{100 * count['holds if nominated'] / count['nominated']:.1f}" if count["nominated"] >= 200 else "too few"
            print(f"{name} {true} | {sd:.2f} | {(square / n) ** .5:.3f} | {pct(count['on'])} | {pct(count['noisy'])} | {pct(count['nominated'])} | "
                  f"{' '.join(pct(first[h]) for h in e.NEW)} | {pct(count['holds'])}, {after}", flush=True)
    draws = rng.normal(0, 1.11, (400_000, 4))  # endgame noise of a run at H=256: two heads that are equally good, blocks a and b
    a, b = draws[:, 0] - draws[:, 1], draws[:, 2] - draws[:, 3]
    print(f"endgame limit, an equally good head: fails for both blocks {100 * ((a + b) / 2 < -2.5).mean():.1f} percent, for the network of block A {100 * (a < -2.5).mean():.1f}, for either {100 * (((a + b) / 2 < -2.5) | (a < -2.5)).mean():.1f}")


if __name__ == "__main__":
    main()
