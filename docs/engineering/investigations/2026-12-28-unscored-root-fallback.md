# The answer of a search that scored no root move

Date: 2026-12-28. Baseline: develop `a417664c`. Related issue: #601. Related pull request: #603.

## The defect

When the hard limit expires before the first root move is scored, `Searcher` answers with the first generated legal move (`firstLegalRootMove`). That is the move on the lowest square in board order. The engine does this even when the table holds a move for the root from an earlier search, and even when it was already searching the move it had ordered first. Develop and the branch of #603 behave the same way here.

## Preregistration

Written and committed before the change and before anything was run on the positions of D4.

### The change to be tested

The answer of a search that scored no root move becomes the move the root searches first, by the root's own ordering: the table move of an earlier search when it is legal here, else the first move in the ordering. `searchmoves` is respected and a terminal root still has no move. No limit, clock, poll or `TimeManager` change is made, and no search is added. A search that scored at least one root move keeps its present answer.

When the root loop ran and was cut inside its first move, the answer is the head of the list that loop had ordered. It is not ordered again, because quiet history and the root's table entry can change while the first move is searched.

### What was known before

An exploratory study, run for #603 on develop's code, compared ways to choose this answer on positions at plies 160, 220, 280 and 340 of a match PGN, with a depth 7 search as the judge. The ordered move lost 82 cp on average against 176 cp for the first generated move. Those figures chose the candidate. They are exploratory and are not evidence for the test below.

### Criteria

All four must hold. A criterion that fails is recorded as failed and is not adjusted.

**D1. No clock change.** `TimeManager.java` is identical to `a417664c`.

**D2. Fixed depth.** The 31 bench positions at depth 13, run through the UCI jar of each build, give the same move, score, node count and line at every depth, with Classical and with Empyrean I.

**D3. Poll cut sweep.** A cut at poll k means that the k-th call of the hard stop and all later calls report expired. For each position, cuts are placed at polls 1 and 2, at p-1, p and p+1 for every poll p that the root loop makes (depths 1 to 3), and at the middle of the first root move. A root move counts as scored when the baseline completed a depth, or when k is at or after the root loop's second poll.

- When a root move was scored, move, score and completed depth equal those of `a417664c`.
- Otherwise the move equals the first root move that `a417664c` makes in an uncut search from the same state. This is read from the board that the caller passed in, at the first poll where its position differs from the root.
- Every answer is legal and inside `searchmoves`. Terminal roots give no move.

The sweep covers the 31 bench positions, a checkmate and a stalemate, a cold table and a table warmed by a search two plies before where a game history exists, no restriction and a `searchmoves` restriction, start depth 1 and 5 (a Lazy SMP helper's start), and both evaluators.

**D4. Held out positions.** Source: `lab/g1/match.pgn` of commit `08a2036e` on `origin/lab/g1-clock` (git blob `299eec53`), 2,000 games of a 5+0.05 match. From every game, the positions after 200, 250 and 310 half moves from the game's starting FEN, when the game has a further move there and the position has at least two legal moves. Exact duplicates by FEN are counted once. All such positions are used; nothing is sampled. These are other plies of the same games as the exploration, so the positions are new and the games are not.

- Warm table: the position two plies earlier is searched by a fresh `Searcher` with a new 16 MB table and new quiet history, stopped at N polls, with N = 2,000 and N = 50,000. The position of the test is then asked with a hard limit that has already expired.
- Old answer: the answer of `a417664c`. New answer: the answer of the change.
- Judge: depth 9 searches with the evaluator of the cell, each with a new 16 MB table and new history. One is unrestricted and one is restricted to each of the two answers.
- Loss of an answer: min(1000, max(0, c(best) - c(s))), where s is the score of the search restricted to that answer, best is the largest of the three scores, and c clamps a score to the range -2000 to 2000.

There are four cells: two evaluators times two values of N. Every cell must meet all three bars:

1. The mean loss of the new answer is at most 0.75 of the mean loss of the old answer.
2. The share of new answers that lose 300 cp or more is lower than the share of old answers that do.
3. A two sided exact sign test on the paired losses, ties left out, gives p below 0.01 with more positions better than worse.

### What this test cannot show

It does not measure playing strength, games lost on time or speed. The judge is Vex's own search at depth 9. Polls stand in for time.

## Results

Run on 2026-12-28 in a Linux container, after the preregistration above was committed. Baseline jar built from `a417664c`, changed jar from the tree of the fix commit `94454de6`. Scripts, summary tables, per position records and checksums are in [the data folder](2026-12-28-unscored-root-fallback-data/MANIFEST.md).

All four criteria are met.

| Criterion | Result |
|---|---|
| D1, no clock change | met. `TimeManager.java` has the same blob id as on `a417664c`. `Searcher.java` is the only main source that changed |
| D2, fixed depth | met. Every depth of the 31 bench positions gives the same move, score, node count and line in both jars, 4,598,870 nodes with Classical and 4,210,493 with Empyrean I |
| D3, poll cut sweep | met. 59,975 cuts, see below |
| D4, held out positions | met in all four cells, see below |

### The change

`firstLegalRootMove` became `orderedRootFallback`. It takes the head of the list that the root loop ordered in this search. When the stop came before the loop, it generates the moves, applies `searchmoves` and orders them with `rootFirstMove` and `MoveOrderer`. `iterativeDeepening` clears that list when it starts, so that a reused `Searcher` cannot answer from an earlier position. `rootFirstMove` and `orderMoves` read the table, the killers and the quiet history and write none of them. No legal root move is added or removed by the ordering, so a table move that is not legal here (two positions with one key) is never played. With move ordering switched off the answer is the first generated move, which is what that root searches first.

14 tests were committed before the change. 9 of them failed on the baseline and passed with the change. The other 5 guard behaviour that did not change.

A review then found that no test pinned the reuse of the root's list: a build that orders again after the abort passed all of them. A fifteenth test was added. From the start position at depth 5, stopped in the middle of the first root move, the answer must stay `a2a3`. The build that orders again answers `d2d4`. The test passes on the baseline too, where `a2a3` is the first generated move.

### D3

The 64 states are the 31 bench positions with a cold table, 31 positions reached from them by the first two moves of a depth 4 search with a table warmed at the bench position with 2,000 polls, a checkmate and a stalemate. The restricted runs allow every second legal move. Tables were 1 MB. Runs from start depth 1 go to depth 3; runs from start depth 5 go to depth 5 only.

- 57,592 cuts with a scored root move: move, score and depth equal to the baseline.
- 2,367 cuts without one: the answer is the first root move the baseline searches. In 1,404 of them it differs from the baseline's answer, in the other 963 the two are the same move.
- 16 cuts on the two terminal roots: no move.
- No illegal answer and none outside `searchmoves`.

A second build that orders the list again after the abort, as the exploratory prototype did, fails D3 at 121 cuts. All of them are at start depth 5, where quiet history has moved on by the time of the stop. Only Lazy SMP helpers start there, and their answers are not used. The change keeps the root's list because the criterion asks for the move being searched.

### D4

The PGN gives 429 positions (no SAN failures, no duplicate FEN, 2 positions left out for having one legal move). Loss is in centipawns against the depth 9 judge.

| Evaluator | Polls of the earlier search | Mean loss, old | Mean loss, new | Ratio (bar 0.75) | Loses 300 or more, old | new | Better | Worse | Equal | p |
|---|---|---|---|---|---|---|---|---|---|---|
| Classical | 2,000 | 185.7 | 95.3 | 0.513 | 19.8% | 10.3% | 232 | 118 | 79 | 1.1e-9 |
| Classical | 50,000 | 186.0 | 58.5 | 0.315 | 19.8% | 6.8% | 259 | 92 | 78 | 1.6e-19 |
| Empyrean I | 2,000 | 190.2 | 107.0 | 0.562 | 18.6% | 11.2% | 217 | 116 | 96 | 3.4e-8 |
| Empyrean I | 50,000 | 190.4 | 51.1 | 0.268 | 18.6% | 4.4% | 249 | 97 | 83 | 1.5e-16 |

The new answer is worse than the old one in 92 to 118 of the 429 positions in each cell. The ordering is better on average and it is not a search.

A second run used the same plies. The exploratory study had proposed them for this test. A separate verification run measured a prototype of the change on plies 200, 250 and 310 of the same file (422 positions, Classical, 2,000 polls, with its own judge). It ran after the D4 run above. The D4 results were committed before it reported, and it reports that it did not inspect this branch, so neither result informed the other. Its data and figures are not in the repository. A later test of this fallback cannot treat these positions as unseen.

The 429 positions come from 237 games, so the sign test per position treats related positions as independent. With one observation per game the four p values are 9.0e-7, 9.8e-17, 3.5e-8 and 6.2e-14 (`d4_by_game.py`, written after the results and not a criterion).

Not part of the criteria, from the same records: the improvement is larger where the table held a move for the root. Where it held none, the ratios of the four cells are 0.755, 0.533, 0.695 and 0.380 (217, 141, 180 and 81 positions), and three of those four subsets would not have reached p below 0.01 on their own. `d4-summary.txt` has all these rows.

### Callers

- UCI: a clock or movetime that expired before the first root move, `stop` before it, `go nodes` with a tiny budget and a ponder search stopped that early now get the ordered move. With `go nodes 1` on `4k3/8/8/N2q4/4P3/8/8/4K3 w - - 0 1` the baseline jar answers `a5b7` and the changed jar `e4d5`. After review, `go infinite` with `stop`, `go ponder` with `stop` and `go movetime 1` on the same position gave the same pair, with no depth completed (`uci-stops.txt`).
- REST: the same fallback applies to an analysis with `movetime`. The fixed depth endpoints never stop a search this early unless the request is superseded, and then no move is sent.
- MultiPV: only the first line supplies the answer. Lazy SMP helpers compute the fallback and their answers are not used. With `vex.smp.diagnostics`, a helper stopped that early can now count one table read after the abort.
- Self-play and the bench never stop a search early.
- Tablebase: as before, the fallback does not probe. With `SyzygyOnline` on and a stop before the root loop, the answer can differ from the tablebase move.
- `UciApplication` still has its own last resort, the first legal move, for a search that returned no move on a position that has one, for instance after an exception. It was not touched.

### Suites

engine-core: 468 search tests, 414 evaluation tests and 211 others, plus the 3 of the `search-regression` profile. engine-uci: 202 tests. No failure or error. 15 tests were skipped by their own conditions (`suites.tsv`). The search tests were run again after the fifteenth test was added; the other groups were not, as only that test file changed.

### The figures quoted before the change

Added after review: the 82 and 176 cp under "What was known before" come from 678 positions of the same match, at plies 160, 220, 280 and 340. That study's data is not in the repository. No result here depends on those figures.

## Qualification

The owner decided on 2026-12-28 that this change is a behavioural search improvement and not a correctness correction, and that it stays separate from #603. It is not a behaviour-preserving change: the search to a fixed depth is identical, and the played move changes when a search ends before it scores a root move. No gain in strength is claimed. No match has been launched and nothing below is a registration.

The owner asked how often representative games reach the changed answer, and which workload would exercise it. The work below ran on 2026-12-28 and changed no engine code. In short: committed games of builds with develop's limits, all with an increment, show it once in 5.3 million moves with a choice, so a 2,000 game screen cannot judge the change. Without an increment the frequency is not known, because no such game has been committed. The proposed validation is a test on positions, where every case runs the changed code.

### How a game record shows an unscored answer

Cute Chess takes the score and depth of a move from the engine's `info` lines. Vex sends a line only for an iteration that has a best root move, so an unscored answer leaves a comment with no score: none at all, or only a time or a termination note. A forced move, with one legal move, is answered without a search and looks the same. Cute Chess's source was not read; this behaviour is inferred from the repository's records, the engine code and the games. "No move without a score" is therefore not the test. Every move without a score has to be checked for the number of legal moves, and `exposure_count.py` does that.

### The match the positions of D4 come from

`lab/g1/match.pgn` is the Empyrean I screen of 2026-12-25: 2,000 games at 5+0.05, native Windows, both builds with develop's clock rule.

- 240,058 moves of both sides, 239,107 with a score and 951 without. All 951 are forced moves. No answer of a move with a choice was unscored.
- 11 answers at depth 1: 6 with a mate score at the end of a game, and 5 at moves 1 to 4 that took 130 to 200 ms.
- The clocks, rebuilt from the printed times and the increment, reach 24 ms, give or take 225 ms of rounding, because Cute Chess prints two significant digits and the error adds up over a game. 75,974 moves had less than 1,000 ms, 18,388 less than 250 ms and 7,842 less than 100 ms.
- Exact one sided 95 percent upper limits for a count of zero: 1.25e-5 of moves with a choice (n = 239,107) and 0.15 percent of games (n = 2,000). The limit by move assumes that moves are independent. Moves of one game share a clock, a process and the load of the host, so it is too tight. The limit by game is the safer one. It still allows 3 games of 2,000 with such an answer, and games of one match share a host too.

### Every committed PGN

199 PGN files with engine comments from the history of all refs, 61,435 games after leaving out 2,456 further copies. Builds with #427 and #438 (develop from 2026-12-08, v0.8.0 and later) set and enforce the limits of a move as develop does.

| Games | Moves with a choice | Unscored |
|---|---|---|
| 5+0.05, limits as on develop (44,977 games) | 5,140,569 | 1 |
| 6+0.06, 10+0.1, 20+0.2 and 60+0.6, limits as on develop (1,402 games, of which 402 had a different control for each side) | 143,405 | 0 |

For the one in 5,140,569 the exact one sided 95 percent upper limit is 9.2e-7 by move and 0.011 percent by game.

The one is the first move of the network side in game 6 of the direction match of 2026-12-17: the published v0.8.1 jar with the Leorik network, with 5,000 ms on the clock and a hard limit of 234 ms. The first six games start together, so this was the first search of a fresh process while twelve engine processes were starting. The warm-up at `isready` searches with the Classical evaluator, so the first network search is not warmed. That the cold start caused it is an inference; it was not reproduced. The answer was the first generated legal move.

These matches ran on native Windows and on qualified WSL2. By the Termination tags no game of these builds ended on time or with a disconnect; 32 were cut off when a match stopped. 17,283 of their games have no such tag, and for those the PGN does not say how they ended. That matters for the count, because Cute Chess does not record a move that arrives after the flag has fallen: in all 520 games of older builds that were lost on time, the loser is the side to move after the last recorded move. Which games belong to these builds was decided from each match record, not from a jar hash per game.

Older builds (one unscored answer at 5+0.05, the first move of v0.7.0 in its cumulative match, and one in a test fixture at 2+0.02) and manual games in a GUI at 15 seconds a move with pondering (168 moves with a choice and no score) are in the summary and are not used here, since their limits differ. No committed game was played on a sudden death clock without an increment, the kind #601 concerns. The few games with a fixed time per move or an hourglass clock are among the older ones.

Differences between the played builds and develop that matter here: none in the limits of a game with a clock, in the old fallback, in the poll throttle or in when an `info` line is sent, for the builds of the table above. Late quiet move pruning, the mate verification correction, the `movetime` and FEN fixes and differences of speed set no clock limit and do not change that path. Builds before 2026-12-08 end a first iteration differently and are kept apart. The network and the host differ between matches.

### Where it can happen

In a game the answer is unscored when the hard limit ends the first iteration before the first root move is scored. The highest clock, at move 40 or later, at which the hard limit of a move is at most the given value:

| Rule and increment | at most 5 ms | at most 35 ms | at most 100 ms |
|---|---|---|---|
| develop and #603, 50 ms (5+0.05) | 41 | 101 | 659 |
| develop, none (10+0, 60+0) | 41 | 101 | 1,214 |
| develop, 10 ms (60+0.01) | 41 | 101 | 1,109 |
| #603, none | 539 | 944 | 1,439 |
| #603, 10 ms | 41 | 734 | 1,334 |

The move of the game from which a side has such a limit, when every earlier move spent its soft limit and nothing else, and in brackets when every earlier move spent its hard limit:

| Control | Rule | hard limit at most 5 ms | at most 35 ms | clock used up |
|---|---|---|---|---|
| 5+0.05 | both | never (never) | never (never) | not in 200 moves |
| 10+0 | develop | 81 (55) | 79 (52) | 116 (90) |
| 10+0 | #603 | 89 (72) | 63 (46) | not in 200 moves |
| 60+0 | develop | 107 (66) | 104 (63) | 141 (100) |
| 60+0 | #603 | 114 (83) | 88 (57) | not in 200 moves |
| 60+0.01 | develop | never (never) | 110 (64) | not in 200 moves |
| 60+0.01 | #603 | never (never) | 99 (63) | not in 200 moves |

A limit is reached only if the first root move is not scored by then. `FirstMovePolls.java` counted the clock polls that the first root move needs, with a cold table and the baseline jar, on 27,266 moves of the match above with less than 400 ms and on 2,936 positions at plies 40, 120, 200 and 280: the median is 4 to 6 polls, the 99th percentile 17 to 59 and the largest 157. At 50 polls per ms, a slow rate, 157 polls take 3.1 ms. These rates are assumptions, not timings. So from 50 polls per ms on, the tree alone leaves no position tried here unscored at a hard limit of 5 ms or more. On these positions and at such rates an unscored answer needs either a hard limit of 1 to 4 ms, which means a clock of about 40 ms or less, or time lost outside the first root move that comes close to the hard limit: a cold start, or a pause of the process. Since the warm-up of #438, a fresh process with Classical completes depth 6 or more on a 100 ms clock on the native host, in 20 of 20 starts and after at most 37 ms (`2026-12-07-first-search-budget-data`). The warm-up searches with Classical only, so the first network search of a process is still cold. The setup of a warm search took 2 to 4 ms in the native record of `2026-11-27-first-search-time-origin.md`. Under #603 without an increment the hard limit is 5 ms over most of the low clock, and a setup of that length would take much of it.

The same moves of the match, each with the hard limit of its own clock and move number and counted with the network as in the match, would give no unscored answer from the tree alone at 50 polls per ms at the recorded clocks, and 6 if every clock is taken at the low end of its rounding error (17 with Classical). The match recorded none.

#603 recorded answers without a completed depth, in simulated 10+0 games of 24 a run, 6 at a time. The pull request does not record them as native or qualified runs, their driver is not in the repository and they were not repeated here, so they are no timing evidence.

| Clock | #603 rule, Classical and Empyrean I | develop, Classical and Empyrean I |
|---|---|---|
| 40 to 600 ms | 30 and 38 | 0 and 1 |
| below 40 ms | 1 and 51 | 241 and 190 |

No denominator was recorded for these. An answer without a completed depth is not an answer without a scored root move: depth 1 took a median of 60 to 120 polls here and the first root move 4 to 6, and an iteration cut after its first root move still gives a scored answer. These counts are upper ends for unscored answers in those runs, not counts of them. They do not bound a match: #603 reports that they depend on load, and its simulation had no adjudication. So without an increment the exposure is open: #603's rule would raise it, since its hard limit is 10 ms or less from about 600 ms of clock down, and by how much was not measured.

No diagnostic run was added. With an increment the committed games already give the order of magnitude. Without one the frequency depends on the pauses of the host under load, and a run in the container this work used would measure that container.

### What a screen at 5+0.05 can see

At the pooled rate, the changed build would give 0.022 unscored answers in a screen of 2,000 games (one sided 95 percent upper limit 0.105). One changed answer can add at most one point of 2,000 games, 0.35 Elo at an even score. So the expected effect is at most 0.008 Elo (upper limit 0.037), even if every such answer turned a loss into a win. Even six, one for the first search of each engine process of the changed build, would add at most 2.1 Elo. That Cute Chess keeps the processes between games is inferred: the launchers pass no restart option, and the five slow first depth answers of the match of 2026-12-25 are all in its first six games. The standard error of the 2,000 game screen above was 5.6 Elo, and a 2,000 game screen is made to find a loss of about 10 Elo. It cannot judge this change.

The screen of kind 2 in the [testing policy](../strength-testing-policy.md) stays as it is. For this change it could only find a large loss elsewhere, and there is little ground to expect one: the searched tree is the same (D2) and the changed code runs only after a search has been stopped. Whether it is still run for that is the owner's decision. So is the kind of match: the policy's table names kind 4 or 5 for a search improvement that changes the tree, and its rule for placing a change gives kind 2 when the expected effect is below about 3 Elo. This change does not change the tree. The test proposed below replaces neither that screen nor a match. The policy binds a search improvement to a match, and this record waives none.

### Recommended validation

A test on positions of the answers that the two jars give. It is a proposal. It needs the owner's approval and a registration before anything runs.

Added 2026-12-28: the owner authorized it, and it is registered in the [preregistration of the position study](2026-12-28-unscored-root-fallback-study.md), with its sample and scripts. It had not been run when that was committed. Where the preregistration differs from the proposal below, the preregistration holds; in particular the primary figure there is the paired difference of the two moves' scores, not of their losses.

Added later on 2026-12-28: the study ran once and its verdict under the frozen rule is PASS in all four cells. The change's move still scores 300 cp or more below develop's in 2.6 to 5.1 percent of the positions. It gives no Elo, no frequency and nothing about time losses, does not satisfy the match policy and was run against `a417664c`, not a later develop. See the [result](2026-12-28-unscored-root-fallback-study-result.md). The text below is the proposal as it was written.

- Positions: 1,400, one from each of 1,400 games of committed 5+0.05 matches. `lab/g1/match.pgn` and its copy in the 2026-12-25 record are left out, with every position that occurs in them, since D4, the exploration and the verification run used that match. From each game one move with a choice and a rebuilt clock below 400 ms, drawn with a seed fixed before the run.
- Answers: one process per build and evaluator, with `ucinewgame` before each position. `go nodes N` on the position two plies earlier, so that the table holds what an earlier search left, then the two moves and `go nodes 1`, which ends before the first root move is scored. An answer preceded by an `info` line is reported and not counted. N = 2,000 and 50,000, Classical and Empyrean I. One thread and node limits make this deterministic, so no timing and no particular host is needed.
- Judge: an engine other than Vex, for example a Stockfish kept outside the repository, at a fixed node count, unrestricted and restricted to each answer. Loss as in D4.
- Proposed pass rule: in each of the four cells the one sided 95 percent lower bound of the mean of old loss minus new loss is above zero, and no larger share of new answers than of old ones loses 300 cp or more.
- Size: the standard deviation of that difference per position in D4 was 330 to 370 cp, so in each cell 1,400 positions detect a mean improvement of 26 to 29 cp with 90 percent power (one sided 5 percent). D4 measured 83 to 139 cp with Vex as its own judge. With a spread of 370 cp, 83 cp would need about 170 positions and 40 cp about 730. The 1,400 leave room for a judge that sees only a third of D4's smallest gain; a smaller set is possible if that room is not wanted. The judge's spread is not known.
- Exercised answers: one per position. The two builds gave different moves in 375 to 382 of D4's 429.
- Cost: no games and no match slot. At most nine judge searches a position. Their time depends on the node count and was not measured.
- A pass would show that the answer given when nothing was scored is better than before, on games no earlier test of this change used and by an independent judge. It would not show playing strength, how often a game reaches the answer, or anything about games lost on time.
- What it leaves out: `go nodes 1` stops inside the first root move. A stop before the root loop orders the same list, and D3 cut there too. The one unscored answer seen with an increment came on the first move of a process, in the opening and with an empty table, while these positions are late ones with a warmed table. D4's gain was smaller where the table held no root move. The same `go nodes 1` directly after `ucinewgame` on opening positions would cover that case; it is not part of the proposed rule.

### Alternatives

| Workload | Exercised answers of the changed build | What a pass would show | Size and host time |
|---|---|---|---|
| Screen of kind 2 at 5+0.05 | about 0.00001 a game | no loss of about 10 Elo or more | 2,000 games, 1.31 h measured on the match above |
| Match at 10+0 or 60+0, both builds with #603's clock rule | unknown. #603's simulated 10+0 games had at most about 0.65 (Classical) and 1.85 (Empyrean I) a game, which does not bound a match | a screen: no large loss without increment. An SPRT: a gain there. Both for develop plus #603 only | 2,000 games: the two clocks allow at most 1.85 h at 10+0 and 11.1 h at 60+0, 6 at a time. No native game without increment has been measured |
| Match from late positions with a small fixed clock such as 1+0, both builds with #603's rule | unknown | harm or gain where limits are a few milliseconds | the two clocks allow at most 0.19 h for 2,000 games |
| Position test above | one per position | the answer is better where it happens | no games |

Of the matches, the one without increment is the closest to a real game. It has three limits. It needs #603, which is not merged, in both builds, since under develop's rule long games end on time. An answer that is reached rarely, and late in a game, may change too few results for a screen or an SPRT to measure, and the size such an SPRT would need cannot be estimated without the exposure. And every other strength record of this project used an increment. For the late start match it is not known how many such games are already decided or would end on time, and the move number in the starting position changes the limits. Whatever match is run, `exposure_count.py` on its PGN gives the number of answers it exercised, and its result should be read with that number.

## Repeated on the develop of the match

Develop changed the search tree with #602 and the board with #597 after the checks above. They were repeated on 2026-12-28 on the integrated tree. The change is the same by `git patch-id` over `engine-core/src` and `engine-uci/src`. The reference is the jar of that develop, `702143de3514a5b4`, and the changed jar is `8180f4b192bae977`. The outputs are in [`integrated`](2026-12-28-unscored-root-fallback-data/integrated).

| Check | Result |
|---|---|
| Fixed depth: 31 bench positions at depth 13 and 40 middlegame positions at depth 12, both evaluators | move, score, node count and line identical in 142 of 142 comparisons (4,119,334 and 4,010,286 bench nodes) |
| Interruption sweep, D3 above with the committed files | met. 59,966 cuts. With a scored root move (57,581) move, score and depth equal the reference. Without one (2,369) the answer is the first root move that the reference searches, and it differs from the reference's answer in 1,415. 16 cuts on the terminal roots give no move. Nothing illegal and nothing outside `searchmoves` |
| UCI cases: `go nodes 1` with and without `searchmoves`, `go infinite` and `stop`, a stopped ponder search, `go movetime 1` | the answers recorded above |
| Tactical screen under the [protocol](../search-development.md#tactical-screen) of #613, 1,000,000 nodes, 1,070 positions, both evaluators | exit status 0. All 2,140 rows are equal but for the time. The shortest mating move is selected in 893 of 1,008 resolved positions with Classical and 908 of 1,010 with Empyrean I, by both builds, with none lost and none gained. No false report |
| Native time to depth, exclusive host lock, 7 rounds, limit 1.05 | median ratio over the reference 1.003 with Classical (0.965 to 1.036) and 1.005 with Empyrean I (0.956 to 1.015), pass |

The tactical screen is no evidence for the changed answer. Its searches end at a node limit, long after the first root move, so equal rows are what D2 predicts. The sweep had no positive control this time: the build that orders the list again was not rebuilt. The judge of the tactical screen was Stockfish 16. It only sorts moves without a proved mate and is not part of the comparison. A second run with Stockfish 18 changed some of its evaluations and no category.

## Registration of the screen

The owner decided on 2026-12-28 that the change gets a bounded screen of 2,000 games, kind 2 of the [testing policy](../strength-testing-policy.md), and no SPRT for a gain. This registration was written before any game. **The match is not approved by it and waits for the owner's word.**

| Item | Value |
|---|---|
| Question | Does the changed build lose a large amount of strength when both sides use Empyrean I? |
| Kind | 2, bounded screen: a fixed number of games, no stopping rule, no `-sprt` group |
| NEW / OLD | `root-fallback.jar` / `develop.jar`, see [Identities](#identities). NEW is the first engine, so a positive Elo means that the change is stronger |
| Games | 2,000, that is 1,000 opening pairs. No extension, no second seed, no interim reading |
| Pass rule | FAIL if the Elo estimate is below -1.645 times its standard error, both from the opening pairs as `pair_screen.py` of the [mate verification record](2026-12-25-mate-verification.md) computes them, otherwise PASS. That is the rule of the policy. The two earlier runs with this evaluator and time control had a standard error of about 5.6, so the threshold will be near -9.2 |
| PASS means | no large regression was detected. It is no proof of neutrality or of a gain, and it does not test the changed answer (below) |
| FAIL means | evidence of harm at that threshold. The change is held until the owner decides |
| Evaluator | `EvalType=NNUE`, `StrictNnue=true`, `empyrean-1.nnue`, network UUID `vex-own-1`, on both sides |
| Setting | 5+0.05, concurrency 6, one thread, Hash 16, native Windows, cutechess-cli 1.5.1 |
| Other options, equal on both sides | `PawnHashSize=1`, `MultiPV=1`, `Contempt=0`, `OwnBook=false`, `SyzygyOnline=false` |
| Adjudication | `-resign movecount=5 score=400 twosided=true` and `-draw movenumber=40 movecount=8 score=10`, as in the match of #602 |
| Openings | `noob_3moves.epd`, random order, `-repeat`, seed 20261251 |
| Host | exclusive reservation, no other match, the quiet host check, mean CPU at most 15 percent and at least 8,192 MiB free at the start, pressure and memory recorded during the match |
| Void | the validator does not report `COMPLETE_CAP`, a hash differs from the prepared record, more than 5 percent of the host samples are disturbed, or OLD loses more than 5 games on time |
| Held | a crash, stall or illegal move of either side, or more than 5 games that NEW loses on time, whatever OLD loses. It comes before the void rule. No verdict is read and the change is held until the cause is known, so that harm done by the change cannot pass as a void run. Fewer time losses count as the losses they are and are reported beside the verdict |
| Stop | the watcher ends the match at the first crash, stall or illegal move, above 10 games lost on time, or 8 hours after the start |
| A void screen | has no result and none of its games is counted. It is repeated only with the owner's word |
| Prediction | an estimate that cannot be told from 0 |

**Chance of FAIL by the true difference,** from the normal approximation with a standard error of 5.6: 0.6 percent at +5 Elo, 5 at 0, 23 at -5, 56 at -10, 85 at -15 and 97 at -20.

**What this screen cannot do.** By the count above, NEW is expected to give about 0.02 unscored answers in 2,000 games. The screen therefore says almost nothing about whether the new answer is better. It can find harm that nobody expects elsewhere, such as a crash or a cost in time. The evidence about the answer itself is the [position study](2026-12-28-unscored-root-fallback-study-result.md). After the match `exposure_count.py` counts the unscored answers in its PGN, and the result is reported with that number. Classical is not screened, although it is the default evaluator. Empyrean I was chosen because its searches are slower, so a hard limit is more likely to end one before a root move is scored, and because the one unscored answer in the committed games of current builds was a network search.

### Identities

| Item | SHA-256 |
|---|---|
| NEW, `root-fallback.jar`: this branch at `da0c7b2b` (develop `7b347c2b` with the change) | `8180f4b192bae977bf4b7f2a9a564c15f91232ad89f0a4c991979751cbe5d2ee` |
| OLD, `develop.jar`: develop `7b347c2b` | `702143de3514a5b44d0ed7b5910e0826ed9460f1cbf8f5b33daa73b3501c3100` |
| `empyrean-1.nnue`, `vex-own-1`, both sides | `490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748` |
| `noob_3moves.epd` | `2011193b4854e9a8cfdc05312ca2dbaffa6ceae3abbdee20e2ead2a18a603347` |
| `cutechess-cli.exe` 1.5.1 | `8889f9582dc688c567704cf083f6025baf77f791cde903698c70b3420caf5d7e` |
| `launch.ps1` | `27969a217120ff234c8fea826c927879dc2b5c70fe2964cb1df0e22e839a2e11` |
| `run_match.sh` | `f188d1b055fb39d390ba8bc3babd97ec665cc38f5ed187f96c725a7b260ed26a` |
| `watch_match.sh` | `360a33525a5890a8849f05c6d4a7a84e1fa9d1694469f0d2b2fb08a9b816d09e` |
| `judge_screen.sh` | `a16cd0e02532ab6b10637d3eb5ddc19398a4851d7f636160a734978a7184e8a9` |
| `arguments.json`, the prepared argument manifest | `0e28ded13fce43fb09b129687bb8892b3b98561e1471e50aec63f60bfaa43e4b` |
| `prepared.json`, the prepared record | `867d89df35abc6ab1c5755bde593929b846b3791dbe94549c8135e2a9a906b2b` |

Both jars were built twice from clean source trees with Ubuntu OpenJDK 21.0.13 and came out identical. The engine sources of develop have not changed between the first build (the head of #597 before its last commit) and `7b347c2b`, so the checks above were made with the same bytes that will play. The four scripts are in [`screen`](2026-12-28-unscored-root-fallback-data/screen). No ref of the repository and no match folder on the match host had the seed before this text.

### Start

The run folder `root-fallback-7b347c2b` on the match host holds the jars, the network, the book, the scripts and an export of develop's `tools`. `launch.ps1 -Prepare` was run there on 2026-12-28 and started no game. The printed arguments have NEW first, `-games 2000`, `-repeat`, `-srand 20261251`, `twosided=true`, equal option lists on both sides but for the jar, and no `-sprt`. After the owner's approval, and only if develop still has the engine sources of `7b347c2b`:

```bash
# QUIET_HOST, VEX_LOCK, VEX_PWSH, VEX_PYTHON_WIN, JAVA (the JDK folder) and CUTECHESS are set
bash run_match.sh screen          # reserves the host, checks it, plays once
bash watch_match.sh "$PWD" screen # beside it: stops at a fault or at the limit, prints no score
bash judge_screen.sh              # after the end: complete, host, faults, time losses, then the pass rule
```

`judge_screen.sh` was tested on the finished Empyrean I screen of #495, where it gives the published result (+5.7 Elo, standard error 5.6, PASS), and with planted time losses of each side, a planted disconnect without a finished game and a failed runner, which it answers with held or void as the table says. The screen takes about 80 minutes at the rate of earlier matches with this setting.

### Independent review

One read only review of the integrated branch (Gemini Helium, high effort, 2026-12-28) covered the code, the tests, the position study, the exposure count and this registration. It ran no engine. Nothing was blocking. It found the fallback's order equal to the root loop's on the new develop, since neither uses continuation history, found no way to an illegal move or to a move of an earlier position, and computed the four cells of the position study, the exposure limits, the failure chances and the native ratios again with the same results.

| Finding | Disposition |
|---|---|
| Material: a fault that stops the match before a game is finished ended as void, and so did many time losses of NEW beside 6 of OLD | corrected in `judge_screen.sh` and in the rule, and tested |
| Material: `judge_screen.sh` and `run_match.sh` look for `quiet_host.py` in different places | both use `QUIET_HOST`. A copy also lies in the run folder |
| Material: 402 games with a different control for each side were counted twice in the table of committed games | corrected to 1,402. The move counts were right |
| Material: the checksum list of the position study names a log that is not in the repository | the entry is gone and the result says that the log is missing |
| Minor: games without a Termination tag, options missing from the table, stale sentences, a test helper that did not check that its cut lies inside the first root move | corrected |
| Minor: a game that ended after only an unscored first move is not counted by `exposure_count.py` | stated here, not changed |
| Minor: the comment of `orderedRootFallback` says that it writes nothing, while the table's optional statistics count the read | left, so that the jars stay as registered. The statistics are off in play |

## Result of the screen (2026-12-29)

The owner approved the match on 2026-12-29. It ran once, as registered, from 2:29 to 3:49 AM IST. Develop was still at `7b347c2b`.

**PASS: +4.3 Elo, standard error 5.6, against a threshold of -9.1.** No large regression was detected. That is no gain and no proof of neutrality.

| Item | Value |
|---|---|
| Games | 2,000 of 2,000, 1,000 complete pairs. NEW won 560, lost 535 and drew 905 |
| Estimate from the pairs | score 0.50625, +4.34 Elo, standard error 5.55, 95 percent interval -6.5 to +15.2. Threshold -9.13 |
| By colour | 0.5145 with White, 0.4980 with Black |
| Pairs that scored 0, 0.5, 1, 1.5 and 2 points | 58, 253, 366, 252, 71 |
| Validity | runner exit 0, `COMPLETE_CAP`, 0 of 148 host samples disturbed, least free host memory 5,565 MiB, no game lost on time by either side, no crash, stall or illegal move |
| Recount | a second count of the PGN, with code that shares nothing with the match tools, gives the same wins, losses, draws, pairs, estimate and standard error |
| Reached the changed answer | **never.** `exposure_count.py`'s count on this PGN finds 241,308 moves, 1,171 of them unscored and forced, and none unscored with a choice. 0.02 were expected |

So the screen says what it was registered to say: the changed build does no large harm elsewhere, with Empyrean I. It says nothing about whether the new answer is better. That evidence is the [position study](2026-12-28-unscored-root-fallback-study-result.md) alone, and Classical was not screened.

`match.pgn` has SHA-256 `44a288e0d8b0acb5ec51be0c9d988c1b7cfacb8d808706f0bdb60540d66d1e43`, `match.log` `57914db45e1265d5a53de3d8f57db5edb6552cee9fc901a986d92e2afc2bce8e` and `provenance.json` `b8f6a4532f46594d004e944bd0d6eec1a0e979bae76a63d7fb7b4e836db363a9`. They are kept in the run folder on the match host and in the second drive backup. The printed verdict and the host judgement are in [`screen`](2026-12-28-unscored-root-fallback-data/screen).

By the owner's conditional approval of the same day the change is merged with #608.

## What this does not do

- It does not complete depth 1. An answer without a scored root move is still an answer without a search.
- It changes no limit, clock or poll, so it does not address the number of games lost on time, and that number was not measured. The ordering pass runs after the stop. Its time was not measured.
- #601's criteria stay unmet as they were.
- No gain in playing strength was shown. The screen above excludes a large loss only. The loss figures are against Vex's own depth 9 search on positions from one match.
- How often a game reaches this answer was counted only on games with an increment. No game on a sudden death clock without one has been committed.
- On native Windows only the time to depth gate was run. It does not reach the changed code, which runs when a search is stopped before it scores a root move.
