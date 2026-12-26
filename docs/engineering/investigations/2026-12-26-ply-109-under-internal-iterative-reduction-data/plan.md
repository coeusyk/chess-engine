# Plan for the variants of internal iterative reduction (PR #587, head 7f78f722)

Written 2026-12-26, before any variant was built or run. The hash of this file is in plan.sha256.

## What was run before this plan (diagnosis only, none of it is a candidate for keeping)

Cold search at ply 109, Hash 64, contempt 50, Classical, develop's tree taken as `-Dvex.off=iir`.

1. Develop proves the mate in six at iteration 10 with 3.76 M calls, the candidate at iteration 13 with 17.07 M. The history of the game does not matter: the FEN alone gives the same trees. Develop spends 3.66 M of its calls in iteration 10, the candidate 16.54 M in iteration 13.
2. In both mate iterations most calls are at ply 11 or beyond (86 and 96 percent) and carry a mate-range window.
3. One position of the mating line (after six moves) and the pawn ending 8/4kp2/8/7p/5K1P/8/8/8 w always share a table slot (the folded keys agree in the low 24 bits). The store of the second removes the first in every iteration, so the rule reduces the first at every visit.
4. With 12 other slot layouts (a diagnostic salt on the index function) the candidate proves the mate at iteration 10 in 12 of 12, with 2.32 to 2.69 M calls. Develop needs iteration 10 in all of them, with 3.55 to 3.82 M calls.
5. Dropping only the colliding store, or not reducing only that one position, gives iteration 10.
6. With the collision and the reduction left in place, the mate is still hidden at iterations 11 and 12 because razoring (depth 2 or less) sends two attacker nodes into quiescence, which plays no quiet checks. Not razoring those two nodes gives iteration 11.

So the rule contributes one ply at one node. The rest is behaviour develop also has.

## Consequence for the test, stated before any variant

Almost any change to the tree moves which positions meet in a slot. A variant that passes the ply 109 assertion therefore shows nothing about its restriction. It is a necessary condition and never evidence.

## Variants (two, and no more)

V1, PV and expected cut nodes only. The reduction is skipped at expected all nodes: `depth >= 4 && no table move && (PV node or expected cut node)`. Reason from how the technique is used: at an all node every move is searched whatever the order, so a missing table move costs no ordering there, and the reduction is only lost depth. This is the form in current Stockfish (step 11, `if (!allNode && ...) depth--`). Reason from the mechanism: the node that carried the failure is an all node. The expected node type follows Stockfish's convention: a zero-window child expects the opposite of its parent, a late move reduction probe expects a cut node, a null move child expects an all node, the verification search keeps the parent's. The minimum depth stays 4.

V2, V0 (the rule as it is) plus one consistency fix: the quiet history bonus and malus of a reduced node use the depth it is searched at. Reason from how the technique is meant to work: a reduced node is a node of one ply less. This is the open defect of the record. No effect on the mechanism above is predicted, so a pass at ply 109 would be chance.

Not run, with the reason: a higher minimum depth (no reason in the mechanism, and choosing the value would be tuning on the failing node, which has depths 4 to 6 in the iterations that miss), a limit on repeated reductions on one path (the failing node has one reduction on its path), any condition on mate scores, the gap between alpha and the static value, the material or the piece count (special cases for this test).

## Measurements for each variant, against develop and V0

M1. The five methods of MateTtRepetitionRegressionTest, production table layout.
M2. Cold mate searches at plies 105, 107, 109, 111 and 113 of the game, Hash 64, contempt 50, slot layouts 0 to 8: discovery iteration and calls. A cell is good when the mate that develop proves there is proved within iteration 12.
M3. The same plies, production layout, Hash 8, 16, 32 and 128 and contempt 0 and 20.
M4. Parity with the key off (-Dvex.off=iir): the 31 bench positions to depth 13, both evaluators, identical info lines and best moves against develop.
M5. The known-mate set of 1,070 positions at 1,000,000 nodes, both evaluators, exact paired sign test against develop, defects and short mates listed one by one.
M6. engine-core and engine-uci suites.
M7. Bench nodes to depth 13. Informative only.

## Rule for keeping a variant, all of it

K1. M4 is identical on 31 of 31 with both evaluators.
K2. M6 has no failure other than the pins of the tree shape that the protocol allows to be recaptured. No assertion is changed, and MateTtRepetitionRegressionTest passes unchanged.
K3. M5 shows gained above lost with p below 0.01 with both evaluators, and no defect of the screen table.
K4 (stricter than the minimum). The net gain is at least half of the net gain of V0 with each evaluator (V0 is +36 Classical and +23 Empyrean I, so at least +18 and +12).
K5 (stricter). Over the cells of M2, the variant has at least as many good cells as develop.

If both pass, the one with the smaller change to the code is kept. If none passes, the recommendation is to reject the implementation as built and to keep the evidence.

## Further measurements of the mechanism in other positions (diagnosis, not variants)

D1. How often the trigger occurs: reductions of a position that was stored earlier in the same search and is no longer in the table, as a share of all reductions. Sets fixed by rule: the 31 bench positions at depth 13 and the 40 middlegame positions of the earlier study at depth 12.
D2. The mates lost and gained by V0 (8 and 44 Classical, 14 and 37 Empyrean I), searched in slot layouts 0 to 8 by develop and V0. A loss that is a property of the rule shows as develop finding it in most layouts and V0 in few. A loss that is layout luck shows as similar counts.
D3. The whole mate set in two more layouts, develop and V0, to give the number of mates that change between two layouts of one build.
D4. Counterfactual for the cost claim only, never a candidate here: mate distance pruning added to both builds at ply 109. Prediction: the calls of the mate iteration fall by at least 80 percent in both, and the discovery iteration does not change.
