# Verification of the late discovery study

Adversarial check of `REPORT.md` from the raw files of runs 52161519839, 52164004953, 52165678845 and 52167102656 and the code on `lab/b2-late-discovery`. Local recomputation only. No new Actions run was started: the objections below are decided by the stored files, and the one open mechanism is named at the end.

## Main objection: the delay sits in the iteration the trace excluded

`classify.py` traces only iterations below the discovery depth. The entries to find are counted to the completion of the discovery iteration.

| Class A, 60 traced per evaluator | Classical | Empyrean I |
|---|---|---|
| share of entries spent inside the discovery iteration, median | 98.7% | 98.4% |
| the same, lower quartile | 95.5% | 95.2% |
| previous iteration completed within 1,000,000 | 60 of 60 | 58 of 60 |
| entries at completion of the previous iteration, median | 47,000 | 44,000 |
| growth of the discovery iteration over the previous one, median | 177x | 176x |
| ordinary growth per iteration before it, median | 2.4x | 2.4x |

And for all of class A from the round 1 screen:

* The move that develop returns at the 1,000,000 budget (round 3 screen, base) is already the move of the first mate iteration in 93 of 170 (Classical) and 94 of 160 (Empyrean I). For these the move is not late. Only the mate score is.
* The median score of the iteration before the mate is +1740 cp and +1924 cp.
* krfp screen gains with a known move (found by develop within 10,000,000): develop already returned the mating move at 1,000,000 in 9 of 20 and 14 of 34.

Rival explanation, from the code and not measured: `isMateWindow` turns off reverse futility, razoring, futility, late move pruning, singular extension and quiescence delta pruning, and `canApplyNullMove` refuses a mate beta. The aspiration loop falls back to (-INF, INF) after two failures, and once a root move raises alpha to a mate score every later root move is searched with a mate window. So finishing the discovery iteration is close to an unpruned search of the remaining root moves. The report does not mention this.

## Other findings

* "Ordering the solution move first was the largest line only effect" is false for Empyrean I. The report's own table gives reverse futility 0.73 [0.49, 0.99] against ordering 0.80 [0.62, 1.00].
* "No rule reaches a quarter in any column" is false. Empyrean test half: reverse futility 22 of 87 (25.3%). The preregistered rule is on the discovery half (15% and 17%), where it holds.
* Denominator: 43% of position-iterations are off the line (cause not identified) and 20% horizon. Among the 129 where a rule blocks the line, reverse futility has 64 (50%).
* Late move reduction: first block in 3 of 360, but a reduction is upstream in 63 of 360 (19 of the 29 table cuts). Only line moves were unreduced. Reductions in side lines were never switched.
* Line only geometric means come from a few positions. Dropping the 3 largest gains of 60: reduction 1.01 and 1.09, reverse futility 1.01 and 0.96, ordering 0.69 and 0.91, all rules 0.70 and 0.92 (Classical, Empyrean I).
* krfp late rows of the test half: medians 1.00 and 0.98. Dropping 3 of 34 and 29: 1.10 and 0.89.
* Class B "3 positions" is 2 distinct ones: `src-9` and `mirror-9` of the same epd line are file mirrors.
* Deviation not recorded as an amendment: the quiet solution line is Vex's own line (`screen.py`), the preregistration says Stockfish's.
* The question's three way division (horizon, evaluation, rule) is not delivered. Evaluation was not measured.
* Mate replay: 161 to 194 reports per build have lines shorter than the mate and are not checked, and replaying one line does not show the mate is forced.

## What held

* Parity: 31 of 31 bench rows identical with both evaluators in rounds 1 and 3. Traced entry counts equal the screen on 145 of 145.
* Screen counts 751 / 171 / 148 and 790 / 160 / 120.
* Cause counts, line only ratios, depth figures and move index figures reproduce.
* krfp screen: 770 (+24 -5) and 833 (+50 -7), test half 387 and 424. Gains are spread over distinct positions.
* Price table reproduces. The 12 lost mates are found at 10,000,000.
* At line nodes where reverse futility was the block, the guard's condition holds in 19 of 26 (Classical) and 39 of 47 (Empyrean I, classes A and B) position-iterations.
* Where reverse futility is the block of the last traced iteration, its line only switch gives 0.27 (9 positions) and 0.22 (14), against about 1.0 elsewhere.

## Missing check

Record inside the discovery iteration the entry count at which the root first fails high or raises alpha to a mate score, and the entries spent after that with a mate window. If most of the 98% is spent after the mate move is already scored, the study's late set is mostly a cost of proving, not of finding. A late set should be defined by the returned move at the budget, not by the completed mate score.
