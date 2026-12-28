# Preregistration: cost of mate search and the mechanisms behind the observed tactical failures

Date: 2026-12-27. Develop `63c497ad`. Lab branch `lab/c1-mate-cost`. Written before the first run of this study.

## Question

Do the observed tactical failures share one mechanism, and can the pathological cost of mate search be removed by a principled rule?

## Hypothesis H1

The extreme cost (mate iteration, depths after the first mate, the go mate failure of #593, ply 109) comes from the absence of mate distance pruning: once a mate of length k is in the window, nodes at ply k and beyond are still searched in full, with every static pruning off. Clipping the window at the entry of alpha-beta (and quiescence) to [-MATE + ply, MATE - ply - 1] removes most of that cost. It does not address the failures where the mate is pruned or reduced away before it is ever seen (Empyrean I `mates-60`, `mirror-4`, the played endings).

## Rival explanations

- R1: the cost is mostly inside the mate distance (nodes at ply below k searched without pruning because of the mate window), so the clip recovers little, and keeping pruning on inside mate windows is what matters.
- R2: the cost is in proving the other root moves after the first mate, so ending the iteration at the first winning mate score recovers as much as the clip.
- R3: the cost is quiescence, not alpha-beta.

## Arms (one jar, property `lab.arm`, feature key `mate_dist`)

`base` develop jar; `off` `-Dvex.off=mate_dist`; `mdp` clip in alpha-beta and quiescence; `noq` clip in alpha-beta only; `stop` no clip, the root iteration ends at the first winning mate score; `prune` no clip, the mate-window guard applies to infinite bounds only, so static pruning and null move stay on for real mate scores.

## Predictions

| Measure | H1 | R1 | R2 | R3 |
|---|---|---|---|---|
| Depths after the first mate, two go mate positions, mdp vs off | at least 80 percent fewer entries | under 40 percent fewer | n/a | n/a |
| Mate iteration entries, mates screen, mdp vs off (geometric mean over positions found by both) | at least 30 percent fewer | under 10 percent | n/a | n/a |
| stop vs mdp on mate iteration entries and mates found | stop saves less or reports longer mates | | stop saves at least as much at equal distances | |
| noq vs mdp | little difference | | | noq loses most of the saving |

## Positions

`lab/bench31.fens` depth 13 and `lab/middle40.fens` depth 12 (parity); the 1,000 positions of `lab/mates.tsv` at 1,000,000 nodes plus the 70 WAC and short-mate rows of the step 1 set (1,070 in all); the two `goMateKeepsSearchingWhenOnlyALongerMateExists` positions; the ply 109 position; `mates-60` and `mirror-4`. Nothing is tuned: the clip has no constant. Both evaluators, one thread, new game before each position, Hash 64 (go mate also Hash 16).

## Measures

Parity of info lines; mates found, lost and gained against `off`; reported distance against the known distance; line verification (verified, truncated, wrong) with python-chess; alpha-beta plus quiescence entries, total and in the iteration that first reports the mate; entries of the two depths after the first mate. Ratios are geometric means over positions with a bootstrap interval over positions.

## Falsification

H1 is rejected if, with the clip, the depths after the first mate on the two go mate positions fall by less than 50 percent with Classical, or the mate iteration geometric mean over positions found by both falls by less than 10 percent. The rule is rejected as unsound if a reported mate becomes shorter than the known shortest mate, a line that was verified becomes wrong in kind (ends without checkmate), or the tree changes on a search in which no mate score occurs.

## Budget

About 100 minutes of wall time, Actions runs included.
