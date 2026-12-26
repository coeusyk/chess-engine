# The answer after a fail high: studied, built, not played

When the hard limit cuts an iteration after a root move has failed high, Vex answered with the previous depth's move or with an exact score of the running pass, and the move that had just beaten the window was dropped. An offline study registered before any count found that playing that move is better on the measures it had, in a case that is uncommon. The rule is built on `feat/answer-after-fail-high` from develop `722c336a` and reproduces the study cut for cut. No match has been played, so playing strength is unknown. Merging needs two owner decisions: whether the rule is allowed by #356, and which match to run.

## The rule

An iteration of the first principal variation is cut. A root move `m` failed high in an earlier pass of the same depth and has not been searched to the end again since. Then `m` is played, ahead of the previous depth's move and of an exact score that another move has in the cut pass. A mate or tablebase score of `m` leaves the answer as it was. Any cut counts, whether it comes from the hard time limit, a node limit or `stop`; the study measured call budgets only. `-Dvex.failhighanswer=off` restores develop.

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

The one sided sign test on positions gives p = 8.6e-19. The static loss of `m` is lower in 305 positions, higher in 147 and equal in 27 (median difference -17 cp). Without the 4 positions whose difference is 500 cp or more the mean is -31.3 cp. In 44 of the 658 cuts today's move was a third move with an exact score, and `m` still did better there (agrees with the reference in 38.6 percent against 15.9, static loss lower by 27 cp).

The decision rule needed p below 0.05 pooled, `m` ahead with each evaluator, a mean loss not worse, and at least 0.3 changed moves per 100. All four held.

**How often.** 412 of the 2,956 positions reach the hard limit in the simulation at their own clock, 44 more run beyond the logs, and 17 are in the case with another move: 0.55 moves in 100, or one move in three games per engine. With Classical alone it is 0.16 in 100. The simulator reaches the hard limit less often than the matches did (11.5 and 15.2 percent against 22.2 and 27.3). Scaled by that ratio the figures are 0.31 and 1.32, which is a rough correction and was not used for the decision.

**What the study does not show.**

- Its own clock sample alone is too small to decide anything: at most 333,333 calls it has 2 positions for `m` and 2 for today's move. The decision rests on the fixed budgets, where the direction holds in each budget band.
- Classical alone is below the frequency bar, which was registered as pooled.
- The reference is the same search carried on. After a fail high it goes on to order `m` first, so agreement favours `m` by more than the budget ratio suggests. The static loss does not share that path.
- A static loss measured by Vex's own search is not a proof of a better move, and none of this is an Elo figure.
- Calls stand in for time and every search starts with a cold table.

Validity: the new and old logs give the same final move and finished iterations on all 2,956 positions, the replayed move of today equals the simulator at every own clock cut, a real engine cut by a node budget played the replayed move in 400 of 400 sampled cuts, and no pass log has a fail high that is not the last move of its pass. `python3 decide.py` in the [data folder](2026-12-26-answer-after-a-fail-high-data/) recomputes the counts from the tables there.

## The build

`searchRootWithAspiration` keeps the last pass that failed high. `searchRoot` forgets it when it finishes a search of that move. When a pass is cut and the failed pass is still held, it is returned in place of the cut one. The state is one field, a comparison per finished root move and one record per cut. A search that is not cut is not touched.

The score of the played move is a lower bound. It is marked as one where it is shown: `score cp N lowerbound` in UCI and `"bound": "lower"` in the score of the REST stream. `IterationInfo` carries the mark.

### Who reads the score or the line of such an answer

| Reader | What it gets |
|---|---|
| UCI `bestmove` | `m`. The ponder move is the second move of the failed pass's line. That line comes from a node that failed low: its moves are legal, but it is not a principal variation |
| UCI info line | Depth of the cut iteration, `score cp N lowerbound`, the line. Cute Chess 1.5.1 reads a bound as an exact score, so a PGN and score adjudication see `N` |
| `go mate` hold, time and SMP diagnostics | `SearchResult.scoreCp` holds `N`. A mate score never gets there. The diagnostics print it on stderr without a mark |
| REST analysis stream | The info event marks the bound. It is reached only with `movetime`. The `bestmove` event has no score |
| REST evaluate | Not reached: it searches to a depth, and a cancelled search is reported as an error |
| Self-play data and diversity selection | Use completed iterations only, so the line never becomes a sample |
| Eligibility smoke, bench | A bound check, and fixed depth searches that are never cut |
| Time statistics | No counter for the new rule. `partialRootAdopted` is no longer set where the rule takes precedence over an adoption |
| Lazy SMP helpers | Run the rule but answer nothing. The shared table is unaffected |

MultiPV applies the rule to the first line only. `searchmoves` is respected, because the failing move comes from the same filtered move list.

### Open decisions

**#356.** It has the criterion that a bound result from an aborted iteration is never played, and `isExactRootScore` implements it. This rule takes `m` from a pass that finished, not from the aborted one, but the score of that move is a lower bound from the same iteration. `isExactRootScore` and its tests are unchanged. Whether the criterion covers the new path is for the owner to decide.

**The same move with another score.** When `m` already is today's move, the rule changes only what is reported: the bound at the cut depth in place of the previous depth's score. In the replay below this happened in 62 of 1,200 other cuts, with the bound 25 to 89 cp above (median 50). Keeping develop's report in that case is a possible variant and was not built, because the studied rule was worded without it.

## Evidence for the build

**Tests.** `FailHighAnswerTest` takes its positions, budgets and moves from the study's logs: the plain case with both evaluators, precedence over an exact third move, depths 9 and 10, a fail low pass that has not reached `m`, a move searched again, a fail low that has reached it, a mate score, and the key. Each group was seen failing before its code. Removing the clearing fails two tests, removing the mate condition fails one and ignoring the key fails one. No existing test was changed.

**Replay against the study.** Develop, the candidate and the candidate with the key off, on the 658 test cuts and on 1,200 other cuts (seed 20261226, 600 per evaluator, from all logged positions at the fixed budgets). The table is `replay.tsv` in the data folder.

| Check | Classical | Empyrean I |
|---|---|---|
| Test cuts: the candidate plays `m`, marked as a bound, with the study's score | 170 of 170 | 488 of 488 |
| Test cuts: develop plays the study's move of today | 170 of 170 | 488 of 488 |
| Test cuts: key off plays develop's move | 170 of 170 | 488 of 488 |
| Other cuts: key on plays develop's move | 600 of 600 | 600 of 600 |
| Other cuts: key off, same move, score, depth and nodes | 600 of 600 | 600 of 600 |

In all 1,858 searches of each of the three runs the reported line starts with the answer and every move in it is legal.

**Fixed depth.** 31 bench positions at depth 13 and 40 middlegame positions at depth 12, both evaluators, key on and off: every info line and best move as develop on all 142 searches in both settings.

**Known mates.** The 1,070 positions at 1,000,000 nodes, develop against the candidate, where a node limit also cuts.

| | Known mates | Develop | Candidate | Lost / gained | Best move differs | Errors, illegal moves, wrong mate lines |
|---|---|---|---|---|---|---|
| Classical | 1,050 | 730 | 730 | 0 / 0 | 23 positions | none |
| Empyrean I | 1,050 | 771 | 771 | 0 / 0 | 21 positions | none |

A different best move in these positions is not a finding in either direction: none of them turned a found mate into a missed one or the reverse.

**Suites.** On WSL2: engine-core 1,062 tests, engine-uci 178 and chess-engine-api 46, with no failure and 24 skipped in the first two.

## Match: proposal, not authorized

The change refines an accepted one (#383) and the expected effect is small, so kind 2 of the testing policy applies: a bounded screen, as #383 and #489 had. The gain test of the search development protocol does not fit. At a true gain of 2 Elo an SPRT with bounds [0, 10] would most likely reach H0 after about 7,900 games, and that would say only that a gain of 10 is not supported.

1. **New engine:** the candidate (`feat/answer-after-fail-high`), first `-engine`. Reference: develop `722c336a`.
2. **Test:** 2,000 games, no `-sprt` group. Fail if the estimate is below -1.645 times its standard error, about -10 Elo.
3. **Cap:** 2,000 games, about 80 minutes.
4. **Identities:** reference jar SHA-256 `4d7e7a8dc9e3b5d9a26b5c7e84a66f735edeab9e217847ece4c78c54aee61dda`, candidate jar SHA-256 `93b4fac4ece2e4dd2c6d62aa5261eebe951678610eb386705ef06c99b8d6d8e5`, Empyrean I SHA-256 `490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748` on both sides with `EvalType=NNUE` and `StrictNnue=true`, book `tools/noob_3moves.epd` with its hash recorded at launch, opening seed 20261266 (proposed, to be checked against the run records).
5. **Unchanged constraints:** concurrency 6, one thread, 5+0.05, `-repeat`, Hash 16, the host gate, native Windows or the qualified WSL2 setup, one match at a time.
6. **Prediction:** an estimate that cannot be told from 0.

**What a match can and cannot show.** The standard error of an Elo estimate is about 284 divided by the square root of the games: 6.4 at 2,000 games and 3.2 at 8,000, so the 95 percent interval is about 12.5 or 6.2 Elo to each side. Telling a gain of 2 Elo from zero (80 percent power, 5 percent level) takes about 158,000 games, some 105 hours. A gain of 5 Elo takes about 25,000 games. With one changed move in two or three games per engine, a gain of more than a few Elo is unlikely (judgement, not a measurement). The screen can find a loss of about 10 Elo or more, for example one caused by adjudication on a bound, and it cannot confirm the expected gain. Whether the study's evidence is enough to adopt the rule without a resolvable match is the owner's decision.

## Not measured

Playing strength, the effect on adjudication, any timing, more than one thread, pondering, and cuts by a real clock: the replay cuts by node budget, as the study does. Fixed depth searches are identical, so the native time to depth gate applies before a merge and has not been run. The scripts that made the tables are in the data folder and read logs and folders that are kept outside the repository.
