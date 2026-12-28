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
