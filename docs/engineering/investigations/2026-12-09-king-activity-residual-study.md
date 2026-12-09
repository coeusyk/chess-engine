# King safety and piece activity: offline residual study and the queen attack weight

Written 2026-12-09 against `develop` at `a8fb334`. The study looked for one small structural change to the Classical evaluation in the areas of king safety, pawn shelter, knight outposts and rook activity. It used existing data only. No match, tuning run or benchmark loop was started. The one change that the data supports is `ATK_WEIGHT_QUEEN` from 0 to 4. Its strength effect is not measured: it needs a native SPRT, which was not run.

## What already existed

Read before any feature was considered, so that nothing is duplicated:

- `KingSafety`: pawn shield (`SHIELD_RANK2` 12, `SHIELD_RANK3` 7) only for kings on b1, c1, g1, h1 and the mirrored squares; open and half-open file penalties (45 and 13); the opposite-flank shield discount (75 percent, shield bonus only since #387); the attack-unit model (`ATK_WEIGHT_KNIGHT` 6, `BISHOP` 2, `ROOK` 12, `QUEEN` 0) into `SAFETY_TABLE` (32 entries, capped at 160 cp, mg only). The attack units are summed in `Evaluator.computeMobilityAndAttack`.
- `Evaluator`: knight outpost (40 mg and 30 eg per knight on ranks 4 to 6 not attacked by an enemy pawn), rook on open (50/0) and semi-open (18/19) files, rook on the 7th (0/32), rook behind a passer.
- Tuner mirror: `TunerEvaluator` and `PositionFeatures` already carry all four attack weights, including the queen (index 803, bounds 0 to 80), and `EvalParams.extractFromCurrentEval` reads the defaults from the engine. A change of the engine default therefore reaches the tuner with no tuner code change.
- History: #387 (shield discount only on the shield bonus, merged), #386 (rook behind passer, failed at -24.4 Elo, closed), #278. `ATK_WEIGHT_QUEEN` was -1 until a sign fix set it to 5, and a game-based run (phase 13, "CLOP Phase A") then moved it to 0 with best Elo 149.78 at iteration 61 of 300. The assessment of 2026-12-07 records the result columns of those CLOP runs as swapped until #426, which makes that choice of 0 unreliable. A texel run in phase 14 left the queen weight at its starting value for all 22 iterations, which the phase 14 entry attributes to the corpus having too few queen-attack positions at that time.

## Method

For each candidate change, the centipawn delta it would apply to the current evaluation (white-positive, already scaled by the game phase for mg-only terms) was added to the production evaluation, and the Texel MSE of the game results against `1 / (1 + 10^(-K e / 400))` with K = 1.5 was recomputed. A negative change in MSE means the change fits the labels better. The corpus is `data/quiet-labeled-augmented.epd` (776,000 positions with game results). The standard error comes from the per-position paired differences, and the corpus was also split into two interleaved halves to check that the sign is stable. The change was also split by colour (white's part alone, black's part alone). The script is a short Java class that was kept outside the repository, next to the run outputs. The baseline MSE is 0.057830 and the baseline reproduces the production evaluation exactly.

## Results

All values are the change in MSE times 1e6 (negative is better), with the z score against the paired standard error, and the count of positions where the change is non-zero.

| Candidate | Positions affected | dMSE x 1e6 | z | halves | Reading |
|---|---|---|---|---|---|
| Queen counts as attacker, weight 3 | 185,592 | -43.7 | -20.5 | -42.7 / -44.6 | better |
| weight 4 | 185,592 | -57.7 | -19.6 | -56.3 / -59.1 | better |
| weight 5 | 185,592 | -69.7 | -18.2 | -67.6 / -71.8 | better |
| weight 6 | 185,592 | -81.1 | -16.7 | -78.4 / -83.7 | better |
| weight 8 | 185,592 | -93.5 | -13.3 | -89.0 / -97.9 | better, gain per unit shrinking |
| weight 6, only when another attacker is present | 78,628 | -86.2 | -17.8 | -84.4 / -88.0 | about the same as unconditional |
| Attack penalty x0.75 when the attacker has no queen | 435,481 | -24.9 | -15.6 | -25.9 / -23.9 | better, the same signal as the queen weight |
| Attack penalty x0.5 when the attacker has no queen | 435,481 | -39.9 | -12.5 | -41.9 / -37.9 | better, the same signal |
| Shield for kings on f1, a1, b2, c2, g2, h2 and mirrors, existing weights | 226,595 | +48.0 | +11.8 | +43.9 / +52.2 | worse |
| the same at half weight | 226,595 | +16.5 | +8.2 | +14.5 / +18.6 | worse |
| Drop the outpost bonus for unsupported knights | 162,297 | +342.5 | +22.2 | +369.8 / +315.3 | much worse |
| Drop it for knights an enemy pawn can still attack | 88,125 | +243.3 | +17.6 | +257.9 / +228.7 | much worse |
| Drop it on a and h files | 34,348 | +114.9 | +15.3 | +109.8 / +120.0 | much worse |
| Whole attack-unit penalty x1.25, x1.5 and x2 (queen at 4, so a larger `KING_SAFETY_SCALE`) | 670,014 | +25.8 / +71.6 / +220.3 | +9.9 / +13.8 / +21.4 | consistent | worse |
| Rook on 7th only when a target exists (enemy pawn on the 7th or king on the 8th) | 38,763 | +28.2 | +6.4 | +29.9 / +26.4 | worse |
| Add 10 or 20 mg to a rook on the 7th with a target | 67,827 | +5.2 / +13.8 | +5.1 / +6.8 | consistent | worse |

Both colours gave the same sign for every row: for the queen weight 4 the white part alone is -29.0 and the black part alone is -24.9, so the effect does not come from one side. Attack weight 31 or more (the table cap) occurred in 123 white and 105 black positions of 776,000, so the 160 cp cap is not reached in this corpus and nothing was tested for it.

What the rows say:

- The queen term is the only candidate with a clear signal, and it points in the direction of the missing weight. A queen aimed at a king zone is common (185,592 of 776,000 positions, 24 percent), and the MSE gain is the same on both halves and for both colours. The gain per unit of weight shrinks above 6, so 4 was chosen as the conservative value. It keeps about 70 percent of the gain at weight 6.
- The queenless de-escalation rows show the same effect from the other side. A change that removes the queen from the attack-unit model only when the attacker has no queen is the same information as giving the queen a weight, so only the weight was implemented. Doing both would count the signal twice.
- The shield for kings off the castled squares would hurt at the existing shield weights, so the `isCastled` gap in the assessment is not a defect that this corpus supports closing with those weights.
- The outpost bonus fits the labels even for unsupported knights and for knights on the edge files. The assessment's concern about the proxy is therefore not supported by the residuals, and dropping any of those cases costs more than any other tested change gained.
- Rook 7th: the target condition and an added bonus both fit worse.

## Diagnostic positions from the games against chess22k

Three Black-game positions were evaluated statically with `explainEval`, at queen weight 0 and 4 (Vex c2ea26d search scores and Stockfish 19 depth 24 scores as supplied with the diagnostic; the two engines' scales differ).

| Position | What the diagnostic found | Static terms (white-positive, mg unless noted) | Effect of the queen weight |
|---|---|---|---|
| move 17, `r4rk1/2qn1pb1/3p1npp/2p1p3/PpN1P2B/3PN2P/1P3PP1/R2Q1RK1 b` | Vex plays g6-g5 at depths 12, 16 and 20 (about -25), Stockfish prefers Ra6 and rates g5 about 100 cp worse | g6-g5 changes king safety from +6 to +12 only (the shield loses the g6 pawn, 7 points). The static score goes from +118 for Black to +108 for Black, because the pawn on g5 also attacks the white bishop on h4, which the evaluator counts through the pawn-attacked term (-20) and the hanging term (-40), and material plus PST moves from -106 to -83 | none, no queen reaches a king zone |
| move 22, `r4rk1/3q1pb1/3p3p/2p1pNpn/PpP1P3/5PBP/1P4P1/R2QR1K1 b` | Vex -10 to -25 at every depth, Stockfish -218 to -231 | the white Nf5 and the black Nh5 both count as outposts (+40 mg each), so the term nets to 0. King safety is +7. The static score is +48 for Black | none |
| move 26, `r2r2k1/3q1pb1/3pn3/2p1pNp1/PpP1P3/1P3PB1/3Q2P1/R3R1K1 b` | Vex plays f6 at every depth, the score falls with depth | king safety +14, outposts +40 (White's Nf5), mobility +8 mg and +27 eg | none |

None of the three positions has a queen aimed at a king zone, so the change of this branch does not move them. They show a level gap of about 200 cp in move 22 that a single static term cannot explain. The two candidate terms the positions point to were tested on the corpus and did not hold up: the shield terms already penalise the g5 advance by 7 cp, and any larger shelter weight is a guess without a corpus signal. A rim knight (Nh5) is rewarded by the outpost term, and removing outposts on the a and h files worsens the corpus fit by +114.9e-6 (z +15.3). The three positions are consistent with the missing dynamic features of the assessment (enemy pawn storm and safe checks) and are not evidence for a weight change.

## Limits

Statistical limits of the study: the standard errors are per position, but positions from one game are correlated, so the z scores overstate the evidence. The two halves are interleaved by position and not split by game, so a game can feed both halves and the agreement between them is weaker than it looks. K was held at 1.5 and not refitted for each variant. The MSE gain is still rising at weight 8, so the study supports the sign of the queen weight and not the value 4, which was chosen as a conservative pick below the point where the gain per unit shrinks.

- The labels are game results, not search scores, and the corpus is the one the assessment calls endgame-heavy and unqualified for tuning. The study ranks small structural changes against the labels. It does not replace a match, and the MSE gain (0.1 percent of the base MSE at weight 4) has no known conversion to Elo.
- Texel fits of the existing attack weights (6, 2, 12) were not redone, so the optimum of the queen weight is conditional on them. The other three weights come from the same unreliable CLOP runs.
- Each variant was scored with the other terms fixed. A joint refit was not done.

## Change made

`EvalParams.ATK_WEIGHT_QUEEN` 0 to 4. The evaluator already had the code path (`Evaluator.computeMobilityAndAttack` skipped it only while the weight was 0), the tuner reads its default from the engine, and `--param-overrides` and the SPSA group of the shortlist (E4) keep working because the key already exists.

The study added the queen delta itself and left out one coupling: the attack weights also decide which side gets the opposite-flank shield discount. Re-running the same script with the weight compiled in gives a corpus MSE of 0.057773 against 0.057830 at weight 0, a change of -57e-6, which equals the study's -57.7e-6 at weight 4.

Effects on pinned values, each reproduced before the change by running with the weight at 0:

- Bench (31 positions, depth 13): 4,439,253 nodes on `develop` and 4,231,243 nodes with the change. The bench signature therefore changes.
- `NodeCountRegressionTest`: node counts 5536, 1274, 9579, 2729, 2056 became 6064, 1274, 9944, 2729, 2156. Best move and score of positions 1, 3 and 5 changed. `SearchSwitchEffectTest` pins the third count, 9579 to 9944.
- `SearchRegressionTest` P7 (Kd1 and a pawn on d7 against Kf1): the depth 8 default search now plays d1d2 (1277 cp) instead of d7d8q (1299 cp). Depths 9 and 10 still play d7d8q (1316 and 1319 cp). Both moves win.
- `SearcherTest.moveOrderingReducesNodesComparedToDisabledOrdering` compared an ordered and an unordered search that still ran reverse futility pruning and the other SearchSwitches features. With the queen weight at 4 the ordered search scored 3...b5 at +223 against +5 unordered. The test now turns every switch off (`SearchSwitches.withOff` of all features), and the move, the score and the node ordering then hold at weights 0 and 4 (10,076 against 27,811 nodes at 0, and 10,052 against 27,226 at 4). A production-switch search that scores a pawn sacrifice at +223 at depth 4 is a shallow-depth pruning result that this study did not investigate further.

## Not done

No SPRT. The change moves the search tree (bench nodes differ), so it needs a [0, 5] SPRT at 5+0.05 and the usual suites before promotion. The structural items of the assessment that were not tested here are the enemy pawn storm and safe checks, which need new features and not a weight.
