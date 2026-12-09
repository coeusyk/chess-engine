# Vex v0.7.0 parameter quality assessment

Written 2026-12-06 for Phase 23 and revised the same day after the owner's decisions on priorities (section 9). Nothing here changes a parameter, and no tuning run, strength match or reference analysis was started to write it. Every number comes from a file in the repository, from the outputs of earlier runs that are still on disk, from the four manual external games played today, or from the small offline checks described in sections 4.2, 5 and 6. Where I could not find an origin I say so.

The question was whether the production Classical parameters (evaluation and search) are well founded, whether the corrected Texel infrastructure and the existing corpus can be trusted to tune them, and what to do first. The short answers:

1. No evaluation value in v0.7.0 was produced by a tuning run made after the tuner parity fix (#274, 2026-11-25). The candidates that were (B, C and D, 2026-11-29) were screened and never merged.
2. The search constants are mostly hand set. Four recent changes have sound strength evidence (RFP, LMP, quiet history, the stability fix), but in each case what was validated was the feature, and its constants were an untuned start.
3. The corrected Texel infrastructure is sound for what it measures: on every position where mop-up is inactive, the tuner and the production evaluator agree exactly (section 4.2). It is not fully qualified yet, because of three residual items listed there, and because the labels have not been audited (section 4.3).
4. There is no game-outcome tuner in working order. The repo's CLOP script accepts a candidate when its single noisy measurement beats the best so far. A simulation at equal game budgets (section 5) shows that rule returns a vector worse than the baseline in about four runs out of five. Its past outputs, including the king safety weights, are untrusted for that reason as well as the one the Phase 13 notes gave.
5. In all four external losses Vex reports a smaller deficit than its opponent while the opponent's advantage builds (section 6). Three of the losses were king attacks and the fourth, against Stockfish 4 as Black, turned in a rook endgame, so the investigation covers king activity, pawn structure, passed pawns, rook activity and low material search as well as king safety. That is a recurring observation. It is not a confirmed common cause, and the opponents also searched about twice as deep.
6. The offline label and adjudication audit (A0, section 8) has been run. Its answer on the adjudication bias hypothesis is inconclusive: the TEMPO effect lives in adjudicated labels, and the data suggest a termination proximity effect (it is larger in positions close to the end of a game and not detectable 60 or more plies from it), but they do not establish that it is confined to the last 60 plies, because the far from the end cell is too small to exclude a quarter of the overall effect. X1, the consolidated diagnostic of the external losses, was approved and run afterwards (section 8).
7. X1 (34 positions, section 8) found that, of the 12 positions where Stockfish scores the played move well below its best, Vex re-searched keeps the game move at or beyond the game's own depth in 7, moves to Stockfish's move at a deeper iteration in 2, and is undetermined in 3 that hit the cap at a lower depth. It never ends on a third move. The gap to the reference narrows from depth 12 to 16 and is flat after. Search limitation therefore explains at most the 2, so it is not the best supported hypothesis, as I first wrote. An evaluation gap and parameter quality are not separated from unresolved tactics, and X1 has no way to test incorrect pruning. (A first version of this section counted the last line of each capped search as a finished iteration. The engine prints an aborted iteration the same way, so those lines are now excluded; see the correction in section 8.) The next step is the cheap king-safety sensitivity replay (#408, formerly X2), then fail-closed parameter exposure for the search constants (#409, formerly E0). Work is now tracked as named initiatives (Parallax, Gradient, Invariant, Flux, Horizon, Vertex, Equilibrium, Signal, Synapse, Confluence, Crucible); see the decision entry in `dev-entries/phase-23.md`.

## 1. What I read, and what was already settled

I did not repeat research that is recorded. The sources used:

- `docs/architecture/research/2026-12-02-playing-strength-roadmap.md` (sections 2 to 7a), for the Phase 22 plan and its parity finding.
- `docs/engineering/investigations/2026-12-02-scalar-reversion-triage.md` and `2026-12-02-selfplay-corpus-inventory.md`, for the candidate D analysis and the corpus.
- `dev-entries/phase-8.md`, `phase-13.md`, `phase-14.md` and `phase-22.md`, for the history of each value.
- Issues #274 (parity fix, closed), #350 (barrier and L-BFGS fixes, merged) and #354 (open).
- The coverage audit, run provenance and production verification files of the 2026-11-29 candidate runs under `tools/output/classical-strength-2026-11-29/`, and the 2026-11-28 pilot under `tools/output/texel-pilot-2026-11-28/`.
- The tags `cand/classical-2026-11-29-B`, `-C` and `-D`, which are still on the remote.
- `engine-tuner` (`EvalParams`, `GradientDescent`, `TunerMain`, `TunerEvaluator`, `PositionFeatures`) and `tools/clop_tune.ps1`.

A separate read-only pass traced each production value through `git log -S` and the dev entries. Its findings are folded into the tables below. I checked its main claims against the files (the CLOP invalidation notice at `dev-entries/phase-13.md:1425`, the CLOP result files, the candidate status in `phase-22.md`).

## 2. Evidence tiers

Each value gets one tier. A value that was tuned and then changed by hand is placed by what exists now.

| Tier | Meaning |
|---|---|
| S | A recorded SPRT or fixed-count match covers this exact value and the record is sound (native or qualified, threads 1, adequate games, a baseline that differs only in the change). |
| T-pre | Fitted by Texel before the parity fix, so by an evaluator that disagreed with the engine on 308 of 311 positions. |
| T-post | Fitted by Texel after the parity fix. |
| C-inv | Set by a CLOP run that the project itself declared invalid, or chosen as the best single measurement of a noisy run (section 5). |
| U | Backed only by an unsound SPRT (short, two threads, a different baseline jar, or a gain for both +10 and -10 of the same parameter). |
| H | Hand set or arbitrary, no tuning record. |
| I | Inherited from another engine or a convention, not validated here. |

### 2.1 Evaluation scalars

Values are from `EvalParams.java`, `Evaluator.DEFAULT_CONFIG` and `PawnStructure.java` at v0.7.0.

| Parameter | Now | Tier | Note |
|---|---|---|---|
| SHIELD_RANK2 / RANK3 | 12 / 7 | T-pre | Two later refits (18, then 11) both lost short non-inferiority SPRTs, which is weak support for 12 and nothing more. |
| OPEN_FILE / HALF_OPEN_FILE | 45 / 13 | T-pre | Not at a tuner bound. |
| ATK_WEIGHT N / B / R / Q | 6 / 2 / 12 / 0 | C-inv | Bishop, rook and queen came from the invalid CLOP runs. The queen weight is on the tuner's lower bound. The penalty formula changed after they were set (below). Never SPRT-confirmed. |
| KING_SAFETY_SCALE | 100 | H | Pinned by the tuner as an anchor. |
| SAFETY_TABLE (32 entries, cap 160) | see `KingSafety.java` | H | First 18 entries hand built (2026-04-19), 18 to 31 extended by a growth pattern (2026-07-01). The switch from `w*w/4` to the table won at 84 games, which is not a sound record. |
| HANGING_PENALTY | 40 | C-inv | Best iteration of an invalid run. Candidate D wanted 27. |
| PIECE_ATTACKED_BY_PAWN_MG | -20 | H | No tuning record. Candidate D wanted -32. |
| OPPOSITE_FLANK_SHIELD_SCALE | 75 | H | Hand edit. The related change in #387 passed a 1,000 game non-regression screen (+13.9, SE 8.4), which shows it did no harm and nothing more. |
| TEMPO | 17 | C-inv | A CLOP pick kept in a partial revert. Its SPRT was 188 games at +3.7 +/-36.3. The dev entries contradict each other on whether it was Texel or CLOP. D wanted 30, which is the tuner cap. |
| CONTEMPT_THRESHOLD / VALUE | 150 / 50 | H, inert | The UCI `Contempt` option defaults to 0 and each search takes the UCI value. |
| Passed pawn bonuses MG / EG | see file | T-pre | `PASSED_EG[6]` is 129 by hand (the tuner gave 123) to force monotonicity. The MG row is not monotone (0 at rank 3, 10 at rank 6, 52 at rank 7). |
| Bishop pair 29 / 52, rook on 7th 0 / 32 | | T-pre | The only recorded SPRT for these (149 games, +186) is not credible as a measure of a few centipawns. The rook on 7th MG of 0 is a fitted zero. |
| Rook open file 50 / 0, knight outpost 40 / 30 | | T-pre | Fitted while the tuner caps were lower, so they may have been pinned at the old cap. Not refit. |
| Connected, backward, rook behind passer | 9/4, 0/0, 12/4 | T-pre | Backward pawns were fitted before the backward count was fixed, so 0/0 was fit against a wrong feature. Candidate D activated 13/11. |
| Isolated 14 / 7, doubled 0 / 13 | | T-pre | Doubled MG sits on the tuner lower bound. Both are constants in `PawnStructure.java`, so they cannot be overridden at run time. |
| Mobility MG N7 B8 R7 Q2, EG N1 B3 R2 Q6 | | T-pre | Two later refits lost. |
| MOBILITY_BASELINE 4 / 7 / 7 / 14, king zone, castled-shield test, MopUp, TOTAL_PHASE 24 | | H or I | Never tuned. Phase weights are the conventional 1 / 1 / 2 / 4. |
| Material MG 100/391/428/558/1200, EG 89/287/311/555/1040 | | T-pre | The run behind some of these values is not documented. Pawn MG is the scale anchor. |
| Piece-square tables (12 tables) | | T-pre | Group fit of 2026-04-09 on 703,755 positions. The strength check after a convention bug was left at an interim result of 20 games. `PieceSquareTables.java` still says "PeSTO" in its header. Two king entries sit at the tuner bound of 200. |

Three things make this table worse than it looks:

- **The king safety terms were fitted under a formula that no longer exists.** The attacker weights came from the CLOP runs. The penalty formula then changed from `w*w/4` to the table (2026-04-19), and the shelter rule changed again on 2026-12-04 (#387). The weights were not refit under either.
- **The CLOP runs are untrusted in both directions.** The Phase 13 entry says both sides ran the same jar, which gives a flat surface. But the result files do not look flat: the mean Elo over the 300 iterations is +43.9 and +44.4 for the two 64 game runs and +127.5 for the 16 game run. Random candidates should not average above zero against their own defaults, and I do not know why they do. Separately, section 5 shows that taking the best single noisy iteration, which is what the script does, selects noise.
- **PST, material and scalars were never fitted together.** The tables were fit once, then the scalars were changed by CLOP and by hand around them.

### 2.2 Search and time management

The roadmap already covers the sound recent changes. I list only what each one validates.

| Group | Value now | Tier | What the evidence covers |
|---|---|---|---|
| Reverse futility | depth up to 6, margin 80 per ply | S for the feature | 979 games, +51.5 +/-18.0, LLR 2.96. The margin and depth are the roadmap's untuned start. |
| Late move pruning | depth up to 3, counts {2,3,5} and {5,7,11} | S for the feature | 1,567 games, +30.7 (+17.2 to +44.3). Counts are Ethereal's, per a code comment. |
| Quiet history | gravity 16384, bonus min(170*depth - 87, 1500), same size malus | S for the feature, constants H | 2,390 games, +21.3 +/-11.1. The 170 / 87 / 1500 constants have no source I could find. |
| Time stability scale | 1.20 / 0.85 / 0.75, clamp 0.4 to 2.0 | S for the fix | 2,000 game screen, +17.4 (SE 6.2). The scale values were never tuned. |
| Aspiration delta | 25 | U | 120 and 185 game runs against a baseline jar that differed. A Phase 13 run at 783 games kept 50, so the records disagree. |
| Null move depth threshold | 4 | U | Thresholds 2 and 4 both passed at 59 to 100 games on two threads. |
| Null move reduction | 2, or 3 above depth 6 | H | Spec driven, no SPRT. |
| Razoring 300 / 600, futility 150 / 300 | | H | 150 had an indirect test at 992 games (+20.6, H0). |
| LMR divisor 1.7, start at move 4 and depth 3 | | U / H | Divisor 2.0 also passed at the same time. |
| Singular extension | depth 8, 8 per ply, offset -10 | H / U | Offsets -10 (+162) and +10 (+116) both passed, which means the test could not tell them apart. |
| Delta pruning 200, Q-search depth 6, check extension cap 16 | | H | Never tuned. |
| Correction history | size 4096, grain 256, max 32*256 | U | Three results on 20 games each. Defects were found later in #267. |
| Move ordering scores (TT 2,000,000, capture 1,000,000, killers 900,000 / 800,000) | | H | These are ordering tiers and are not worth tuning. |
| Time manager | soft = remaining / clamp(50 - move, 15, 40) + 3/4 increment, hard = min(remaining / 3, 2 * soft), overhead 30 ms | U | The 46 game win in 2026-04 counted 19 time forfeits by the old engine. |

Count of tunable search constants with no sound record of their value: about 25 (every row above except the four feature validations, and those four have untuned constants). This is where the largest unexamined headroom is.

## 3. Constraints that bind tuning

- Tuner bounds (`engine-tuner` `EvalParams`): pawn MG is fixed at 100 as the scale anchor, king material is fixed at 0, KING_SAFETY_SCALE is fixed at 100. Tempo is limited to 5 to 30, hanging penalty to 0 to 100, attacker weights N, B, R to 0 to 60 and Q to 0 to 80. PST entries are limited to +/-200. A parameter with equal bounds is frozen.
- The post-run validator requires material ordering (P <= N <= B < R < Q) and absolute material bounds, and checks convergence and a smoke game.
- Several fitted values sit on a bound (TEMPO at 30 in D, ATK_QUEEN at 0, DOUBLED_MG at 0, two king PST entries at 200). A value on a bound is a constraint result, not an estimate.
- Not exposed to the tuner at all: OPPOSITE_FLANK_SHIELD_SCALE, CONTEMPT, MopUp, SAFETY_TABLE (which exists in three copies, in the engine and twice in the tuner), mobility baselines, phase weights, the king zone and every search constant.
- Run time: `--param-overrides` reads a file once at start up and accepts 27 integer keys (king safety, tempo, contempt and the passed pawn rows). **An unknown key falls through to `default: break` and is silently ignored.** Material, PSTs, mobility, bishop pair, rook terms, pawn structure terms and all search constants cannot be set this way.
- UCI options that exist: Hash, PawnHashSize, MoveOverhead, Threads and Contempt.

## 4. Is the Texel pipeline suitable for the current engine

### 4.1 Infrastructure

What I confirmed from the retained outputs of the 2026-11-29 run (candidate D, L-BFGS on the scalar group, 57 active parameters):

- Train, validation and test were split by exact position and by mirrored twin, with zero overlap on every pair (`overlap_exact` and `overlap_twin` both 0), sizes 1,125,980 / 140,778 / 140,752. The primary corpus hash and the split ids are recorded.
- The coverage audit on the same corpus marks 706 of 832 parameters `ok`, 122 `STARVED` (119 of them PST entries) and 4 `LOCKED`. Of the 52 scalar rows (index 780 and up), 50 are `ok`, one is `STARVED` (PASSED_MG_6) and one is `LOCKED` (KING_SAFETY_SCALE). The least activated `ok` scalar is PIECE_ATK_BY_PAWN_MG at 9,802 positions, and most are in the hundreds of thousands.
- Identifiability looks adequate for the scalars: every conditional Fisher value is positive and between about 1.5e-8 and 2.8e-6. I did not run a collinearity check beyond what the audit reports. The one weak scalar is PASSED_MG_6 (57,136 activations), because rank 6 passers are rare in quiet positions.
- Convergence: 5 L-BFGS iterations, termination `CONVERGED`, validation `PASS`. Final MSE 0.05687844 on train and 0.05683050 on validation, against a baseline of 0.05788015 and 0.05773635.

### 4.2 Residual differences between the objective and the production evaluator

The tuner optimizes a feature objective (`PositionFeatures.eval`, a dot product in doubles). It also has a static integer evaluator (`TunerEvaluator.evaluateStatic`) and can score the compiled production `Evaluator` (`--verify-production-eval`). The question was how far the three still differ now that #274 is fixed. I checked this on the current tree with a scratch probe (not in the repo) over a seeded random sample of 100,000 positions per corpus, and I re-ran the four parity and evaluator test classes (41 tests, all pass).

| Corpus (sample of 100,000) | Mop-up active | Production equals static, non mop-up | Static vs production MSE, all | Static vs production MSE, non mop-up | Feature minus static MSE |
|---|---|---|---|---|---|
| `data/quiet-labeled.epd` (703,755 parsed) | 14.2% (14,185) | 85,815 of 85,815 | +1.26e-5 | exactly 0 | -6e-8 |
| self-play corpus, train (303,332 parsed) | 0.17% (165) | 99,835 of 99,835 | +4.2e-6 | exactly 0 | +3.0e-5 |
| self-play corpus, confirmation (112,136 parsed) | 0.13% (127) | 99,873 of 99,873 | +5.1e-6 | exactly 0 | +2.5e-5 |

What this shows:

- **Exact agreement where it can be exact.** On every position without mop-up the production evaluator and the tuner's integer evaluator return the same number. The earlier parity fix holds on the current tree.
- **R1, mop-up is outside the objective.** The tuner leaves `MopUp` out on purpose, and the parity test skips those positions. Where mop-up is active, production and tuner differ by 49 to 52 cp on average (maximum 96). All of the residual MSE offset comes from these positions. On `quiet-labeled.epd` they are 14.2% of the sample, so the endgame material and piece-square fits on that corpus were made against an objective that is missing about 50 cp on one position in seven. On the self-play corpus they are 0.13% to 0.17% and the effect is negligible. The retained verification files agree: candidates A to D differ from production by a constant +1.32e-5 to +1.35e-5 on the quiet-labeled validation split, so the offset does not distort a ranking of candidates, but it does bias the fitted tables.
- **R2, the feature objective is not the integer evaluator.** On the self-play corpus the feature MSE sits 2.5e-5 to 3.0e-5 above the static MSE, and the per-position scores differ by up to 1 cp for all but 34 to 79 positions per 100,000, with none above 5 cp. That is continuous against integer arithmetic. It is comparable to or larger than most single scalar effects in the candidate D triage (ATK_BISHOP 7.7e-5, ATK_KNIGHT 2.3e-5, and everything else below 1e-5 apart from TEMPO). A claim about one scalar below about 3e-5 cannot rest on the feature objective alone and has to be checked on the production evaluator.
- **R3, rounding on export.** For candidate D the validation MSE of the rounded export is 0.05682922 against 0.05683050 for the continuous vector, which is immaterial.

Conditions before the Texel path is called fully qualified:

1. Either drop mop-up active positions from the objective or add the mop-up score to each position as a fixed offset, and re-run the parity check including those positions.
2. Select candidates on production evaluator MSE (`computeProductionEvaluatorMse`), not on the feature objective.
3. Record a `--verify-production-eval` result against the exact v0.7.0 build in the run's provenance. The probe above covers the current tree but is not a run artifact.
4. The label audit in section 4.3.

Status of these conditions on 2026-12-08 (#411; evidence in `2026-12-08-pawn-structure-parameters.md`):

1. Met. The tuner carries the production mop-up term (frozen at the production material values, see the class comment of `TunerEvaluator`), and the parity check that includes mop-up positions was run on the three corpora above (100,000 position seeded samples, seed 411): 0 of 100,000 differing on `data/quiet-labeled.epd` (14,124 mop-up positions), on the 2026-12-02 self-play train split (150) and on its confirmation split (123), maximum difference 0 cp, static and production MSE equal. The residual that remains for candidates that move piece values is the frozen mop-up material (section 4 of the note), 1.2e-07 to 4.8e-06 in the selection set re-score.
2. Met (2026-12-09, `2026-12-09-texel-production-ranked-selection.md`). The start, every reached checkpoint and the final iterate are scored by the production evaluator with all 832 parameters loaded (`SelectionProtocol.productionMse`), and the lowest production MSE is exported. The tuner's static score is reported beside it for every candidate. The test `theProductionScoreDecidesAndEveryReachedCheckpointIsScored` makes the two rankings disagree and checks that production decides. The two scores agree exactly at the production parameters and differ by the frozen mop-up material for candidates that move endgame material. The fixed mop-up offset stays in the objective by the owner's decision of 2026-12-09.
3. Met for the tree and the published build. `--verify-production-eval` was run with the production `Evaluator` taken from the published `engine-uci-0.7.0.jar` (SHA-256 `6897300de233f46d6f2649a3fa026c01acb443f2265fe8fa31711afa97a4574e`) and with develop and branch builds on the 2026-12-02 train split and on `data/quiet-labeled.epd`: production and static MSE are equal to the eighth decimal in every run, and the three builds give the same numbers. It is stored under `2026-12-08-pawn-structure-parameters-data/verify/`. Recording the result in the provenance of a future tuning run is still a per-run step.
4. Open. The label audit is tracked in the Signal initiative and is not part of #411.

### 4.3 Objective quality: the limiting factor

- A fit to game results is not a measure of strength. D lowered validation MSE by about 0.001 (1.6 percent) and measured +8.7 Elo with a 95 percent interval of -20.8 to +38.3 over 400 games. B measured -3.5. A 400 game screen cannot see a difference of this size, so the experiment cannot say whether lower MSE predicts Elo for these terms.
- The labels come from Vex against Vex games at fast time controls, and both label classes are selected by the engines' own scores. I counted the screen archives: in each 400 game screen 252 to 269 games ended by adjudication with a decisive result (63 to 67 percent), 9 to 16 ended in an adjudicated draw, 101 to 125 were natural draws and only 8 to 15 were natural decisive games. So an adjudicated label means an engine held +4 or more for five moves, and the natural subset is almost all draws.
- That is why the triage saw two scales (K 0.077 for natural results against 1.78 for adjudicated). Neither class is a clean control. The natural class is a draw-heavy selection, and the adjudicated class is, by construction, a set of games the evaluation itself scored as winning.
- I had guessed that TEMPO might work through draw adjudication. The counts do not support that: adjudicated draws are 9, 16 and 15 of 400 games in B, C and D, and 2 to 4 percent of games overall. The remaining hypothesis in the triage, that part of the TEMPO signal is the adjudication rule reacting to the score offset, is about resign adjudication and still untested.
- The corpus describes older engines. It was built from games between pre-v0.7.0 builds, so its positions are not what v0.7.0 search reaches, and the best value of an evaluation weight depends on the search that uses it.
- The corpus is large enough. The limit is the label, not the position count.

### 4.4 Verdict

The Texel pipeline is qualified for evaluator parity on non mop-up positions and not yet for objective quality. Use it for the 768 table entries and, after the audit (A0), for scalars. Do not use it for search constants, because the objective is a static evaluation and a search constant is not in it. Do not treat a Texel fit as strength evidence for any term. A game based check is part of every plan below.

## 5. Optimizer comparison

| Method | In the repo | Strengths | Limits here |
|---|---|---|---|
| Coordinate descent | `CoordinateDescent` | Simple, works on any objective that gives a number. | Slow in 832 dimensions. Only useful for one-off scalar checks. The Phase 13 scalar runs collapsed to their lower bounds (`phase-13.md` line 16), which I did not trace to a specific optimizer. |
| Adam | `GradientDescent` | Cheap per step, handles the 768 PST entries. | Needs a learning rate schedule, and its early runs hit the barrier defect fixed in #350. No regularisation term exists, so starved PST entries are free to drift. |
| Projected L-BFGS | `GradientDescent` | Best choice for the smooth Texel objective. It converged in 5 iterations on the scalar group. | Same label limits. Frozen parameters and bounds are handled by projection. |
| `clop_tune.ps1` | `tools/clop_tune.ps1` | Game based, the game loop, openings and PGN archive already exist. | Despite the name it is not CLOP. It samples around the current best vector and keeps a candidate if its one noisy measurement beats the best measurement so far. |
| CLOP (Coulom) | none | Fits a regression to all samples, so noise is averaged, and reports a confidence region. | Quadratic regression needs on the order of dimension squared samples, so it suits about six parameters, not twelve or more. |
| SPSA | none | Two evaluations per step whatever the dimension, tolerant of noise, handles integer parameters by rounding, can reach search constants. | A local method. It needs the tooling in section 8 (E0). |

### 5.1 What the existing script does, in numbers

At 16 games per iteration the standard deviation of one measurement is about 71 Elo, and at 64 games about 36 Elo (about 285 Elo per square root of a game, from a 33 percent draw rate as in the RFP SPRT). The script takes the best of 300 such measurements. The maximum of 300 draws from a distribution with standard deviation 36 is about 100 Elo above the mean by chance alone, so a 'best iteration' is mostly noise. The ATK_WEIGHT_QUEEN value of 0 was the best single iteration of a 64 game run.

I simulated this to see how bad it is (scratch script, pure Python, not in the repo). The model is a 12 parameter response with 30 Elo of headroom, Elo falling quadratically away from the optimum, measurement noise as above, and equal total game budgets for every method. The SPSA settings were picked as the best of 16 on the same model, so its figures are optimistic, and the regression method was not tuned.

| Curvature | Budget | Existing script, 16 games per sample | Existing script, 64 games per sample | Diagonal quadratic regression, 16 games | SPSA |
|---|---|---|---|---|---|
| spread evenly | 4,800 games | -11.9 Elo, worse than baseline in 82% of runs | -7.9, 80% | +4.2, 13% | +5.9, 18% |
| spread evenly | 24,000 games | -11.8, 83% | -6.8, 77% | +13.4, 0% | +14.9, 0% |
| three parameters carry 90% | 4,800 games | 0.0, 48% | +5.0, 32% | +14.1, 2% | +19.5, 0% |
| three parameters carry 90% | 24,000 games | +2.9, 37% | +11.5, 12% | +24.1, 0% | +24.7, 0% |

(Mean final gain over 60 runs per cell, and the share of runs whose final vector is worse than the baseline.)

Limits of this check: the response is a perfect quadratic, the noise is known, the 30 Elo of headroom is an assumption, and real parameters interact. What it does show is robust to those: selecting the best single noisy measurement can return a vector worse than the starting point, and any scheme that averages over samples does not. It also shows that how much a game based tuner can gain depends strongly on how concentrated the curvature is, which nobody knows yet.

### 5.2 Is a new optimizer needed

Not as new infrastructure. The expensive parts (cutechess launch, paired openings, pinned jars, result validation, PGN archive) exist in `tools/sprt_linux.py` and `tools/clop_tune.ps1`. What has to change is the update rule: replace "keep the best measurement" with an estimator that averages. Two candidates fit that:

- A repaired version of the existing loop that fits a regression to all samples (CLOP style). It is the smaller change and works for groups of about six parameters.
- SPSA, about a hundred lines on the same loop. It scales to the 12 to 13 parameter groups planned here.

The groups in section 7 have 12 to 13 parameters each, which favours SPSA. The decision is not final: both can be run on the same synthetic objective in a few seconds (no games) before any is built, and the harness qualification (#410, formerly E1) runs only the one that is picked.

## 6. External games as diagnostic evidence

Five manual games against unrestricted opponents (Vex played the White pieces in three of them) are saved in the play folder and processed with the light pipeline (`tools/output/pgn-pipeline-2026-12-06/manual-external-games/`, local). All five replay legally and none is quarantined. The sign check agrees on 240 of 240 strong plies. The files were copied by hand, so the provenance of each file is unrecorded; the checks above are internal only.

I added one figure to the pipeline summary because it was not extracted anywhere: when the opponent's own score is at least +1.0, how much less deficit Vex reports than the opponent's score implies (`deficit_underreport`: Vex's score plus the opponent's score for the same position one move apart, positive meaning a smaller reported deficit), with both search depths alongside.

| Game | Result, time control | Opponent first at +1.0, Vex then showed | Opponent first at +2.0, Vex then showed | Pairs (opponent at +1.0 or more) | Gap: mean / median, share of pairs at 1.0 or more | Mean depth, Vex / opponent |
|---|---|---|---|---|---|---|
| 1712 White vs chess22k | draw, 10+5 | never | never | 0 | none | |
| 1750 Black vs chess22k (Lolli, C57) | loss, 3+2 | move 6: -0.07 (opponent +1.03, depth 16 / 25) | move 9: -0.61 (+2.86) | 41 | +3.50 / +1.63, 85% | 17.3 / 28.0 |
| 1807 White vs chess22k | loss, 3+2 | move 26: -0.24 (+1.34, depth 18 / 28) | move 29: -0.42 (+2.37) | 26 | +6.29 / +2.62, 96% | 17.0 / 27.4 |
| 1826 White vs Stockfish 4 | loss, 15 s per move | move 11: -0.48 (+1.09, depth 21 / 27) | move 18: -0.48 (+2.26) | 28 | +4.10 / +2.02, 86% | 17.4 / 27.1 |
| 1849 Black vs Stockfish 4 (Ruy Lopez exchange, rook endgame) | loss, 15 s per move, mated on move 73 | move 29: -0.73 (+1.29, depth 23 / 35) | move 41: -0.85 (+3.05, depth 22 / 33) | 22 | +9.76 / +1.65, 59% | 22.1 / 34.1 |

The gap columns come from the pipeline output (pairs with a mate range score are dropped, because chess22k prints a mate as a score such as +327.26). The mean is pulled up by the late, lopsided stretch of each game, where the opponent shows +10 or more, so the median and the first-crossing columns say more about the developing attack than the mean does. The two columns on the left are readings of the game score sequence.

In the draw the opponent never reached +1.0, so there is nothing to compare. In the first three losses Vex showed a deficit under 0.7 pawns when the opponent first showed one or two pawns, and over the whole stretch the median gap was 1.6 to 2.6 pawns. The fifth game differs in kind. Stockfish 4 showed +0.6 to +1.0 against Vex's -0.2 to -0.3 on every move from 20 to 28, in a position that stayed level in material, and the gap in the pairs where Stockfish was ahead by a pawn or more is smaller (median +1.65, 59% of pairs at 1.0 or more, against 85% to 96% in the others). Its mean of +9.76 comes from the last stretch of the game, where Stockfish shows +6 to +10. Vex's own evaluation did move with the position: -0.55 to -0.91 over moves 36 to 41 and -1.87 to -2.9 afterwards. Different engines print different score scales, so a constant offset of a few tenths between two engines is not evidence of an evaluation defect, and I do not read the early gap as one. This is a recurring observation. It is not a confirmed common cause, for three reasons: it is four games, the opponents searched to depth 27 to 28 on average in these pairs against Vex's 17 so a deeper search can see an attack earlier with no difference in evaluation, and Stockfish 4 and chess22k are different engines.

### 6.1 Static evaluation at the critical positions

For the five Lolli positions and every Stockfish 4 position from move 7 to move 24 (23 positions, Vex to move; the key ones are in section 6.2) I read Vex's static evaluation, with no search, and moved one king safety parameter at a time (scratch probe, not in the repo). The static value is positive for Vex at most of them, up to +1.38 pawns in the Stockfish 4 game (move 23) and +2.74 for Black in the Lolli game at move 9 (a piece up for pawns), while Vex's search score at the same moment was -1.4 and -0.6 and the opponents showed -3.2 and -2.9 for Vex. So search recovers part of the difference and the opponent's deeper search recovers more.

Changing one king safety parameter moves the static evaluation of these positions by at most this much (centipawns): attack weights all doubled 65, attack weights back to the pre-CLOP 6/5/5/6 62, attack weight queen 6 37, king safety scale 200 38, shelter terms doubled 33, open file penalties doubled 13, opposite flank scale 100 9, hanging penalty doubled 40, pawn attacked penalty 0. Most positions move by far less. None of these gets near the 2 to 4 pawn difference between Vex's static value and the opponent's deep score. Two readings fit and the data do not separate them: the gap lies in search (depth, pruning, extensions in positions with a developing attack), or in an evaluation term that none of these parameters expresses. This is why section 7 investigates the mechanism before it tunes king safety.

### 6.2 Critical positions

Positions before Vex's move, with Vex's reported score and depth, the opponent's reply score and depth, and the full FEN. The games are in the play folder, so each position is reproducible from the PGN.

Lolli game (Vex Black, 3+2). The move numbers are those of the request.

| Move | Position (FEN) | Vex | Opponent reply | Depths |
|---|---|---|---|---|
| 5...Nxd5 | `r1bqkb1r/ppp2ppp/2n2n2/3Pp1N1/2B5/8/PPPP1PPP/RNBQK2R b KQkq - 0 5` | +0.00 | 6.d4 +0.66 | 18 / 26 |
| 6...h6 | `r1bqkb1r/ppp2ppp/2n5/3np1N1/2BP4/8/PPP2PPP/RNBQK2R b KQkq d3 0 6` | -0.07 | 7.Nxf7 +1.03 | 16 / 25 |
| 7...Kxf7 | `r1bqkb1r/ppp2Np1/2n4p/3np3/2BP4/8/PPP2PPP/RNBQK2R b KQkq - 0 7` | -0.03 | 8.Qf3+ +1.37 | 16 / 26 |
| 9...Nb4 | `r1bq1b1r/ppp3p1/2n1k2p/3np3/2BP4/2N2Q2/PPP2PPP/R1B1K2R b KQ - 3 9` | -0.61 | 10.Qe4 +2.86 | 17 / 25 |
| 10...c6 | `r1bq1b1r/ppp3p1/4k2p/3np3/1nBPQ3/2N5/PPP2PPP/R1B1K2R b KQ - 5 10` | -1.65 | 11.a3 +2.78 | 15 / 25 |

Stockfish 4 game (Vex White, French Classical, queenside castling on move 10, then a queenside pawn advance and an attack). Scores are from Vex's point of view for the first and from the opponent's for the second, as printed in the PGN.

| Move | Position (FEN) | Vex | Opponent reply | Depths | Note |
|---|---|---|---|---|---|
| 7.Qe2 | `rnb1k2r/pppnqppp/4p3/3pP3/3P4/2N5/PPP2PPP/R2QKBNR w KQkq - 0 7` | -0.15 | O-O +0.22 | 20 / 28 | first reported deficit |
| 10.O-O-O | `rnb2rk1/pp1n1ppp/4p3/2qpP3/8/2N2N2/PPP1QPPP/R3KB1R w KQ - 0 10` | -0.32 | a6 +0.50 | 21 / 29 | queenside castling |
| 11.g3 | `rnb2rk1/1p1n1ppp/p3p3/2qpP3/8/2N2N2/PPP1QPPP/2KR1B1R w - - 0 11` | -0.48 | Qc7 +1.09 | 21 / 27 | opponent first at +1.0 |
| 14.a3 | `r1b2rk1/2qn1ppp/p1n1p3/1p1pP3/8/2N2NP1/PPP1QPBP/2KRR3 w - b6 0 14` | -0.29 | Rb8 +1.63 | 20 / 26 | pawn cover changes |
| 15.Kb1 | `1rb2rk1/2qn1ppp/p1n1p3/1p1pP3/8/P1N2NP1/1PP1QPBP/2KRR3 w - - 1 15` | -0.70 | b4 +1.91 | 19 / 30 | |
| 16.axb4 | `1rb2rk1/2qn1ppp/p1n1p3/3pP3/1p6/P1N2NP1/1PP1QPBP/1K1RR3 w - - 0 16` | -0.98 | Nxb4 +1.73 | 19 / 29 | a file opens |
| 18.Rf4 | `1rb2rk1/2qn1ppp/p1n1p3/3pP3/3R4/2N2NP1/1PP1QPBP/1K2R3 w - - 2 18` | -0.48 | Na5 +2.26 | 18 / 26 | opponent first at +2.0 |
| 21.b3 | `1r3rk1/1bqn1ppp/p3p3/3pP3/2n3R1/2N2NP1/1PP1QPBP/2K1R3 w - - 8 21` | -1.01 | Na5 +2.60 | 17 / 29 | pawn cover changes |
| 22.Kb2 | `1r3rk1/1bqn1ppp/p3p3/n2pP3/6R1/1PN2NP1/2P1QPBP/2K1R3 w - - 1 22` | -1.36 | Rfc8 +3.39 | 17 / 24 | |
| 24.Rf4 | `1rr3k1/2qn1ppp/p1b1p3/n2pP3/6R1/1P3NP1/NKP1QPBP/4R3 w - - 5 24` | -1.49 | Nc4+ +4.00 | 16 / 26 | |

Vex's own score slides from -0.32 at move 10 to -1.49 at move 24 with no single large drop, while the opponent's rises from +0.50 to +4.00. Vex's move choices in this stretch include a rook lift (Rd4, Rf4, Rg4, Rf4 on moves 17 to 24) while the queenside pawn storm continues. I draw no conclusion about those moves from the text.

### 6.3 The fifth game: Stockfish 4 as White, Vex as Black, a rook endgame

The fifth game (saved as `1849_black_classical.txt`, mated on move 73, 15 seconds per move) went wrong somewhere else. Vex was never in a king attack. It traded into a rook endgame with seven pawns each (29...Bxe3 30.Kxe3, 18 pieces left) and lost it. Positions with the full move history for Vex's moves 29 and 39 to 43 are in `2026-12-06-v070-parameter-quality-assessment-data/stockfish4-black-rook-endgame-positions.tsv` (the data file was checked: each history replays to its FEN and matches the replayed game).

| Move | Vex search | Stockfish 4 (its previous move) | Vex static, no search | What the position shows |
|---|---|---|---|---|
| 29...Bxe3 | -0.73, depth 23 | +1.29, depth 35 (29.Ne3) | +0.09 | the trade into the endgame; Black's kingside pawns stand on g5 and h4 |
| 39...Rg8 | -0.91, depth 24 | +1.09, depth 35 (39.Kg4) | +0.34 | White king on g4 and rook on the a file, Black king on c5 |
| 40...g4 | -0.82, depth 23 | +1.91, depth 34 (40.Kf5) | -0.31 | White king on f5, the g5 pawn attacked |
| 41...Rg5+ | -0.85, depth 22 | +3.05, depth 33 (41.hxg4) | -1.05 | a pawn down, White king on f5 |
| 42...Rxg4 | -1.87, depth 21 | +5.67, depth 31 (42.Kxf6) | -2.32 | White king has taken the f6 pawn |
| 43...Rg5+ | -2.06, depth 20 | +5.91, depth 31 (43.Kxe5) | -1.60 | White king has taken the e5 pawn |

What I can say from the text and from the evaluator's own breakdown, without a search:

- **The score gap before move 41 is small and steady.** Stockfish 4 showed +0.6 to +1.0 for nine moves before the trade and Vex -0.2 to -0.3. A constant offset like that can come from the two engines' score scales, and I do not treat it as a defect. What changed was the position: Vex's own score fell from -0.55 to -0.91 over moves 36 to 41 and to -1.87 at move 42. Vex was never time pressed (mean 13.3 s of the 15 s per move).
- **King activity, source inspection completed.** I read `MopUp.java`, the king tables in `PieceSquareTables.java`, `PawnStructure.java` and every king reference in `Evaluator.java` and `KingSafety.java`. What the evaluator does with a king in an endgame:
  - *King piece-square table (`EG_KING`).* A static table, centre high (+37 to +53 on the four centre squares) and corners and edges low (-71 to -81 in three corners). It is not mirror symmetric: the average gap between a square and its mirror across the board is 21.5 cp (largest 86), so the table prefers some files to their mirror. It was fitted by Texel (tier T-pre in section 2) and has a number of starved entries.
  - *`MopUp`.* Applies only when the phase is 8 of 24 or lower, the material difference is 400 cp or more, and the stronger side has a piece besides pawns. It pushes the weaker king to the edge and brings the kings together. It never applies in a level rook endgame, so it is silent in this game.
  - *Passed pawns.* `PawnStructure` takes only the two pawn bitboards and gives a bonus by rank. Nothing refers to either king. The rook behind a passed pawn term takes rooks and pawns only.
  - *Mobility and attack counting.* Counts knights, bishops, rooks and queens. The king is used only to define the enemy king zone for attack weights.
  - *King safety.* Pawn shield, open files and the attack table, all middlegame terms, scaled to almost nothing at phase 4 of 24.
  - *Hanging pieces.* Excludes kings by construction.
  - *Search side.* Not part of this inspection.

  So in the evaluator a king's activity is a static centralization table and nothing else: no term depends on where a king stands relative to the pawns, to a passed pawn, or to the enemy king, and no opposition or tempo count exists. I read this as a description of the current design, not as a defect: whether the absence costs anything is what X1d tests. Engines commonly add king to pawn terms, but that is a comparison with other engines and not evidence about Vex. At move 39 the evaluator scored the position +0.34 for Black (white king on g4, Black king on c5, Black to move), and the search then put it at -0.91. The White king then walked f5, f6, e5 and took two pawns.
- **Rook activity.** The rook on an open file term is +50 in the middlegame and 0 in the endgame, and at phase 4 of 24 it adds about 8 cp. White's rook went a7, a5, a7, a6, a2 behind the Black queenside pawns. Vex's rook shuffled between b8 and f8. The text gives no way to say whether that was passive, so I list it as something to examine.
- **Pawn structure and passed pawns.** The breakdown shows no passed pawns for either side until the pawns started falling (all the passed pawn terms are 0 at move 39 and 40), and the structure terms are about equal. The kingside pawns were advanced to g5 and h4 on moves 23 to 26 while the king stayed on the queenside. Whether that created the weakness the White king used is a question for a search comparison, not for the text.
- **Low material search.** The PGN carries no node counts, so I cannot say whether Vex searched the endgame inefficiently. At depth 20 to 26 against Stockfish's 31 to 43 the ratio is about 1.5 to 1.6, close to the ratio in the other games, so the depth gap alone does not single out this game. Measuring nodes per second and nodes to a fixed depth on these positions needs a compute window.

This game is therefore a different kind of evidence from the other three, and the plan below treats it as such rather than folding it into the king safety question.

## 7. Priority order (revised)

The owner's decisions are to audit the labels before any new tuning, to put the external losses and the historically untrusted king safety parameters first, and not to commit to a large SPSA run until the harness and the priorities are justified.

| Order | Work | Why | Needs |
|---|---|---|---|
| 1 | A0, label and adjudication audit (done, inconclusive) | The Texel scalar evidence rests on labels that are selected by the engines' own scores (4.3). It tested one hypothesis and did not settle it. | Offline only |
| 2 | X1, controlled investigation of the external losses | A recurring observation with no identified mechanism. It decides whether king safety is the right target at all. | Done 2026-12-06 (external-loss diagnostic replay, historically X1, results in section 8). The king-safety sensitivity replay (#408, formerly X2) is the cheap follow-up and needs a compute window |
| 3 | King safety group (about 12 to 13 parameters) | Set by invalid runs under an obsolete formula, and every key is already overridable. Tune only if the diagnostic replay and the sensitivity replay (#408) point at evaluation. | Fail-closed exposure (#409, formerly E0), harness qualification (#410, formerly E1), then a sized run |
| 4 | Search pruning and reductions (about 12) | About 25 constants with no sound record, and the two sound recent gains came from such features. | Fail-closed exposure for these keys (#409), pruning ablation (#412), harness qualification (#410), then a sized run |
| 5 | TEMPO and the phase scalars | Depends on A0. | A0 |
| 6 | Material and PST by Texel | Only tool that reaches 768 entries. Needs the mop-up fix, audited labels and a regularisation term toward the current tables (119 starved entries). | A0, 4.2 conditions |
| 7 | Time management | Needs longer games. | Later |

Ordering tiers, killer scores and the contempt values are not worth tuning. Contempt is inert at the default.

## 8. Experimental plan

Nothing below is approved. Every stage that plays games or runs a search needs a compute window agreed with the owner, because the owner plays manual games on this host, only one match may run at a time, and the resource gates (CPU, free memory) apply.

### A0. Label and adjudication audit (offline, no games), run 2026-12-06

Question: is the evidence that TEMPO (and the other scalar changes in candidate D) cost fit real, or is it produced by how the labels were made.

Method, reusing `2026-12-02-scalar-reversion-triage-data/` (`EvalDump.java`, `triage.py`) and the per-position provenance of the self-play corpus (`natural_count`, `adjudicated_count`, game ids):

1. Split the validation and test positions (76,673) into four label classes: natural draw, natural decisive, adjudicated resign, adjudicated draw. Refit K per class and report the MSE difference between D, A and the rev3 variant (TEMPO, HANGING, PIECE_ATTACKED_BY_PAWN reverted) per class, with the game clustered bootstrap the triage used.
2. Within the adjudicated resign class, stratify the position by distance to the end of its game and by the size of the static evaluation. If the TEMPO effect sits in positions near the adjudication point or at large evaluations, it follows the adjudication rule. If it is spread over early, balanced positions, the rule is not the explanation.
3. Count how many positions in each class fall in the 8-ply window before a resign adjudication, to size the circularity.

Cost: static evaluation of 76,673 positions under a few variants and a bootstrap of 2,000 resamples. No search and no games. I expect minutes on one core and will report the measured time.

**Preregistration, written before the run on 2026-12-06 (approved by the owner with a refined reading).**

What the experiment can and cannot settle. It tests one hypothesis: that the TEMPO effect seen in the triage is produced by the resign adjudication rule reacting to the score offset. If the effect persists in early, balanced positions, far from any adjudication point, that hypothesis is not supported. It does not independently qualify any other scalar's Texel fit, and it does not qualify the Texel path. An inconclusive outcome is allowed and will be reported as inconclusive.

Deviation from the triage, stated up front. The triage ran candidate D's jar. I use the v0.7.0 production evaluator and move only TEMPO, 17 against 30 (D's value). TEMPO is added to the side to move's score, so this is a shift of 13 cp for the side to move, white point of view. As a check, the same pass over all positions and over the natural and adjudicated classes is compared with the triage's figures (+0.000901 for the single TEMPO reversion on all positions, about +0.0000085 on natural ones). If the calibration differs by more than a factor of two, the base evaluator matters and the result is reported with that caveat.

Statistic. MSE of the sigmoid fit with K refit per variant inside each stratum (the triage's method), reported as the difference MSE(TEMPO 30) minus MSE(TEMPO 17); positive means 30 is worse. 95% interval from a game clustered bootstrap, 2,000 resamples, seed 22, the first game of each position as the cluster. Each stratum is reported with its position count and cluster count.

Strata, fixed now, with |e| the absolute static evaluation at TEMPO 17, white point of view, and ply the plies played before the position:

| Stratum | Definition | Applies to |
|---|---|---|
| all | every position | the calibration |
| natural, adjudicated | by the label class in the provenance | the calibration |
| E1 early balanced | ply 59 or lower (move 30 or earlier) and |e| below 100 cp | all sources |
| E2 far from the end, balanced | at least 60 plies to the end of the game and |e| below 100 cp | sources whose PGN is on this host (mate-tt and phase21-stage6, about 70% of positions) |
| L1 near the adjudication score | |e| at or above 300 cp | all sources |
| L2 late | at most 20 plies to the end of the game | sources with a PGN on this host |

Each position stratum is reported for natural labels, adjudicated labels and both together. The primary cells are E1 and E2 with adjudicated labels.

Decision rule. Let D_all be the point estimate on all positions. For a primary cell: the effect **persists** if its interval excludes zero on the same side as D_all; it is **absent** if the interval includes zero and its upper end, on the D_all side, is at most a quarter of D_all, so a quarter of the overall effect can be excluded; otherwise the result is **inconclusive**. A persisting effect counts against the adjudication-bias hypothesis only. An absent effect supports it and means adjudicated labels are not used to fit or rank scalars, and the Texel plan for scalars waits for a label source that does not depend on the engines' scores (for example fixed depth reference scores, which are expensive and need approval). Either way no parameter changes.

Budget. One core, lowest priority, no search and no games. I expect a few minutes of wall time, will record the measured time, and will stop and report if it passes 30 minutes.

**Result.** Measured cost: 1.2 s to evaluate the 76,673 positions at both TEMPO values and 18.5 s for the audit itself, one core, lowest priority. The script is `2026-12-02-scalar-reversion-triage-data/a0_label_audit.py` and its full output is `a0-report.json` in the same folder, with the input hashes. Game lengths came from the two source PGNs that are on this host (53,540 positions, 70%), and every one of those positions is consistent with its game's `PlyCount`.

Calibration passed. On all positions the TEMPO effect is +0.000888 (the triage found +0.000901), and on natural labels +0.0000083 (the triage +0.0000085), so using the production evaluator in place of candidate D's jar does not change what is measured.

Difference in MSE, TEMPO 30 minus TEMPO 17, positive meaning 30 is worse, with the game clustered 95% interval:

| Cell | Positions | Games | Difference | 95% interval | Verdict by the rule |
|---|---|---|---|---|---|
| all positions | 76,673 | 7,364 | +0.000888 | +0.000685 to +0.001094 | reference |
| all, natural labels | 28,590 | 2,714 | +0.0000083 | -0.0000005 to +0.0000179 | |
| all, adjudicated labels | 48,055 | 4,649 | +0.001716 | +0.001284 to +0.002129 | |
| E1 early balanced, adjudicated | 26,187 | 4,375 | +0.001573 | +0.000969 to +0.002176 | persists |
| E1, natural | 17,618 | 2,646 | +0.0000063 | -0.0000012 to +0.0000141 | |
| E2 far from the end, balanced, adjudicated | 10,471 | 1,938 | +0.000081 | -0.000595 to +0.000715 | inconclusive |
| E2, natural | 7,456 | 1,251 | +0.0000103 | +0.0000018 to +0.0000191 | |
| L1 evaluation of 300 cp or more, adjudicated | 2,813 | 1,219 | -0.0000025 | -0.0000465 to +0.0000452 | |
| L1, natural | 300 | 128 | -0.000125 | -0.000400 to +0.000060 | |
| L2 last 20 plies, adjudicated | 4,498 | 1,597 | +0.000912 | -0.000084 to +0.001848 | |
| L2, natural | 2,936 | 859 | +0.0000190 | -0.0000161 to +0.0000586 | |

A quarter of the overall effect is 0.000222, and the upper end of the E2 interval is 0.000715, so E2 cannot exclude a persisting effect of up to about 80% of the overall size.

Post hoc cuts, chosen after seeing E1 and E2 disagree and therefore not part of the decision: inside E1 with adjudicated labels, positions at least 60 plies from the end of the game (9,734) show -0.0000123 (-0.000678 to +0.000659), while positions under 60 plies from the end (8,164) show +0.004170 (+0.002867 to +0.005610). The E1 effect is positive in all five source files (from +0.00064 to +0.00399, two of them with intervals that include zero), and the sources without a PGN on this host give +0.001804 (n = 8,289) against +0.001470 for the ones with one (n = 17,898). The side to move scored 0.4867 in E1 with adjudicated labels (26,187 positions) and 0.4973 with natural labels, and in E2 0.511 with adjudicated labels and 0.4951 with natural ones, each from its own point of view.

What this does and does not show:

- **The adjudication bias hypothesis is not settled.** By the preregistered rule E1 persists and E2 is inconclusive. E1 is defined by the ply from the start of the game, so it also contains many positions close to the end of a short game, and the post hoc cut shows the E1 effect sits there, not in early positions that are far from the end. The cell that does test distance from the end, E2, shows a point estimate near zero but with an interval too wide to exclude a quarter of the effect. The honest summary is inconclusive.
- **What is established.** The TEMPO effect belongs to adjudicated labels: with natural labels the difference is at most about 0.00002 wherever the interval is tight (all, E1, E2, L2), against +0.0017 for adjudicated labels overall. It is not found at large evaluations, where the rule would be reading the score (L1, interval within +/-0.00005). It is larger close to the end of a game, which suggests a termination proximity effect. The data do not establish that it is limited to the last 60 plies: the far from the end cell cannot exclude a quarter of the overall effect.
- **A confound I cannot remove here.** Positions near the end of a game have labels that are nearly decided, so the same 13 cp shift moves their MSE more than it moves a position that is 100 plies from a draw-ish outcome. Concentration near the end can come from that sensitivity as well as from selection. Telling the two apart needs labels that do not depend on how the game ended, which is the fixed depth reference score option and is not approved.
- **What it does not show.** One scalar, one corpus. It says nothing about the other scalars of candidate D, and it does not qualify the Texel path or the corpus as a whole. No parameter changed, and the earlier decision stands that Texel fits must be checked in games.

### X1. Controlled investigation of the external losses

Offline, done: the pipeline figure (6), the static evaluation sensitivity (6.1), the critical position lists (6.2 and, for the rook endgame, 6.3 and its data file).

Next, each step needs a compute window:

- X1a. Vex fixed depth replays of the 29 critical positions (the 23 attack positions and the six rook endgame positions of 6.3) at depths 12, 16, 20, 24 and 28, one thread, Hash 64 MB. Question: does Vex's score move toward the opponent's as depth grows (the gap is search depth) or stay at about the same distance at depth 24 to 28 (the gap is evaluation)? Cost estimate: a few minutes per position at the deepest setting, to be measured on the first position before the rest are run.
- X1b. Pinned Stockfish reference scores of the same positions at one fixed depth, so that the comparison does not depend on which engine the opponent was. Cost to be measured on one position first.
- X1c. If X1a shows the gap shrinking with depth, ask which of the search features that reduce or cut moves is involved by comparing node counts and scores at fixed depth with and without each (needs the E0 style switches for RFP, LMR and null move, only for those). If it stays, look at the evaluation terms that are not king safety weights (mobility, pawn storm, piece placement), again descriptively.

- X1d. The rook endgame needs its own questions, because it is not a king attack. On the six positions of 6.3, in the same compute window: (i) nodes per second and nodes to a fixed depth at low material against the same measures on middlegame positions of similar depth, to see whether the endgame search is less efficient than the middlegame one, which the PGN cannot show; (ii) the moves Vex and the pinned Stockfish choose at each position and the line they expect, to see whether Vex's 40...g4 and the rook moves differ from the reference choice or only from Stockfish 4's score; (iii) the static breakdown of the position after each move of the best line, to read which evaluation terms (king activity, passed pawns, rook activity, pawn structure) move across the line. The evaluator already has `explainEval`, so (iii) needs no new code.
- Different engines print different score scales. A constant gap in a quiet position is not treated as evidence of an evaluation defect in any of these, and a finding needs the pinned reference or the depth sweep to agree with it.

Decision rule: X1a, X1b, X1c and X1d decide whether the next experiment is a search parameter run (section 7 row 4), a king safety run (row 3), or a new evaluation feature, which is outside this plan and would be a separate decision. No opening specific rule, no retuning toward these games, no opening book.

### X1 as one workload, and the recommended next experiment

A0 is done and inconclusive, so the next executable experiment is X1, run as a single consolidated workload over 29 positions with Vex to move: the five Lolli positions (moves 5, 6, 7, 9, 10 of the Black game), the 18 positions of the Stockfish 4 attack game (every Vex move from 7 to 24), and the six rook endgame positions (moves 29 and 39 to 43). It needs a compute window that you approve, because it measures time and nodes and the host also runs your manual games.

| Step | What runs | Searches | Cost bound |
|---|---|---|---|
| X1a | Vex v0.7.0, one thread, 64 MB, fixed depth 12, 16, 20, 24 and 28 on every position, recording score, best move, principal variation, nodes and time | 29 x 5 = 145 | A cap of 180 s of wall time per search, so a hard worst case of 7.25 h that I do not expect. My estimate is under an hour, from depth 24 to 26 being reached in 13 to 15 s in the played games. I will replace it with a measured figure from the first position. |
| X1b | Pinned Stockfish 19 (`stockfish-19` in `tools/external-engines.json`, hash checked), one thread, 64 MB, one fixed depth (24), score, best move and principal variation | 29 | A cap of 60 s per search. Cost to be measured on the first position. |
| X1d (i) | Nodes per second and nodes to a fixed depth, read from the X1a records, for the six endgame positions against six middlegame positions of similar depth | 0 extra | none |
| X1d (ii) | Vex and Stockfish moves and lines compared, read from X1a and X1b | 0 extra | none |
| X1d (iii) | `explainEval` on the position after each move of the best lines, static, no search | 0 searches | seconds |

Stop rules: the first position runs through every depth before anything else starts, and if it takes more than 10 minutes in total I stop and report. One search at a time, no Cute Chess running, CPU and free memory gates checked before the start and recorded with the result, and a stop on any gate failure. The outputs go to a new folder under `tools/output/` and are not committed. The decision rule is the one under X1 above, and nothing is tuned or changed.

### X1 results (run 2026-12-06)

X1 ran as approved, on 34 positions: the 29 above plus five from the third chess22k game (moves 26, 29, 32, 35 and 37, the representative selection asked for). Every position has its complete history from the start position. The driver is `x1_probe.py`, with `x1_positions.py`, `x1_summarize.py` and `x1_report.py`, all in the data folder next to this note. The position list and the structured summary are committed in `x1/` in that folder, together with `x1/MANIFEST.md`, which gives the hashes of everything and the location of the raw records. The raw records (`x1-results.jsonl`, `x1-run.log`) stay local in `tools/output/x1-2026-12-06/`, because the records file is close to a megabyte.

**Correction (made during review, before this was merged).** The first version of this section treated the last iteration line of every capped search as a finished iteration. Vex prints an iteration that the stop request aborted as an ordinary `info depth N` line (`Searcher.java` calls the listener with the iteration marked aborted, and `UciApplication.printInfoLine` drops that mark). The last line of a capped record is stamped within a few seconds of the 180 s cap in 17 of the 34 capped records, which a finished iteration would rarely be. The summarizer now drops the last line of every incomplete search (`finished()` in `x1_summarize.py`); if an aborted iteration printed nothing this drops one finished iteration, which understates and never overstates. The depth completion counts were already right, because they use the `incomplete` flag. Everything that used the last line of a capped search changed: the three rook examples I gave (rook 41 at -283 on depth 22, rook 43 at -184 on depth 20, rook 40 `Rh8` on depth 24) were aborted lines, and the claim that the rook endgame shows a depth horizon is withdrawn. The superseded summary and artifacts are kept locally, with their hashes in the manifest.

**How it ran.** One search at a time, one fresh process per search (so no shared hash table or history between probes), Vex v0.7.0 with one thread and Hash 64 MB, Stockfish 19 with one thread and 64 MB, no book, no strength option sent. Cute Chess was closed. The one preflight reading that the driver logs was 13,068 MiB host memory free, 4.7% mean host CPU over 30 s and 12,556 MiB free in the VM. Before every search the driver checks that Cute Chess is not running, that VM available memory is at least 8,192 MiB (the preflight used 10,240) and that no swap is in use. Host free memory and mean host CPU were checked only at the preflight, and the driver does not log per-search readings, so I do not have a minimum free memory figure for this run. The run has two start records: the first produced position `lolli-m5` (559.5 s through every depth, under the 600 s stop rule) and ran before the skip rule existed, so on that position depth 24 ran although depth 20 had hit the cap, and the search restricted to Stockfish's move ran at depth 24 and hit the cap. The retained `x1-run.log` covers only the second run, so that first-position time cannot be checked against it. The whole run took about 7,600 s including that first position.

**What finished.** Only finished iterations count. A fixed depth search that reached the 180 s cap is incomplete, and its requested depth is not evidence. Where a lower fixed depth was incomplete, the higher ones were recorded as skipped, because they would only hit the cap again. The skip rule assumes the search is deterministic. I checked that on one position only: the depth 20 and depth 24 runs of `lolli-m5` agree exactly on every iteration both finished.

| Vex fixed depth | Complete | Hit the 180 s cap | Skipped |
|---|---|---|---|
| 12 | 34 | 0 | 0 |
| 16 | 32 | 2 | 0 |
| 20 | 18 | 14 | 2 |
| 24 | 2 | 17 | 15 |

Stockfish 19 completed all 34 searches at depth 24 (2.0 to 3.8 s median per group), all 18 searches restricted to the played move and all 6 restricted to Vex's choice. Vex completed 17 of 18 searches restricted to Stockfish's move. Depth 28 was not run: the depth 24 searches complete on only two positions (the rook endgame moves 29 and 39, 34.5 s median), and the node growth per ply (below, about 1.9) puts depth 28 at roughly 13 times the depth 24 time, over twice the 180 s cap even on the faster positions, so it could not finish under the retained timeout. I did not widen the cap.

**1. The game moves, re-searched.** Of the 34 positions, Stockfish 19 at depth 24 scores the played move at least 50 cp below its own best in 12. Re-searching those 12 without the game clock:
- Vex's deepest finished iteration leads with the game move, at a depth at or beyond the game's, in 7: lolli 5 (depth 18) and 7 (17), attack 11 (21), 12 (23) and 14 (21), rook 39 (24) and rook 40 (23).
- It also leads with the game move in 3 more, but only at a depth below the game's, because the search hit the cap: lolli 9 (16), attack 22 (15) and rook 41 (21). Those are undetermined, and I do not count them as reproduced.
- Vex leads with Stockfish's move at a deeper iteration in 2: attack 24 (depth 18 against 16 in the game) and chess22k game 3 move 26 (depth 21 against 18).
- It never ends on a third move.
So the game moves are not noise from the clock: re-searched at or beyond the game's own depth, Vex plays the same move in 7 of the 12, and a deeper search moves toward the reference move in only 2. That argues against a pure depth limit as the explanation for most of them. It does not say why the engine prefers those moves.

**2. The rook endgame shows no depth horizon in the finished iterations.** The first version of this point described a late change of leader at depth 20 to 24 in three rook positions. Those were aborted iteration lines (see the correction above). In the finished iterations:
- Rook 41: the played `Rg5` leads from depth 12 through the deepest finished iteration, 21, at -28 cp (the game search reached 22, so this one is undetermined at the game's depth).
- Rook 43: the score is exactly 0 from depth 13 through 19, the deepest finished iteration (the game search reached 20). Stockfish scores every move near -583.
- Rook 40: the played `Rg4` leads from depth 16 through 23 (-72 at 23), which is the game's own depth.
Nothing here shows the problem appearing only at the depth the engine just reaches in its time. The rook group runs at a median 430,000 nodes per second at depth 20, against 271,000 for the attack positions at depth 20 and 255,000 for the Lolli positions at depth 16, and reaches depth 20 in a median 1.9 million nodes against 9.0 million in the attack positions. I found no low material inefficiency in node rate or in nodes to depth.

**3. Deeper search moves Vex toward the reference but does not close the gap.** Taking the root score at each finished iteration, the distance from Stockfish's score is smaller at Vex's deepest finished iteration than at depth 12 in 24 of 34 positions. The median of (Vex root minus Stockfish best) falls from 228 cp at depth 12 to 193.5 at depth 16 and is 194.5 at the deepest finished iteration, so it narrows to depth 16 and is flat after, and Vex's own root score for the side to move falls by a median 28 cp between depth 12 and the deepest iteration. This is the trend only. The two engines print different scales and the absolute gap is not read as an evaluation defect. Across the groups the median gap at the deepest finished iteration is 185.5 cp in the Stockfish 4 attack positions, 277 in the rook endgame, 106 in the Lolli positions and 396 in the chess22k game 3 positions, which were already lost.

**4. The static evaluation is more favourable than the search in the attack positions.** The static score of the root position is positive for Vex in all 18 attack positions (8 to 138 cp) while Vex's own search score at the deepest finished iteration is zero or negative in 17 of them (-144 to +14, the exception being attack 7 at +14), and Stockfish's best score runs from +29 to -561 (at or below zero in 15 of the 18). The median static minus Vex's deepest root score is +81.5 cp over all 34 positions and +94 over the attack group. A static score is not supposed to match a search score in a position with loose tactics, so this does not name a defect. It is the direction the king safety hypothesis predicts, and it is also what unresolved tactics predict. The static values along the Stockfish lines (plies 1 to 6) are taken mid-exchange in some positions, for example +349 at ply 4 of lolli 7, and I do not use them as evidence.

**5. Where Vex and Stockfish disagree on a move.** Of the 12 positions of point 1, 10 have both a Vex score for Stockfish's move and a Vex score for its own move at the same depth (attack 22 and chess22k game 3 move 26 have none). In those 10, Vex rates Stockfish's move 55 to 127 cp lower in 7 (lolli 7 and 9, attack 11, 12 and 14, rook 40 and 41) and within 8 cp or better in 3 (lolli 5, attack 24, rook 39, where it rates Stockfish's move 28 cp higher at depth 24 than the move it chose). This list of seven is the set where the two engines hold opposite views at a finished depth, and it is the natural set for a sensitivity test.
- In rook 39 the unrestricted depth 24 search gives -105 for its best move while the search restricted to Stockfish's move gives -77. Same depth, same engine, different root restriction, 28 cp apart, with the leader changing 8 times over the iterations. I read this as an unstable position for the selective search, not as proof of anything.

**6. Search growth.** Vex's node count grows by a median 1.89 per ply between depth 16 and depth 20 (18 positions with both complete), Stockfish's by 1.51 (34 positions). Stockfish reaches depth 16 in a median 200,000 nodes and depth 24 in 3.1 to 5.6 million. Vex needs a median 0.3 to 0.9 million nodes for depth 16 in the rook, attack and chess22k groups (7.3 million in the five Lolli positions) and 1.9 to 18.7 million for depth 20 in the groups where it completed. Depths are not comparable across engines, because reductions and extensions differ, and a higher growth rate means fewer nodes cut, not over-pruning. It gave no evidence of incorrect pruning, because nothing in X1 switches a pruning feature on or off, so it does not test pruning at all.

**7. An unexplained exact zero.** Counting each position and depth once (the deeper probes repeat the earlier iterations identically, so the raw count of 920 overstates it), 16 of 358 finished iterations at depth 10 or more score exactly 0, in 7 positions: lolli 9 and 10, attack 12, 21 and 22, rook 43 and chess22k game 3 move 32. The long one is rook 43 (7 consecutive iterations, depths 13 to 19, the position having a halfmove clock of 0, so neither the fifty move rule nor a repetition against game history can be the source). Some of the zeros have a principal variation that shuffles pieces back and forth, for example lolli 9 at depths 12 and 13, which is what a repetition inside the search line would look like. I read `Board.isRepetitionDraw`: it counts a repeat inside the search line, or a third occurrence across history, and the default contempt is 0, so nothing in the source explains it. It may be a perpetual that is real inside the horizon, or it may not. I do not call it a defect.

*Follow-up probe (2026-12-06, #287, `zero_probe.py` in `2026-12-06-exact-zero-score-probe-data/`).* Each of the 16 (position, depth) cases was searched again in fresh processes at the same fixed depth under four variants: the replay's own setting, the position as a bare FEN without game history, Contempt 100 with `CONTEMPT_THRESHOLD` 0 so that a repetition or fifty-move draw scores plus or minus 100 for the side that is ahead, and Contempt 100 with the default threshold. 64 searches, 361 s of search time in total, none incomplete.
- The zero reproduced in 16 of 16, so it is deterministic.
- The bare FEN search also scored 0 in 16 of 16, so no earlier game position is needed to produce it.
- Root halfmove clocks are 0 to 8 and searches are at most depth 19, so the fifty-move rule cannot fire. Insufficient material scores 0 regardless of contempt. A contempt change can therefore only act through repetition draw nodes somewhere in the searched tree.
- The draw-scoring variant changed the score in 15 of 16 cases (by -85 to +31 cp) and left `sf4_attack-m12` at depth 13 at 0. The default-threshold contempt variant changed it in 13 of 16. By the rule written into the probe, 2 cases classify as draw-derived, 1 as not draw-derived and 13 as unclear, because the second contempt variant also moved the score. That rule separated less than intended.
- Post hoc reading, outside the written rule: in 15 of 16 cases, changing the value returned at repetition nodes anywhere in the searched tree changes the root score. The 15 are the 2 draw-derived cases (the control score stayed 0) plus the 13 unclear ones (the control score moved too). This does not show that the zero itself is a repetition score. The node count changed in all 16 draw-scoring searches, including the one whose score stayed 0, so a change elsewhere in the tree is enough to move a score. The zeros are consistent with the search finding a repetition line, which is ordinary behavior with contempt 0, and the probe gives no sign of a defect. It does not test whether a repetition-derived score stored in the transposition table is later reused on a path where the repetition does not occur, which is what #287 asks. The probe cannot see that, and the 2026-11-24 harness found no effect above its warm-up noise.
- One case, `sf4_attack-m12` at depth 13, shows no sensitivity to either contempt variant, so its zero is not tied to a draw node by this probe.

**What this says about the four hypotheses**
- Search limitation: supported only in the 2 positions where a deeper iteration moves the leader to the reference move (point 1). In 7 of the 12 the game move is kept at or beyond the game's depth, and 3 are undetermined because they hit the cap. It is not the best supported hypothesis, and the rook endgame shows no depth horizon (point 2).
- Evaluation feature gap: not separated from unresolved tactics. Point 4 is the consistent direction and nothing more. If a move is kept at or beyond the game's depth, a search limit is a weaker explanation, which leaves the evaluation, the pruning and the parameter values as the open candidates without ranking them. No term for king activity was tested, only described in 6.3.
- Parameter quality: not tested by X1. The seven positions in point 5 are the right test set.
- Incorrect pruning: no evidence either way, and X1 cannot produce any, because it has no switches for the pruning features.

**Limits.** 34 positions from five games, three opponents and one engine version, selected because Vex lost, so Vex's mistakes are over-represented by construction. No interval is attached to any count above. Stockfish 4, chess22k and Stockfish 19 are different engines, and a score disagreement alone is not a finding.

### King-safety sensitivity replay (run 2026-12-06; formerly X2; issue #408 under Gradient)

Aim: separate parameter quality and the evaluation from search depth on the seven positions of point 5. Each position was searched at fixed depth 16 (1 thread, 64 MB, a fresh process per search, the pinned v0.7.0 jar, a 180 s cap) with the production values, with the ten king-safety scalars that `--param-overrides` reaches moved up by 50 percent, and with the same scalars moved down by 50 percent. No game was played and no production value changed. The driver is `docs/engineering/investigations/2026-12-06-king-safety-sensitivity-replay-data/gradient_replay.py`, and the decision rule is fixed in its `classify()` before any search ran: "sensitive" needs the leading move to change to Stockfish's move in at least 3 of the 5 king attack positions under one direction of change with neither rook endgame control moving; "insensitive" needs no leading move to change anywhere; anything else is "mixed". The records and the generated report are retained locally under `tools/output/gradient-2026-12-06/`.

**Application, checked without search.** The static evaluation breakdown was compared against the baseline for each override file. An identical file changed nothing. A file with a mistyped key and a missing file also changed nothing, and the v0.7.0 jar accepted both without a message, which is the gap #409 closes. The up and down files changed the final static score in 7 of 7 positions. Set singly, `HALF_OPEN_FILE_PENALTY` changed it in 7 of 7, `SHIELD_RANK2`, `ATK_WEIGHT_QUEEN` and `KING_SAFETY_SCALE` in 3 of 7, `ATK_WEIGHT_ROOK` in 2 of 7 and `ATK_WEIGHT_KNIGHT` and `ATK_WEIGHT_BISHOP` in 1 of 7. `SHIELD_RANK3`, `OPEN_FILE_PENALTY` and `OPPOSITE_FLANK_SHIELD_SCALE` changed nothing in these seven positions, so the search results say nothing about them individually. Two settings differ from the nominal 50 percent: `OPPOSITE_FLANK_SHIELD_SCALE` is clamped at 100 on load (a 33 percent increase) and `ATK_WEIGHT_QUEEN` is 0 in production, so scaling leaves it at 0.

**Classification: mixed.**

| Position | Stockfish 19 move | Leader, production | Leader, up | Leader, down |
|---|---|---|---|---|
| lolli-m7 | f8b4 | e8f7 | f8b4 | e8f7 |
| lolli-m9 | c6d4 | c6b4 | no completed search | c6b4 |
| sf4_attack-m11 | f3g5 | g2g3 | g2g3 | g2g3 |
| sf4_attack-m12 | h2h4 | f1g2 | f1h3 | f1g2 |
| sf4_attack-m14 | f3d4 | a2a3 | c1b1 | a2a3 |
| sf4_rook-m40 (control) | c5d4 | g5g4 | g8d8 | g5g4 |
| sf4_rook-m41 (control) | c5d6 | g8g5 | g8g5 | g8g5 |

- Moving the group down changed no leading move in any position.
- Moving it up changed the leader in 4 of the 6 positions with a completed search. Only lolli-m7 moved to Stockfish's move (1 of 5 attack positions against the 3 required), and the control sf4_rook-m40 also moved. The missing lolli-m9 result cannot change the label, because "sensitive" is already excluded by the control and "insensitive" by the four changes.
- The leader table comes from the single-line (MultiPV 1) searches. The separate 5-line searches at the same depth and settings do not confirm two of the four changes. In sf4_attack-m12 up they keep the production leader f1g2 first (-11) and place f1h3 fourth (-70). In sf4_attack-m14 up they keep a2a3 first (-76) with c1b1 level at -76. Those two changes are search instability or near ties. sf4_rook-m40 changes in both kinds of search, and lolli-m7 has no 5-line result. The label stays mixed, because lolli-m7 and the m40 control are unaffected.
- In sf4_attack-m11, m12 and m14 Stockfish's move is not among the 5 reported lines at any of the three settings. In the rook controls it appears in slot 4, 3 and 3 (m40) and 2, 2 and 2 (m41). These are MultiPV slot numbers. Later slots are not strictly ordered by score, so a slot number is not a score ranking.

Score of the move played in the game, in centipawns from Vex's side, production / up / down. The sf4 figures are taken from the 5-line searches: sf4_attack-m11 -11 / -43 / +6, m12 -10 / -11 / +1, m14 -16 / -76 / -7. The lolli figures are from single-move searches: lolli-m7 -29 / -129 / +42 and lolli-m9 0 / incomplete / +18. The rook controls moved as well (5-line searches): m40 -58 / -88 / -57 and m41 -48 / -64 / -35. The direction is the expected one for a defender, since a heavier king-safety weight lowers the score of the side under attack. In lolli-m7 the difference between Stockfish's move and the played move goes from -59 at production to +19 at up and -118 at down, so that position is the only one where the game move loses its place, and it needs the 50 percent increase to do so.

**Reading.**
- A uniform change of the king-safety group is a weak lever on these positions. Reaching Stockfish's move in one of five attack positions, with a control moving in the same direction, does not support putting the king-safety group ahead of the search work, which is what a "sensitive" result would have done. Lowering the weights changed no leader.
- The rook endgame controls moved by 16 to 30 cp, so the group is not confined to king attacks. It acts wherever the king-safety term is nonzero.
- The three attack positions where the leader did not move to Stockfish's move keep Stockfish's choice outside the top 5, which points away from a king-safety weight as the missing ingredient there. Search order, pruning or a different feature remain open and were not tested.
- The result is a fixed depth, single-run replay on 7 positions chosen from lost games, with no interval attached. In the production 5-line searches the gap from the leader to the next best score is 8 to 79 cp, so a small perturbation can reorder some of them, which is why the controls matter. A control moved in the same direction as lolli-m7, so the lolli-m7 movement is weak evidence.

**Run notes.** Searches that hit the cap were treated as incomplete and not used: `lolli-m9` up (leader search and the played-move pair search at depth 15) and the baseline 5-line search of `lolli-m7`. The 5-line ranking was skipped for `lolli-m7` and `lolli-m9` at the other settings because their baseline single-line search took more than 20 s, and the two single-move pair searches replaced it. Host checks during the run stayed inside the gates (lowest free memory seen 9,979 MiB, highest mean CPU 7.0 percent), Cute Chess was closed, and the search stage was stopped once to add the cost-based skip and resumed from the saved records, which shows as a second `run` record in the retained file.

**Consequence for the queue.** The pre-registered rule has no promotion for a mixed result, so the order of the Gradient, Vertex and Horizon issues stays as planned. The one concrete follow-up is a per-key replay of lolli-m7 (about 10 searches, an estimated 5 minutes) to find which key moves it, and then a check of whether that key is a genuine candidate for the Equilibrium tuning group. It is recorded in #408 as optional and needs its own approval.

### Fail-closed parameter exposure, scoped to what is tuned (formerly E0; issue #409 under Vertex)

Not a registry for every constant. Only the parameters of the group about to be tuned, and only when its tuning is approved:

- King safety: all keys are already accepted by `--param-overrides`. Only the strictness is needed.
- Search group: UCI spin options for the 12 or so constants chosen, with the production value as default and hard bounds.
- Unknown keys, malformed values and out of range values fail closed with an error that names the key, for the file and for UCI.

Verification without games:

1. A test that an unknown or out of range key exits with an error.
2. A test per exposed parameter that moving it from its minimum to its maximum changes a static evaluation (evaluation parameters) or a fixed depth node count (search parameters), so a parameter that does nothing fails.
3. The default build still reports the same bench node count as v0.7.0, and `--verify-production-eval` on the exposed evaluation parameters is unchanged.

### Tuning harness qualification, with budgets derived from the statistics (formerly E1; issue #410 under Vertex)

The noise on one game is about 285 Elo, so the standard error of a match score over n games is 285 divided by the square root of n: 28.5 Elo at 100 games, 20 at 200, 9 at 1,000, 6.4 at 2,000. A bias is detectable at 80 percent power and a 5 percent two sided level when it is about 2.8 times that: 25 Elo at 1,000 games, 11 at 5,000.

- **A/A null, 1,000 games.** The aim is to catch a harness that is mechanically broken (an option that changes one side only, a colour or opening assignment fault, a launcher fault), which shows up as tens of Elo. At 1,000 games it detects 25 Elo. Smaller colour and opening biases are cancelled by the paired, colour reversed openings, so a larger run would buy resolution that the harness does not need at this stage. Acceptance: the score of the candidate side is within 2.6 percentage points of 50 percent (two standard errors of the score at 1,000 games, since one game has a standard deviation of about 0.41 points and 0.41 divided by the square root of 1,000 is 1.3 points), and no parameter in the tuning loop drifts by more than one step when the step size is zero.
- **Planted defect, one parameter, a defect of at least 100 Elo.** First 100 paired games to confirm the defect is at least 100 Elo (3.5 standard errors). Then the tuner starts from the defect. In the simulation of section 5 a one parameter, 100 Elo defect was recovered by at least 50 percent in 200 of 200 runs within 500 games and by 98 percent on average within 1,000. The simulation is idealised, so the budget is 2 to 4 times that: cap 2,000 games. Acceptance: at least half of the defect is recovered, and a fresh 400 game match of the end vector against production is within 2 standard errors (28 Elo) of equal or better.
- If either test fails the work stops and the harness is investigated. The budget is not raised automatically.

Total cap about 3,500 games (1,000 + 100 + 2,000 + 400), replacing the earlier 5,000 game proposal. The wall time per game on this host in a tuning loop is not measured, so I quote none.

### Group runs (deferred; formerly E2 and E3; under Horizon and Equilibrium, no issue yet)

The earlier 24,000 game commitment is withdrawn. A group run is sized after the label audit (historically A0), the diagnostic replay (X1) and the harness qualification (#410), from the measured throughput and from how concentrated the curvature turns out to be (section 5 shows the expected gain is about half the headroom when curvature is spread evenly and about four fifths when a few parameters dominate, at 24,000 games). A fixed rule helps: to resolve a gain g Elo at 95 percent confidence a confirmation needs about (1.96 x 285 / g)^2 games, which is 780 for 20 Elo, 3,100 for 10 Elo and 12,500 for 5 Elo. Acceptance for any promoted vector, set now:

- A fresh SPRT with bounds [0,5], or at least 3,000 fixed count games whose 95 percent interval lies above zero, on a seed and openings not used in tuning.
- No loss over at least 400 games at 60+0.6.
- Unchanged bench signature apart from the expected node count, and the perft, mirror symmetry, search regression and mate suites pass.
- No promotion from the optimizer's own score or from a 400 game screen.

### Texel on tables (deferred; formerly E4; under Equilibrium, no issue yet)

Only after the mop-up condition and the verification in 4.2 are met, the label audit against reference scores (#413) has decided what the labels can support, and a regularisation term toward the current tables exists (the one extension to the Texel code I would make, justified by the 119 starved PST entries). Candidates are selected on production evaluator MSE and predicted before any games: the sign of the Elo change is written down from validation MSE and checked afterwards. If MSE does not predict strength here, MSE stops being the selection step.

### What I would not do

- Run the existing CLOP script with a larger budget. Its update rule selects noise.
- Tune on the five manual games, on any opening, or on a single external engine.
- Read a lower Texel MSE as an improvement on its own.
- Promote anything from a 400 game screen. Its resolution is about +/-28 Elo.

## 9. Decisions recorded on 2026-12-06

These changed the first version of this document:

- The corpus label and adjudication audit moves forward, before any new tuning.
- Controlled investigation of the external losses and the king safety parameters comes before group tuning. The external observation is treated as recurring, not as a confirmed common cause.
- E0 is kept but scoped to the parameters actually tuned. Unknown keys fail closed and application is verifiable without games.
- The A/A and planted defect qualification is kept, with the game budget justified by the statistics in E1 and not fixed at 5,000.
- The 24,000 game SPSA run is deferred until the harness and the priorities are justified.
- CLOP and SPSA are compared without assuming a new optimizer is needed (section 5).
- The residual feature objective versus production evaluator differences are checked before the Texel path is called qualified (section 4.2).
- No tuning, strength match, expensive reference search or production parameter change is authorized yet.

## 10. Open items that I could not settle

- The run behind the material values committed on 2026-04-02 is not documented.
- Why the CLOP result files average +44 and +127 Elo for random candidates.
- Whether the interim 20 game PST check in `phase-13.md` ever reached a verdict.
- The origin of the 170 / 87 / 1500 quiet history constants.
- The labels of the `tools/quiet-labeled.epd` corpus used by the 2026-11-29 runs were not re-traced here. The 2026-12-02 self-play corpus is documented in its inventory.
- Disagreements among earlier records: TEMPO 17 is called both Texel converged and CLOP in `phase-13.md`, and the king safety weights are given as 5 / 5 / 12 / 0 in one line and 6 / 2 / 12 / 0 in the code. The code is the value in v0.7.0.
- `PieceSquareTables.java` still says "PeSTO" in its header, and `tools/clop_params.json` holds starting values that match no production state. I left both alone.
- One archive's `provenance.json` records the text `fatal: not a git repository` where a commit id should be (`stop-test-2026-12-03`). It does not affect any figure here.

## 11. Roadmap check

Two lines in the 2026-12-02 roadmap need updating. It lists RFP, LMP, history malus and persistent history as missing, and v0.7.0 has them. It also says the earlier Texel rejections predate the parity fix and are not evidence against tuning. That is correct, but the same is true of every production evaluation fit, which the roadmap does not say.
