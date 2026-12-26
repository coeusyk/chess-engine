# Plan: depth reduction without a table move, at PV and expected cut nodes only

Written on 2026-12-26, before the new build existed. Branch `feat/node-type-depth-reduction` from develop `ae50e6bc`. The idea comes from the [study of the ply 109 delay](https://github.com/coeusyk/chess-engine/blob/80a3961a/docs/engineering/investigations/2026-12-26-ply-109-under-internal-iterative-reduction.md), which built it as a research variant (V1) on a develop before #584. No research code is reused.

## Why PV and expected cut nodes, and not expected all nodes

A PV node has an open window. An expected cut node is expected to fail high after one good move. An expected all node is expected to fail low after every move has been searched.

| Node | What the missing table move costs | What the reduced result is used for | What a later iteration repairs |
|---|---|---|---|
| PV | The first move gets the full window. A better move found later needs a probe and a full-window re-search, and the moves before it were searched against a worse bound | The value and line of the principal variation | The PV is visited again in every iteration. The entry, one ply short, does not cut the deeper request, and its move is tried first |
| Expected cut | The refutation may come late, after several full subtrees. The table move is the best predictor of it | A lower bound with which the parent dismisses the move that led here | The next iteration asks for one more ply, the entry does not cut, the stored refutation is tried first and the node runs at full depth |
| Expected all | Little. Every move is searched in any order. The order only changes which late quiet moves are reduced or skipped | An upper bound that is the proof of the parent's fail high | Little. The stored move of a fail low predicts badly, and the parent has already stored its cut with its nominal depth |

The rule buys something where a missing move makes a node expensive: the reduced search is cheaper and leaves a move for the next visit at full depth. At an expected all node there is little ordering cost to save, so the reduction mostly takes depth away from a proof that a cutoff rests on.

Limits of this argument:

- "Order costs nothing at an all node" is not exact in a selective search, because late move reductions and late move pruning depend on the order.
- It does not show that the unrestricted rule is weaker. The unrestricted rule found more known mates than V1 in the earlier study (+36 against +26 with Classical, +23 against +21 with Empyrean I). Neither was ever played.
- Reducing all nodes is not wrong in itself. Stockfish reduces late moves more at all nodes. The argument concerns only the reason tied to a missing table move.
- The repair assumes that the entry is still in the table at the next visit. A collision removes it, which is what happened at ply 109.

## The same restriction in a strong engine

Stockfish, `src/search.cpp` (public repository `official-stockfish/Stockfish`), read at four release tags. Every one of them leaves expected all nodes out.

| Tag | Place | Condition |
|---|---|---|
| `sf_16` | lines 825 to 838 | PV node without a table move, and separately cut node of depth 8 or more without one |
| `sf_17` | lines 814 and 823 | PV node without a table move, and cut node of depth 7 or more without one or with an upper bound |
| `sf_17.1` | line 913 | `(PvNode \|\| cutNode) && depth >= 7 - 3 * PvNode` and no table move |
| `sf_18` | lines 929 to 933, "Step 10. Internal iterative reductions" | `!allNode && depth >= 6 && !ttData.move && priorReduction <= 3` |

In `sf_18`, line 620 defines `allNode` as `!(PvNode || cutNode)`. The expected type is passed to every child search: `false` to the null move child (line 902), `true` to the late move reduction probe (line 1241), `!cutNode` to the full depth and zero window searches (lines 1256 and 1272), `false` to a full window PV child (line 1289), and the singular verification of the same node keeps `cutNode` (line 1137). The history update (line 1417) receives the `depth` that step 10 has already lowered. The margins and minimum depths differ from Vex, and nothing is taken from them.

## What was chosen with the ply 109 case in view

The earlier study picked this variant knowing that the position which carried the failure is an expected all node. A pass of the ply 109 assertion is therefore no evidence for the restriction, and it is treated only as a condition. What speaks for the restriction and does not come from that case: the argument above, and Stockfish having had the same restriction since before the case existed. The study's own data do not favour it beyond that. In eight other table layouts develop, the unrestricted rule and V1 had the same good cells, so the restriction fixes nothing there.

## The rule

- A node of remaining depth 4 or more with no table move is searched one ply shallower when it is a PV node or an expected cut node. The minimum depth stays 4 and nothing is tuned.
- A node in check, a singular verification reply and a node whose result the fifty-move rule could shape are not reduced, as in V1.
- Switch `-Dvex.off=iir`.

Expected node type: the root is a PV node. A full window child is a PV node. A null move child is an expected all node. A late move reduction probe is an expected cut node. Every other zero window child (the first move of a non-PV node, a zero window sibling, the full depth re-search after a probe, a singular verification reply) expects the opposite of its parent. A node that is neither PV nor expected cut is an expected all node.

## The history defect: fixed in this candidate

A reduced node updates its quiet history at the depth it was searched at (`Math.min(depth, effectiveDepth)`). The bonus weighs the work behind a cutoff, and on a reduced node that work is one ply less. Every other use after the reduction already takes the reduced depth, and Stockfish does the same. A candidate should not add a weight for a depth that was not searched. An extended node keeps develop's update at the requested depth, and with the key off the tree is develop's. Only this form is built. The screened tree therefore differs from V1, whose numbers serve only as the gain to reproduce.

## Criteria, fixed before any run of the new build

| | Condition |
|---|---|
| C1 | With the key off, the 31 bench positions to depth 13 give develop's info lines and best move, 31 of 31 with Classical and with Empyrean I |
| C2 | engine-core, engine-uci and the search-regression profile have no failure other than tree shape pins. Each recaptured pin gets its reason, and a new best move needs evidence that no win or draw is given up |
| C3 | `MateTtRepetitionRegressionTest` passes unchanged, and no mate assertion anywhere is changed |
| C4 | Known mates (1,050 in 1,070 positions, 1,000,000 nodes): mates gained are at least mates lost, with each evaluator |
| C5 | No illegal move, engine error or false mate that develop does not also produce. Every lost mate is searched again at 10,000,000 nodes by both builds, and no mate in 3 or less that develop finds stays missed |
| C6 | The reported gain is reproduced: net gain at least +13 with Classical and +11 with Empyrean I |
| C7 | No allocation is added on a search path, bytes per node on the probe are within 10 percent of develop's, and the live heap after a search is within 1 MB of develop's |

The exact paired sign test is reported beside C4 and C6. Depth and nodes on the bench positions are reported and judge nothing. No match is played and no timing is reported as performance.
