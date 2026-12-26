# The answer after a fail high: studied, built, not played

When the hard limit cuts an iteration after a root move has failed high, Vex answered with the previous depth's move or with an exact score of the running pass, and the move that had just beaten the window was dropped. An offline study registered before any count found that playing that move is better on the measures it had, in a case that is uncommon. The rule is built on `feat/answer-after-fail-high` from develop `722c336a` and reproduces the study cut for cut. No match has been played, so playing strength is unknown. **The rule is on hold.** It is against the decision in #356 that a bound from an aborted iteration is never played ([why](#356-covers-this-case)). A second check supports the choice of the move and not its printed score. Whether #356 is amended is for the owner, and a match comes only after that.

## The rule

An iteration of the first principal variation is cut. A root move `m` failed high in an earlier pass of the same depth and has not been searched to the end again since. Then `m` is played, ahead of the previous depth's move and of an exact score that another move has in the cut pass. A mate or tablebase score of `m` leaves the answer as it was. Any cut counts, whether it comes from the hard time limit, a node limit or `stop`; the study measured call budgets only. `-Dvex.failhighanswer=off` restores develop.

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
| `go mate` hold, time and SMP diagnostics | `SearchResult.scoreCp` holds `N`. A mate score never gets there. The diagnostics print it on stderr without a mark |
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

The criterion was a precaution. No game or bug is on record behind it, and #356 itself was opened because a cut iteration was thrown away. So the data below can be a reason to amend it. That is a decision of the owner, and until it is made the rule is not a candidate for a match or a merge.

## Evidence for the build

**Tests.** `FailHighAnswerTest` takes its positions, budgets and moves from the study's logs: the plain case with both evaluators, precedence over an exact third move, depths 9 and 10, a fail low pass that has not reached `m`, a move searched again, a fail low that has reached it, a mate score, a move that is the last depth's already (the whole output must equal develop's), and the key. Each of the groups that test the rule was seen failing before its code. Removing the clearing fails two tests, and removing the mate condition, the same move condition or the reading of the key fails one each. No existing test was changed.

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

The gate ran on the first form. The later change is one assignment at the start of a search and a comparison that only a cut iteration reaches, so it was not run again.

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

## Match: proposal, not authorized and on hold

**On hold until #356 is decided.** No registration is prepared. The text below is the earlier proposal. One figure in it was too favourable: a screen of 2,000 games fails a true loss of 10 Elo only about half the time, 15 Elo about 8 times in 10 and 20 Elo 19 times in 20.

The change refines an accepted one (#383) and the expected effect is small, so kind 2 of the testing policy applies: a bounded screen, as #383 and #489 had. The gain test of the search development protocol does not fit. At a true gain of 2 Elo an SPRT with bounds [0, 10] takes about 5,600 games on average (Wald, with the policy's formula), reaches H0 in about 85 percent of runs and H1 in about 15, and an H0 would say only that a gain of 10 is not supported.

1. **New engine:** the candidate (`feat/answer-after-fail-high`), first `-engine`. Reference: develop `722c336a`.
2. **Test:** 2,000 games, no `-sprt` group. Fail if the estimate is below -1.645 times its standard error, about -10 Elo.
3. **Cap:** 2,000 games, about 80 minutes.
4. **Identities:** reference jar SHA-256 `4d7e7a8dc9e3b5d9a26b5c7e84a66f735edeab9e217847ece4c78c54aee61dda`, candidate jar SHA-256 `8fdf7883c88fc4f7ed687ca95e7484a118556fda322362138024e37fecf32ff7` (built on WSL2; a jar built on the match host is hashed again and its bench lines compared), Empyrean I SHA-256 `490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748` on both sides with `EvalType=NNUE` and `StrictNnue=true`, book `tools/noob_3moves.epd` with its hash recorded at launch, opening seed 20261266 (proposed, to be checked against the run records).
5. **Unchanged constraints:** concurrency 6, one thread, 5+0.05, `-repeat`, Hash 16, the host gate, native Windows or the qualified WSL2 setup, one match at a time.
6. **Prediction:** an estimate that cannot be told from 0.

**What a match can and cannot show.** The standard error of an Elo estimate is about 284 divided by the square root of the games: 6.4 at 2,000 games and 3.2 at 8,000, so the 95 percent interval is about 12.5 or 6.2 Elo to each side. Telling a gain of 2 Elo from zero with 80 percent power at a two sided 5 percent level takes about 158,000 games, some 105 hours, and a gain of 5 Elo about 25,000. One sided the figures are about 125,000 and 20,000. With one changed move in two or three games per engine, a gain of more than a few Elo is unlikely (judgement, not a measurement). The screen can find a loss of about 15 Elo or more, for example one caused by adjudication on a bound, and it cannot confirm the expected gain. Whether the study's evidence is enough to adopt the rule without a resolvable match is the owner's decision.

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

## Not measured

Playing strength, the effect on adjudication, timing beyond the gate above, more than one thread, and pondering. Whether the changed moves on a real clock are the better ones was not measured either: the study and the replay cut by node budget. The scripts that made the tables are in the data folder and read logs and folders that are kept outside the repository.
