# Production Classical Texel campaign, offline stages 0 to 4 (#481)

All numbers come from the files of this folder, read by `MANIFEST.md`. Paths are written relative to a checkout (`<corpus>` is the folder of `classical-2026-12-08`, `<out>` the run output folder). Times are UTC, 2026-12-10. No game was played.

## Identity

| Item | Value |
|---|---|
| Baseline | develop `79edf3b`, core `EvalParams.java` blob `eb9f20ed`, tuner `EvalParams.java` blob `720132b0` (both checked in the campaign worktree), baseline jar SHA-256 `eb693075e76c28b17ce9a5b28aba55e49d02948dfd33409d85781873660acce6` (checked) |
| Baseline bench | `--bench 13`, 31 positions: 4,439,253 nodes, re-measured on this host with the baseline jar |
| Corpus files verified | `train.epd`, `validation.epd`, `test.epd`, `confirmation.epd`, `train.provenance.jsonl`, `validation.provenance.jsonl`, `test.provenance.jsonl` and `manifest.json` equal the SHA-256 values of `2026-12-08-corpus-identity-rebuild-data/audit-report.json` (`inputs_sha256`) before any use |
| Not covered by that record | `confirmation.provenance.jsonl`, observed SHA-256 `e39fc433da935c375180813709fb7f8d0facda7a45ddfdbd404c1274759ebd58` (the audit report lists no hash for it) |
| Selection carve | seed 411, 10 percent of the training games: 29,750 selection positions (2,885 games), 273,515 fit positions (26,244 games), 62 mixed positions dropped, `selection_sha256` `5d9f40d64bd72017c836c1c303a97a50d30913e41b0a119242b82f0655a19a3b` (equals the recorded value) |

## Stage 0: parity, K, coverage

Commands (the tuner class is `coeusyk.game.chess.tuner.TunerMain`, run under `tools/run_with_monitor.py` and the shared lock, `java -Xmx6g`, `<COMMON>` = `--optimizer adam --corpus-format epd --validation-corpus <corpus>/validation.epd --selection-provenance <corpus>/train.provenance.jsonl --selection-percent 10 --selection-seed 411`):

| Step | Arguments after `<corpus>/train.epd 2000000` | Wall time with the 10 s preflight |
|---|---|---|
| Selection parity | `400 <COMMON> --selection-parity-only` | 16 s |
| K at the production parameters | `400 <COMMON> --freeze-params` | 16 s |
| Production against tuner evaluator | `400 <COMMON> --verify-production-eval` | 17 s |
| Coverage audit | `<COMMON> --coverage-audit` (over the 273,515 fit positions, not the internal 80 percent slice the plan draft would have used) | 17 s |

Results:

- Selection parity: 29,750 positions compared, 0 differing, maximum difference 0 cp.
- K calibrated once on `validation.epd` (37,678 positions) at the production parameters: 1.128359 (KFinder, MSE 0.12309895). Supplied to every later run as `--k 1.128359 --freeze-k`.
- `--verify-production-eval`: production evaluator MSE on validation 0.12310727, tuner static MSE 0.12310727 (equal to the eighth decimal).
- Production start MSE on the selection carve 0.12787198, as recorded in the earlier #462 run.
- Coverage: 828 adjustable parameters, 4 locked (pawn MG, king MG and EG, king safety scale), 276 starved. All 276 starved parameters are piece-square table entries. No parameter outside the tables is starved, so the audit does not exclude any candidate group.

Occurrence counts of the candidate groups (activation count over the fit set, conditional Fisher information, status `ok` for all). Counts are positions in which the feature is non-zero.

| Group | Parameter (index) | Production value | Bounds | Activations | Conditional Fisher |
|---|---|---|---|---|---|
| A1 | ISOLATED_MG (792) / EG (793) | 14 / 7 | 0 to 60 | 138,715 / 131,797 | 3.17e-07 / 1.67e-07 |
| A1 | DOUBLED_MG (794) / EG (795) | 0 / 13 | 0 to 60 | 65,894 / 65,024 | 1.68e-07 / 5.53e-08 |
| A1 | CONNECTED_PAWN_MG (823) / EG (824) | 9 / 4 | 0 to 25 / 0 to 20 | 188,894 / 170,300 | 5.60e-07 / 2.19e-07 |
| A1 | BACKWARD_PAWN_MG (825) / EG (826) | 0 / 0 | 0 to 25 / -5 to 20 | 89,111 / 76,176 | 2.67e-07 / 5.41e-08 |
| A2 | MOB_MG knight, bishop, rook, queen (804 to 807) | 7, 8, 7, 2 | -5 to 15 | 174,743 / 211,980 / 226,847 / 156,576 | 1.35e-06 / 2.54e-06 / 3.27e-06 / 3.13e-06 |
| A2 | MOB_EG knight, bishop, rook, queen (808 to 811) | 1, 3, 2, 6 | 0 to 15 | 146,875 / 183,514 / 197,940 / 128,147 | 2.14e-07 / 4.98e-07 / 7.92e-07 / 2.98e-07 |
| A3 | BISHOP_PAIR_MG / EG (813, 814) | 29 / 52 | 15 to 60 / 15 to 80 | 57,300 / 57,300 | 1.93e-07 / 3.01e-08 |
| A3 | ROOK_7TH_MG / EG (815, 816) | 0 / 32 | 0 to 50 | 21,857 / 21,827 | 4.88e-08 / 7.14e-08 |
| A3 | ROOK_OPEN_FILE_MG / EG (817, 818) | 50 / 0 | 0 to 100 / -5 to 50 | 86,486 / 82,009 | 1.45e-07 / 6.10e-08 |
| A3 | ROOK_SEMI_OPEN_MG / EG (819, 820) | 18 / 19 | 0 to 30 | 107,551 / 97,107 | 2.26e-07 / 4.90e-08 |
| A4 | SHIELD_RANK2 / RANK3 (796, 797) | 12 / 7 | 0 to 40 | 137,150 / 115,252 | 4.80e-07 / 3.01e-07 |
| A4 | OPEN_FILE / HALF_OPEN_FILE (798, 799) | 45 / 13 | 0 to 80 / 0 to 40 | 40,112 / 85,417 | 6.84e-08 / 1.41e-07 |

Parameters kept fixed, with the reason and their counts: material (pawn EG 141,097, knight 96,399, bishop 100,504, rook 28,843, queen 3,539 activations: collinear with the tables and the mop-up offset is frozen at production material, so moving endgame material is the one case where tuner and production parity is inexact), piece-square tables (768 entries, 276 starved), TEMPO (273,515, direction depends on corpus and optimizer path, adjudication-sensitive), king attack weights (71,687 to 150,653, non-linear through the safety table), knight outpost (102,199 / 85,344) and rook behind passer (69,423 / 61,702) because of the known term defects, passed pawns (7,114 to 31,328 per rank, open #475), hanging penalty (63,809), king safety scale (locked), piece attacked by pawn MG (4,388 activations, threat term on quiet positions).

Termination classes by position (first game uid as the cluster), from `tools/stratified_error_report.py counts`:

| Split | Positions | Natural | Adjudicated | Mixed | Games |
|---|---|---|---|---|---|
| train | 303,327 | 108,631 | 194,570 | 126 | 29,127 |
| validation | 37,678 | 14,228 | 23,434 | 16 | 3,624 |
| test | 38,994 | 14,361 | 24,620 | 13 | 3,740 |
| confirmation (`singular-296`) | 112,130 | 37,518 | 74,505 | 107 | 10,690 |

K per stratum at the production parameters on `validation.epd` (golden section fit, `fit-k`): natural 0.054553, adjudicated 1.785165, mixed 2.386881 (16 positions). The pooled K of the campaign, 1.128359, is the KFinder value.

Identifiability: the audit reports a diagonal Fisher information per parameter. Off-diagonal collinearity between parameters of one group was not computed by the existing tool and is not reported.

## Stage 1: arms

Each arm starts from production, with every parameter outside the arm held at its production value. Common flags after `<COMMON>`: `--checkpoints 5,10,25,50,100,200,400 --min-iterations 400 --freeze-k --k 1.128359 --skip-smoke`. The group flags and the free parameters are in `PREREGISTRATION.md`. Wall time of each run 46 to 48 s with the 10 s preflight.

Production evaluator MSE on the selection carve at K 1.128359 (`selection-report.txt` of each arm; the tuner MSE is equal to the production MSE in every row):

| Candidate | A1 pawn structure | A2 mobility | A3 bishop pair, rook files | A4 shield, file penalties |
|---|---|---|---|---|
| start | 0.12787198 | 0.12787198 | 0.12787198 | 0.12787198 |
| checkpoint 5 | 0.12764408 | 0.12788174 | 0.12775243 | 0.12796816 |
| checkpoint 10 | 0.12750347 | 0.12784782 | 0.12770646 | 0.12798083 |
| checkpoint 25 | 0.12749447 | 0.12777012 | 0.12764458 | 0.12789676 |
| checkpoint 50 | **0.12746963** | **0.12775818** | **0.12763585** | 0.12791924 |
| checkpoint 100 | 0.12747333 | 0.12775818 | 0.12764115 | 0.12789676 |
| checkpoint 200 | 0.12747333 | 0.12775818 | 0.12764115 | 0.12789676 |
| checkpoint 400 | 0.12747333 | 0.12775818 | 0.12764115 | 0.12789676 |
| final | 0.12747333 | 0.12775818 | 0.12764115 | 0.12789676 |
| selected | checkpoint 50 | checkpoint 50 | checkpoint 50 | start |

The runs converge to a fixed point by iteration 100 (Adam projects onto the bounds and the active parameters stop moving). Convergence, material and sanity gates passed in all four (`validator-report.txt`).

Preregistered pass rule applied to the selected checkpoint against production at K 1.128359, 2,000 game-clustered resamples, seed 22 (`stage1/selection-stratified.md`):

| Arm | All positions, difference and 95 percent interval | Natural stratum, difference and interval | Adjudicated stratum, difference and interval | Result |
|---|---|---|---|---|
| A1 | -0.00040236 (-0.00074329 to -0.00007321) | +0.00026681 (-0.00000977 to +0.00053478) | -0.00076433 (-0.00126684 to -0.00027562) | pass |
| A2 | -0.00011380 (-0.00042518 to +0.00019932) | -0.00008809 (-0.00029255 to +0.00012131) | -0.00012681 (-0.00058670 to +0.00029426) | fail, the all-positions interval contains zero |
| A3 | -0.00023613 (-0.00049268 to -0.00000028) | +0.00019333 (+0.00000775 to +0.00038037) | -0.00046615 (-0.00083897 to -0.00008091) | fail, the natural interval lies wholly above zero |
| A4 | 0 (the selected candidate is the start) | 0 | 0 | fail, no improvement over production |

The arm pass rule is evaluated on the carve that also chose each arm's checkpoint, so it is optimistic. The held-out reads below are the independent check.

## Stage 2: joint candidate

The union of the passing arms is A1 alone, so the joint run has the A1 free set. It was run as its own command (`--param-group pawn-structure --freeze-param 780,...,791`, 46 s) and produced `tuned_params.txt` byte-identical to that of arm A1 (SHA-256 `5fff4cdde9345c8f4057875de1595a3b0f61564198d0ab2dedb182dd25eff45d`), which confirms that the pipeline is deterministic. Selected: checkpoint 50, production MSE 0.12746963 against 0.12787198 at the start (-0.00040236, 0.31 percent). The final iterate (iteration 400) scores 0.12747333.

Frozen before the held-out reads: `FROZEN.md`, `candidate/tuned_params.txt`, commit `401cca8`.

## Parameter displacement of the candidate (against production)

| Parameter | Production | Candidate | Move | At a bound |
|---|---|---|---|---|
| ISOLATED MG / EG | 14 / 7 | 5 / 4 | -9 / -3 | no |
| DOUBLED MG / EG | 0 / 13 | 5 / 9 | +5 / -4 | no (MG left its lower bound 0) |
| CONNECTED_PAWN MG / EG | 9 / 4 | 11 / 11 | +2 / +7 | no |
| BACKWARD_PAWN MG / EG | 0 / 0 | 14 / 13 | +14 / +13 | no |

The other 824 parameters are byte-equal to production (`diff` of the two parameter files outside the comment lines shows only the four rows above). No parameter hit a bound. The final iterates of the four arms also touched no bound. Displacement of the other arms, for the record: A2 mobility MG 7, 8, 7, 2 to 5, 9, 3, 5 and EG 1, 3, 2, 6 to 4, 3, 4, 4; A3 bishop pair 29 / 52 to 28 / 68, rook on 7th EG 32 to 39, rook open file 50 / 0 to 28 / 14, rook semi-open 18 / 19 to 5 / 23; A4 selected the start.

## Stratified error of the candidate

K fixed at 1.128359 for every stratum ("frozen K", the primary table), and a second table with the per-stratum K of the validation fit above. Intervals are the 2.5 and 97.5 percentiles of the paired difference, 2,000 resamples of whole games, seed 22. Differences are candidate minus production (negative is better).

Selection carve (29,750 positions), where the candidate was selected, so optimistic:

| Stratum | Positions | Games | K | Production MSE | Candidate MSE | Difference (95 percent interval) |
|---|---|---|---|---|---|---|
| all | 29,750 | 2,885 | 1.128359 | 0.12787198 | 0.12746963 | -0.00040236 (-0.00074329 to -0.00007321) |
| natural | 10,431 | 1,002 | 1.128359 | 0.03245103 | 0.03271784 | +0.00026681 (-0.00000977 to +0.00053478) |
| adjudicated | 19,318 | 1,883 | 1.128359 | 0.17938777 | 0.17862344 | -0.00076433 (-0.00126684 to -0.00027562) |
| mixed | 1 | 1 | 1.128359 | 0.28176334 | 0.29389383 | +0.01213050 (a single position) |
| natural | 10,431 | 1,002 | 0.054553 | 0.01573194 | 0.01571931 | -0.00001263 (-0.00002494 to -0.00000096) |
| adjudicated | 19,318 | 1,883 | 1.785165 | 0.17551871 | 0.17484459 | -0.00067413 (-0.00140080 to +0.00003774) |

`test.epd`, read once after the freeze (38,994 positions, 3,740 games):

| Stratum | Positions | Games | K | Production MSE | Candidate MSE | Difference (95 percent interval) |
|---|---|---|---|---|---|---|
| all | 38,994 | 3,740 | 1.128359 | 0.12520819 | 0.12498317 | -0.00022502 (-0.00050000 to +0.00004791) |
| natural | 14,361 | 1,358 | 1.128359 | 0.03114830 | 0.03162866 | +0.00048036 (+0.00026396 to +0.00069173) |
| adjudicated | 24,620 | 2,382 | 1.128359 | 0.18010451 | 0.17946785 | -0.00063666 (-0.00107061 to -0.00023104) |
| mixed | 13 | 9 | 1.128359 | 0.06727768 | 0.06739157 | +0.00011389 (-0.00601745 to +0.00788307) |
| natural | 14,361 | 1,358 | 0.054553 | 0.01543640 | 0.01543317 | -0.00000322 (-0.00001227 to +0.00000631) |
| adjudicated | 24,620 | 2,382 | 1.785165 | 0.17567546 | 0.17513222 | -0.00054325 (-0.00116538 to +0.00005764) |
| mixed | 13 | 9 | 2.386881 | 0.08920050 | 0.09110471 | +0.00190421 (-0.01202764 to +0.02001053) |

Preregistered test gate: the point estimate of the all-positions difference is below zero (met, -0.000225, interval containing zero) and no stratum interval may lie wholly above zero (not met: at the frozen K the natural stratum, +0.000264 to +0.000692, lies wholly above zero). The gate is therefore not met at the frozen K. At the per-stratum K the natural interval contains zero. No other candidate was taken from the test split. The K scheme of the gate is the frozen one: `PREREGISTRATION.md` fixes K at 1.128359 for the primary stratified tables, so the offline result is recorded as a null result at the test gate. The pass of arm A1 was marginal on natural results (interval lower bound -0.0000098 on the carve).

Ordering of events (commit committer times, UTC): preregistration commit `5c061e3` at 09:28:12, first arm started 09:28:16; freeze commit `401cca8` at 09:34:02, `test.epd` read 09:34:10 and `singular-296` read 09:34:31.

`singular-296` (`confirmation.epd`), read once after the freeze, supporting evidence only (112,130 positions, 10,690 games):

| Stratum | Positions | Games | K | Production MSE | Candidate MSE | Difference (95 percent interval) |
|---|---|---|---|---|---|---|
| all | 112,130 | 10,690 | 1.128359 | 0.13073219 | 0.13044004 | -0.00029215 (-0.00046348 to -0.00012887) |
| natural | 37,518 | 3,542 | 1.128359 | 0.03350938 | 0.03402694 | +0.00051755 (+0.00037683 to +0.00065889) |
| adjudicated | 74,505 | 7,148 | 1.128359 | 0.17976089 | 0.17906335 | -0.00069754 (-0.00094961 to -0.00046635) |
| mixed | 107 | 62 | 1.128359 | 0.08140231 | 0.07948222 | -0.00192009 (-0.00424415 to +0.00020120) |
| natural | 37,518 | 3,542 | 0.054553 | 0.01840944 | 0.01840818 | -0.00000126 (-0.00000745 to +0.00000520) |
| adjudicated | 74,505 | 7,148 | 1.785165 | 0.17559647 | 0.17503793 | -0.00055854 (-0.00092149 to -0.00022965) |
| mixed | 107 | 62 | 2.386881 | 0.10260732 | 0.09853244 | -0.00407488 (-0.00890737 to +0.00016858) |

Reading of the three splits together: the gain sits in the adjudicated labels (the stratum of about 63 percent of the positions and about six times the loss of the natural one at the pooled K). At the pooled K the candidate is worse on natural results by about 0.0003 to 0.0005 and the interval excludes zero on the test and confirmation reads. At a K calibrated for the natural stratum the natural difference is about zero. This is the pattern the A0 audit (`2026-12-06-v070-parameter-quality-assessment.md`) and #413 left unresolved for TEMPO: improvement that lives in adjudicated labels cannot be separated from agreement with the labelling engines' own adjudication rule by this corpus.

## Stage 4: applied build

Worktree and branch `research/texel-production-candidate-applied` (local only, not pushed, not merged), from `79edf3b`:

- `5bcd671` the parameter change, `stage4/applied-parameters.patch` (two files: `EvalParams.java` isolated and doubled, `Evaluator.java` `DEFAULT_CONFIG` connected and backward). Source of the values: `candidate/tuned_params.txt`.
- `1f89b71` six moved test expectations, `stage4/applied-goldens.patch`.

Apply tooling: `tools/apply-tuned-params.ps1 -Group pawn-structure -TunedParamsFile candidate-params.txt`, run with the Windows `pwsh` (7.6.11). Run from the WSL path it was refused by the execution policy (`SecurityError`: the script is on a UNC path and is not signed); no policy was changed. It was instead run on a copy of the script and of the source folders it patches in a scratch folder on the Windows drive, which is a local path. A rehearsal with the production parameter file for the four groups `pawn-structure`, `king-safety`, `mobility`, `scalars` rewrote the sources with CRLF line endings and no other change (identical to the originals when carriage returns are ignored). The candidate run changed exactly the eight values above. The committed change was made with the editor on the LF sources in the worktree and checked equal, ignoring carriage returns, to the tool output (`diff --strip-trailing-cr`, no difference). The tool output itself was not committed, because `Set-Content` on Windows turns every line of the touched files into CRLF.

`mvn -B clean verify`, three runs (`stage4/maven-verify-summary.txt`):

1. Parameters only: BUILD FAILURE in engine-core with five failing tests: `EvaluatorTest.doubledPawnPenaltyFires`, `NodeCountRegressionTest.nodeCountsAreStableForPhase21Pvs`, `SearchSwitchEffectTest.productionSwitchesGiveTheSameTreeAsTheDefaultConstructor` and `SearchRegressionTest.bestMoveIsStable` for P5 and E8. All were expected consequences of an evaluation change (pinned node counts, scores, two best moves of equally winning moves, and one assertion written for the old DOUBLED_MG).
2. After moving those goldens: BUILD FAILURE in engine-tuner, one failing test, `SelectionProtocolTest.theTunerBaselineReadsTheFourPawnTermsFromProductionAndTheirDefaultsAreUnchanged` (pins 14, 7, 0, 13).
3. After pinning 5, 4, 5, 9: BUILD SUCCESS. engine-core 902 tests (6 skipped), engine-uci 158 (8 skipped), chess-engine-api 44, engine-tuner 206 (1 skipped), 0 failures, 0 errors. Perft (`PerftHarnessTest`, 5 tests), `EvalMirrorSymmetryPropertyTest`, `CoreTunerParityTest` (12) and `EvalParamsOverrideTest` (71) passed. The skipped tests were not enumerated.

Every moved golden was updated only after a depth 6 to 12 probe of both builds: the old goldens were reproduced exactly on develop, and the two best-move changes (P5 `c1d2` to `c1c2`, E8 `g1g5` to `h1g2`) are alternations among winning moves (scores of 312 to 491 cp and 708 to 883 cp for White on the candidate, as on develop), the node counts of the NodeCountRegressionTest positions move for four of five, the five best moves stay and the scores move by 2 to 11 cp.

Production parity on the applied build (`--selection-parity-only`, `--verify-production-eval`, same corpus and carve):

- Selection parity: 29,750 compared, 0 differing, max 0 cp, `selection_sha256` unchanged.
- K at the new production parameters, fitted on `validation.epd`: 1.124518 (the campaign K stays 1.128359 for the comparisons above). Production evaluator MSE on validation 0.12260532, tuner static MSE 0.12260532 (equal to the eighth decimal).
- Faithfulness of the loaded candidate: the production column of the applied build (`production=-`, the build's own constants) equals, position by position, the candidate column that `CandidateEvalDump` produced on the baseline build by loading `candidate/tuned_params.txt` into the evaluator: 29,750 of 29,750 equal, 0 differing. This also shows that the harness scores a whole parameter file the way a rebuilt jar does.

Bench signature (`--bench 13`, 31 positions, `java --add-modules jdk.incubator.vector -jar <jar>`), this host, WSL2:

| Build | Jar SHA-256 | Nodes | Positions with a different node count |
|---|---|---|---|
| baseline `79edf3b` | `eb693075e76c28b17ce9a5b28aba55e49d02948dfd33409d85781873660acce6` | 4,439,253 | n/a |
| candidate (`1f89b71`) | `e4020dd558373fba67b88f6b35f8a9352deae86267b174f7c44fcfbee1ba9563` | 4,318,213 (-2.7 percent) | 30 of 31 (position 3 is equal at 8,848) |

The NPS of the two runs (471,859 and 439,826) is a single unpaired reading on a shared host and is not a speed result. The paired native time to depth gate was not run.

## Not run, not verified

- No strength test of any kind (SPRT, 60+0.6, paired time to depth). Nothing here predicts Elo.
- Off-diagonal identifiability (collinearity inside a group) was not computed.
- The skipped tests of the Maven runs were not listed or compared with develop.
- The Stage 4 build and test results are for one WSL2 host.
- `pr315-sprt` is excluded from the confirmation set by the manifest, as in the plan, and the confirmation provenance hash is recorded above as observed only.
