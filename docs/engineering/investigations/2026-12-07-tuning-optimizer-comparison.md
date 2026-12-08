# Tuning optimizer comparison on a synthetic objective (#410 step 0, no game played)

Date: 2026-12-07. Script: `tools/optimizer_comparison.py`, tests: `tools/tests/test_optimizer_comparison.py`, data: `2026-12-07-tuning-optimizer-comparison-data/` (`results.json`, `results.md`, `results-first-grid.*` for the first version of the settings grid, and `results-fresh-seeds.*` for the replication on new evaluation seeds).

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
- Regression: rounds of 2d+2 samples around a centre, a ridge least squares fit of a diagonal quadratic (2d+1 coefficients) to all samples so far, the centre moves to the fitted optimum within a trust step, a convex or flat direction goes to the edge of the trust step. This is one specific regression estimator, a diagonal ordinary-least-squares quadratic with that non-concave rule. Every statement below about "the regression" concerns it and not CLOP or regression-based tuning in general.
- SPSA: gain a_k = a / (A + k)^0.602 with A at a tenth of the iterations, perturbation c_k = c / k^0.101, two matches against production per iteration, final vector the mean of the last 20 percent of the iterates.
- Settings of regression and SPSA come from a grid search per dimension and budget on the tuning seeds 9001 to 9012 (twelve objective instances per response, with their own noise streams), scored by the mean final gain over all four responses. The evaluation seeds are 1 to 60, with the same instance for every method, so differences between methods are paired. A test checks that the two sets are disjoint.
- The first version of the grids picked settings on the edge of the grid for both methods on the tuning seeds, so both grids were widened (72 regression and 60 SPSA settings) and everything was rerun. The tables of the first version are kept as `results-first-grid.md`. The widening was decided from the tuning scores, after the evaluation of the first grid had been seen, and applies to both methods.
- A single replication was run afterwards with the settings of `results.json` unchanged (no new selection, no grid change) on evaluation seeds 101 to 160, which neither the tuning nor the first evaluation used. It is stored apart as `results-fresh-seeds.json` and `.md` and was run once.

## Results

Mean final gain in Elo against production over the four responses (60 instances each), the share of runs that end below the start in parentheses. Per-response tables with the chosen settings and the paired SPSA minus regression differences are in `results.md`.

| Cell | Existing, 16 games | Existing, 64 games | Regression | SPSA | SPSA minus regression |
|---|---|---|---|---|---|
| 6 parameters, 4,800 games | -15.6 (68%) | -1.9 (48%) | +23.5 (0%) | +24.9 (0%) | +1.4 |
| 6 parameters, 24,000 games | -13.7 (66%) | -1.4 (43%) | +27.8 (0%) | +27.9 (0%) | +0.1 |
| 13 parameters, 4,800 games | -26.4 (79%) | -14.3 (70%) | +16.9 (2%) | +20.2 (0%) | +3.3 |
| 13 parameters, 24,000 games | -22.2 (76%) | -11.5 (66%) | +23.4 (0%) | +24.8 (0%) | +1.5 |

The same settings on the fresh seeds 101 to 160 (`results-fresh-seeds.md`), nothing reselected:

| Cell | Existing, 16 games | Existing, 64 games | Regression | SPSA | SPSA minus regression |
|---|---|---|---|---|---|
| 6 parameters, 4,800 games | -20.3 (75%) | -2.0 (42%) | +23.1 (1%) | +25.0 (0%) | +1.9 |
| 6 parameters, 24,000 games | -9.5 (57%) | +2.0 (39%) | +27.7 (0%) | +27.9 (0%) | +0.2 |
| 13 parameters, 4,800 games | -27.7 (83%) | -11.6 (64%) | +16.1 (4%) | +19.1 (0%) | +3.1 |
| 13 parameters, 24,000 games | -25.4 (81%) | -12.2 (66%) | +23.1 (0%) | +24.2 (0%) | +1.1 |

The fresh seeds reproduce the signs and sizes: SPSA is ahead in all four cells by 0.2 to 3.1 Elo on average and in 15 of the 16 responses (on the first seeds also 15 of 16, with the 6 parameter, 24,000 game, even/quadratic response against it in both). The old rule is again below the start on average in three of the four cells at 64 games and in all four at 16 games.

The tuning-seed scores of the chosen settings (the maximum over a grid) were close to the evaluation scores, so the settings are not strongly overfitted to their seeds. The fresh seeds test the sampling of the evaluation instances only. The paired standard errors quoted in this note cover that sampling alone and do not include the selection of the settings.

Grid edges of the chosen settings (both grids as widened): SPSA c is 0.5, the grid maximum, in all four cells; the regression trust step is 0.15, the grid minimum, and shrink is 1.0 in all four cells (the regression ridge is 0.1, the grid minimum, at 6 parameters and 4,800 games and 0.5 elsewhere; its g is at the grid minimum of 8 at 13 parameters and 24,000 games and at the maximum of 64 at 13 parameters and 4,800 games; the SPSA a and g are interior values). Both estimators may therefore still be under-tuned, and the comparison between them is conditional on these grids.

## Findings

1. The old rule behaves as a noise selector on this model. It ends below the start in 43 to 79 percent of runs, and its mean gain over the four responses is negative in every cell at 16 games per sample and in three of four at 64 games. That statement is an average over responses. Per response (cell by response, 16 combinations) the 16-game rule has a positive mean gain in none and the 64-game rule in 4 of 16 on seeds 1 to 60 (5 of 16 on seeds 101 to 160). This agrees with section 5.1 of the assessment only in part: the average is negative as there, but the 64-game rule is positive in a minority of individual responses, and the sizes differ because the optimum here is offset by up to 0.6 of the half range, so a vector chosen from noise lands further from it. The 64-game rule with a 4,800 game budget (75 iterations) is also a configuration that `tools/clop_tune.ps1` cannot run: it raises a hard error below 100 iterations, which `-AllowSlowConfig` does not bypass. That cell describes the rule as a rule, not as something the script can currently be asked to do.
2. Both averaging estimators recover 56 to 93 percent of the 30 Elo headroom (the mean over the four responses of a cell; 54 to 93 percent on the fresh seeds). On average 2 percent or fewer of their runs end below the start (4 percent or fewer on the fresh seeds), and at most 7 percent in any single response (8 percent on the fresh seeds).
3. Between them the gap is small. SPSA is ahead on average in all four cells, by 0.1 to 3.3 Elo, and the fresh seeds give the same four signs (0.2 to 3.1 Elo). The first, narrower settings grid gave a different picture: SPSA minus regression was +0.2, -0.6, -0.8 and 0.0 Elo (a tie), and over 13 parameters five of the eight responses favoured the regression. The 13 parameter lead of SPSA (+3.3 Elo at 4,800 games, +1.5 at 24,000 on seeds 1 to 60) appears only after the later widening of the SPSA perturbation c, which was decided from the tuning scores. The cells where the sign depends on the grid are 6 parameters at 24,000 games and both 13 parameter cells. The paired standard errors (0.2 to 1.2 Elo) cover the sampling of the evaluation instances only, not the selection of the settings, so a difference of about 1 to 3 Elo is of the same order as the effect of the settings grid and does not separate the estimators.
4. The non-ideal responses cost little. The mean gain on a non-ideal response differs from the matching quadratic one by -1.5 to +0.4 Elo for the regression and by -1.1 to +0.9 Elo for SPSA across the eight comparisons of each, so the skew and the correlated directions do not break either estimator at this size.

## Limits of this check

- The headroom of 30 Elo, the response family and the optimum offset are assumptions. Real parameters interact in ways that two random PSD couplings only sample, and the real surface may be flat or discontinuous in places that this one is not.
- The chosen SPSA perturbation (c = 0.5) is the grid maximum in all four cells, and the regression trust step (0.15) and shrink (1.0) are grid edges in all four. A wider grid could move both estimators, so both may be under-tuned and the gap between them is conditional on these grids. SPSA settings of 32 to 64 games per match exceed the 50 game guard of `clop_tune.ps1` and need its `-AllowSlowConfig`; this is a property of that script and not of the estimators.
- SPSA is simulated with two matches against production per iteration. A head-to-head match of the plus and minus vectors, which the current match tooling does not run, would change the noise per iteration.
- Wall time per game on this host is unknown (an open item of #410), so no budget here is a time estimate.
- Both estimators are local methods and the simulation has one optimum.

## Recommendation (the choice is the owner's)

Both averaging methods are far better than the old rule on this model, and the old rule is not a sound basis for tuning. The data do not separate SPSA from this regression estimator beyond about the size of the settings effect: SPSA is nominally ahead by 0.1 to 3.3 Elo on average with the same sign on fresh seeds, but the grid dependence seen between the first and the final grid is of the same order, and both estimators sit at grid edges. Practical differences are that SPSA needs two matches per step whatever the dimension and has less code, while the regression is the smaller change to the existing sampling code. The choice between them is the owner's. The qualification runs of #410 (null match, planted defect) go through whichever estimator is chosen, one at a time.
