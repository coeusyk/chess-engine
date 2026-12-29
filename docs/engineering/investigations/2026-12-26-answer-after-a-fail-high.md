# The answer after a fail high: studied, built, not played

When the hard limit cuts an iteration after a root move has failed high, Vex answered with the previous depth's move or with an exact score of the running pass, and the move that had just beaten the window was dropped. An offline study registered before any count found that playing that move is better on the measures it had, in a case that is uncommon. The rule is built on `feat/answer-after-fail-high` from develop `722c336a` and reproduces the study cut for cut. No match has been played, so playing strength is unknown. A second check supports the choice of the move and not its printed score. The rule was against the decision in #356 that a bound from an aborted iteration is never played ([why](#356-covers-this-case)). The owner amended that decision narrowly on 2026-12-26, and the rule was then brought onto develop `ae50e6bc`, narrowed in one point and qualified ([amendment and qualification](#amendment-of-356-and-qualification-2026-12-26)). The final form, which acts on a cut by the clock only, was qualified again on 2026-12-27 ([the final form](#the-final-form-clock-only-436f0410)). After a review of the clock condition it got four tests and was repeated on develop `22735a51` ([after the review](#after-the-review-of-the-clock-condition)). On 2026-12-28 develop took late quiet pruning (#588), and the change was carried onto develop `a417664c` and checked again ([section](#on-develop-a417664c-2026-12-28)). On 2026-12-29 it was carried onto develop `ea35fde3`, with continuation history (#602) and the root fallback (#608), ten test cuts were recaptured and the checks were made again ([section](#on-develop-ea35fde3-2026-12-29)). The registered screen of 2,000 games with the two jars built there passed: +16.2 Elo, standard error 5.8, threshold -9.2 ([result](#result-of-the-screen-2026-12-29)). It excludes a large loss with Empyrean I and shows no gain.

## The rule

An iteration of the first principal variation is cut. A root move `m` failed high in an earlier pass of the same depth and has not been searched to the end again since. Then `m` is played, ahead of the previous depth's move and of a lower exact score that another move has in the cut pass. A mate or tablebase score of `m` leaves the answer as it was. So does a move of the cut pass that has already scored above the bound of `m` (added on 2026-12-26; the study and the replay below had `m` ahead of it). Only a cut by the clock counts, `go movetime` included. A `stop` command, a cancellation and a node limit give develop's answer (since 2026-12-26). The test is whether the hard limit of the running search has expired when the cut pass is handed back, so a `stop` or a node limit that cuts after the limit has also expired counts as the clock. The study, the replay and the 1,000,000 node screen below cut by call and node budgets as a stand-in for the clock and were made before that limit. `-Dvex.failhighanswer=off` restores develop.

When `m` already is the move that would be played, nothing changes: develop's score, depth, line and reports stay. That move is the exact move of the cut pass where it is adopted, and otherwise the last completed depth's. The last depth's move is searched first in every pass, so while a fail high by it stands the cut pass has finished no move, and one comparison with the last depth's move covers both cases. This narrowing came from the independent review. It changes the played move in no case, so the study still applies.

The key is a property of its own, like `vex.partialroot`, and not a `vex.off` key. Three existing tests pin the set of `vex.off` keys and require each of them to change a fixed depth tree, which this rule never does.

## The study

Plan SHA-256 `52b86faee18652b4c5a0f37df35d70126ffa93f992fa9b4b6e46b04b44f29585`, written before any count ([plan](2026-12-26-answer-after-a-fail-high-data/plan.md)). All 2,956 positions of the time by effort study (1,000 Classical, 1,956 Empyrean I) were logged again with a temporary root logger: fresh `Searcher`, 16 MB, contempt 0, one thread, 1,000,000 calls, develop `722c336a`. A cut is that log stopped at a call budget: the position's own simulated hard limit, or ten fixed budgets from 10,000 to 330,000 calls. The test uses the cuts of at most 333,333 calls where `m` differs from the move played today (658 cuts in 479 positions). The reference is the final move of the same search carried to 1,000,000 calls. Static loss is measured with a fresh search of the child position after each move.

| | Classical | Empyrean I | pooled |
|---|---|---|---|
| Positions where `m` agrees with the reference more often | 77 | 184 | 261 |
| Positions where today's move does | 21 | 76 | 97 |
| Tied, left out | 17 | 104 | 121 |
| Mean static loss, `m` minus today (cp) | -27.4 | -31.9 | -30.8 |
| Changed moves per 100 moves, own clock | 0.16 | 0.73 | 0.55 |

The one sided sign test on positions gives p = 8.6e-19. The static loss supports the result on its own: that of `m` is lower in 305 positions, higher in 147 and equal in 27 (median difference -17 cp; one sided sign test p = 4.3e-14, computed after the decision). Without the 4 positions whose difference is 500 cp or more the mean is -31.3 cp. In 44 of the 658 cuts (in 42 positions) today's move was a third move with an exact score, and `m` still did better there: it agrees with the reference in 17 of those cuts against 7, and its static loss is lower in 28 and higher in 16, by 27 cp on average.

The decision rule needed p below 0.05 pooled, `m` ahead with each evaluator, a mean loss not worse, and at least 0.3 changed moves per 100. All four held.

**How often.** 412 of the 2,956 positions reach the hard limit in the simulation at their own clock, 44 more run beyond the logs, and 17 are in the case with another move: 0.55 moves in 100, or one move in three games per engine. With Classical alone it is 0.16 in 100. These rest on few events. Counted without the weighting by game length the 17 positions are 0.58 percent (95 percent interval 0.34 to 0.92, only just above the bar of 0.3), 2 of 1,000 with Classical (0.02 to 0.72) and 15 of 1,956 with Empyrean I (0.43 to 1.26). The intervals cover sampling of positions and not the error of the simulator.

In 44 positions (23 Classical, 21 Empyrean I) the simulated hard limit, at most 960,020 calls, lies beyond the last root move that the log shows as finished, so the simulation cannot tell what happened. They count as not cut and stay in the denominator. The simulator reaches the hard limit less often than the matches did: 11.5 and 15.2 percent of all logged positions against 22.2 and 27.3. The plan quotes 12.0 and 16.5 percent, which are the rates of the half of the positions that calibrated the simulator. Scaled by the ratio to the matches the frequencies are 0.31 and 1.32, which is a rough correction and was not used for the decision.

**How often the move stays the same.** `m` is already today's move in 1,572 of all 2,243 cuts in the case (70.1 percent), and in 18 of the 35 cuts at the own clock.

**What the study does not show.**

- Its own clock sample alone is too small to decide anything: at most 333,333 calls it has 2 positions for `m` and 2 for today's move. The decision rests on the fixed budgets, where the direction holds in each budget band.
- Classical alone is below the frequency bar, which was registered as pooled.
- The reference is the same search carried on. After a fail high it goes on to order `m` first, so agreement favours `m` by more than the budget ratio suggests. The static loss does not share that path.
- A static loss measured by Vex's own search is not a proof of a better move, and none of this is an Elo figure.
- Calls stand in for time and every search starts with a cold table.

Validity: the new and old logs give the same final move and finished iterations on all 2,956 positions, the replayed move of today equals the simulator at every own clock cut, a real engine cut by a node budget played the replayed move in 400 of 400 sampled cuts, and no pass log has a fail high that is not the last move of its pass. `python3 decide.py` in the [data folder](2026-12-26-answer-after-a-fail-high-data/) recomputes the counts from the tables there.

## The build

`searchRootWithAspiration` keeps the last pass that failed high. `searchRoot` forgets it when it finishes a search of that move. When a pass is cut and the failed pass is still held, with another move than the last depth's, it is returned in place of the cut one. The state is one field, a comparison per finished root move and one record per cut. A search that is not cut is not touched.

The score of the played move is a lower bound, and it can come from a zero window search (any root move after the first). It is marked as one where it is shown: `score cp N lowerbound` in UCI and `"bound": "lower"` in the score of the REST stream. `IterationInfo` carries the mark.

### Who reads the score or the line of such an answer

This applies only where the played move differs from develop's.

| Reader | What it gets |
|---|---|
| UCI `bestmove` | `m`. The ponder move is the second move of the failed pass's line. That line comes from a node that failed low: its moves are legal, but it is not a principal variation |
| UCI info line | Depth of the cut iteration, `score cp N lowerbound`, the line. Cute Chess 1.5.1 reads a bound as an exact score, so a PGN and score adjudication see `N` |
| `SearchResult` of the search | `scoreCp` holds `N` and `lowerBound` is true (mark added on 2026-12-26) |
| `go mate` hold | Reads `scoreCp` for a mate within the limit. A bound is never a mate score, so it cannot satisfy the hold |
| SMP diagnostics on stderr | `main_score_cp=N main_score_lowerbound=true` (mark added on 2026-12-26). The time diagnostics print no score |
| REST analysis stream | The info event marks the bound. It is reached only with `movetime`. The `bestmove` event has no score |
| REST evaluate | Not reached: it searches to a depth, and a cancelled search is reported as an error |
| Self-play data and diversity selection | Use completed iterations only, so the line never becomes a sample |
| Eligibility smoke, bench | A bound check, and fixed depth searches that are never cut |
| `tools/uci_driver.py` | Drops every info line with `lowerbound` or `upperbound`, so a caller gets `bestmove m` with the score of the previous depth, which belonged to another move. Its users here search to a depth, which is never cut |
| Time statistics | No counter for the new rule. `partialRootAdopted` and `partialRootChangedMove` are no longer set where the rule takes precedence over an adoption |
| Lazy SMP helpers | Run the rule but answer nothing. The shared table is unaffected |

MultiPV applies the rule to the first line only. `searchmoves` is respected, because the failing move comes from the same filtered move list.

### Why a move that stays the same is left alone

The first form of the build also replaced the report when `m` was already today's move. The move was the same and only the printed score rose: in the replay of that form 62 of 1,200 other cuts differed from develop in score alone, by 25 to 89 cp (median 50, mean 39.5), and Cute Chess takes such a bound as an exact score. That is most of the cuts in the case (1,572 of 2,243), with nothing gained in play.

### #356 covers this case

**The rule is against the decision in #356, in its wording and in its reason.** An independent check on 2026-12-26 read the issue again ([section](#second-check-of-2026-12-26)).

- **Wording.** The criterion is that "a bound result from an aborted iteration is never played", and the comment of 2026-12-03 names the case: "only an exact score, never a fail-high lower bound or a null-window result". An iteration there, as in the code, is a depth with all its aspiration passes. That the pass which failed high had finished does not take its move out of the aborted iteration.
- **Reason.** The issue lists a fail high under an aspiration window, a null window search and a pending re-search as the reasons for the criterion. This case has all three.
- **The test does not notice.** `PartialRootResultTest` pins `isExactRootScore`, and the new path does not call it. It stays green although the property it stands for no longer holds.
- **#240** has a criterion that this rule touches too: "Aborted retries do not replace the last completed iteration".

The criterion was a precaution. No game or bug is on record behind it, and #356 itself was opened because a cut iteration was thrown away. So the data below can be a reason to amend it. That is a decision of the owner, and until it is made the rule is not a candidate for a match or a merge. It was made on 2026-12-26 ([below](#amendment-of-356-and-qualification-2026-12-26)).

## Evidence for the build

**Tests.** `FailHighAnswerTest` takes its positions, budgets and moves from the study's logs: the plain case with both evaluators, precedence over an exact third move, depths 9 and 10, a later pass that has not reached `m`, a move searched again, a fail low that has reached it, a mate score, a move that is the last depth's already (the whole output must equal develop's), and the key. Each of the groups that test the rule was seen failing before its code. Removing the clearing fails two tests, and removing the mate condition, the same move condition or the reading of the key fails one each. No existing test was changed. This describes the tests as written on the earlier baselines. On develop `a417664c` eight cuts were replaced, with budgets and moves read by a root logger and not taken from the study's logs ([below](#recaptured-test-cuts)).

**Replay against the study.** Develop, the candidate and the candidate with the key off, on the 658 test cuts and on 1,200 other cuts (seed 20261226, 600 per evaluator, from all logged positions at the fixed budgets). The table is `replay.tsv` in the data folder.

| Check | Classical | Empyrean I |
|---|---|---|
| Test cuts: the candidate plays `m`, marked as a bound, with the study's score | 170 of 170 | 488 of 488 |
| Test cuts: develop plays the study's move of today | 170 of 170 | 488 of 488 |
| Test cuts: key off plays develop's move | 170 of 170 | 488 of 488 |
| Other cuts: key on, same move, score, depth and nodes as develop | 600 of 600 | 600 of 600 |
| Other cuts: key off, same move, score, depth and nodes as develop | 600 of 600 | 600 of 600 |

In all 1,858 searches of each of the three runs the reported line starts with the answer and every move in it is legal. The candidate plays the move of its first form, before the narrowing, in all 1,858.

**Fixed depth.** 31 bench positions at depth 13 and 40 middlegame positions at depth 12, both evaluators, key on and off: every info line and best move as develop on all 142 searches in both settings.

**Known mates.** The 1,070 positions at 1,000,000 nodes, develop against the candidate, where a node limit also cuts.

| | Known mates | Develop | Candidate | Lost / gained | Best move differs | Errors, illegal moves, wrong mate lines |
|---|---|---|---|---|---|---|
| Classical | 1,050 | 730 | 730 | 0 / 0 | 23 positions | none |
| Empyrean I | 1,050 | 771 | 771 | 0 / 0 | 21 positions | none |

A different best move in these positions is not a finding in either direction: none of them turned a found mate into a missed one or the reverse. The reported line differs in those 23 and 21 positions and in no other (the first form also changed the report in 100 and 82 positions where the move stayed), and the best move is that of the first form in all 2,140 searches.

**Suites.** On WSL2: engine-core 1,063 tests, engine-uci 178 and chess-engine-api 46, with no failure and 24 skipped in the first two.

## Native time to depth gate

PASS with both evaluators. `tools/native-bench-pairs.ps1`, the 31 bench positions at depth 13, 7 paired rounds in rotated order, judged by `tools/bench_gate.py`, on native Windows from 00:21 to 00:27 UTC on 2026-12-26 after a passed quiet host check. Candidate built natively from `7950169b`, jar SHA-256 `83da63dfba1b051894c3f73b20e198bd1c3554a24c0c7c4cbc712d93f8bd61f9`, against develop `722c336a`, `e0ebee3c247962aec065266c8b9322dc25097408ffcf763bcf67cc95e9abc1f1`. The runs and verdicts are in `gate/` in the data folder.

| Evaluator | Median time ratio | Rounds | Nodes, both sides |
|---|---|---|---|
| Classical | 0.992 | 1.034, 1.011, 0.982, 0.993, 0.992, 0.988, 0.992 | 4,393,349 |
| Empyrean I | 1.000 | 0.982, 0.998, 0.989, 1.024, 1.007, 1.000, 1.013 | 4,511,289 |

The table above is of the first form. The gate was run again on the current jars.

**Final form (2026-12-28). PASS with both evaluators.** Native Windows, 4:02 to 4:14 AM IST, under an exclusive host lock: the production bench, the 31 positions at depth 13, 7 rounds with rotating order and five variants in one session, judged by `tools/bench_gate.py`. The preflight checks read a CPU load of 1.7 and 1.4 percent with 14,303 and 13,450 MiB free. The reference is develop `22735a51`, jar SHA-256 `bb64287f2a15d57c600b44ddfabd75a3cb8b7b4f941abd796005a628bfe37390`. The candidate was built again on the host from a clean checkout of `6032e96f` and is byte identical to the registered jar, `a38f97f2fb878bc0f409e050879e112c94600b99eb0cef2ac1d8de65492abfaf`. The raw output of this session is not in the data folder.

| Evaluator | Median time ratio, candidate (rounds) | Median time ratio, develop a second time (rounds) | Nodes, both sides |
|---|---|---|---|
| Classical | 0.999 (0.983 to 1.005) | 1.004 (0.997 to 1.014) | 4,387,839 |
| Empyrean I | 0.996 (0.969 to 1.015) | 0.994 (0.966 to 1.014) | 4,660,948 |

**This result does not carry over to develop `a417664c`.** The two jars of that session are superseded. The gate has to be run natively on the jars of the registration before a launch. It was, on 2026-12-29 for develop `ea35fde3` ([section](#on-develop-ea35fde3-2026-12-29)).

## Searches on a real clock

All checks above cut the search by a node budget. 1,500 positions of the study were searched once more over UCI, each with `go wtime btime winc binc` and the time its game had left at that move, with Empyrean I, one thread and 16 MB (`clock_smoke.py`, seed 20261226, output `clock-smoke.txt`). The build was a local trial merge of this branch with #584, #585, #586, #589 and #590, jar SHA-256 `3bce821b9fc03e94429d9ed82b6b81efaba28b59cffdec0f10a5569e00eb9869`. The host was shared, so this checks behaviour and is no timing.

- No illegal move, no illegal ponder move, and the last line with a variation shows the played move in all 1,500.
- 15 answers were a move that failed high and is not the last depth's, which is 1.0 percent (95 percent interval 0.56 to 1.64). The study gives 0.73 percent for Empyrean I, and 1.32 scaled to the hard limit rate of the matches.
- The slowest answer took 234 ms.

## Second check of 2026-12-26

A separate investigation of the rule, with its own plan fixed before any count (`second-check/plan.md`, SHA-256 `170e6fcaa2f4f8a57e3aa47dbf658c96600fe9638d75eeb5da29ffb82abea133`). `m` is the move that failed high, "today" the move develop plays at the same cut.

**A completed fail high is enough evidence for the move and not for its score.**

| Question | Finding |
|---|---|
| Is `m` the better move? Stockfish 18, 1,500,000 nodes, each move alone, 479 positions | +0.029 expected score for `m` (95 percent +0.016 to +0.042). `m` better by more than 0.02 in 116, today's move in 67 |
| The same with Vex, 3,000,000 calls, each move alone | +31 cp for `m`, better by more than 20 cp in 219, worse in 87 |
| With Classical alone (115 positions) | +0.013 by Stockfish, and the interval includes 0 (21 against 19). Not decided |
| Does a completed depth choose it too? | `m` in 442 of 642 cuts (69 percent), the last depth's move in 122 (19), a third move in 78 (12) |
| Does the bound hold when `m` is searched again? | In 311 of the 643 cuts with a later search of `m` (48 percent) |
| What is the printed score? | In 611 of 658 cuts exactly the upper edge of the window, which is the previous score plus 25 or 50 cp. It says nothing about the size of the gain |

- **The share that holds, against the plan.** The plan counted it against the mechanism if fewer than half of the fail highs that were searched again held. Over all fail highs in the logs 56.3 percent hold: 58.7 percent of those by the first move and 49.9 percent of those by a later move, which come from a null window. The rule acts on later moves only, and there, as in the 658 cuts, the share is just below half. The criterion is met for all fail highs together and missed for the kind that matters here.
- **Across depths.** The comparison is not one of two depths. The last depth's move is searched first in every pass, so when `m` fails high that move already has a result of the same depth below the bound.
- **Where today's move stays better.** Both graders prefer it in 32 positions. No condition fixed beforehand separates them (depth, several fail highs, a fail low of the old move, captures, the size of the excess, an exact score of another move), so no restriction is proposed. Two of the conditions have an interval that excludes 0, one in each direction, and each rests on two positions. In 22 of their 38 cuts the completed depth also chose `m`.
- **One logical gap.** `m` goes ahead of an exact score that is not below its bound. It occurred in 2 of 658 cuts, without harm.
- **State.** After each of the 658 cuts the same `Searcher` searched a second position, with identical move, score, depth, nodes and line on both builds. The root stores no table entry, killer or history for a cut pass.
- **Line.** Legal and started by the answer everywhere, also with MultiPV, `searchmoves`, contempt and fixed depth. The ponder move of such an answer is weak: it is Stockfish's reply in 8 of 39 cases, against 47 of 100 for other answers (`second-check/ponder.out`).

An independent review of this section (Gemini Helium, high effort) agreed with the reading of #356 and found nothing blocking. The share against the plan and the note on two conditions come from it.

**Real clock, alone on the host** (`clock_real.py`, conditions fixed in its header, summary in `second-check/clock_real.out`). 1,500 positions with both evaluators, develop `722c336a` and this branch in turn, each on the clock its game had. PASS: no illegal answer or ponder move, the last line is always the answer, no search past its hard limit with either build, and the rule decided 9 searches (0.60 percent). It replaces the check above, whose raw output was not kept and which ran Empyrean I only.

## Amendment of #356 and qualification (2026-12-26)

The owner lifted the ban of #356 narrowly on 2026-12-26: a completed root pass that establishes a valid fail high lower bound may select the move when the clock expires, subject to verified root search semantics, and no bounded or unfinished result is shown as exact. The old wording, the new rule and its limits are in the entry "#356 is amended" in [dev-entries/misc.md](../../../dev-entries/misc.md). The decision names the clock, and the owner confirmed on the same day that it covers the clock only, `go movetime` included, and neither `stop` nor a node limit. The rule reads the hard time limit of the running search (`clockExpired`) and is off without one. Tests cover a node limit, a stop command and a timed search that is cut before its time, and all three fail without the condition. The replay was not run again: with the clock condition met the choice of the move is the same code, and a node limit now gives develop's answer. A replay with the clock condition set, and one without it, are due before a match.

The branch was merged with develop `ae50e6bc`, which has #584, #585, #586, #589 and #590. The engine code merged without a textual conflict. #584 changes the trees of nodes that would claim to be mated, below the root only, so some cuts of the study fall differently. #590 lets `go movetime` use its whole time, so such a search is now cut more often and the rule decides more often there. #589 is a test, and #585 and #586 are documents. Develop `63c497ad` (#592) was merged afterwards: it raises `go movetime 0` to 1 ms instead of ending the process, and such a search ends before an aspiration window is used, so the rule does not reach it.

### One narrowing

The build also played `m` when the cut pass had already scored another move exactly above the bound of `m`. Nothing the search had established supports that choice, so the cut pass now keeps its answer. A score equal to the bound leaves the rule in force, since `m` is then at least as good. The same condition yields to a mate that the cut pass has found, which is no exact score. In the 658 cuts of the study two are of this kind, `nnue-1529` (575 against 571) and `nnue-1845` (121 against 117). In both the higher score is the last depth's move, and the completed depth later chose `m`, so the narrowing gives up two cases where the old choice held. It changes no other of the 1,858 replayed searches.

### Semantics, by reading and by test

| Point | What holds | Test |
|---|---|---|
| Finished against unfinished | `searchRoot` returns before an unfinished move is recorded, and a cut pass is never stored as a fail high | `anUnfinishedResearchIsNotPlayedAndDoesNotReplaceTheFinishedFailHigh`, `anUnfinishedResearchWithoutAFinishedFailHighDecidesNothing` |
| What the bound is | The root has no reduction and no pruning. A later move can fail high from its zero window search alone, which is a lower bound of a selective search and not a proof (48 percent hold when searched again) | second check |
| Repeated fail highs | The later one is held | `theLaterOfTwoFailHighsIsPlayed` |
| A fail low, or a new result of `m`, after the fail high | The held pass is forgotten once `m` has been searched to the end | `aMoveRefutedByTheNextPassIsNotPlayed` and two tests on study cuts |
| Across depths | The bound is at least the last depth's score plus 25, and the last depth's move is searched first in every pass | study cuts |
| A higher score or a mate in the cut pass | The cut pass keeps its answer | `aBoundDoesNotOutrankAHigherScoreOfTheCutPass`, `aHigherExactScoreOfTheLastDepthsMoveIsKept`, `aMateFoundByTheCutPassIsNotPassedOverForTheBound` |
| MultiPV, `searchmoves`, threads, ponder | First line only. `m` comes from the filtered root list. Only the main thread answers, and helper results reach diagnostics alone. A ponder search is a clock search after `ponderhit` | behaviour check below, earlier UCI runs |
| The line | Starts with the answer and is legal. The second move, the ponder move, comes from a node that failed low: legal, not a best reply | replay, behaviour check |
| Never shown as exact | `lowerbound` in UCI, `"bound": "lower"` in the REST stream, `SearchResult.lowerBound`, and `main_score_lowerbound` in the SMP diagnostics. The other readers of `SearchResult.scoreCp` cannot meet a bound ([below](#who-can-take-the-bound-for-a-score)) | `UciInfoLineTest`, `ApiCorrectnessTest`, `FailHighAnswerTest`. The `true` value of the diagnostic field has no test since the clock only form ([below](#the-final-form-clock-only-436f0410)) |
| State after a cut | Board, evaluator, history and table are as without the rule | `theRuleChangesNoSearchState`, second check |

Each new condition was checked against its test: without the narrowing three tests fail, keeping the first of two fail highs fails one, and never forgetting a searched move fails three.

### Who can take the bound for a score

Every reader of `SearchResult.scoreCp` in the repository was checked. Only a search that is cut can carry a bound.

| Reader | Can it meet one |
|---|---|
| UCI `go mate` hold | Meets it and is unaffected: it asks for a mate within the limit |
| UCI SMP diagnostics | Meets it and marks it |
| REST evaluate | No. It searches to a depth, and a search that a newer request cuts is answered with an error before the score is read |
| Eligibility smoke, bench, `Phase21ControlHarness`, `Phase21DecisionTrace`, `ReleaseComparisonHarness` | No. Fixed depth searches without a stop |
| Self-play | Reads completed iterations only |
| `Replay.java` of this record | Cuts by nodes and records the mark of the info line beside the score |

`tools/uci_driver.py` reads UCI output and not this record. It drops lines marked `lowerbound`, so a caller that cuts a Vex search by nodes would pair `bestmove m` with the score of the previous depth. No caller can meet that: the two that run Vex, `warm_tt_sequence.py` and `reference_label_audit.py`, search to a depth, and the callers with a node budget label positions with Stockfish. It is not changed.

### Where the move that failed high is not the better one

The engine plays it all the same, because at the moment of the cut nothing says so. What the earlier evidence shows: Stockfish 18 prefers the old move by more than 0.02 in expected score in 67 of the 479 positions (and `m` in 116), Vex by more than 20 cp in 87 (and `m` in 219). Counted in cuts, a difference of 0.25 or more goes to `m` 64 times and to the old move 20 times. Where a later search contradicted the bound, the two moves are even (49 against 50 positions, computed after the decision), which is not known at the time of the cut.

On the trees of develop `722c336a` to `22735a51`, `theRestOfTheDepthCanTakeBackTheMoveThatFailedHigh` pinned three such positions, in each of which the finished depth returns to the old move:

| Position | Rule plays | Old move | Stockfish 18 |
|---|---|---|---|
| `classical-21`, 330,000 nodes | `f4b8` | `a7a8q` | a won position becomes mostly a draw: +63 against +488 |
| `classical-980`, 10,000 nodes | `f3g5` | `c3d4` | -176 against -43 |
| `nnue-121`, 15,000 nodes | `h6e3` | `h6g6` | mated in 7 against -656, both lost |

On develop `a417664c` the test pins an Empyrean I position, `nnue-1252` (`e3f2` against `e3d2`, Stockfish 18 as recorded +72 against +142), in place of `classical-21`, where nothing fails high by `f4b8` any more. The other two rows are still pinned.

The held score is never a mate or tablebase score, but the move can still be a losing one by mate, as the last line shows. In the other direction, in `classical-851` the old move is the one that gets mated (in 3) and `m` is not. A tablebase score cannot take part: a probe inside the tree returns a tablebase win or loss score, which is excluded, or 0 for a draw, and a root probe answers before any window pass.

### Verdict

The mechanism holds after the narrowing and qualifies for the screen proposed below. That is a statement about its semantics and its behaviour. Playing strength is not measured.

### Checks on the merged tree

The replay harness of the study was run again on its 1,858 cuts, develop `ae50e6bc` against the candidate with the key on and off, with these criteria fixed before the runs. A fourth run of the merge without the narrowing (`244c1378`) was added after the first reading, to tell the narrowing from the tree change. The table, the scripts and the outputs are in [merged/](2026-12-26-answer-after-a-fail-high-data/merged/).

| Check | Result |
|---|---|
| Key off: move, score, depth and nodes of develop | 1,858 of 1,858 |
| Key on differs from develop only as a marked bound with another move | 651 differ, all so |
| The 1,200 cuts outside the test set equal develop | 1,200 of 1,200 |
| Reported line starts with the answer and is legal | all, in all three runs |
| Test cuts that play the failing move of the study | 651 of 658. Two are the narrowing, and in five the tree of #584 differs: develop already plays `m` in two, and `m` no longer is the failed move in three |

- **Fixed depth.** The 31 bench positions at depth 13 give the same node count per position for develop, the candidate and the key off: 4,387,839 with Classical and 4,660,948 with Empyrean I.
- **Real clock behaviour.** 780 UCI searches on 60 positions with Empyrean I (clock 20 ms to 6 s, movetime 1 to 700 ms, nodes, `go infinite` and `go ponder`), on a shared host: exactly one `bestmove` each, no illegal move or ponder move, no answer after the clock it had, 11 answers with a bound. No timing is reported from it.
- **Suites.** engine-core 1,082 tests, engine-uci 178 and chess-engine-api 46, no failure, 6 and 9 skipped in the first two.
- **Known mates.** 1,050 known mates among the 1,070 positions at 1,000,000 nodes, develop `ae50e6bc` against the candidate: 729 to 729 with Classical and 769 to 769 with Empyrean I, none lost or gained, no error, illegal move or wrong mate line. The best move differs in 18 and 16 positions, which is no finding in either direction.
- **After the mark in `SearchResult` and develop `63c497ad` (`82ac52cb`).** engine-core 1,082 tests, engine-uci 185 and chess-engine-api 46, no failure. The bench node counts equal those of develop `63c497ad` on all 31 positions with both evaluators, and the key on replay of the 1,858 cuts gives the same output line for line as before the mark. The replay against develop, the known mates and the behaviour check above were not repeated.
- **Not run again.** The native time to depth gate passed on the first form (above). The trees of an uncut search are unchanged, as the node counts show. The study and the Stockfish grades are of develop `722c336a`. The gate was run on the final form on 2026-12-28 ([native time to depth gate](#native-time-to-depth-gate)).

### The final form, clock only (`436f0410`)

Qualified on 2026-12-27 on shared GitHub Actions runners, with no local engine and no timing. The criteria were written before the first run. The harness is on the branch `lab/e-591` (`lab/`, commits `d6812713` and `b1063286`), runs `52161396674` (replay and UCI behaviour) and `52164168341` (fixed depth). A node budget still stands in for the clock in the replay: `Searcher.clockExpired` is set to true by reflection, so the runner's speed cannot change a result.

**Replay of the 1,858 cuts**, one thread per search, new searcher per cut.

| Check | Differences |
|---|---|
| Develop against the develop columns recorded in `merged/replay-merged.tsv` | 0 of 1,858 |
| Key off, clock set, against develop (move, score, depth, nodes, bound mark, line length and legality; the moves of the line in the [repeat](#after-the-review-of-the-clock-condition)) | 0 of 1,858 |
| Key on, no clock set (a node limit), against develop | 0 of 1,858, no bound mark |
| Key on, clock set, against the recorded `on` columns of the earlier form | 0 of 1,858, 651 marked bounds |
| Reported line starts with the answer and is legal | all |
| MultiPV 3, clock set: unmarked lines against develop, marked ones another move, only the first line marked, lines legal | no fault, 48 marked bounds |
| `searchmoves` with every second legal move, clock set: the same and the answer in the list | no fault, 79 marked bounds |

All 651 marked lines have a second move, so the answer still carries a ponder move, as develop's answer did on the same cuts.

**Fixed depth 13 on the 31 bench positions.** Every info line without its time fields and the best move are identical to develop for the candidate, for the candidate with `-Dvex.failhighanswer=off` and for the candidate on a clock that cannot expire (`go depth 13 nodes 1000000000 movetime 3600000`, the node limit being there because a clock search ignores the depth). 4,387,839 nodes with Classical and 4,660,948 with Empyrean I.

**UCI behaviour** (`behaviour_check.py`, plus a fault for a bound in a `go nodes` or `go infinite` search), 40 positions and 13 kinds of `go`, at 1 and at 4 threads, Empyrean I: 520 searches each, one legal `bestmove` each, no illegal ponder move, no fault. 4 and 1 answers with a bound. Times from a shared runner are not reported as evidence.

**The points of the clock condition, in `Searcher.java`.**

| Point | What settles it |
|---|---|
| Only a finished pass that failed high | `unconfirmedFailHigh = iteration` stands only in the fail high branch of `searchRootWithAspiration`, after the aborted pass has already returned |
| Nothing from an earlier iteration or search | `unconfirmedFailHigh = null` at the start of each aspiration search and of each search |
| A later pass contradicts it | `searchRoot` clears it once it has searched that move to the end again |
| Clock against `stop` and node limit | `answerOfCutPass` asks `clockExpired`, which reads the hard limit of the running `TimeManager` and no flag. It is the last condition read |
| Both at once | An expired clock counts, whatever also cut |
| Ponder | Before `ponderhit` the hard limit is set out of reach by `configurePonder` |
| Nothing left for the next `go` | `timedDeepening` restores `clockExpired` in a `finally`. Lazy SMP helpers never set it |
| Never an exact score | `lowerBound` travels with the line and the result, and the iteration loop ends with the cut, so neither the stability scale nor a later depth reads the bound |

**Changed expectations.** The clock only commit changed two engine-uci tests that cut by nodes. Both now expect what develop does, which the amendment requires for a node limit. No assertion that exists on develop was changed. Two cases rest on reading alone and have no test: the `true` value of `main_score_lowerbound`, and a `stop` or node limit that coincides with an expired clock. Since 2026-12-28 a test documents what the code does with a `stop` that coincides with one. A node limit that does still has none.

### After the review of the clock condition

A read only review of the clock condition found nothing blocking and two gaps. No test failed when `clockExpired` was fed by the wrong signal, and the replay table named a comparison of the line that compared its length and validity and not its moves.

**Tests (`ceb8af9b`).** Four cases in `FailHighAnswerTest`, on the Classical and the Empyrean I cut that the first test uses. Each runs the timed search with a time manager whose two limits the test sets, or with a move time of an hour that a `ponderhit` dated two hours back spends at once, so nothing depends on the wall clock.

| Test | What it pins |
|---|---|
| `theHardLimitOfATimedSearchPlaysTheMoveThatFailedHigh` | The control of the next two: the same cut made by the hard limit plays the move and marks the bound |
| `aStopBetweenTheTimeLimitsDoesNotPlayTheMoveThatFailedHigh` | A `stop` after the soft limit and before the hard limit gives develop's answer |
| `aNodeLimitBetweenTheTimeLimitsDoesNotPlayTheMoveThatFailedHigh` | A node limit at the same point gives develop's answer. `aTimedSearchCutBeforeItsTimeDoesNotPlayTheMoveThatFailedHigh` already covered a node limit before the soft limit |
| `aPonderSearchPlaysTheMoveThatFailedHighOnlyWhenTheClockExpiresAfterPonderhit` | A `stop` while pondering gives develop's answer. A hard limit that expires after `ponderhit` plays the move |

Each mis-wiring was put into line 663 of `Searcher.java` on a commit of `lab/e-591` that was reverted afterwards, and only this class was run (27 tests, all passing without a fault in the CI of `dfca1177`).

| Fault in the clock condition | Commit, run | Failing tests |
|---|---|---|
| Hard stop (with the stop flag) or a spent node budget | `5ecdd410`, `52169909804` | the stop, node limit, ponder and earlier timed node limit tests |
| Soft limit | `bdb56bcf`, `52170302483` | the stop and node limit tests |
| Hard stop with the stop flag, no budget part | `7cf98687`, `52170669038` | the stop and ponder tests |
| Hard limit or a spent node budget | `03aa7bc8`, `52171086941` | the node limit test and the earlier timed node limit test |

Every failure reads `expected: <b4c3> but was: <b4f8>`: the bound was played where develop's answer was due.

**Repeat on develop `22735a51`.** Develop took #595 (UCI position handling and `Board.isLegalFen`, no search change) and was merged into the branch (`dfca1177`). Both jars were built again, and the replay and the fixed depth comparison were repeated in run `52168035827`. The replay now writes the moves of the line and compares them for the key off and for the key on without the clock. All rows of the replay table hold as above with 0 differences, 651 marked bounds, 48 with MultiPV 3 and 79 with `searchmoves`. Fixed depth 13 gives 31 of 31 identical positions for the candidate, the key off and the unreachable clock with both evaluators, at 4,387,839 and 4,660,948 nodes. The UCI behaviour check was not part of that run. It was repeated on the same jar in run `52173707519`: 40 positions and 13 kinds of `go`, 520 searches at 1 thread and 520 at 4, no fault, 2 answers with a bound in each.

**Two readings of "the clock", open for the owner.** The code has both, and the amendment of #356 names neither.

- A `go ponder` search is a clock search from `ponderhit` on, so the rule can decide its answer. A test now pins this.
- A `stop` or a node limit that arrives after the hard limit has expired counts as the clock. Since 2026-12-28 `aStopTogetherWithAnExpiredHardLimitPlaysTheMoveThatFailedHighAsTheCodeStands` documents this for a `stop`. It records what the code does and decides nothing.

**Recommendation, not a decision: keep both readings as the code has them.** From `ponderhit` the original budget is restored and charged from the hit, and its expiry is an ordinary clock expiry, which is what the amendment names. For the second reading, the clock had expired, and the hard stop poll would have cut shortly afterwards anyway. "The first signal wins" cannot be told apart faithfully, because the stop flag is read before the throttled clock read. Neither case can occur in the screen below: it sets no ponder and no node limit, and by the source of Cute Chess 1.5.1 it sends `stop` during a search only on a ponder miss, a book move, a time forfeit or the end of a game.

## On develop `a417664c` (2026-12-28)

Develop took #588, which skips late quiet moves on the static value (`late_quiet_static`). The branch of #591 stays as it is, at `1b5667f0`. A new branch, `feat/answer-after-fail-high-a417664c`, starts at that head and has develop `a417664c` merged into it (`f530b12c`). The engine code merged without a conflict. The CI build of the develop merge commit has passed. Everything below ran in a Linux container that shares its cores, so nothing in it is a timing or a statement about strength.

### Where the two rules meet

- **No root move is skipped.** `canPruneLateQuietOnStatic` is called in `alphaBeta` only and never at a node of the principal variation. `searchRoot` searches every root move, so the fail high rule never sees a root move that was left out.
- **Neither reads the state of the other.** `answerOfCutPass` reads the held fail high, the cut pass and `clockExpired`. Late quiet pruning reads none of them and writes none.
- **A partial root pass means what it meant.** A cut pass still holds the root moves that were searched to the end, and `isExactRootScore` still reads the window of the pass.
- **A fail high can rest on skipped replies.** The node below a zero window root probe is outside the principal variation, so quiet replies can be skipped there and further down. Leaving a reply out cannot raise the score of the side that replies, apart from effects through the table and history, so it can only favour the root move. The bound of a fail high was already a lower bound of a selective search and not a proof, and it is now somewhat more selective. The pruning depends on the window, so a later pass with another window can skip other replies. The 48 percent of bounds that held when the move was searched again is a figure of the old tree and was not counted again.

### Checks

| Check | Result |
|---|---|
| Suites | engine-core 1,108 tests (6 skipped), engine-uci 205 (11 skipped), chess-engine-api 46, engine-tuner 210 (1 skipped) and the `search-regression` profile 3, with no failure |
| Fixed depth 13, 31 bench positions, both evaluators | candidate, `-Dvex.failhighanswer=off` and a clock that cannot expire give develop's info lines and best move on 31 of 31. 4,598,870 nodes with Classical and 4,210,493 with Empyrean I |
| Replay of the 1,858 cuts, key off with the clock set | 0 differences from develop in move, score, depth, nodes, bound mark and line |
| Replay, key on without a clock (a node limit) | 0 differences from develop |
| Replay, key on with the clock set | 237 differ from develop (75 Classical, 162 Empyrean I), each with a marked bound and another move, each with a ponder move |
| MultiPV 3 and `searchmoves` | unmarked answers as develop, 41 and 68 marked bounds that name another move, only the first line marked, every line legal |
| Root logger on develop, without the rule | 325 cuts hold a fail high that has not been searched again. The rule does not apply to 1 with a mate or tablebase score, 84 where the move is the last depth's and 3 where the cut pass scores higher. The logger's reading of the other 237, and develop's answer for the rest, equal the candidate on all 1,858 |

The 1,858 are the position and budget pairs of the earlier replay. The harness and the clock stand-in are those of the clock only qualification. The criteria are its criteria, with develop `a417664c` in place of the recorded columns of the old trees. The logger is a second reading that does not use the code under test. Scripts, outputs and the table of every cut are in [a417664c/](2026-12-26-answer-after-a-fail-high-data/a417664c/).

**What the old evidence still covers.** The study chose its 658 test cuts on the tree of develop `722c336a`. On the new tree 225 of those pairs give an answer other than develop's, 206 of them the failing move of the study. Of the other 1,200 pairs, 12 differ from develop. These counts say how far the trees moved at fixed budgets. They are no rate of the rule. The agreement counts of the study, the Stockfish 18 and Vex grades, the frequency of 0.55 moves in 100, the real clock runs and the known mates all belong to earlier baselines and were not repeated. Refreshing them needs the root logger of the study over its 2,956 positions, grades for the new pairs, the known mate screen and a real clock run on the new jars. The positions of the study are kept outside the repository.

The UCI behaviour check, the known mates and the faults in the UCI layer were not run again.

**Pending external independent verification (Gemini Helium).** The merge, these checks, the recaptured cuts and the new registration have had no independent review. The review of `c7098db7` below covers the engine change as it stood on develop `22735a51`, not this merge.

### Recaptured test cuts

The cases of `FailHighAnswerTest` on study positions are node budget cuts, so they are pinned to the shape of the tree. On the merged tree 7 of its 29 tests failed. Eight cuts no longer showed their case. At three of them (`e6c6`, `d8d6` and the `f4b8` of `classical-21`) nothing failed high any more. The test of the `e6c6` cut still passed, and the `d8d6` cut stood behind a failing cut in its test, so no failure came from either of the two. They were replaced by cuts that show the same case on develop `a417664c`, chosen with the root logger from the study's budgets and the 1,858 pairs. No assertion changed.

| Case | Before | Now |
|---|---|---|
| Over an exact third move, Classical and Empyrean I | two positions | two other positions |
| Depth nine, Empyrean I | `f7g7` at 15,000 nodes | same position and budget, `c7d8` |
| A mate score | 178,039 nodes | same position at 160,000 |
| The move that is played anyway, Classical | `e6c6` | another position, `g6f5` |
| A higher score in the cut pass | `nnue-1529` and `nnue-1845`, both the last depth's move | two other positions, in one the last depth's move and in one a third move |
| The finished depth takes the move back | `classical-21`, `f4b8` for `a7a8q` | an Empyrean I position, `e3f2` for `e3d2` (Stockfish 18 as recorded: +72 against +142). Of the Classical pairs of the replay where Stockfish grades the move worse, only `classical-980`, which the test already has, takes it back |

Faults were put into a scratch copy of the rule: no mate condition, no higher score condition, no same move condition, never forgetting a searched move, no clock condition and keeping the first of two fail highs. The class fails on each.

## On develop `ea35fde3` (2026-12-29)

Develop took continuation history (#602), which searches another tree, the long game history (#597), the ordered root fallback (#608) and the merged tests, tools and studies. This branch merged them, and no engine file conflicted. The checks of the section above were made again. Those that count nodes ran on GitHub Actions while the development host played the screen of #608. Every search in them is cut by a node count or a depth with one thread, so no result depends on the clock. The reference is `915bfbf9`, the head of #608, whose engine code is that of develop `ea35fde3`.

### Where the rules meet

- **#608 and this rule never act on the same search.** #608 answers a search that has completed no depth and scored no root move. A fail high can stand only in the aspiration passes of a depth that follows a completed one, so there is always a last depth's move by then.
- **#602 orders quiet moves below the root.** Neither reads the state of the other. As with #588, the tree under a root move is another one, so the fail highs fall at other places.
- **Late quiet pruning and root moves:** as above, no root move is skipped.

### Checks

| Check | Result |
|---|---|
| Suites, in CI on the merge with `7b347c2b` | engine-core 1,130 tests (6 skipped), engine-uci 212 (9 skipped), chess-engine-api 46, engine-tuner 210 (1 skipped) and the `search-regression` profile 3, with no failure |
| Fixed depth 13, 31 bench positions, both evaluators | candidate, `-Dvex.failhighanswer=off` and a clock that cannot expire give the reference's info lines and best move on 31 of 31. 4,119,334 nodes with Classical and 4,010,286 with Empyrean I |
| Replay of the 1,858 cuts, key off with the clock set | 0 differences from the reference in move, score, depth, nodes, bound mark and line |
| Replay, key on without a clock (a node limit) | 0 differences |
| Replay, key on with the clock set | 144 differ (53 Classical, 91 Empyrean I), each with a marked bound, another move and a ponder move |
| MultiPV 3 and `searchmoves` | unmarked answers as the reference, 51 and 50 marked bounds that name another move, every line legal |
| Root logger on the reference, without the rule | 253 cuts hold a fail high that has not been searched again. In 109 the move is the last depth's, so the rule does not apply. None has a mate score and none is outranked by the cut pass. The logger's reading of the other 144, and the reference's answer for the rest, equal the candidate on all 1,858 |
| Known mates, 1,070 positions at 1,000,000 nodes, both evaluators | all 2,140 rows equal the reference but for the time, as a rule that acts on the clock alone predicts for searches that end at a node limit |
| Eight planted faults (`mutants.py`, `mutants.txt`) | each fails 1 to 11 of the 37 tests of `FailHighAnswerTest` and `UciInfoLineTest`, and the unchanged code fails none |
| Native time to depth on the two jars of the match, exclusive host, 7 rounds, limit 1.05 | median ratio over develop 0.998 with Classical (0.984 to 1.020) and 0.996 with Empyrean I (0.966 to 1.042), same nodes, PASS. Develop against itself gave 0.995 and 0.997 in the same session |

Outputs and the table of every cut are in [ea35fde3/](2026-12-26-answer-after-a-fail-high-data/ea35fde3/). The scripts are those of [a417664c/](2026-12-26-answer-after-a-fail-high-data/a417664c/), whose `logger.patch` still applies with an offset.

**What the old evidence still covers.** The recorded pairs of position and budget were chosen on older trees, and fewer of them meet the rule each time the tree changes: 651 on develop `ae50e6bc`, 237 on `a417664c`, 144 here. On this tree 126 of the study's 658 pairs give an answer other than develop's, 112 of them the failing move of the study. Of the other 1,200 pairs 18 differ. These counts are no rate of the rule. The study, its grades, the frequency of 0.55 moves in 100, the real clock runs and the UCI behaviour check belong to earlier baselines and were not repeated.

### Recaptured test cuts

On the merged tree 11 of the 30 tests of `FailHighAnswerTest` failed, and one of `UciInfoLineTest` that uses the same position. The scan of every pinned position at many budgets showed more: at the cut for a move that is played anyway nothing failed high any more, and its test still passed. Ten cuts were replaced by cuts that show the same case. No assertion was removed or weakened.

| Case | Before | Now |
|---|---|---|
| Plain, Classical (also `UciInfoLineTest`) | `b4f8` at 749 nodes | `classical-351`, `b4c5` at 840. The old position has its next fail high at 1,131 nodes, which the timed tests cannot use: a timed search reads its clock at every poll for 1,024 polls and once in 1,024 after that |
| Searched to the end again, Classical | `b4f8` at 1,076 | same position, `b4d2` at 1,266 |
| Deep iteration, Classical | depth 10 | another position, `b2b4` at depth 11 |
| Depth nine, Empyrean I | `c7d8` at 15,000 | same position and move at 13,867 |
| A mate score | `d7d8` at 160,000 | a mate in 3 of the known mate list, `e4f6` at 2,928 |
| The move that is played anyway, Classical | `g6f5` | another position, `a7a8` |
| A higher score in the cut pass | two Empyrean I positions | `nnue-532` at 34,898 (the last depth's move, 325 against 288) and `classical-99` at 3,221 (a third move, 206 against 198) |
| The finished depth takes the move back | `e3f2` and `h6e3`, Empyrean I | `classical-391`, `b3b4` for `d4d2`, and `nnue-1157`, `f1e2` for `c4c7`. The Classical `f3g5` stays |

Three of these cases have become rare. No recorded cut has a standing fail high with a mate score or an outranked one, so both were looked for at 37 budgets of every study position and of every known mate of three or more (1,085 cuts found). And of the 144 cuts where the rule applies, 21 are taken back at the end of the depth. Stockfish 18 (1,500,000 nodes, each move alone) finds the failing move worse by more than 0.01 in expected score at two of these positions, both with Classical. The third cut of that test, with Empyrean I, shows the return without a cost and says so.

One assertion is new. Every study cut has to fall in a later pass of its depth, where alone a fail high can stand. A cut that a change of the tree has moved into a first pass used to pass every test that expects the answer from before the rule.

## Match: registration

Status: played on 2026-12-29, [PASS](#result-of-the-screen-2026-12-29). On that day the owner approved the screen, to be played after the decision on #608 and with the registration renewed for the develop that follows it. This is that registration. It replaces, before any game, the registration for develop `a417664c` with the jars `072f608d…` (NEW) and `f10fd431…` (OLD), the one for develop `22735a51` with `a38f97f2…` and `bb64287f…`, and the earlier proposals against develop `722c336a` (seed 20261266) and with the candidate `82ac52cb`. None of them was played. The pass rule, its threshold, the number of games and the seed are unchanged.

The 2,000 game screen was authorized on the condition that both registered experiments were at a valid stopping point. It did not start on 2026-12-28, because the condition was not met: the continuation history match was void by its host check.

**Resignation is judged by both sides** (`--resign-twosided`). This was changed before any game was played. Until then the registered commands passed the one sided rule. It was open for the owner when the previous registration stood. The owner decided it on 2026-12-28, in the brief for this preparation: symmetric resignation where the launcher supports it, and no resignation on evaluations otherwise. That settles the setting and does not approve the match. The change prints a bound that Cute Chess records as an exact score ([below](#adjudication-and-the-printed-bound)), and with the two sided rule no game ends by resignation on one engine's numbers. The match of #588 used the same setting. The launcher already has the flag, so no match tool is modified.

The change refines an accepted one (#383) and the expected effect is small, so kind 2 of the testing policy applies: a bounded screen, as #383, #489 and #584 had. The gain test of the search development protocol does not fit. At a true gain of 2 Elo an SPRT with bounds [0, 10] takes about 5,600 games on average (Wald, with the policy's formula), reaches H0 in about 85 percent of runs and H1 in about 15, and an H0 would say only that a gain of 10 is not supported.

| Item | Value |
|---|---|
| Question | Does the change cause a large loss of strength when both sides use Empyrean I? Nothing is claimed about a gain |
| Kind | 2, bounded screen, fixed count, no stopping rule, no `-sprt` group |
| Objective | Rule out a large loss before the rule is considered for adoption |
| NEW / OLD | `fail-high.jar`, built from this branch with develop `ea35fde3` merged / `develop.jar`, develop `ea35fde3`. NEW is the first engine. A positive Elo means that the change is stronger |
| Games | 2,000, that is 1,000 opening pairs. No extension, no second seed, no interim reading |
| Adjudication | `-resign movecount=5 score=400 twosided=true` and `-draw movenumber=40 movecount=8 score=10`. Both read the scores that the engines print |
| Match manager | cutechess-cli 1.5.1, `cutechess-cli.exe` SHA-256 `8889f9582dc688c567704cf083f6025baf77f791cde903698c70b3420caf5d7e` (the executable of the #584 screen) |
| Pass rule | FAIL if the Elo estimate is below **-9.2**, otherwise PASS. The number is fixed now (1.645 times the standard error of 5.6 that the #584 screen had with Empyrean I) and does not move with the standard error of this run. `pair_screen.py` of the data folder of the mate verification record computes the estimate and the standard error from the opening pairs. Its standard error is reported and its own verdict line is not the rule. The fixed threshold is a deliberate difference from the testing policy, which takes it from the standard error of the run. The 5.6 comes from a screen with one sided resignation. The 2,040 complete pairs of the #588 gain match, played with Empyrean I and both sides judging, give 5.66 for 1,000 pairs (computed from its published pair counts), so the number stands |
| Outcomes | PASS: no large regression was detected. It is not proof of non-regression, neutrality or a gain, and it merges nothing: adoption stays a separate decision. FAIL: evidence of harm at that threshold, and the change is held until the owner decides. No valid result: see the void rule |
| Evaluator | `EvalType=NNUE`, `StrictNnue=true`, `empyrean-1.nnue`, network UUID `vex-own-1`, SHA-256 `490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748`, on both sides |
| Setting | 5+0.05, concurrency 6, one thread, Hash 16, native Windows |
| Openings | `noob_3moves.epd`, SHA-256 `2011193b4854e9a8cfdc05312ca2dbaffa6ceae3abbdee20e2ead2a18a603347`, random order, seed `20261241`. On 2026-12-29 the seed was searched in the history of every ref and in every match folder of the host: it stands only in texts and scripts of this branch and never in a match. The seed of #608, searched the same way as a control, was found in its match |
| Jars (SHA-256) | NEW `d53b03359bdeb89c2b17da3cdc72bfa190f88b99236a798ef477a65473b350d0`, OLD `8180f4b192bae977bf4b7f2a9a564c15f91232ad89f0a4c991979751cbe5d2ee`. NEW was built from clean trees on GitHub Actions and on the development computer, OLD three times and on both, and each came out identical. OLD is the jar that played as NEW in the screen of #608. Fixed depth 13 on the 31 bench positions, on both: 4,119,334 nodes with Classical and 4,010,286 with Empyrean I |
| Host | exclusive reservation, no other match, the quiet host check, mean CPU at most 15 percent and at least 8,192 MiB free at the start, pressure and memory recorded during the match |
| Prediction | an estimate that cannot be told from 0 |
| Void when | the validator does not report `COMPLETE_CAP`, a hash differs from this table or from the prepared record, more than 5 percent of the host samples are disturbed, OLD loses more than 5 games on time, or another match, build or engine job runs on the host during it |
| Held when | a crash, stall or illegal move of either side, or more than 5 games that NEW loses on time. It comes before the void rule, as in the screen of #608, so that harm done by the change cannot end as a void run. No verdict is read and the change is held until the cause is known. In the registration before this one such a run was void. The change was made before any game and is stricter for NEW |
| A void screen | has no result, whatever its score: no verdict is read from it and none of its games is counted. It is repeated only with the owner's word, from the first game, under this same registration |
| Before it | the owner's approval, given on 2026-12-29. Develop still has the engine sources of `ea35fde3`, otherwise both jars are rebuilt and this table is updated first. The native time to depth gate passes on these two jars. The preflight checks of the scripts below pass |

**Error rates of the pass rule**, from the normal approximation. The chance to FAIL by the true difference in Elo, for a standard error of 5.6 (and of 6.2, the figure of earlier screens):

| True difference | +5 | +2 | 0 | -3 | -5 | -10 | -15 | -20 |
|---|---|---|---|---|---|---|---|---|
| Chance of FAIL, percent | 0.6 (1.1) | 2.3 (3.5) | 5.0 (6.9) | 13 (16) | 23 (25) | 56 (55) | 85 (83) | 97 (96) |

**What this screen can and cannot show for a change this rare.** On the old baselines the rule decided about 0.55 moves in 100 (study) and 0.60 in the real clock check, so about one move in three games for each engine, and most games never met it. Neither figure was measured again on develop `a417664c` or `ea35fde3`. The screen can find a large loss, about 10 Elo half of the time and 15 Elo 85 times in 100, for example one caused by a fault. Adjudication on the printed bound is not expected to cause one: in the resignation rule it can only favour NEW ([below](#adjudication-and-the-printed-bound)). It cannot confirm the expected gain: telling +5 Elo from zero with 80 percent power at a one sided 5 percent level takes about 15,500 games, and +2 Elo about 97,000. With one changed move in three games a gain of more than a few Elo is unlikely (judgement, not a measurement). Whether the study's evidence is enough to adopt the rule on top of a PASS is the owner's decision.

### Adjudication and the printed bound

What Cute Chess 1.5.1 does, read in its source at tag `v1.5.1`:

- `uciengine.cpp` reads `score cp N lowerbound` as the exact score N, because it steps over the token after the number. A bound placed before `cp` would make it drop the whole score. Vex prints it after the number.
- Resignation (`gameadjudicator.cpp`): the side that just moved loses when its last 5 moves were all at -400 or lower. With `twosided=true` the last 5 moves of the other side must also all be at +400 or higher. The default is `false`.
- Draw: from move 40, 16 plies in a row within 10 cp of zero, one counter for both sides, reset by a capture or a pawn move. It needs both engines by construction and has no option.

Which way the bound can push. By construction the bound is at least 25 cp above the score of the last completed depth, and the rule does not act where the cut pass has scored a move above the bound. So the printed score is never below the one develop prints at the same cut. In resignation it can therefore postpone a loss of NEW, and it can supply some of NEW's five confirming scores for a win that OLD already calls lost. The bound alone cannot bring a resignation on NEW. Both effects favour NEW, so they lean the screen toward PASS and not toward FAIL. A draw can be postponed or brought forward.

How often it can matter, against develop's score at the same cut. These are cuts at the budgets of the study and no rate per game.

| Replay | Changed cuts | Bound above / equal to develop's score | Median difference | Crosses -400 / +400 | Leaves / enters the draw band |
|---|---|---|---|---|---|
| Develop `ae50e6bc`, superseded baseline | 651 | 651 / 0 | +33 cp | 14 / 11 | 72 / 37 |
| Develop `a417664c` | 237 | 236 / 1 | +50 cp | 5 / 6 | 27 / 13 |
| Develop `ea35fde3` | 144 | 143 / 1 | +50 cp | 2 / 5 | 15 / 3 |

The effect on a 2,000 game result is expected to be far below the standard error (judgement from these counts, not a measurement).

What the two sided rule changes for length. In the #584 screen (one sided, same network, book and time control) 1,038 of 2,000 games ended by resignation, and by replaying its PGN comments through the rule, the two sided form would not have fired at the same ply in 349 of them. The script is [`adj_sim2.py`](2026-12-26-answer-after-a-fail-high-data/a417664c/adj_sim2.py), and it reads the unpacked [`match.pgn.gz`](2026-12-25-mate-verification-data/desktop/run-empyrean/match.pgn.gz) of that screen. Those games run longer. The #588 match, with both sides judging, still ran at about 1,520 games an hour (4,082 games in 2 h 41 min), as the #584 screen did (2,000 games in 1 h 19 min), so the screen takes about 80 minutes.

### Start

The commands of the registration before this one stand in this file at `239d59a8`. They are replaced by the scripts that ran the screen of #608, with the jars, the seed and the fixed threshold of this table. They are in [screen](2026-12-26-answer-after-a-fail-high-data/ea35fde3/screen), and the options of both engines are the same as before (`Hash=16`, `PawnHashSize=1`, `EvalType=NNUE`, `StrictNnue=true`, `EvalFile`, `MultiPV=1`, `Contempt=0`, `OwnBook=false`, `SyzygyOnline=false`).

```bash
# QUIET_HOST, VEX_LOCK, VEX_PWSH, VEX_PYTHON_WIN, JAVA (the JDK folder) and CUTECHESS are set
bash run_match.sh screen          # reserves the host, checks it, plays once
bash watch_match.sh "$PWD" screen # beside it: stops at a fault or at the limit, prints no score
bash judge_screen.sh              # after the end: complete, host, faults, time losses, then the fixed threshold
```

`-Prepare` compared every file with the hashes in `launch.ps1` before the start. The match was played once, on 2026-12-29.

### Result of the screen (2026-12-29)

**PASS: +16.2 Elo, standard error 5.8, against the fixed threshold of -9.2.** No large regression was detected.

**No gain is claimed.** The interval lies above zero, which the registered prediction (an estimate that cannot be told from 0) did not expect. The match was registered as a screen for a large loss and its rule has no verdict on a gain. A rule that changes about one move in three games is unlikely to be worth 16 Elo (judgement), so chance probably has a large part in the size. The printed bound can also lean a result toward NEW a little ([below](#adjudication-and-the-printed-bound)). A gain would need its own registered test.

| Item | Value |
|---|---|
| Games | 2,000 of 2,000, 1,000 complete pairs. NEW won 622, lost 529 and drew 849 |
| Estimate from the pairs | score 0.52325, +16.17 Elo, standard error 5.85, 95 percent interval +4.7 to +27.6 |
| By colour | 0.5240 with White, 0.5225 with Black |
| Pairs that scored 0, 0.5, 1, 1.5 and 2 points | 72, 203, 387, 236, 102 |
| Validity | runner exit 0, `COMPLETE_CAP`, 0 of 146 host samples disturbed, least free host memory 3,451 MiB, 0 games lost on time by NEW and 0 by OLD, no crash, stall or illegal move |
| Recount | a second count of the PGN, with code that shares nothing with the match tools, gives the same estimate and standard error |

The match does not show how often the rule acted: a bound is recorded by Cute Chess as an exact score, so the PGN has no trace of it. Classical was not screened.

`match.pgn` has SHA-256 `5ffb8eaedc9a1dd0e1e0ac1255a674fed6333e792000b080b40a4af527a0ca81`, `match.log` `8ba14aa4e0626fe6770270f78e9a4447751973c33803885fe85fe584778c0c24` and `provenance.json` `33cce3e66a4ce3afba4fdfed3649ed686a68a8bc0b925477bf39dbd2c9864b67`. They are kept in the run folder on the match host and in the second drive backup. The printed verdict and the host judgement are in [screen](2026-12-26-answer-after-a-fail-high-data/ea35fde3/screen).

By the owner's conditional approval of the same day the change is merged with #609.

## Independent review

A read only review of the first form (`7950169b`, `b14e217c`) checked the code, the reporting paths, the study and the proposal, ran no engine and found nothing blocking. It had two material and five minor findings.

| Finding | Disposition |
|---|---|
| Material. In most cuts in the case the move does not change (1,572 of 2,243, and 18 of 35 at the own clock), and only the printed score rose, which Cute Chess takes as exact | Changed. Develop's report stays when `m` is the move that is played anyway |
| Material. The frequency rests on 17 positions and had no interval, the 44 censored positions were not explained and two sets of hard limit rates appeared | Added to the study section |
| Minor. The SPRT length at 2 Elo ignored the runs that reach H1, and the power figures did not say that they are two sided | Corrected and labelled |
| Minor. `tools/uci_driver.py` was missing from the readers | Added |
| Minor. The field that holds the failed pass outlived its search on a reused `Searcher`. It could not be played | Cleared at the start of `iterativeDeepening` |
| Minor. The zero window origin of the score was not stated, nor that 44 counts cuts and not positions | Stated |
| Minor. `partialRootChangedMove` was missing from the statistics row. The ledger and `dev-entries/misc.md` will conflict with `fix/unsupported-mate-scores` | Row completed. The conflicts are left to the merge |

A second read only review covered the changes made after the first (`3141f114`, `ac80395a`). It found nothing blocking and one minor point: a root move hint set by a test goes ahead of the last depth's move, so the reason for the single comparison holds in production only. The Javadoc says so. The searches on a real clock were added after it and are not reviewed.

**Review of `c7098db7` (Gemini Helium, high effort).** A read only review of the final form with its tests and registration ran no engine. It found nothing blocking in the engine code, with two material findings and several minor ones.

| Finding | Disposition |
|---|---|
| Material. The registered commands are refused by `nnue_preflight`: the network UUID and the four pin flags are missing | Taken (`cc6aee3e`). Run `52173707519` runs the commands as written, with a stub Cute Chess, a stand-in book and Linux path separators: both sides pass the preflight with uuid `vex-own-1`, and without the pins the launcher refuses |
| Material. Wrong implementations pass every test | Taken in part (`e0150f79`): the timed search without a listener, a tablebase score, the length and legality of the line, and `lowerbound` with MultiPV on. Each test fails on its fault (same run). Not taken: a `stop` or node limit that coincides with an expired clock, which waits for the owner's reading, the `true` value of `main_score_lowerbound`, a `ponderhit` from the UCI command thread, and a REST analysis on a move time |
| Minor. The verdict line of `pair_screen.py` can contradict the registered threshold, and a fixed threshold differs from the testing policy | Taken. The commands record the verdict against -9.2 and leave out the script's own, and the table says that the difference is deliberate |
| Minor. More than 5 games lost on time voids the screen, and the commands only printed the counts | Taken. The commands stop before a verdict |
| Minor. `configurePonder` is not synchronized | Not taken. UCI calls it and `configurePonderHit` on the command thread |
| Minor. A reader that ignores `lowerbound` takes the bound for a score | No change. Already stated in this record |

**Review of the merge with develop `ea35fde3` (Gemini Helium, high effort, 2026-12-29).** Read only, of the merged code, the recaptured cuts, the outputs in `ea35fde3/` and this registration. It counted the replay table and the native times again from the raw files. It ran no engine. Nothing was blocking.

| Finding | Disposition |
|---|---|
| Material. `theBestmoveDiagnosticSaysThatANodeLimitAnswersWithNoBound` in the UCI tests still uses the old plain cut at 800 nodes, where nothing fails high any more | Taken. It uses the new plain cut at 840 nodes. With the clock condition of the rule removed the test now fails, and with the old position it passed under the same fault |
| Minor. The Empyrean I time ratio is 0.99647, so 0.996 and not 0.997 | Corrected |
| Minor. The new assertion on the study cuts sees a later pass of the depth, and a fail low before it would pass too | No change. The replay with the root logger is what shows the standing fail high, and has to be repeated when the tree changes |
| Minor. A crash that Cute Chess reports in other words ends as void and not as held, and up to 5 time losses still allow a verdict | No change. Neither can end as a PASS by mistake, and the second is the registered rule |
| Minor. `launch.ps1` does not check the time control, the threads, `-repeat` and the hash size in the prepared arguments | No change to the script. They were read in the prepared arguments: `tc=5+0.05`, `Threads=1`, `Hash=16` and `-repeat` |
| Minor. Two sentences of this record still spoke of an older develop | Corrected |

## Not measured

Playing strength, the effect on adjudication, timing beyond the gate above, more than one thread, and pondering. On develop `a417664c` and `ea35fde3` also not: how often the rule acts, whether its moves are the better ones and its behaviour over UCI on a real clock. The known mates were not run on `a417664c` and were on `ea35fde3`. Whether the changed moves on a real clock are the better ones was not measured either: the study and the replay cut by node budget. The scripts that made the tables are in the data folder and read logs and folders that are kept outside the repository.
