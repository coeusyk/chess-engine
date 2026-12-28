# Late discovery: what delays an important move

Written before the first run. Later changes are appended with a reason.

## Question

When Vex finds an important move late, what exactly delayed it?

## Hypothesis and rivals

H1 (hypothesis): for most late found solutions, a selectivity rule acting on the solution line itself (late move reduction, late move pruning, futility, losing capture skip, null move, reverse futility, razoring, table cut) is the main delay. Prediction: in the iterations before the solution is found, the first place where the line is not followed is one of these rules in more than half of the cases, and switching the leading rule off along the line only lowers the entries to find on the held out half (geometric mean ratio below 0.9, interval excluding 1).

R1 (horizon): no rule blocks the line, the nominal depth has simply not reached the end of the solution. Prediction: the line is followed to the horizon without reduction, and switching all rules off along the line changes the entries to find by little.

R2 (off the line or evaluation): the line is followed and the delay lies in side defences or in the score of the line end. Prediction: the line moves are searched in the late iterations, and switching all rules off along the line gives little.

R3 (ordering): the solution move is tried late, so it is reduced or pruned because of its index. Prediction: ordering the line move first at line nodes gains as much as switching the rule off.

## Positions

Pool: the 1,070 positions of the known mate screen (20 of wac.epd, 50 of mate_2_3_50.epd, 1,000 of lab/mates.tsv) and 40 positions of middle40 as quiet decisions. Classical and Empyrean I, one thread, Hash 64 MB, fresh searcher and table per position, limit 10,000,000 entries (alphaBeta and quiescence), 20,000,000 for middle40 and for counterfactual runs.

Found: for mates, the first completed iteration with a mate score for the side to move. For best move positions, the first completed iteration from which every later completed iteration and the last one have a solution move.

Class A: not found within 1,000,000 entries, found within 10,000,000. Class B: found within 1,000,000 entries but at least 100,000 entries in, at an iteration depth of at least the solution length in plies plus 4. Quiet: positions of middle40 whose move at 20,000,000 differs from the move at 1,000,000.

Split, fixed now: last hexadecimal digit of SHA-256 of the FEN, even = discovery half, odd = test half. If class A is larger than 90 per evaluator, the 90 smallest SHA-256 values are kept (class B: 30).

The solution line is Stockfish's principal variation (on the runner) for the move Vex found.

## Measures

1. Trace on the discovery half: in up to three iterations before the found iteration, the first line node at which the next line move is not searched, and the rule that ended that node's deepest visit (one cause per position and iteration). A line that runs out of depth after a reduction is counted to the reduction.
2. Counterfactual: entries to find with one rule off along the line, divided by entries to find with develop, geometric mean over positions, 95 percent bootstrap interval over positions. A run that does not find the move within 20,000,000 counts as 20,000,000.
3. Price of a class wide form of the leading rule: entries on bench31 and middle40 at fixed depth.

## Falsification

H1 is rejected if no rule is the first block in more than a quarter of the discovery cases, or if the leading rule's line only switch on the test half has a ratio above 0.9 or an interval that includes 1.

## Limits of what this can show

Line only switches are diagnostic upper bounds and cannot be built into an engine. Mates and tactics are not ordinary play. Fixed entry counts say nothing about Elo.

## Budget

About 100 minutes of wall time, up to three rounds on Actions: screen, trace with line only switches, class wide switch with price.

## Amendment 2, after the discovery half and before the test half was read

Discovery half: no rule is the first block in more than a quarter of the cases (reverse futility leads with 12 of 78 and 16 of 93 position-iterations of class A), so H1 is already rejected by the rule above. The leading rule, reverse futility at defender nodes, is still carried to the test half with its line only switch, together with the combined switch (all rules off on the line) and ordering first (R3). Run probe parity: the discovery entries of the traced runs equal those of the screen on all 145 positions.

## Amendment 1, after the screen and before any trace was seen

The screen took 19 minutes and gave 170 class A positions with Classical and 160 with Empyrean I, far more than nine variants each can cover in the budget. The class A cap is 60 per evaluator (smallest SHA-256 keys, so the split by parity is unchanged). Quiet positions run base, lmr, prune, null, rfp and the combined switch only, because each of their runs goes to the full 20,000,000 entries.
