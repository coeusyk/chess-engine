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

The class and the match are the owner's decision and are open. The [testing policy](../strength-testing-policy.md) leaves these limits:

- It is not a behaviour-preserving change (kind 1). The search to a fixed depth is identical, and the played move still changes when a search ends before it scores a root move.
- It restores no rule of chess, score, protocol or written contract, so it does not fit the definition of a correctness correction, and in doubt the policy calls a change an improvement.
- No gain is claimed. The test that the policy names for a change that should not hurt is the bounded screen (kind 2), with 2,000 games when the root or time handling is touched. How often a match at 5+0.05 reaches this answer was not measured. If it is rare, such a screen can find a large loss elsewhere and says nothing about the answer itself.

## What this does not do

- It does not complete depth 1. An answer without a scored root move is still an answer without a search.
- It changes no limit, clock or poll, so it does not address the number of games lost on time, and that number was not measured. The ordering pass runs after the stop. Its time was not measured.
- #601's criteria stay unmet as they were.
- No playing strength was measured. The loss figures are against Vex's own depth 9 search on positions from one match.
- The review by Gemini Helium is pending. It was not available where this was run.
- Nothing was run on native Windows. The time to depth gate was not run; the changed code is reached only when a search is stopped before it scores a root move.
