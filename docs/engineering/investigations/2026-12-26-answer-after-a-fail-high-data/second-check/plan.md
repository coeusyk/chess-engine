# Independent check of the answer after a fail high (PR #591): plan and decision rules

Written 2026-12-26 before any outcome of this check was seen. Seen before writing: the brief, the PR text, the investigation note and its data folder (so the study's own counts are known: 261 positions for the failing move against 97, static loss lower in 305 and higher in 147), issue #356 with its comments, issue #240, and the code of `Searcher.java`, `UciApplication.java` and `AnalysisService.java` at 019b2764. Not seen: any count of my own, any re-search outcome, any grade.

Names used below. `m` is the move that failed high and was not searched again. `today` is the move develop plays at the same cut. `P` is the last completed depth's move. `s_m` is the fail high score, `beta1` the upper bound of the pass that produced it.

## A. Counts from the study's own logs (no new search)

Input: the traced logs of the 2,956 positions (develop 722c336a, 1,000,000 calls), in the evidence folder of the overnight study.

- A1. For every root fail high that has a later pass at the same depth: what the next search of the same move returns. Classes: held (value at least beta1), contradicted (value below beta1 and either exact, or an upper bound below beta1), undecided (only shown to be no better than a move that is itself at least beta1), not searched again. Also: share where the completed depth's best move is `m`, and is `P`.
- A2. Among the study's test cuts (moves differ, at most 333,333 calls): how often the cut pass holds an exact score of another move that is at least `s_m` (the rule then plays a lower bound over an exact score that is not below it).
- A3. Among the same cuts: was `P` exact inside the window or failed low in the pass where `m` failed high.

Counts against the idea: fewer than half of the re-searched fail highs held.

## B. Independent grading of the two moves

Population: every test cut of the study (658 cuts, 479 positions). No sampling: all distinct (position, move) pairs are graded. The unit is the position; a position with several cuts gets the mean over its cuts. Difference = value of `m` minus value of `today`.

- G1 (primary): Stockfish 18, one thread, 64 MB, each move alone (`ucinewgame`, `go nodes 1500000 searchmoves <move>`), value = expected score (W + D/2)/1000 from its WDL, for the side to move.
- G2 (Vex, without the order advantage): develop 722c336a, each move alone with `searchmoves` from an empty 16 MB table, contempt 0, the position's own evaluator, 3,000,000 calls (at least 9 times the cut), value = root score clipped to 1,000 cp. Mate scores clip to the same limit.

The evidence for the mechanism holds only if all of these are true:

1. G1 mean difference above 0 with a 95 percent bootstrap interval (10,000 resamples over positions, seed 20261226) that excludes 0;
2. G1: more positions with difference above +0.02 than below -0.02, one sided sign test p below 0.05;
3. G1 mean difference not below 0 with each evaluator;
4. G2 mean difference not below 0.

Conditions that might separate the cases where `today` is better, fixed now:

- C1. `today` has an exact score in the cut pass that is at least `s_m` (or another move has, see A2).
- C2. `P` failed low in the pass where `m` failed high (against: was exact inside the window).
- C3. `s_m - beta1` is 25 cp or more (against: below 25).
- C4. Depth of the cut iteration 8 or more (against: 7 or less).
- C5. The iteration had more than one fail high before the cut (against: one).
- C6. `m` is a capture or a promotion (against: quiet).

A condition separates if, on G1, the subset it would exclude has a mean difference at or below 0 and the two subsets differ by a bootstrap interval at level 1 - 0.05/6 that excludes 0. C1 has a reason of logic that does not depend on the outcome (a lower bound does not beat an exact score at least as high); its data are reported, and the logic argument is dropped only if `m` is clearly better in that subset (G1 interval above 0).

Worst cases: the 10 positions with the most negative G1 difference are listed and read by hand. A common cause named there is a hypothesis, not a result.

## C. Behaviour checks without timing (develop against candidate, node limits, so deterministic)

- C1u. 1,500 positions of the study's position table (shuffled with seed 20261227), over UCI, `go nodes N`, N drawn from the study's fixed budgets with the same seed, both jars, Empyrean I and Classical. Required: legal best move; last line with a variation starts with it; ponder move legal; the two jars differ in move exactly when the candidate's last line is marked `lowerbound`; unmarked outputs equal in move, score, depth and nodes.
- C2u. The same with MultiPV 3, with `searchmoves`, with contempt 50 and with fixed depth.
- C3u. After a cut search, a following search on the same Searcher gives identical results (move, score, nodes) on develop and candidate: the state left behind is the same.
- C4u. For answers marked as bounds: length of the variation, and whether the ponder move is the reply a search of the position after `m` chooses.

Any violation of C1u to C3u counts against the build.

## Judgement

The mechanism counts as sound if B holds, C has no violation and A1 is not below half. Consistency with #356 is judged from its text, not from these numbers. A match registration is drafted only if both hold.
