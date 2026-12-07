# Tuning optimizer comparison on a synthetic objective (#410 step 0, no game played)

Date: 2026-12-07. Script: `tools/optimizer_comparison.py`, tests: `tools/tests/test_optimizer_comparison.py`, data: `2026-12-07-tuning-optimizer-comparison-data/` (`results.json`, `results.md`, and `results-first-grid.*` for the first version of the settings grid).

## Question

Step 0 of #410 asks which estimator a repaired game-based tuning loop should use: a regression fitted to all samples (CLOP style, suited to about six parameters) or SPSA (two matches per step whatever the dimension). Section 5 of the v0.7.0 parameter quality assessment ran such a comparison once, in a scratch script that is not in the repository, on a perfect quadratic, with the SPSA settings picked as the best of 16 on the evaluated model. This note repeats it with the code committed, a response that is not a perfect quadratic, noise generated game by game, several dimensions and budgets, and settings fixed on seeds that the evaluation never uses.

## What was reused and what was not

The scratch script of the assessment is not in the repository, so nothing was reused from it. `tools/clop_tune.ps1` has no regression: it keeps the best single noisy measurement, and the "repaired regression loop" does not exist yet. The regression estimator in `tools/optimizer_comparison.py` is therefore new Python, written as the code a repaired loop would port, and the comparison cannot call a fit that the real loop already has. The old rule is reproduced from `clop_tune.ps1` (iteration 1 at the start values, Gaussian samples with sigma of one sixth of the range around the best vector, Elo from `Compute-Elo`) as the reference.

## Model

- Parameters are scaled to [-1, 1] and the production build is the origin. The true Elo against production is zero there and 30 Elo (the assumed headroom of the assessment) at an optimum drawn from [-0.6, 0.6] per coordinate.
- Four responses: curvature spread evenly over the parameters, or three parameters carrying 90 percent of it, each as a pure quadratic and as a non-ideal surface (a cubic skew of 0.4 per coordinate and two correlated directions worth about a quarter of the curvature, which a diagonal model cannot represent).
- A measurement plays g games at the true Elo with a 33 percent draw rate, draws the W/D/L counts game by game, and converts them to Elo with the formula of `clop_tune.ps1`. The noise per game is 285 Elo, as in the issue. A shutout is finite through the 0.5 floor of that formula.
- Dimensions 6 and 13, budgets 4,800 and 24,000 games as in the assessment. Every method spends the same budget (a test checks that no method exceeds it or leaves more than one match unspent).

## Methods and how the settings were fixed

- Existing rule at 16 and 64 games per sample, as documented in the script. Not tuned.
- Regression: rounds of 2d+2 samples around a centre, a ridge least squares fit of a diagonal quadratic (2d+1 coefficients) to all samples so far, the centre moves to the fitted optimum within a trust step, a convex or flat direction goes to the edge of the trust step.
- SPSA: gain a_k = a / (A + k)^0.602 with A at a tenth of the iterations, perturbation c_k = c / k^0.101, two matches against production per iteration, final vector the mean of the last 20 percent of the iterates.
- Settings of regression and SPSA come from a grid search per dimension and budget on the tuning seeds 9001 to 9012 (twelve objective instances per response, with their own noise streams), scored by the mean final gain over all four responses. The evaluation seeds are 1 to 60, with the same instance for every method, so differences between methods are paired. A test checks that the two sets are disjoint.
- The first version of the grids picked settings on the edge of the grid for both methods on the tuning seeds, so both grids were widened (72 regression and 60 SPSA settings) and everything was rerun. The tables of the first version are kept as `results-first-grid.md`. The widening was decided from the tuning scores, after the evaluation of the first grid had been seen, and applies to both methods.

## Results

Mean final gain in Elo against production over the four responses (60 instances each), the share of runs that end below the start in parentheses. Per-response tables with the chosen settings and the paired SPSA minus regression differences are in `results.md`.

| Cell | Existing, 16 games | Existing, 64 games | Regression | SPSA | SPSA minus regression |
|---|---|---|---|---|---|
| 6 parameters, 4,800 games | -15.6 (68%) | -1.9 (48%) | +23.5 (0%) | +24.9 (0%) | +1.4 |
| 6 parameters, 24,000 games | -13.7 (66%) | -1.4 (43%) | +27.8 (0%) | +27.9 (0%) | +0.1 |
| 13 parameters, 4,800 games | -26.4 (79%) | -14.3 (70%) | +16.9 (2%) | +20.2 (0%) | +3.3 |
| 13 parameters, 24,000 games | -22.2 (76%) | -11.5 (66%) | +23.4 (0%) | +24.8 (0%) | +1.5 |

The tuning-seed scores of the chosen settings (the maximum over a grid) were close to the evaluation scores, so the settings are not strongly overfitted to their seeds.

## Findings

1. The old rule is confirmed as a noise selector on this model too. It ends below the start in 43 to 79 percent of runs and its mean gain is negative in every cell, at 16 and at 64 games per sample. The sign agrees with section 5.1 of the assessment. The size does not: the optimum here is offset by up to 0.6 of the half range, so a vector chosen from noise lands further from it than in the assessment's model.
2. Both averaging estimators recover 56 to 93 percent of the 30 Elo headroom (the mean over the four responses of a cell). On average 2 percent or fewer of their runs end below the start, and at most 7 percent in any single response.
3. Between them the gap is small. Averaged over the four responses it is 0.1 to 1.4 Elo over six parameters, which is within what the settings grid moves: with the first grid the sign of the difference was reversed in three of the four cells (-0.8 to +0.2 Elo on average, a tie). Over 13 parameters SPSA is ahead by 3.3 Elo at 4,800 games and 1.5 Elo at 24,000, with every response favouring it (paired standard errors 0.4 to 1.1 Elo, so 3 to 5 of them at 4,800 games), and its tenth percentile of the final gain is higher in both 13 parameter cells.
4. The non-ideal responses cost little. The mean gain on a non-ideal response differs from the matching quadratic one by -1.5 to +0.4 Elo for the regression and by -1.1 to +0.9 Elo for SPSA across the eight comparisons of each, so the skew and the correlated directions do not break either estimator at this size.

## Limits of this check

- The headroom of 30 Elo, the response family and the optimum offset are assumptions. Real parameters interact in ways that two random PSD couplings only sample, and the real surface may be flat or discontinuous in places that this one is not.
- The chosen SPSA perturbation (c of 0.35 to 0.5 of the half range) is at the edge of its grid in several cells, and the chosen regression trust step (0.15) and ridge sit at grid edges in some. A wider grid could move both. SPSA settings of 32 to 64 games per match exceed the 50 game guard of `clop_tune.ps1` and need its `-AllowSlowConfig`; this is a property of that script and not of the estimators.
- SPSA is simulated with two matches against production per iteration. A head-to-head match of the plus and minus vectors, which the current match tooling does not run, would change the noise per iteration.
- Wall time per game on this host is unknown (an open item of #410), so no budget here is a time estimate.
- Both estimators are local methods and the simulation has one optimum.

## Recommendation (the choice is the owner's)

Either estimator is far better than the old rule, and the old rule should not be used. SPSA is the one the data lean towards at 13 parameters and is not behind at six, it needs only two matches per step, and its code is smaller than a regression with a fit and a trust region. The regression is the smaller change to the existing sampling code and is as good as SPSA at six parameters within the noise of the settings. If the group runs planned in Horizon and Equilibrium use 12 to 13 parameters, SPSA is the better supported choice. The qualification runs of #410 (null match, planted defect) go through whichever estimator is chosen, one at a time.
