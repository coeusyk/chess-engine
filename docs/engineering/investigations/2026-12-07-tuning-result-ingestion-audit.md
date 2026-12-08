# Tuning result ingestion audit: the CLOP script and its committed result files

Written 2026-12-07 for #423 (Vertex, #402). It covers how `tools/clop_tune.ps1` turned Cute Chess output into optimizer samples, what the committed result files look like once that is corrected, and which recorded conclusions leaned on them. No tuning run or match was started to write it. Every number comes from files in the repository or from its git history.

Status note (added with the SPSA loop of #410): the CLOP route of `tools/clop_tune.ps1` is unqualified and unsuitable for tuning. Correcting its result ingestion did not change that, because its update rule keeps the best single noisy measurement (the evidence is the simulated comparison of `2026-12-07-tuning-optimizer-comparison.md`, #443). The game-based loop is `tools/spsa_tune.py`, described in `docs/engineering/spsa-tuning-loop.md`. The script and its committed result files stay in the repository as history.

## 1. Summary

- Cute Chess prints `Score of A vs B: W - L - D`. The script read the line as `W - D - L`, so the CSV column `draws` holds losses and the column `losses` holds draws. Every historical version of the script has the same parse, back to the first one (0e52783).
- When no score line was found the script returned every game as a draw. The game count was never compared with the requested count.
- With the columns put back, the mean Elo over the 300 iterations of each committed file changes from +44.4 to -7.8, +43.9 to -10.5, and +127.5 to -65.0. This answers the open question in `2026-12-06-v070-parameter-quality-assessment.md` about why random candidates averaged above zero.
- The corrected values do not rehabilitate any pick. The corrected maximum of each file is the size that the largest of 300 noisy samples is expected to have (section 4).
- The script now validates every match through `tools/match_validation.py` and stops the run on an invalid one. Its CSV columns are in Cute Chess order and a file with another header is never appended to (section 6).

## 2. The column order, from real captured output

The phase 21 stage 6 run keeps its raw Cute Chess log at `tools/results/phase21-stage6/20261011T061318503Z-b5a507c6/match.log` (the folder is marked `-text` in `.gitattributes`). Cute Chess prints a `Score of` line after every finished game, so the running tally of the `Finished game` lines in the same file shows which column is which. The first 62 lines of that log are kept, with CR characters removed and nothing else changed, as `tools/tests/fixtures/clop_ingestion/cutechess-running-score-real.log.txt`. Three places in it settle the order (line numbers of the original file):

- Lines 8 and 9: game 5 (NEW as White) ends `0-1`, a loss for NEW, and the next score line reads `0 - 1 - 0`. The second number counts the loss.
- Lines 14 and 15: game 2 is a draw by repetition and the line reads `0 - 2 - 1`. The third number counts the draw.
- Line 36 reads `2 - 2 - 6  [0.500] 10`. The bracketed value is (W + D/2) / N, which gives (2 + 3) / 10 = 0.500 only when the third number is the draws. Read as W - D - L it would be (2 + 1) / 10 = 0.300.

Over the whole log the final line is `4080 - 3829 - 5209  [0.510] 13118`. The log contains exactly 5,209 finished games that are draws, and (4080 + 2604.5) / 13118 = 0.510.

A second real log gives the same reading. `tools/results/p17-4/20260920-103500/06a-sprt-authoritative.log` has the line `0 - 13 - 1  [0.036] 14`, and a score of 0.036 is 0.5 / 14. The validator agrees as well: `tools/match_validation.py:313-325` (before this change, 311-323) compares the score line with wins, losses, draws counted from the games, in that order.

One more check does not depend on knowing Cute Chess. In `tools/clop_queen_results.csv`, iteration 1 tests `ATK_WEIGHT_QUEEN=5`, which is the compiled-in default, against the same jar with the defaults (`dev-entries/phase-13.md:1238` and `:1254`). Two engines that play identically should score about 0 Elo. The row reads wins 28, draws 26, losses 10, and the script recorded +100.42. Read correctly it is 28 wins, 26 losses and 10 draws, +10.9 Elo.

## 3. What produced the committed files

`git log` shows that the CSV header `...,wins,draws,losses,elo,best_elo` and the two-decimal Elo belong to the script as it was before the 2026-04-12 rewrite (0292146). All versions up to that rewrite compute `Compute-Elo $w $d $l` on the parsed groups in the order wins, second number, third number, with `effectiveWins = w + d/2`, `effectiveLosses = l + d/2`, a null result when either is zero, and `best_elo` holding the best value so far. The recorded `elo` column of all four files matches that formula on the recorded `wins`, `draws`, `losses` columns in 300 of 300 rows. The rewrite kept the same parse. The Elo values quoted below use the formula of the script version that produced each file.

The files map to the runs as follows (from `git log` and the dev entries):

| File | Added in | Games per iteration | Note |
|---|---|---|---|
| `clop_results.csv` | ac809eb (2026-04-10) | 16 | Best recorded iteration 58, vector 2 / 1 / 7 / 3 / 73 / 17. Byte identical to `clop_results_run1_smp.csv`, which the Phase 13 entry at `:1197` calls the SMP-contaminated run. |
| `clop_results_run1_smp.csv` | 19301d9 (2026-04-11) | 16 | Same bytes as above. |
| `clop_queen_results.csv` | 67c6c61 (2026-04-12) | 64 | Phase A, `ATK_WEIGHT_QUEEN` only. |
| `clop_kbrh_results.csv` | 67c6c61 (2026-04-12) | 64 | Phase B, knight, bishop, rook and hanging penalty. |

The Phase 13 entry at `:1197` describes the contaminated run as a "99-iteration" run, while the file has 300 rows and was committed twice with the same bytes (ac809eb as `clop_results.csv`, 19301d9 as `clop_results_run1_smp.csv`). The entries are not consistent with the files on this point and the discrepancy is left unresolved here.

An earlier version of `clop_results.csv` (b50dbe5, the run described at `dev-entries/phase-13.md:972`) is also in the history and was overwritten in the tree. It is included in the recomputation below as a fifth data set.

## 4. Recomputed numbers

All files have 300 iterations and every row sums to the stated games per iteration. "Recorded" is the `elo` column. "Corrected" applies the same formula with the draws and losses columns exchanged. No row has an undefined Elo in either reading.

| File | Mean recorded | Mean corrected | SD corrected | Recorded pick (iteration, recorded, corrected) | Corrected maximum (iteration, value) |
|---|---|---|---|---|---|
| `clop_kbrh_results.csv` | +44.4 | -7.8 | 36.3 | 283, +237.5, +83.0 | 141, +83.0 (iteration 283 has the same value) |
| `clop_queen_results.csv` | +43.9 | -10.5 | 37.5 | 61, +149.8, +65.9 | 288, +77.2 |
| `clop_results.csv` | +127.5 | -65.0 | 90.0 | 58, +293.0, +137.0 | 208, +221.1 |
| `clop_results_run1_smp.csv` | +127.5 | -65.0 | 90.0 | same file | same file |
| `clop_results.csv` at b50dbe5 | +153.5 | -14.7 | 77.8 | 96, +338.0, +190.9 | 101, +221.1 |

The numbers in section 1 of #423 are confirmed, including that the recorded pick differs from the corrected maximum in 3 of the 4 files (the queen file and the two copies of the 16 game run). In the knight, bishop, rook and hanging penalty file the recorded pick, iteration 283, ties the corrected maximum with the same value as iteration 141, so the script's strict greater-than rule would have kept iteration 141 under the corrected reading. In every case the corrected maximum is only the best value on a path that the swapped selection produced. Each new candidate is drawn around the current best vector, so a corrected run would have visited different vectors.

Pooled over all games, the corrected score is 0.4889 for the knight, bishop, rook and hanging penalty file (19,200 games, -7.7 Elo), 0.4851 for the queen file (19,200 games, -10.4 Elo) and 0.4136 for `clop_results.csv` (4,800 games, -60.6 Elo).

Two diagnostics on the corrected values:

- The spread of the per-iteration score is 0.95, 0.97 and 0.96 of the spread expected from sampling noise alone (binomial with the observed draw share) for the three distinct 64, 64 and 16 game files. No excess spread is visible.
- The corrected maximum lies 2.50, 2.34 and 3.18 standard deviations above the file mean. The largest of 300 independent normal draws has a mean of 2.86 and a standard deviation of 0.39 (a 2,000 trial simulation). Each corrected maximum is therefore the size that noise alone produces.

This is a normal approximation applied to Elo values from 16 and 64 game matches and it is a rough check only. It is consistent with the assessment's position that a corrected selection from single noisy measurements is still noise. It does not show that any parameter has no effect.

## 5. Conclusions that relied on these runs

| Where | What it claims | Effect of the corrected numbers |
|---|---|---|
| `dev-entries/phase-13.md:972-1010` (first run, b50dbe5) | Best iteration 96, "W=12 D=4 L=0", Elo 338.04, best vector 5 / 3 / 9 / -1 / 52 / 12. | The match was 12 wins, 4 losses and 0 draws, +190.9 Elo, and iteration 101 is higher (+221.1). The vector was already rejected for its queen sign (Q=-1), and the baked vector with that queen weight lost the `phase13-clop-baked` SPRT. Conclusion unchanged. |
| `dev-entries/phase-13.md:1062-1190` and the `SearchRegressionTest` comments | A later CLOP run found TEMPO=17, kept in the partial revert. The SPRT of the revert was neutral (+3.7 +/-36.3, 188 games). | The vector with TEMPO 17 is iteration 58 of `clop_results.csv`: 11 wins, 5 losses, 0 draws (+137.0, recorded +293.0). The corrected maximum of that file has TEMPO 15. A 16 game result cannot separate 15 from 17, so the corrected numbers neither support nor undo the pick. The TEMPO value rests only on the 188 game neutral SPRT. The dev entry tables list a different vector for this run (5 / 3 / 9 / -1 / 52 / 17); the entries and the file disagree, and this note does not settle which is right. |
| `dev-entries/phase-13.md:1244-1255` | Phase A results are "all positive" and CLOP is exploring. The table labels its columns W, D, L. | The three columns are W, L, D. The positive values come from the swap: iteration 1 is an engine against its own defaults and reads +10.9, not +100.4. |
| `dev-entries/phase-13.md:1262-1345` | Phase A picked Q=0 (iteration 61, +149.78). Phase B picked K=6, B=2, R=12, H=40 (iteration 283, +237.45). A marginal analysis of the "top 50 percent Elo band" gives bishop 2 (+51.70) and rook 12 (+51.02). The values were baked into `EvalParams.java`. | Iteration 61 was 34 wins, 22 losses and 8 draws (+65.9) and iteration 283 was 39 wins, 24 losses and 1 draw (+83.0). The band was ranked and averaged on the swapped Elo, so the +51.70 and +51.02 figures and the ranking itself are not valid. The queen file's corrected maximum (iteration 288) also has Q=0, and the other file's corrected maximum ties iteration 283, but both are noise-sized maxima (section 4). The baked values keep the status the assessment gave them. |
| `dev-entries/phase-13.md:1420-1457` | Phases A and B are invalid because baseline and candidate ran the same jar and the win rate is about 50 percent everywhere. | The corrected files are close to flat in spread, but the pooled mean score is below 0.5 (0.4889 and 0.4851), so the sampled override candidates were slightly weaker than the compiled-in defaults. The invalid status stands. The recorded explanation of the positive means was the swap. |
| `docs/phase-13-summary.md:27-34` and `CHANGELOG.md:198-203` | The two-phase CLOP produced the baked king safety values. No Elo is quoted. | The values were picked on the swapped Elo. Statement of origin unchanged, evidence status as in the previous rows. |
| `dev-entries/phase-14.md:85` | Gives the pre-tune baseline "from Phase 13 CLOP". | Value list only. Unchanged. |
| `docs/mse-history.md:90` | "The CLOP hand-tuned values remain superior" to Adam runs that lost -9 to -16 Elo. | That comparison rests on SPRT results and does not use the CLOP files. Unchanged. |
| `tools/clop_params.json`, `clop_kbrh_params.json`, `clop_queen_params.json` | Starting values. `clop_params.json` was warm-started with the recorded iteration 58 vector (6f500e5). | These are starting inputs and carry no result. The warm start was chosen from a swapped pick. Unchanged. |
| `2026-12-06-v070-parameter-quality-assessment.md`, section 2.1 and the open questions | The means of +43.9, +44.4 and +127.5 are unexplained and "random candidates should not average above zero". | Explained by the swap. The corrected means are below zero. The C-inv tier of the attacker weights, hanging penalty and TEMPO is unchanged, and the section 5 selection simulation does not depend on the column order. |
| `dev-entries/phase-23.md:204` | The script reads the score line as W, D, L and was not changed. | Correct for the time it was written. The script is changed by the fix that goes with this note. |

Nothing here says whether the current production values (6 / 2 / 12 / 0, hanging penalty 40, TEMPO 17) are good or bad. Both the original evidence and the corrected view are single measurements picked from noise.

## 6. The fix

`tools/clop_tune.ps1` now writes each match's Cute Chess output to a log file and its games to a fresh per-iteration PGN (Cute Chess appends to `-pgnout`, so the archive file could not be validated as one match). It then calls `tools/match_validation.py --expected-games <GamesPerIteration> --print-score` and reads the `SCORE <engine> <W> <L> <D>` line from it. The validator already treats all of these as invalid or incomplete:

- a missing or malformed score line
- a score line that disagrees with the games
- a game count different from the requested one
- a game that ended by a disconnect or a stalled connection
- an unterminated game
- an incomplete opening pair
- an empty log or PGN
- a log without `Finished match`

An odd `GamesPerIteration` would leave one opening without its twin under `-repeat` and the validator would report every match as incomplete, so the script now refuses an odd or sub-2 value at start (the default of 16 and the 64 used by the old phase runs are even). The only change to the validator is that a successful verdict now carries the counts it already computed (`RunVerdict.score`) and `--print-score` prints them.

The script stops the run on an invalid match, with the log and PGN left in the output folder, instead of marking the iteration and continuing. Reasons: an engine that cannot start (#417 is one cause) would otherwise fail every one of the remaining iterations and burn hours; skipping would also change how many samples reach the optimizer without any record of it, and under the keep-the-best rule an unrecorded skip is indistinguishable from a bad result. A stopped run leaves the CSV with only valid rows. The script has no resume mode, and the override file then holds the last candidate, as it does after an interrupted run.

Result files. The CSV now has the columns `iteration,<parameters>,wins,losses,draws,elo_estimate,is_best` (Cute Chess order), and the script refuses to append to an existing file whose header differs, so rows with the old swapped meaning and rows with the corrected meaning can never share a file. The default output `tools/clop_results.csv` is committed with 300 rows in the old meaning, so a run with the default `-CsvFile` is refused until another file name is given. The four committed files are left as they are.

Environment. The script needs PowerShell 7 (`Join-String`), which a `#Requires -Version 7.0` line now states, and no longer carries comments about Windows PowerShell 5.1 behaviour. At start it probes the interpreter once (`python -c pass`, so a Windows Store alias stub fails before the first match, not after it), resolves `-OutputDir` to an absolute path (the log writer, Cute Chess and python then use one location), and runs the validator under the same `$ErrorActionPreference = 'Continue'` guard as the Cute Chess call, so a stderr line from python cannot turn into a terminating error and lose the captured output.

The update rule, the sampling and the parameters are unchanged. They belong to #410.

## 7. Related ingestion code

- `tools/match_validation.py:313-325`: reads wins, losses, draws and checks them against the games. Correct.
- `tools/phase21-stage6-common.ps1:107-112`: reads groups 1, 2, 3 as wins, losses, draws and reconciles them with the finished games. Correct.
- `tools/release-sprt-analyze.py:165-167`: compares the PGN counts (wins, losses, draws) with the log in that order. Correct. When the log has no score line `games_reconcile_with_log_score` stays `None`, which is a gap in an analysis report and does not feed an optimizer.
- `tools/selfplay_batch.ps1:174-180 and 199`: the comment gives the right order and the script only reads the game count. If Cute Chess never starts a game, `$gamesPlayed` is 0 and the three checks (crashes, time forfeits, illegal moves) all count zero, so the script prints `RESULT: PASS - 0 games, 0 crashes, 0 time forfeits, 0 illegal moves` and exits 0. `$ccExit` is stored on line 163 and never read. This is the same class of defect (a match that did not run counted as clean) in a stability gate. The crash pattern on line 174 (`disconnects|loses on time by disconnecting|forfeits`) also does not match Cute Chess's `connection stalls` wording, which the validator lists as an abandoned game. It is reported here and not changed. The file is outside this change (the optimizer ingestion), and it cannot be executed in the environment used. It is filed as #428. A small fix would add a `Fail` when `$gamesPlayed -ne $Games` or `$ccExit -ne 0` and add `connection stalls` to the crash pattern.

## 8. What was not verified

- `pwsh` is not installed in the WSL environment where the change was written. The Python side of the interface is tested here. The PowerShell side has source guard tests (run here) and two groups of tests that skip without `pwsh` and were therefore not run here: a parse-only test, and `ScriptExecution`, which runs the real `clop_tune.ps1` under PowerShell 7 with the real validator and a stub in place of Cute Chess (`tools/tests/fixtures/clop_ingestion/stub_cutechess.ps1`). `ScriptExecution` covers a valid 100 iteration run (the CSV rows, W, L, D and Elo), a score line from the wrong engine, a missing score line, a non-zero Cute Chess exit code, a short match, a score line in the wrong order, an odd game count and an existing file with the old header. The stub replays the real 30-game fixture with only the engine names changed to `Vex-candidate` and `Vex-baseline`, the names the script gives its engines, and every rejecting test asserts the reason the script printed. A first run of this file on a Windows host with PowerShell 7.6 passed 33 of 34 tests (the parse test and 6 of 7 execution tests). The failure was the valid case, which stopped at the script's own side check because the fixture still named its engines NEW and OLD; the check was right and the fixture was changed. A second run passed the valid 100 iteration case, and the whole file took about 15 s on that host. The one remaining failure was a message match: PowerShell's concise error view wrapped the validator reason with ANSI colour codes and a gutter. The tests now start PowerShell with plain output rendering and the classic error view, and fail with an explicit message if colour codes still appear. A third run on the same host passed all 36 tests in about 16 s, so every `ScriptExecution` case, including the valid 100 iteration run, has executed the real script under PowerShell 7. Cute Chess itself has still not been run with the script.
- No Cute Chess log of an engine that fails to start was captured, so the exact wording of that case is unknown. The validator rejects it through other conditions (no finished game, empty PGN, missing score line), which the tests cover with constructed input. The disconnect wording (`{White disconnects}`) is from the real #296 tail fixture.
- No real 16 game CLOP log with the script's flags (`-resign`, `-draw`, `-recover`) was available. The adjudication texts that appear in the real phase 21 log are within the validator's vocabulary, but a first real run is the only complete check.
- The recomputed Elo values use the formula of the script version that produced each file. The current script formula floors the numerator and denominator at 0.5 instead of returning no value, and the two agree up to rounding on every row of the five data sets, since no row has a zero numerator or denominator.
