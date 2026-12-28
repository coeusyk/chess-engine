# Continuation history on develop with late quiet pruning: checks without games

Date: 2026-12-28. Candidate: commit `741f1e60` of `feat/continuation-history-22735a51` (PR #602). Baseline: develop `a417664c`, which contains late quiet pruning (#588).

**Status: accepted for develop on 2026-12-28 by an explicit exception of the owner ([decision](#acceptance)). The qualification itself was not passed, under condition 3 of the [preregistration](2026-12-28-continuation-history-requalified-data/prereg.md).** Two mates in 3 meet it ([section](#the-stop-condition-that-is-met)). Parity, suites, context check and native timing pass, and there is no significant net loss of mates (Empyrean I is at -2 on both counts, p 0.87 and 0.69). The owner admitted the build to the gain match on 2026-12-28 as an explicit exception ([decision](#exception-for-the-gain-match)). The exception does not turn the qualification into a pass. The gain match was played on the same day and accepted H1 ([result](#result-of-the-gain-match)): 1,149 games, +21.8 Elo (7.1 to 36.6) with Empyrean I. The check with Classical accepted H1 at [-10, 0] on the same day ([result](#result-of-the-check-with-classical)): 411 games, no loss of 10 Elo, and no established gain with Classical. The sections up to the registration were written before the match.

The first gain match of this rule (frozen build of `feat/continuation-history`) stays void. None of its games or numbers is used here, and its files are unchanged.

## What was merged

The engine diff against develop is line for line the one of the earlier build `4da982fe`. Late quiet pruning and this rule meet in one place, the move loop of `alphaBeta`:

- **What the pruning reads.** It skips a quiet from the fifth move on, with a margin that depends on the index of the move. Continuation history decides which quiets come that late, so it now also decides which quiets are skipped and not only which are reduced.
- **What a skipped move leaves behind.** Nothing. It is skipped before its line key is written, and it is not in the list of tried quiets, so no history lowers a move that was not searched.
- **How much is skipped.** Close to develop with Classical. With Empyrean I the rate moves by about a quarter, in opposite directions on the two sets:

| Quiets skipped, candidate and develop | Total | Per 1,000 calls |
|---|---|---|
| Classical, 31 bench positions | 4,378,893 and 4,765,893 | 236.6 and 229.2 |
| Classical, 40 middlegame positions | 3,441,583 and 3,450,608 | 230.5 and 235.2 |
| Empyrean I, 31 bench positions | 4,044,977 and 4,044,989 | 252.0 and 205.2 |
| Empyrean I, 40 middlegame positions | 3,992,559 and 3,981,467 | 169.7 and 229.8 |

**Pins of the shape of the tree.** Only these moved, and no other expectation was changed. The probes behind the best moves are in `pins.txt`.

| Pin | Against develop `a417664c` | Against the earlier build `4da982fe` |
|---|---|---|
| Node counts, five positions | all five | three |
| Scores and moves of the same positions | two scores, no move | three scores, one move (Rb4xf4 to Ka5-a6) |
| Best move at depth 8, P7 | d1d2 to d7d8q | d1d2 to d7d8q |
| E1 | unchanged, f1f6 | f1b5 to f1f6 |
| E5 | a2e2 to a2a6 | unchanged, a2a6 |

In P7, E1 and E5 the old and the new move both win in the tablebase. With `cont_hist` off the pinned counts are develop's, and with `late_quiet_static` off they are those of `4da982fe`.

## Results

All with one thread. The scripts and outputs are in the [data folder](2026-12-28-continuation-history-requalified-data/).

| Check | Classical | Empyrean I |
|---|---|---|
| Key off against develop, 71 positions, best move and every depth line without time, nodes per second and hash fill | identical | identical |
| `late_quiet_static` off against `4da982fe`, 71 positions | identical | identical |
| Mating moves played, 1,550 known mates, 1,000,000 calls | 1,499 to 1,499 (5 gained, 5 lost) | 1,523 to 1,521 (2 gained, 4 lost, p 0.69) |
| Mates reported | 1,063 to 1,072 (25 gained, 16 lost, p 0.21) | 1,140 to 1,138 (17 gained, 19 lost, p 0.87) |
| Mates in 3 or less (840), reported: newly found, newly missed, still missed at 10,000,000 | 5, 0, 0 | 2, 1, 0 |
| The same, moves played | 1, 1, 1 | 0, 1, 1 |
| False mate lines, illegal moves | 0, 0 | 0, 0 |
| Calls to depth 13, bench positions, geometric mean (95 percent) | 0.949 (0.808 to 1.122) | 0.862 (0.673 to 1.034) |
| Calls to depth 12, 40 middlegame positions | 1.022 (0.907 to 1.153) | 1.111 (0.959 to 1.279) |
| Native time to depth 13, 31 bench positions, median of 7 rounds, limit 1.05 (advisory here) | 0.957 (0.947 to 0.977), pass | 0.977 (0.954 to 1.005), pass |
| Develop against itself in the same rounds | 0.997 (0.915 to 1.008) | 1.006 (0.972 to 1.034) |

- **Context check:** a second record of the moves agreed with the history context at 102,319,951 nodes, 2,864 second passes and 36,479,942 history updates. No update fell inside a second pass, so that path is covered by reading the code only. A planted defect was reported.
- **Skipped quiets in the histories:** the check as preregistered could not see a skipped quiet in the list of tried quiets, which the review found. It was extended and run again on all positions (`context-check.txt`): 34,538,332 late quiets skipped, 18,335 history updates at nodes that had skipped one, and no skipped quiet was penalised. The defect planted for it was reported.
- **Suites:** CI run 52230339800 on `741f1e60` passes.
- **Middlegame calls with Empyrean I:** the sum is 1.36 times develop's. Three positions carry most of it, 22 positions need more calls and 18 fewer. It is a cost seen at one depth, not a measure of strength.
- **Nodes per second** are 0.930 and 0.975 of develop's. The two search different trees, so this mixes the cost of a node with the kind of nodes. The time is still lower, because fewer nodes are searched.
- **Noise of the timing session:** the 0.915 of develop against itself is one round. The other six lie between 0.980 and 1.008. The gain in time with Empyrean I is inside the range of develop against itself.

## The stop condition that is met

Condition 3 says that the build is not qualified when a mate in 3 or less that develop reports or plays at 1,000,000 calls is still missed by the same measure at 10,000,000. No reported mate meets it. Two played ones do:

| | `mates-801`, Classical | `src-29-L33`, Empyrean I |
|---|---|---|
| Moves that force mate in 3 (every legal move tried) | g4g3 only | f2a7 only |
| Develop at 1,000,000 and 10,000,000 | c6d4, no mate reported | f2f3, no mate reported |
| Candidate at the same | e5d4, no mate reported | b1a2, no mate reported |
| Stockfish 18 on develop's move | mate in 9 | mate in 8 |
| Stockfish 18 on the candidate's move | +7.99, no mate found | mate in 8 |
| Develop at 40,000,000 | g4g3, mate in 3 | f2f3, no mate reported |
| Candidate at 40,000,000 | g4g3, mate in 3 | f2a7, mate in 3 |

- **Neither build finds the mate in 3 at either budget.** Develop got the credit because its move, chosen on an ordinary score, leads to a longer mate.
- **`src-29-L33` is an error of the judge.** Both moves mate in 8 by the longer search. The judge's 3,000,000 nodes did not prove the candidate's.
- **`mates-801` is a real difference.** The candidate's move wins, and no mate was found for it. With `late_quiet_static` off the candidate plays develop's move, so the two rules together cause it.

On `mates-801` the last completed depth is 7 at 10,000,000 calls and 8 at 1,000,000. By the code, the smaller budget ends inside depth 8 with a partial result that is taken over, and the larger one ends later in the same depth without one. No build finishes depth 8 at 10,000,000, and all of them do at 40,000,000.

The condition was written for this run, before it, and is not changed after it: the build is not qualified under it. The standing protocol of `search-development.md` is weaker here. It asks that a missed short mate is searched again and explained before a match is proposed, which is done above. It does not replace the stricter rule of this run.

### Exception for the gain match

Decided by the owner on 2026-12-28, after the results above and before any game:

- **`src-29-L33` is classed as a judging error.**
- **`mates-801` is classed as a genuine tactical regression at the specified search budget.**
- **The build may play the gain match all the same.** The reasons are the results over all mates, no correctness defect, the native timing and the independent review.
- **The criterion, the results and the verdict stay as they are.** Condition 3 is unmet, and this record is not cited as a full pass.

The exception covers this build and this match. It does not cover a merge.

## Deviations

- The judge of moves played was Stockfish 18 and not 17.1 as in the earlier runs. Both builds were judged the same way, but the totals are not exactly comparable with the earlier ones.
- Stockfish 18 crashed on one composed position with more pieces than a game can have. That third of the screen ended without results and was run again, with Stockfish 16 as the judge of the two moves in question. No result of it had been seen.

## Review

One independent review of `3e305203` (Gemini Helium, high effort, read only) found nothing blocking and called the integration sound. Its findings on this record are taken in: the status line and one sentence softened the stop condition, the skip counts hid the change of the rate, the pins mixed two baselines, the context check had the gap above, and the registration left out items of the launch note. Left as it is: a quiet promotion is scored by the histories, as develop does with quiet history, and is never skipped by the rule.

## Registration of the gain match

**Authorized on 2026-12-28 under the exception above, and played on the same day as written here.** The text of this section is the one from before the match. It starts only after the owner has confirmed that the machine is free. The header of `launch.ps1` still says that the match is not authorized. The file is left as it is, because its hash is part of this table.

| Item | Value |
|---|---|
| Question | Is continuation history stronger than develop at equal time with Empyrean I? |
| Hypotheses | H0: the gain is 0 Elo. H1: the gain is 10 Elo |
| Expected length | by the formula of the testing policy about 4,750 games for a true effect of 0 or 10 Elo, about 7,900 for 8, and the maximum near 5 |
| New | jar of `741f1e60`, first `-engine`, SHA-256 `f69787201848fddc4597f3c05a72017d3b1a1bf95c9f9e66ccfdc66dcd3bd328` |
| Old | jar of develop `a417664c`, SHA-256 `f10fd431072e3aa9ae97928fa49f9b969ddcbf151e3f41fa9f4dd1e00fc6f6b1` |
| Evaluator, both sides | Empyrean I, network id `vex-own-1`, `StrictNnue=true`, SHA-256 `490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748`, with the vector module |
| Test | SPRT, elo0 = 0, elo1 = 10, alpha = beta = 0.05, bounds of the log likelihood ratio -2.944 and +2.944 |
| Maximum | 8,000 games |
| Conditions | native Windows, 5+0.05, one thread, Hash 16, six games at once, paired openings (`-repeat`), `-recover`, rating report every 10 games |
| Adjudication | resignation at 400 cp for 5 moves, agreed by both engines. Draw from move 40 at 10 cp for 8 moves |
| Openings | `noob_3moves.epd`, SHA-256 `2011193b4854e9a8cfdc05312ca2dbaffa6ceae3abbdee20e2ead2a18a603347`, EPD, 4 plies, random order, seed 20261246, which was in no branch, tag or match folder |
| Prepared files | `arguments.json` `34f372f73a317466`, `launch.ps1` `7928180cc1c81cab` (first 16 digits of SHA-256, copies in the data folder). The arguments equal those prepared for `4da982fe` but for the folder, the jars and the seed |
| Host | exclusive reservation, start check and 8,192 MiB free. More than 5 percent disturbed samples make the match void. `run_match.sh` of the match folder enforces the first three and calls `launch.ps1`, which does not check the host by itself and is not started directly |
| Stops | a crash, a stall or an illegal move, more than 10 losses on time, or 8 hours. `watch_match.sh` of the match folder enforces them and has to run beside the match |
| Start | the hash of `arguments.json` is compared with this table first. `launch.ps1` then checks the jars and the book, builds the arguments again and refuses when they differ from the file |
| H1 accepted | a gain is shown, and not a gain of 10. A Classical check at [-10, 0] with its own seed and approval comes next |
| H0 accepted, or the maximum without a boundary | no demonstrated gain, no merge |

If develop takes another change of the engine before the start, the branch takes it and the checks are repeated.

## Result of the gain match

**H1 accepted at 1,149 games.** By the reading fixed above, a gain is shown with Empyrean I at 5+0.05, and it is not shown to be a gain of 10. The test stopped early, and a run that stops early at the upper bound tends to overstate the gain, so +21.8 is not a forecast.

| Item | Value |
|---|---|
| Score of NEW | 346 wins, 274 losses, 529 draws, 53.13 percent |
| Log likelihood ratio | 2.97, upper bound 2.944. Computed again from the counts: 2.972 |
| Elo | +21.8, 95 percent interval 7.1 to 36.6 from single games, 7.0 to 36.2 from the 573 complete pairs of openings |
| Pairs, by points of NEW out of 2 | 0: 34, 0.5: 123, 1: 197, 1.5: 176, 2: 43 |
| Archive | the validator reports `COMPLETE_BOUNDARY`, and a count of the PGN gives the same score. No game was abandoned and none was lost on time, and there was no illegal move, crash or stall. Five games were in flight at the boundary and are not counted, and three finished games have no partner because of that |
| Play | 12.40 against 12.47 plies of mean depth, 0.1164 s a move on both sides, longest move 0.26 s |
| Host | start check passed. None of 85 samples was disturbed (limit 5 percent). Mean CPU of the host 41.7 percent, least available host memory 7,522 MiB, no swapping |
| Time | 46 min on 2026-12-28 |
| Files | `match.pgn` `fc36a78adcfeb435`, `match.log` `9cedb29c03d90b43`, provenance `6bc172c0936fd415` (first 16 digits of SHA-256), kept with the monitor files outside the repository. Both jars, the network, the book, the arguments and the launch script had the registered hashes before and after the match |

The match started at the second attempt. At the first one the start check refused the host, because another process had used 1.47 s of processor time in 60 s (limit 1.0). No game was started then, and the record of the refusal is kept. The second attempt was approved separately and used the same check with the same limits after two idle minutes.

What the result does not say: nothing was measured with Classical, the default evaluator. `mates-801`, the tactical regression on record, was found with Classical, and the match does not remove it.

The owner accepted this result on 2026-12-28.

### Failed analysis after the match

`tools/sprt.ps1` runs an optional analysis of the PGN after a valid run (`tools/sprt_pgn_pipeline.py`). It ended with `ModuleNotFoundError: No module named 'pgn_pipeline'`. The match folder was made from the files of `tools/` without its subfolders, and this module is one of them. The launcher treats the analysis as separate from the verdict and exits with 0. The game log, the PGN, the validator and the host samples were complete before it and do not use it, so the match stands and is not repeated. The folder is left as it is, and the same message is expected after the check with Classical.

## Registration of the check with Classical

**Authorized by the owner on 2026-12-28, before the first game, and played on the same day as written here.** It starts only when the other session on the machine is quiet, two further minutes have passed, and the owner has confirmed that the machine is free. The start is tried once. If the host check refuses, nothing is repeated without a new approval.

Everything is as in the registration of the gain match, except:

| Item | Value |
|---|---|
| Question | Does the rule lose strength with Classical? |
| New and old | the same two jars, so that both tests judge one build. `EvalType=Classical` on both sides in place of the three network options |
| Test | SPRT, elo0 = -10, elo1 = 0, alpha = beta = 0.05, bounds of the log likelihood ratio -2.944 and +2.944, at most 8,000 games |
| Hypotheses | H0: the loss is 10 Elo. H1: there is no loss |
| Openings | the same book, seed 20261247, which was in no branch, tag or match folder |
| Prepared files | `arguments.json` `2491fcc41cc47c87`, `launch.ps1` `1bf89b06a2803472` (first 16 digits of SHA-256, copies in the data folder as `classical-arguments.json` and `classical-launch.ps1`). The arguments differ from those of the gain match in the evaluator options, the two bounds, the output path and the seed only |
| H1 accepted | a loss of 10 is rejected in favour of no loss. It is not a proof of zero regression, and a small loss can pass |
| H0 accepted | a consequential regression with Classical. No merge on this evidence, and any use with Empyrean I alone is a separate decision of the owner |
| 8,000 games without a boundary | inconclusive, no merge on this evidence |

No outcome merges the build. The exception to condition 3 stays an exception, `mates-801` stays an unresolved tactical regression, and the acceptance is a separate decision of the owner after the check.

## Result of the check with Classical

**H1 accepted at 411 games.** By the reading fixed above, a loss of 10 Elo is rejected in favour of no loss. The interval lies above 0, which points to a gain with Classical as well, but the test was registered as a check against a loss and not as a gain test.

| Item | Value |
|---|---|
| Score of NEW | 161 wins, 102 losses, 148 draws, 57.18 percent |
| Log likelihood ratio | 2.96, upper bound 2.944. Computed again from the counts: 2.958 |
| Elo | +50.2, 95 percent interval 23.5 to 77.6 from single games, 24.1 to 75.4 from the 205 complete pairs of openings |
| Pairs, by points of NEW out of 2 | 0: 9, 0.5: 37, 1: 75, 1.5: 55, 2: 29 |
| Archive | the validator reports `COMPLETE_BOUNDARY`, and a count of the PGN gives the same score. No game was abandoned and none was lost on time, and there was no illegal move, crash or stall. Five games were in flight at the boundary and are not counted, and one finished game has no partner because of that |
| Play | 12.41 against 12.44 plies of mean depth, 0.1185 and 0.1184 s a move, longest move 0.27 and 0.28 s |
| Host | start check passed at the single attempt. 1 of 32 samples was disturbed (3.1 percent, limit 5): 92.8 percent processor use of the host 3 s after the launch, when the engines start. Mean CPU of the host 42.4 percent, least available host memory 8,046 MiB, no swapping |
| Time | 17 min on 2026-12-28 |
| Files | `match.pgn` `334e60491d3058d0`, `match.log` `e21cc7b344cade6e` (first 16 digits of SHA-256), kept with the monitor files outside the repository. Both jars, the book, the arguments and the launch script had the registered hashes before and after the match |

The estimate is larger than expected of a change to the order of quiet moves, so the archive was looked at for a cause other than strength. None was found: NEW is ahead in each quarter of the match (0.588, 0.549, 0.617, 0.534), no game occurs twice, each opening was played at most twice, and both sides used the same time and options. What remains is a short match that stopped at its upper bound, which overstates the size. The number is not a forecast and is not evidence that the rule is worth more with Classical than with Empyrean I: the two intervals overlap.

By colour, a look taken after the result and not a registered question:

| Match | NEW as White | NEW as Black | Develop as Black |
|---|---|---|---|
| Empyrean I | 0.564 | 0.498 | 0.436 |
| Classical | 0.563 | 0.580 | 0.437 |

NEW scores more with Black than develop does in both matches. The level score with Black under Empyrean I is therefore no weakness of the rule, because Black starts at a disadvantage there. White scored 0.533 over all games with Empyrean I and 0.491 with Classical, a difference that chance can explain (about 1.8 standard errors).

The optional analysis after the match failed with the same missing module as before, as expected.

The match does not settle `mates-801`, which stays an unresolved tactical regression, and it does not turn the qualification into a pass. At this point the build waited for the acceptance decision of the owner.

## Acceptance

Decided by the owner on 2026-12-28, after both matches: the build is accepted and may be merged into develop.

- **`mates-801` is accepted as a known tactical regression, by explicit exception.** With Classical at the specified search budget develop answers it with a move that mates in 9, and this build answers with a winning move without a mate. The regression is neither repaired nor explained away.
- **The qualification stays failed.** Condition 3 of the preregistration was not met. The first exception admitted the build to its matches, and this one admits it to develop. Neither is cited as a pass.
- **The two matches answer two questions.** The test with Empyrean I was a gain test at [0, 10], and it shows a gain. The test with Classical was a check against a loss at [-10, 0], and it rejects a loss of 10 Elo. The +50.2 Elo of that check is not an established gain with Classical and is not cited as one.
- **Both sizes come from tests that stopped at their upper bound**, after 1,149 and 411 games. Such estimates are too high on average, and their intervals are not corrected for the stop.

The engine that is merged is the one that was played. After `741f1e60`, the commit of the match jar, the branch changed documentation and evidence files only. develop is `a417664c`, the baseline of both matches.

Kept with this record: both valid matches, the void match of the frozen build with its branch and folder, and the refused start of the gain match.
