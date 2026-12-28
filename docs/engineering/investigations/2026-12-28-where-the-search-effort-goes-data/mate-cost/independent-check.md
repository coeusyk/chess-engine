# Verification of the mate cost study (c1-mate-cost)

Date: 2026-12-27. Method: the lab diff, the harness, the preregistration and the raw rows were read, and the main numbers were recomputed with a short script (`verify.py` beside this file for the move-level table). No engine was run locally and no Actions run was started.

## What replicates

Screen counts 729, 873, 933 (Classical) and 769, 878, 929 (Empyrean I). Mate iteration geometric means 0.168, 0.090, 0.219, 0.115. Depths after a first mate 0.031 and 0.006. Gains at exactly the depth before proof 132 of 144 and 95 of 109. Full-width exactness 741 of 741 with the same distance. The key-off build gives develop's lines on 71 of 71. Trees differ on 10 and 14 of 71 (node clip) and 11 and 14 (both). Suite failures as listed, engine-uci passes.

## Main objection: a missed mate report is not a missed mate

"Found" in the study means that the last completed depth reports a mate. A search cut off at 1,000,000 calls can still return the mating move from the unfinished iteration (partial root adoption, `Searcher.java` around line 961). Counting the move returned instead (first move of a mate that any arm reported for that position, 1,050 known mates):

| Evaluator | Arm | Reports a mate | Plays the mate | Gained, lost against develop |
|---|---|---|---|---|
| Classical | develop | 729 | 910 | |
| Classical | node clip | 873 | 959 | 51, 2 |
| Classical | both clips | 933 | 970 | 62, 2 |
| Empyrean I | develop | 769 | 925 | |
| Empyrean I | node clip | 878 | 957 | 34, 2 |
| Empyrean I | both clips | 929 | 970 | 49, 4 |

Of the reported gains, develop already plays the mating move in 95 of 144 and 144 of 204 (Classical), 76 of 109 and 112 of 160 (Empyrean I). "Loses none" holds for reports only. With verified lines only in the reference set the picture is the same (gains 54 and 65, 35 and 51). A different winning move that no arm reported counts as wrong for every arm.

The alternative that keeps pruning on in mate windows plays 972 and 974, level with or above both clips. The study's table compares it on reports and distances only.

The failure table's Empyrean I `mates-438` is the same case: develop returns `e8c6`, the move the clip arm proves, at 1M and at 10M calls.

## Side effect of the move clip that the soundness notes miss

The floor `bestScore = alpha` (a mate-range value, line 1976) reaches the correction history update (line 1994), which has no mate-range or floored-node guard. One such write clamps the pawn entry to the positive cap (+32 cp) for that colour, and ordinary nodes read it in their static value. In develop the same node, failing low, would normally write a centipawn score. The exactness run cannot see this, because it switches every selective rule off. The magnitude is unmeasured. It bears on the closed correction-history saturation item only in that the clip adds writes into that table.

## Preregistration and selection

The move clip is not among the preregistered arms and `prereg.md` has no appended amendment. It was added after the first screen and reported on the same 1,070 positions, as was the choice to leave out the quiescence clip. No held-out positions exist for either.

## Rival explanation not tested

`Searcher.java` line 1507 extends a leaf by one ply whenever alpha is a winning mate. That extension exists only inside mate windows, so it is a candidate source of the cost the study assigns to missing static pruning and missing distance bounds. No arm switches it off and the preregistration does not name it. The deciding check is one arm with that extension off and the clip off, on the after-mate set, the named positions and the screen.

## Smaller points

The headline's "90-position sample" for 0.006x is a ratio over 57 positions (those where develop completed both further depths). It is a `go mate 1` measure and says nothing about play under a clock. The #593 statement that part of the net mate gain was a cost effect holds for reports (+28, +26 to -2, +17). On moves played it is +10 to -1 (Classical) and +3 to +7 (Empyrean I), so it does not hold for Empyrean I.

## What may be relied on

The node clip is a correct bound, leaves develop's tree alone without mate scores, and cuts the calls needed to complete and report a mate by a large factor. It may be taken as a reporting, `go mate` and search-cost change. The size of its effect on moves chosen is about a third of the reported mate gain, on known-mate positions only. The move clip should not be taken as exact until the correction history write is guarded and it is measured again on positions not used to choose it. Nothing here bears on strength.
