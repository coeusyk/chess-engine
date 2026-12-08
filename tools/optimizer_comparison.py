#!/usr/bin/env python3
"""No-game comparison of two game-based tuning estimators on a synthetic objective (#410, step 0).

Question: should the repaired tuning loop fit a regression to all samples (CLOP style) or run SPSA? Both are run against the
same simulated engine, with equal game budgets, and the old `tools/clop_tune.ps1` rule (keep the best single noisy
measurement) is run as the reference. No game is played and no engine, Cute Chess or tuner is started: a "match" is a draw
of W/D/L counts from a response surface, with the per-game noise of the real matches.

Model
  Parameters are scaled to [-1, 1]; the production build is the origin. The true Elo of a vector against production is
  E(x) = s * (Q(-x*) - Q(x - x*)) with the optimum x* drawn from [-0.6, 0.6]^d, so E(0) = 0 and E(x*) = 30 Elo of headroom.
  Q is "quadratic" (sum of c_i v_i^2) or "nonideal" (cubic skew c_i (v_i^2 + 0.4 v_i^3) plus two correlated directions worth
  about a quarter of the curvature, which a diagonal model cannot represent). The curvature is "even" (c_i equal) or
  "concentrated" (three parameters carry 90 percent). A measurement plays g games at the Elo E(x) with a 33 percent draw
  rate and converts the W/D/L counts to Elo with the formula of tools/clop_tune.ps1, so the noise is 285 Elo per game.
Methods (all get the same total number of games)
  existing    clop_tune.ps1: Gaussian samples (sigma = range / 6) around the best vector, keep the best single measurement.
  regression  rounds of 2d+2 samples around a centre, a ridge least squares fit of a diagonal quadratic to ALL samples so far,
              the centre moves to the model's optimum within a trust step. The code is written here: the repository has no
              regression loop (clop_tune.ps1 has no fit), so this is the estimator a repaired loop would port.
  spsa        two matches per iteration against production at theta +/- c_k delta, gain a_k, average of the last 20 percent
              of the iterates.
Settings of regression and SPSA are fixed by a grid search on TUNE_SEEDS (objective instances and noise streams that are not
used in the evaluation), per dimension and budget, before the evaluation seeds are touched. The existing rule is run with its
two documented game counts and is not tuned.

Usage:
  python optimizer_comparison.py --out DIR [--workers 4] [--quick]
  python optimizer_comparison.py --out DIR --confirm-from DIR/results.json [--workers 4]
Writes DIR/results.json (settings, tuning scores, every evaluation cell) and DIR/results.md (the tables). The second form
replicates the evaluation only, on new seeds, with the settings already chosen, and writes DIR/results-fresh-seeds.*.
"""

from __future__ import annotations

import argparse
import json
import math
import random
import statistics
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from pathlib import Path
from typing import Dict, List, Sequence, Tuple

HEADROOM_ELO = 30.0
DRAW_RATE = 0.33
DIMENSIONS = (6, 13)
BUDGETS = (4800, 24000)
PROFILES = ("even", "concentrated")
FAMILIES = ("quadratic", "nonideal")
EVAL_SEEDS = tuple(range(1, 61))
TUNE_SEEDS = tuple(range(9001, 9013))
SIGMA_RANGE_FRACTION = 1.0 / 3.0  # sigma = (max - min) / 6 in units where the range is 2

# The first version of these grids (g 16 to 64; trust 0.15 and 0.4; ridge 0.5 and 5; c 0.1 to 0.35) picked settings on the edge
# of the grid for both methods on the tuning seeds, so both were widened (g 8 to 64 and 16 to 128, trust to 0.8, ridge to
# 0.1, c to 0.5). The tables of the first grid are kept next to the final ones.
REGRESSION_GRID = {"g": (8, 16, 32, 64), "shrink": (1.0, 0.8), "trust": (0.15, 0.4, 0.8), "ridge": (0.1, 0.5, 5.0)}
SPSA_GRID = {"g": (16, 32, 64, 128), "a": (1e-3, 2e-3, 4e-3, 8e-3, 1.6e-2), "c": (0.2, 0.35, 0.5)}
EXISTING_GAMES = (16, 64)


# --------------------------------------------------------------------------------------------------------------------
# The simulated engine
# --------------------------------------------------------------------------------------------------------------------

class Response:
    """True Elo of a parameter vector against production, with E(0) = 0 and E(optimum) = HEADROOM_ELO."""

    def __init__(self, seed: int, d: int, profile: str, family: str):
        rng = random.Random(f"objective-{seed}-{d}-{profile}")  # the same optimum and heavy parameters in both families
        self.d = d
        self.optimum = [rng.uniform(-0.6, 0.6) for _ in range(d)]
        if profile == "even":
            self.c = [1.0] * d
        elif profile == "concentrated":
            heavy = set(rng.sample(range(d), 3))
            self.c = [0.9 * d / 3.0 if i in heavy else 0.1 * d / (d - 3) for i in range(d)]
        else:
            raise ValueError(profile)
        self.cubic = 0.4 if family == "nonideal" else 0.0
        self.couplings: List[List[float]] = []
        if family == "nonideal":
            coupling_rng = random.Random(f"coupling-{seed}-{d}-{profile}")
            for _ in range(2):
                g = [coupling_rng.gauss(0, 1) for _ in range(d)]
                norm = math.sqrt(sum(x * x for x in g))
                self.couplings.append([x / norm for x in g])
        elif family != "quadratic":
            raise ValueError(family)
        self.scale = HEADROOM_ELO / self._raw([-o for o in self.optimum])

    def _raw(self, v: Sequence[float]) -> float:
        q = sum(ci * (vi * vi + self.cubic * vi ** 3) for ci, vi in zip(self.c, v))
        rho = 0.25 * sum(self.c) / 2.0
        for g in self.couplings:
            dot = sum(gi * vi for gi, vi in zip(g, v))
            q += rho * dot * dot
        return q

    def elo(self, x: Sequence[float]) -> float:
        v = [xi - oi for xi, oi in zip(x, self.optimum)]
        return self.scale * (self._raw([-o for o in self.optimum]) - self._raw(v))


def measured_elo(wins: int, draws: int, losses: int) -> float:
    """The Elo clop_tune.ps1 computes from one match (Compute-Elo), floors and one decimal included."""
    w_eff = max(wins + draws / 2.0, 0.5)
    l_eff = max(losses + draws / 2.0, 0.5)
    return round(400.0 * math.log10(w_eff / l_eff), 1)


def play(rng: random.Random, elo: float, games: int) -> Tuple[int, int, int]:
    """W/D/L of `games` games between a build that is `elo` Elo above its opponent and that opponent."""
    p = min(max(1.0 / (1.0 + 10.0 ** (-elo / 400.0)), 0.17), 0.83)
    p_win = p - DRAW_RATE / 2.0
    p_draw = p_win + DRAW_RATE
    wins = draws = 0
    for _ in range(games):
        u = rng.random()
        if u < p_win:
            wins += 1
        elif u < p_draw:
            draws += 1
    return wins, draws, games - wins - draws


class Ledger:
    """Plays matches for a method and keeps the game count, so every method spends the same budget."""

    def __init__(self, response: Response, rng: random.Random, budget: int, exact: bool = False):
        self.response, self.rng, self.budget, self.exact, self.used = response, rng, budget, exact, 0

    def can_play(self, games: int) -> bool:
        return self.used + games <= self.budget

    def measure(self, x: Sequence[float], games: int) -> float:
        if not self.can_play(games):
            raise RuntimeError("budget exceeded")
        self.used += games
        elo = self.response.elo(x)
        if self.exact:
            return elo
        return measured_elo(*play(self.rng, elo, games))


def clip(x: float) -> float:
    return -1.0 if x < -1.0 else 1.0 if x > 1.0 else x


# --------------------------------------------------------------------------------------------------------------------
# Methods
# --------------------------------------------------------------------------------------------------------------------

def run_existing(ledger: Ledger, d: int, rng: random.Random, g: int) -> List[float]:
    """tools/clop_tune.ps1: iteration 1 at the start values, then Gaussian samples around the best, keep the best single Elo."""
    best = [0.0] * d
    best_elo = None
    first = True
    while ledger.can_play(g):
        if first:
            cand = [0.0] * d
            first = False
        else:
            cand = [clip(b + rng.gauss(0, SIGMA_RANGE_FRACTION)) for b in best]
        elo = ledger.measure(cand, g)
        if best_elo is None or elo > best_elo:
            best_elo, best = elo, cand
    return best


def _solve_spd(a: List[List[float]], b: List[float]) -> List[float]:
    n = len(b)
    lower = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(i + 1):
            s = a[i][j] - sum(lower[i][k] * lower[j][k] for k in range(j))
            lower[i][j] = math.sqrt(s) if i == j else s / lower[j][j]
    y = [0.0] * n
    for i in range(n):
        y[i] = (b[i] - sum(lower[i][k] * y[k] for k in range(i))) / lower[i][i]
    x = [0.0] * n
    for i in reversed(range(n)):
        x[i] = (y[i] - sum(lower[k][i] * x[k] for k in range(i + 1, n))) / lower[i][i]
    return x


class DiagonalQuadraticFit:
    """Least squares y ~ a + sum b_i x_i + sum c_i x_i^2 over all samples, with a ridge on b and c. Normal equations are
    accumulated per sample, so a refit costs one small Cholesky solve whatever the sample count."""

    def __init__(self, d: int, ridge: float):
        self.d, self.p = d, 2 * d + 1
        self.xtx = [[0.0] * self.p for _ in range(self.p)]
        self.xty = [0.0] * self.p
        self.ridge = ridge

    def add(self, x: Sequence[float], y: float) -> None:
        f = [1.0, *x, *[xi * xi for xi in x]]
        for i in range(self.p):
            fi = f[i]
            row = self.xtx[i]
            for j in range(self.p):
                row[j] += fi * f[j]
            self.xty[i] += fi * y

    def coefficients(self) -> Tuple[List[float], List[float]]:
        a = [row[:] for row in self.xtx]
        for i in range(1, self.p):
            a[i][i] += self.ridge
        a[0][0] += 1e-9
        beta = _solve_spd(a, self.xty)
        return beta[1:1 + self.d], beta[1 + self.d:]


def run_regression(ledger: Ledger, d: int, rng: random.Random, g: int, shrink: float, trust: float, ridge: float,
                   per_round: int = 0) -> List[float]:
    per_round = per_round or 2 * d + 2
    fit = DiagonalQuadraticFit(d, ridge)
    center = [0.0] * d
    sigma = SIGMA_RANGE_FRACTION
    first = True
    pending = 0
    while ledger.can_play(g):
        if first:
            x = [0.0] * d
            first = False
        else:
            x = [clip(c + rng.gauss(0, sigma)) for c in center]
        fit.add(x, ledger.measure(x, g))
        pending += 1
        if pending == per_round or not ledger.can_play(g):
            center = _move_center(fit, center, trust)
            sigma *= shrink
            pending = 0
    return center


def _move_center(fit: DiagonalQuadraticFit, center: List[float], trust: float) -> List[float]:
    b, c = fit.coefficients()
    out = []
    for ci, bi, qi in zip(center, b, c):
        target = -bi / (2.0 * qi) if qi < -1e-6 else (1.0 if bi > 0 else -1.0)  # a flat or convex direction runs to the edge
        step = max(-trust, min(trust, target - ci))
        out.append(clip(ci + step))
    return out


def run_spsa(ledger: Ledger, d: int, rng: random.Random, g: int, a: float, c: float,
             alpha: float = 0.602, gamma: float = 0.101, stability: float = 0.1) -> List[float]:
    iterations = ledger.budget // (2 * g)
    big_a = stability * iterations
    theta = [0.0] * d
    tail: List[List[float]] = []
    keep_from = int(iterations * 0.8)
    for k in range(1, iterations + 1):
        a_k = a / (big_a + k) ** alpha
        c_k = c / k ** gamma
        delta = [rng.choice((-1.0, 1.0)) for _ in range(d)]
        plus = [clip(t + c_k * dl) for t, dl in zip(theta, delta)]
        minus = [clip(t - c_k * dl) for t, dl in zip(theta, delta)]
        y_plus = ledger.measure(plus, g)
        y_minus = ledger.measure(minus, g)
        diff = y_plus - y_minus
        theta = [clip(t + a_k * diff / (2.0 * c_k * dl)) for t, dl in zip(theta, delta)]
        if k > keep_from:
            tail.append(theta)
    if not tail:
        return theta
    return [sum(t[i] for t in tail) / len(tail) for i in range(d)]


def run_method(method: str, settings: Dict[str, float], response: Response, budget: int, stream: str,
               exact: bool = False) -> Tuple[float, int]:
    """Final true gain in Elo against production, and the games spent."""
    rng = random.Random(f"stream-{stream}")
    ledger = Ledger(response, rng, budget, exact)
    d = response.d
    if method == "existing":
        final = run_existing(ledger, d, rng, int(settings["g"]))
    elif method == "regression":
        final = run_regression(ledger, d, rng, int(settings["g"]), settings["shrink"], settings["trust"], settings["ridge"])
    elif method == "spsa":
        final = run_spsa(ledger, d, rng, int(settings["g"]), settings["a"], settings["c"])
    else:
        raise ValueError(method)
    return response.elo(final), ledger.used


# --------------------------------------------------------------------------------------------------------------------
# Tuning (separate seeds) and evaluation
# --------------------------------------------------------------------------------------------------------------------

def _job(args) -> float:
    method, settings, d, budget, profile, family, seed = args
    stream = f"{method}-{sorted(settings.items())}-{d}-{budget}-{profile}-{family}-{seed}"
    gain, used = run_method(method, settings, Response(seed, d, profile, family), budget, stream)
    assert used <= budget
    return gain


def _grid(grid: Dict[str, Sequence[float]]) -> List[Dict[str, float]]:
    keys = list(grid)
    return [dict(zip(keys, values)) for values in product(*(grid[k] for k in keys))]


def tune(pool, method: str, grid: Dict[str, Sequence[float]], d: int, budget: int, seeds: Sequence[int]) -> Tuple[Dict, List[Dict]]:
    """The settings with the best mean gain over all profile and family combinations of the tuning seeds."""
    rows = []
    for settings in _grid(grid):
        jobs = [(method, settings, d, budget, p, f, s) for p in PROFILES for f in FAMILIES for s in seeds]
        gains = list(pool.map(_job, jobs, chunksize=16))
        rows.append({"settings": settings, "mean_gain": statistics.fmean(gains)})
    best = max(rows, key=lambda r: r["mean_gain"])  # first of equals, in grid order
    return best["settings"], rows


def summarize(gains: Sequence[float]) -> Dict[str, float]:
    ordered = sorted(gains)
    n = len(ordered)
    return {
        "mean": statistics.fmean(gains),
        "sem": statistics.stdev(gains) / math.sqrt(n) if n > 1 else 0.0,
        "median": statistics.median(ordered),
        "p10": ordered[int(0.1 * n)],
        "worse_than_baseline": sum(1 for x in gains if x < 0.0) / n,
    }


def evaluate(pool, chosen: Dict, d: int, budget: int, seeds: Sequence[int]) -> Dict[str, Dict]:
    cells: Dict[str, Dict] = {}
    for profile, family in product(PROFILES, FAMILIES):
        gains: Dict[str, List[float]] = {}
        for label, (method, settings) in chosen.items():
            jobs = [(method, settings, d, budget, profile, family, s) for s in seeds]
            gains[label] = list(pool.map(_job, jobs, chunksize=8))
        cell = {label: summarize(g) for label, g in gains.items()}
        diffs = [s - r for s, r in zip(gains["spsa"], gains["regression"])]
        cell["spsa_minus_regression"] = {
            "mean": statistics.fmean(diffs),
            "sem": statistics.stdev(diffs) / math.sqrt(len(diffs)),
            "spsa_better_share": sum(1 for x in diffs if x > 0) / len(diffs),
        }
        cells[f"{profile}/{family}"] = cell
    return cells


def run_all(workers: int, quick: bool) -> Dict:
    eval_seeds = EVAL_SEEDS[:8] if quick else EVAL_SEEDS
    tune_seeds = TUNE_SEEDS[:2] if quick else TUNE_SEEDS
    dims = DIMENSIONS[:1] if quick else DIMENSIONS
    budgets = BUDGETS[:1] if quick else BUDGETS
    regression_grid = {k: v[:1] for k, v in REGRESSION_GRID.items()} if quick else REGRESSION_GRID
    spsa_grid = {k: v[:2] for k, v in SPSA_GRID.items()} if quick else SPSA_GRID
    assert set(tune_seeds).isdisjoint(eval_seeds)
    out: Dict = {"eval_seeds": list(eval_seeds), "tune_seeds": list(tune_seeds), "headroom_elo": HEADROOM_ELO, "cells": []}
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for d, budget in product(dims, budgets):
            reg, reg_rows = tune(pool, "regression", regression_grid, d, budget, tune_seeds)
            spsa, spsa_rows = tune(pool, "spsa", spsa_grid, d, budget, tune_seeds)
            chosen = {"existing_g16": ("existing", {"g": 16}), "existing_g64": ("existing", {"g": 64}),
                      "regression": ("regression", reg), "spsa": ("spsa", spsa)}
            out["cells"].append({
                "d": d, "budget": budget,
                "chosen_settings": {"regression": reg, "spsa": spsa},
                "tuning_best_mean_gain": {"regression": max(r["mean_gain"] for r in reg_rows),
                                          "spsa": max(r["mean_gain"] for r in spsa_rows)},
                "tuning_scores": {"regression": reg_rows, "spsa": spsa_rows},
                "evaluation": evaluate(pool, chosen, d, budget, eval_seeds),
            })
    return out


FRESH_SEEDS = tuple(range(101, 161))


def confirm(source: Dict, seeds: Sequence[int], workers: int) -> Dict:
    """Evaluation only, on new seeds, with the settings that `source` (a results.json) already chose. Nothing is selected or
    tuned again, so the result is a replication of the evaluation and says nothing about how the settings were picked."""
    if not set(seeds).isdisjoint(source["eval_seeds"]) or not set(seeds).isdisjoint(source["tune_seeds"]):
        raise ValueError("the confirmation seeds must be new")
    out: Dict = {"eval_seeds": list(seeds), "tune_seeds": source["tune_seeds"], "headroom_elo": source["headroom_elo"],
                 "note": f"Replication on seeds {seeds[0]} to {seeds[-1]} with the settings chosen in results.json (evaluation seeds "
                         f"{source['eval_seeds'][0]} to {source['eval_seeds'][-1]}). No setting was selected or changed.",
                 "cells": []}
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for cell in source["cells"]:
            chosen = {"existing_g16": ("existing", {"g": 16}), "existing_g64": ("existing", {"g": 64}),
                      "regression": ("regression", cell["chosen_settings"]["regression"]),
                      "spsa": ("spsa", cell["chosen_settings"]["spsa"])}
            out["cells"].append({"d": cell["d"], "budget": cell["budget"], "chosen_settings": cell["chosen_settings"],
                                 "tuning_best_mean_gain": cell["tuning_best_mean_gain"],
                                 "evaluation": evaluate(pool, chosen, cell["d"], cell["budget"], seeds)})
    return out


# --------------------------------------------------------------------------------------------------------------------
# Report
# --------------------------------------------------------------------------------------------------------------------

LABELS = ("existing_g16", "existing_g64", "regression", "spsa")


def markdown(results: Dict) -> str:
    lines = [f"Mean final gain in Elo against production over {len(results['eval_seeds'])} evaluation instances per row "
             f"(headroom {results['headroom_elo']:.0f} Elo, 0 = no gain), the share of runs whose final vector is worse than the "
             "start in parentheses, and the paired SPSA minus regression difference with its standard error.", ""]
    if results.get("note"):
        lines += [results["note"], ""]
    for cell in results["cells"]:
        lines.append(f"### {cell['d']} parameters, {cell['budget']:,} games")
        lines.append("")
        lines.append(f"Chosen on the tuning seeds: regression {cell['chosen_settings']['regression']}, SPSA {cell['chosen_settings']['spsa']}. "
                     f"Their mean gain on the tuning seeds, the maximum over the grid and so optimistic: regression "
                     f"{cell['tuning_best_mean_gain']['regression']:+.1f}, SPSA {cell['tuning_best_mean_gain']['spsa']:+.1f}.")
        lines.append("")
        lines.append("| Response | Existing 16 games | Existing 64 games | Regression | SPSA | SPSA minus regression |")
        lines.append("|---|---|---|---|---|---|")
        for name, row in cell["evaluation"].items():
            parts = [f"{row[k]['mean']:+.1f} ({row[k]['worse_than_baseline'] * 100:.0f}%)" for k in LABELS]
            diff = row["spsa_minus_regression"]
            lines.append(f"| {name} | " + " | ".join(parts) + f" | {diff['mean']:+.1f} +/- {diff['sem']:.1f} |")
        lines.append("")
    return "\n".join(lines) + "\n"


def main(argv: Sequence[str] = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--out", required=True, help="Directory for results.json and results.md.")
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--quick", action="store_true", help="A small run for a smoke test, not for results.")
    p.add_argument("--confirm-from", metavar="RESULTS_JSON",
                   help="Replicate the evaluation only, on the seeds 101 to 160, with the settings chosen in this results.json. "
                        "Writes results-fresh-seeds.json and .md; nothing is tuned or selected again.")
    args = p.parse_args(argv)
    started = time.time()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    if args.confirm_from:
        source = json.loads(Path(args.confirm_from).read_text(encoding="utf-8"))
        seeds = FRESH_SEEDS[:8] if args.quick else FRESH_SEEDS
        results = confirm(source, seeds, args.workers)
        stem = "results-fresh-seeds"
    else:
        results = run_all(args.workers, args.quick)
        stem = "results"
    (out / f"{stem}.json").write_text(json.dumps(results, indent=1, sort_keys=True), encoding="utf-8")
    (out / f"{stem}.md").write_text(markdown(results), encoding="utf-8")
    print(f"wrote {out / (stem + '.json')} and {out / (stem + '.md')} in {time.time() - started:.0f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
