# Do the endgame failures come from state kept between moves?

The [endgame pilot](2026-12-15-endgame-pilot.md) found four positions in which Vex gave up a win or a draw during a game and chose the right move when the same position was searched from an empty table. This study separates the causes.

**Result.** No defect in the retained state was found. Searches with and without it lose the outcome about equally often, in different positions. The cause is that Vex scores the moves that keep the outcome and the moves that lose it almost alike. Any change of the search, such as a warm table or another node limit, can then change the choice. For king and pawn against king, exact knowledge in the evaluation removes every error in the tests. It does not repair the rook endings or the bishop and knight mate.

## What is kept

The UCI layer builds a new `Searcher` for every `go`. Killers, correction history and the pawn hash start empty each time. Two things are handed over: the transposition table and the quiet history. Both are cleared by `ucinewgame`. The evaluator did not change, and the book, the online prober and the helper threads were off. The four conditions below therefore cover everything that is retained.

## Method

`RetainedState.java` calls the classes of the pilot jar itself (develop `47a2a951`, SHA-256 `1c6ec6e6...`). It repeats the searches of a game as the UCI layer makes them, copies both tables before a move and searches that position from each starting state. The board keeps its history, its repetitions and its clock in every condition. All searches have 2,000,000 nodes as in the pilot.

With both tables kept, the driver repeats all 484 searches of the 20 pilot games exactly, in move, depth, score and node count.

## Pilot games

Every position with at most seven pieces in which Vex was to move, 443 in all. The successful games are the controls. The tablebase judged the moves.

| Starting state | Moves that lost the outcome |
|---|---:|
| Both kept, as played | 4 |
| Table cleared, history kept | 6 |
| Table kept, history cleared | 1 |
| Both cleared | 2 |

The search from empty tables fails in two positions of the rook against rook and bishop ending where the retained state gave the right move. The pilot looked only at positions where the game search had failed, so it could not see this. Between both kept and both cleared, 4 positions go one way and 2 the other (sign test p = 0.69). The two searches choose different moves in 159 of the 443 positions, nearly always without harm.

The three failures fewer with a cleared history looked like a lead and were tested on new positions.

## New king and pawn lines

The comparison was fixed before the run (`PLAN.txt`): 200 new lines, three earlier searches each, and a last position in which one move keeps the outcome.

| Starting state | Defend a draw, 100 | Keep a win, 100 | Together |
|---|---:|---:|---:|
| Both kept | 12 | 2 | 14 |
| History cleared | 14 | 3 | 17 |
| Both cleared | 6 | 9 | 15 |
| Table cleared | 6 | 6 | 12 |
| Table kept for its moves only, no scores | 5 | 7 | 12 |

The planned comparison, both kept against history cleared, shows no effect (2 against 5 positions, p = 0.45). The two secondary ones show none either (10 against 11 for both cleared, 12 against 10 for table moves only). No position fails in all five states.

One pattern was not planned for. With the scores of the table kept, Vex defends draws worse and keeps wins better than without them. The two directions cancel. It is recorded as an observation and nothing is concluded from it.

## Why the choice is unstable

Each root move of the four failures was searched alone from empty tables.

| Position | Move that keeps the outcome | Moves that lose it | Its rank by score |
|---|---:|---|---|
| Pawn opposition | -226 | -202 to -282 | 3 of 6 |
| Philidor position | -183 | best -196 | 1 of 17 |
| Side defence | -297 | best -303 | 1 of 19 |
| Bishop and knight mate | 892 | best 910 | 6 of 18 |

The right move and the best wrong one are 6 to 24 cp apart, where the true difference is half a point or a whole one. In the pawn ending the draw is worth -226 to Vex. A root move is replaced only by a strictly better one, so on such a plateau the move searched first tends to stay, and the table supplies that move.

The choice also changes with the node limit, with empty tables as well. In the pawn ending the empty search loses at 500,000 and 1,000,000 nodes and draws from 1,500,000. The retained one loses up to 4,000,000 and draws from 6,000,000. In the Philidor position the empty search is right at 4,000,000 and wrong again at 6,000,000 and 8,000,000.

**Reused scores.** Before the failing search in the pawn ending, the table held an entry for the losing move Kc6: a bound that makes it worth at least -216 for Black, from depth 17. Searched alone, Kc6 is worth -240 at depth 21. The entry is 24 cp too friendly, which is an ordinary difference between two selective searches, and it is enough to decide the choice.

- **Position.** The entry belongs to the position after Kc6, and the key is the full 64-bit hash.
- **Repetition.** With the game history removed from the board and both tables kept, Vex still loses the outcome in all four positions, in three of them with the same move, depth and score. The repetition effect of #287 is therefore not the cause here. That defect stays confirmed and deferred as before.
- **Fifty-move rule.** The clocks are 2, 10 and 20 in the three drawn positions, far from the limit at these depths. In the bishop and knight mate the clock is 56 and the win needs 43 more half-moves, so the rule decides the true outcome there. The search does not reach that far in any state.

Using the table for its moves only gives the right move in all four failures. On the new lines the same change makes no difference, so it is not a remedy.

The late move reduction found in #519 is a different case. There one move has a much better score that a reduced search hides. Here the score is nearly the same at full depth.

## Exact knowledge of king and pawn against king

`KpkProbe.java` replaces the evaluator of the same jar in the driver. It scores a drawn king and pawn ending 0 and adds 600 cp for the side that wins one. Every other position keeps the Classical evaluation. Its table is solved at start in about 0.4 seconds and agrees with Syzygy on all 331,352 positions compared.

| Test | Errors now | Errors with the knowledge |
|---|---:|---:|
| 300 random positions with one saving move, empty tables | 8 | 0 |
| 200 new lines, each of the five states | 12 to 17 | 0 |
| Pawn opposition failure, five states | wrong in three | 0 |
| Philidor position, five states | wrong in two | wrong in all five |
| Side defence, five states | wrong in two | wrong in three |
| Bishop and knight mate, five states | wrong in one | wrong in one |

## How often it matters

Six recorded matches of Vex against Vex hold 6,364 games. King and pawn against king was reached in 177 of them, and 5 moves there changed the outcome. The count is a lower limit, because won and drawn games were often adjudicated earlier and wrong trades into the ending are not counted. The direct gain is still far below 1 Elo, and a [0, 5] SPRT could not show it.

## Classification

| Finding | Class |
|---|---|
| Different moves with and without the retained state | Expected variability. No correctness defect was found |
| King and pawn against king misjudged | Reproducible strength weakness, with a proven remedy |
| Philidor position and side defence | Reproducible strength weakness. The missing knowledge is not identified |
| Bishop and knight mate | Reproducible strength weakness. A missing term for the right corner is suspected and was not tested |
| Draws defended worse and wins kept better with the table's scores | Unresolved, not planned for |

## Proposal

Add exact king and pawn against king knowledge to the Classical evaluator:

- One table of 24 KB, filled once, and a lookup when exactly three pieces are on the board and one is a pawn. A draw is 0 and a win gets a fixed bonus. No allocation in the search and no tuned parameter.
- Tests: every position against the independent solver in `kpk_solve.py`, mirror symmetry, and the pawn opposition position as a regression test by outcome.
- Gates: the production bench with the paired time gate. Node counts may change, because bench searches can reach such endings.

The reason for it is correctness in an elementary ending. No measurable strength gain is expected, so a strength match would not be informative. Clearing the table or the history between moves is not proposed, since neither helps.

Nothing in the engine was changed. The proposal needs approval before implementation.

## Limits

- The 443 positions follow the path that the retained search played. After a failure the game ended, so later positions are missing.
- Fourteen errors in 200 lines leave room for a moderate effect of the retained state. A large one is excluded for this ending only.
- The new lines are played with random moves that keep the outcome and not with Vex's own.
- The rook endings have only two failures here.

## Files

The [data folder](2026-12-15-retained-state-endgames-data/) has the driver, the probe, the generators, the plan, all results and the analysis scripts. `java -cp <classes>:<jar> coeusyk.game.chess.core.search.RetainedState pilot-games.tsv 2000000 all` repeats the main run, and `-Dkpk=true` switches the probe on.
