# Scalar reversion triage of candidate D on the Classical self-play corpus (2026-12-02)

Issue #354 (corpus), roadmap section 4.2 (`docs/architecture/research/2026-12-02-playing-strength-roadmap.md`). No games were played, no parameter was retuned or promoted, and the confirmation archive was not read.

## The question

Candidate D (tag `cand/classical-2026-11-29-D`) scored +8.7 Elo with a 95% interval of -20.8 to +38.3 over 400 games against A (develop `9fd9266`, jar `2ca86a43`), and B scored -3.5. D changed a number of `EvalParams` scalars and also some constants that `EvalParams` does not control. The roadmap suspected that a few of the scalar changes hurt and that the rest were neutral or helped. A cheap check that needs no games is to ask which of D's scalars fit the outcomes of the corpus worse than the values they replaced. I took the three the roadmap named as the likely cost (`TEMPO`, `HANGING_PENALTY`, `PIECE_ATTACKED_BY_PAWN_MG`, called rev3 below) and then, for ranking, reverted each scalar group on its own.

## Data

Validation and test splits of the corpus built in `2026-12-02-selfplay-corpus-inventory.md`: 76,673 positions from 7,364 games. The confirmation split was not opened, and `triage.py` lists only `validation` and `test` in `SPLITS`. Outcomes are the empirical white-point-of-view mean result of each position. Positions are split by how the game ended: 28,590 from natural results (2,714 games), 48,055 from adjudicated ones (4,649 games), 28 mixed. 70 rows come from more than one game and are assigned to their first game for clustering.

## Method

`EvalDump.java` loads one compiled jar and evaluates every FEN statically under named variants, white point of view, by writing the public static `EvalParams` fields before each pass and building a fresh `Evaluator` per variant so the pawn hash cannot carry scores across variants. `triage.py` then refits K for every variant on the subset (golden section search, `sigma(e) = 1 / (1 + 10^(-K e / 400))`) and compares mean squared error. Uncertainty is a game-clustered bootstrap (2,000 resamples of games, seed 22), so the several positions of one game are never treated as independent. The recovery ratio is `(MSE_D - MSE_variant) / (MSE_D - MSE_baseline)`. The roadmap's rule was a ratio of at least 2/3 to accept the hypothesis and below 1/3 to reject it.

## A baseline problem found on the way

My first plan was to use D with every scalar put back to A's value as the A equivalent. It is not. Run on the D jar, that variant disagrees with the B jar's own defaults on 71,403 of 76,673 positions (mean absolute difference 7.6 cp), because D also changed things that `EvalParams` does not expose: the `Evaluator` term table (bishop pair 29,52 to 31,55, rook on the seventh 0,32 to 0,28, rook on open file 50,0 to 53,0, rook on semi-open file 18,19 to 13,13, knight outpost 40,30 to 42,29, connected pawn 9,4 to 10,4, backward pawn 0,0 to 13,11, rook behind passer 12,4 to 21,13), middlegame and endgame material for knight, bishop, rook and pawn, endgame queen mobility, `PawnStructure.ISOLATED_MG` 14 to 11, and the incremental material tables. B has A's scalars, so I used B's jar as the baseline and kept D's jar for D and for every reversion. The reversions therefore put back only what `EvalParams` can set. The structural constants above stay at D's values in every variant, and this analysis cannot say anything about them.

## Results

Mean squared error after refitting K (K in brackets):

| subset | B | D | D with rev3 | D with all settable scalars reverted |
|---|---|---|---|---|
| all (76,673) | 0.124276 (1.142) | 0.124648 (1.106) | 0.123845 (1.129) | 0.123935 (1.141) |
| natural (28,590) | 0.015235 (0.077) | 0.015241 (0.073) | 0.015235 (0.075) | 0.015232 (0.077) |
| adjudicated (48,055) | 0.175407 (1.777) | 0.175899 (1.714) | 0.174363 (1.760) | 0.174584 (1.782) |

Differences with 95% game-clustered intervals (positive means D is worse):

| subset | D minus B | D minus D with rev3 |
|---|---|---|
| all | +0.000372 (+0.000040 to +0.000707) | +0.000803 (+0.000577 to +0.001022) |
| natural | +0.000006 (-0.000009 to +0.000022) | +0.000007 (-0.000003 to +0.000017) |
| adjudicated | +0.000493 (-0.000204 to +0.001237) | +0.001536 (+0.001046 to +0.002018) |

Recovery ratio of rev3: 2.16 on all positions (95% interval 1.19 to 10.47), 1.06 on natural positions (-5.61 to 7.84) and 3.12 on adjudicated positions (-30.99 to 20.79). Reverting every settable scalar gives 1.92 (1.20 to 7.94) on all positions.

Single reversions, all positions, as the reduction in MSE of D (positive means the reversion helps): `TEMPO` +0.000901, `ATK_BISHOP` +0.0000768, `ATK_KNIGHT` +0.0000232, `PASSED_EG` +0.0000021, `HALF_OPEN` +0.0000008, `SHIELD_RANK2` -0.0000008, `PASSED_MG` -0.0000093, `PATK` -0.0000125, `HANGING` -0.0000243, `ATK_QUEEN` -0.0000303 and `ATK_ROOK` -0.000185 (reverting it makes the fit worse, so D's rook attack weight fits better than A's). The intervals for each single reversion are in `triage-report.json`.

## What this says, and what it does not

1. `TEMPO` carries the effect. Reverting it alone improves the fit by 0.000901 on all positions, which is 2.42 times the whole gap between D and B, and 3.53 times on adjudicated positions. No other scalar comes within a factor of ten.
2. The recovery ratio is unstable and should not be read as "a fraction of the gap". The denominator D minus B is small (0.000372, with an interval that nearly touches zero), so the ratio is a quotient of two tiny numbers and the interval runs from 1.19 to 10.47 on all positions and from -31 to +21 on adjudicated positions. A ratio above 1 means reverting scalars makes the fit better than B's, which says that D's scalars cost more than the whole D minus B gap and that its other changes recover part of it. The formal rule (at least 2/3, lower bound above 1/3) is met on all positions, but I would not treat that as a clean pass because the estimate is mostly noise about a small gap.
3. Natural and adjudicated outcomes disagree. On natural results every difference is inside the noise, including the TEMPO effect (+0.0000085). The signal sits in the adjudicated labels, which are 63 percent of the positions. The two subsets also have very different K (0.077 against 1.78), so they are not on one scale. An adjudicated label is a resign or draw decision taken from the engines' own scores (the screens used resign at 400 cp for 5 moves and a draw when both scores stay within 10 cp for 8 moves after move 40), so part of that signal can be the adjudication rule reacting to the score offset that `TEMPO` adds, and not the true outcome of the game. That is a hypothesis I did not test. Until it is, the evidence that `TEMPO` costs real results is weaker than the all-positions number suggests.
4. This is a fit measure, not a strength measure. Better fit to these outcomes is not the same as more Elo, and D's measured score (+8.7 Elo, interval -20.8 to +38.3) is consistent with a cost of a few Elo and with none.

## Not done

No games, no retuning, no promotion of any value, no change to `EvalParams`. Splitting adjudicated games by the score at which they ended, or recomputing the fit on natural games only with more games, would test point 3. Neither was started.

## Files

`2026-12-02-scalar-reversion-triage-data/` holds `EvalDump.java` (the variant evaluator), `triage.py` (analysis, run as `python triage.py analyze <corpus_dir> <D_evals.tsv> <B_evals.tsv> <report.json>`) and `triage-report.json` (every number above, with intervals).
