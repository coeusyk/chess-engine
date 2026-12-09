# Comparative source assessment of Vex 0.8.0 and chess22k 1.14, with corrections (2026-12-09)

Refs #397 (Parallax). An external read-only source comparison ("Neon") of the 0.8.0 release candidate and chess22k 1.14 was checked against the code and against the measurements below. Its text, with local paths removed, is kept next to this note as `2026-12-09-chess22k-comparative-assessment-data/assessment.txt`. This note records which of its claims hold. It does not repeat the assessment.

## What was observed

In the 15 s per move games of `c2ea26d` against chess22k 1.14 (one thread, Hash 256), Vex reported depth 18 to 22 and chess22k depth 22 to 31. These are each engine's own depth numbers. The two engines define depth, extensions and reductions differently, so the numbers are not comparable as a measure of search reach.

## Claims checked

| Claim | Status | Evidence |
|---|---|---|
| Vex counts a node after the TT, RFP, razoring and null-move exits and leaves quiescence out; chess22k counts every `doMove`, quiescence included, so raw NPS is not comparable | Confirmed, with a longer exit list | PR #473. On the 31-position bench at depth 13, Vex reports 4,439,253 nodes; the moves it makes in alpha-beta, singularity search and quiescence plus root moves are 19,500,605 (4.39 times), 4.47 times with null moves and 4.56 times with legality makes. |
| About 2.9 RFP exits per counted node | Refuted as worded | 2.889 is the sum of all early exits per counted node. RFP alone is 1.579 (7,010,248). |
| Vex runs at about 500k NPS | Not reproduced | Native records of recent builds show 427k to 514k. No new native measurement was taken. |
| Full legal generation, SEE on every capture and a sort happen before the TT move is searched | Confirmed | PR #474. 21.4 percent of generating nodes hold a TT move, always legal; the TT move cuts first at 58.2 percent of the eligible ones, which then skip 23.4 generated moves and 2.15 SEE calls each. Whether this saves time is not measured (native gate pending). |
| Pawn key rescanned per evaluation, three parallel pawn-table arrays, three `int[2]` per miss, connected-pawn count outside the cache | Confirmed | PR #471: 72 bytes per miss on develop, identical search signature after the change. Speed not measured. |
| No countermove heuristic | Confirmed | PR #476 (candidate). |
| No endgame scaling, `ATK_WEIGHT_QUEEN = 0`, rank-only passed pawns | True of 0.8.0 | Candidates #469 (scaling), #472 (queen attack weight) and #475 (blocked passers) exist and are not in 0.8.0. |
| "correctionHistory #461" | Wrong reference | #461 is a test of the 32 cp cap. Correction history predates it. |
| chess22k's depth lead is "primarily driven" by its LMR, null-move and futility settings | Not established | No controlled comparison exists. Node accounting, per-node cost, pruning and depth semantics all differ, and the observed depth numbers cannot be split between them from source reading. |
| Retuning or widening LMR, NMP and futility toward chess22k's values would close the gap | Hypothesis | It would need an SPSA run and an SPRT. Nothing here measures it. |
| Vex runs null-move pruning on PV nodes | Not checked | Left for the search work. |
| The RFP stalemate check repeats a check test | Not checked | The ray-guard attack-detection optimization it points to was measured and rejected before (Flux B2a) and is not rerun. |

## Not adopted

Copying chess22k's quiescence return of alpha when in check (it can miss mates), weakening SEE pin handling, and changing the atomic TT storage were not taken up. A four-way associative TT and a quiescence TT probe remain later candidates, each needing its own justification and measurement.
