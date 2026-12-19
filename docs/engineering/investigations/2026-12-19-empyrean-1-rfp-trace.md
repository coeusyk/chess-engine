# Empyrean I: the reverse futility cuts behind the three remaining short mates

Date: 2026-12-19. Plan: revision 3 of `docs/superpowers/plans/2026-12-18-empyrean-1-reliability-investigations.md`, slice R1, committed (`f2f6b09f`) before any trace ran. Tracking: #533.

## Summary

Candidate C (`ee0b7d7b`) still misses three mates in 3 or less after the registered 10,000,000-node re-search: `mates-438`, `mates-60` and `src-3`. With reverse futility pruning switched off, C finds each of them at Classical's depth or below. This slice traced where and why that pruning cuts in the mating root move's subtree, and classified each cut under a rule fixed before the traces.

- Under the preregistered rule, `mates-438` has three causal cuts, all labelled calibration. `mates-60` and `src-3` have none.
- The rule for a correction needs causal cuts with one shared mechanism in at least two of the three positions. It is not met, so no correction was made (slice R2 not attempted), and the tactical gate stays failed on C.
- The rule could not be met in `mates-60` and `src-3` for a reason the rule did not foresee: the search with reverse futility off stops as soon as it proves the mate, so it has no iteration at or beyond Classical's mate depth to compare against. This defect is recorded here. The rule was not changed after the traces.
- Descriptively, outside the rule: in `mates-438` and `src-3` the cut node is the defender's node after a mating move, and the network scores it much more mildly than Classical does (by 16 to 27 pawns in `mates-438`, by 2.8 to 3.2 pawns in `src-3`). In `mates-60` both evaluations are wrong in sign in a zugzwang, and the network's is wrong by 62 cp more. That these three cases reflect a general property of the network's score scale is a hypothesis. The traces do not show it.

## Method

**Instrumented builds.** The record-only instrumentation of the short-mates investigation (`2026-12-18-empyrean-1-short-mates-and-pruning-data/instrumentation.diff`) was applied to C and to candidate A (`40da8fd2`). The reverse futility trace line was extended to print the margin, the `improving` flag and the side to move. The full diffs are `instrumentation-C.diff` and `instrumentation-A.diff`, identical line for line. Neither build is committed anywhere. Both decide nothing differently:

- the instrumented C jar's bench node counts equal C's (Classical 4,393,349, network 4,511,289), and the instrumented A jar's network bench equals A's (3,770,100);
- untraced UCI searches of the instrumented C jar on the three positions give C's results iteration for iteration (`recordonly-*.txt`, made with `compare.py`).

**Traces.** `trace_run.py` sends the registered tactical harness's options (Threads 1, Hash 64, OwnBook false, SyzygyOnline false, StrictNnue true, the network file, EvalType NNUE for the network; the same without the network options for Classical), `ucinewgame`, the position and the re-search's `go nodes 10000000 movetime 120000`. The trace follows the mating root move's subtree to ply 6. Four configurations per position: C, C with `vex.off=rfp`, Classical on the instrumented C jar, and A.

| Position | FEN | Mating root move | Classical's mate depth | C without reverse futility | Iterations traced |
|---|---|---|---|---|---|
| `mates-60` | `8/3p4/pp1B4/k7/p7/P1P5/2K5/4b3 w - - 0 1` | `c3c4` | 5 | 5 | 3 to 6 |
| `mates-438` | `k3B3/2p1B1PK/ppp1B3/4B3/4p3/4B3/PP2B3/1b2B2B w - - 0 1` | `e8c6` | 4 | 4 | 3 to 5 |
| `src-3` | `3N3K/B2bRB2/1Qp4p/1R1pppp1/1P2k3/r3pNP1/2P1P3/b2r3q w - - 0 1` | `d8b7` | 5 | 3 | 3 to 6 |

The ranges were corrected once, before any trace ran: as first written, they ended one past the depth at which C without reverse futility finds the mate, which in `src-3` stops short of Classical's own depth. The plan's execution record notes the correction.

**Classification** (`classify.py`, results in `cls-*.tsv`). For every reverse futility exit in C's traced subtree it records the iteration, ply, path, side to move, depth, window, the static evaluation the search used and the raw one, margin, clearance (`se - margin - beta`), Classical's static evaluation of the same position from `BothEvals.java`, and the verdict on the position. A cut is causal when all three conditions of the plan hold:

1. its iteration is at or beyond Classical's mate depth;
2. the mating side still has a forced mate from the cut node;
3. in the trace with reverse futility off, the same node in the same iteration returns a mate score, or a node below it does.

A causal cut is labelled calibration when the network's static evaluation clears `beta + margin` and Classical's does not, shared when both clear it, and other otherwise.

Condition 2 used Stockfish 19 (`go depth 18`, one thread, Hash 64) as the plan names it, for `mates-60` and `src-3`. Stockfish 19 cannot load `mates-438`: eight white bishops and three white pawns is an impossible material count, and the process exits with status 1. For that position the exact check of the short-mates investigation (`attribute.py`, python-chess, can white still mate within the root mate's remaining plies) replaced it. This is a deviation from the plan, recorded here.

## Results under the preregistered rule

| Position | Reverse futility exits in the traced subtree | In range (condition 1) | Mate holds (condition 2) | Causal | Labels |
|---|---|---|---|---|---|
| `mates-438` | 189 | 183 | 6 | 3 | 3 calibration |
| `mates-60` | 6 | 2 | 5 | 0 | none |
| `src-3` | 6 | 4 | 6 | 0 | none |

The three causal cuts in `mates-438` are the same node type in iteration 4, Classical's mate depth. After `e8c6 a8a7` and white's third move (`e5c7`, `g7g8q` or `g7g8r`), black is to move and white mates next move. The window is the null-window probe of `e8c6` against the best root score so far, +20.57 (beta -2057 from black's side), at depth 2 with a margin of 80.

| Path | Network static evaluation | Clearance | Classical static evaluation | Classical's clearance |
|---|---|---|---|---|
| `e8c6 a8a7 e5c7` | -1190 | +787 | -2827 | -850 |
| `e8c6 a8a7 g7g8q` | -1108 | +869 | -3834 | -1857 |
| `e8c6 a8a7 g7g8r` | -1363 | +614 | -3237 | -1260 |

The cut returns about -12 to -14 pawns for black, so `e8c6` scores 19.83 against the 20.57 it had to beat and is rejected. A cuts the same three nodes with the same values.

**Decision.** The rule for a correction requires causal cuts sharing one mechanism in at least two of the three positions. A position with no causal cut does not count towards that. Only `mates-438` has any, so the rule is not met. By the plan's stopping condition, slice R2 is not attempted and no engine change follows.

## Why the rule could not see `mates-60` and `src-3`

The search with reverse futility off ends once it has proved a mate: in `src-3` its last iteration is 3, in `mates-60` 5, in `mates-438` 4. Condition 3 needs that search to have run the cut's iteration, and condition 1 needs the iteration to be at or beyond Classical's mate depth (5 in `src-3`). In `src-3` no iteration satisfies both, and in `mates-60` only iteration 5 could. The rule was written on the assumption that the comparison search keeps iterating. That defect, not the evidence, decides these two rows. It is recorded and left unchanged: a rule rewritten after the traces would be fitted to them.

## Descriptive findings outside the rule

These are observations from the same traces. None was used for a decision.

**`src-3`.** C cuts one node in the mating subtree: black's reply node after `d8b7`, where white mates in 1 whatever black plays. It is cut in every traced iteration:

| Iteration | Window (beta, black's side) | Depth | Margin | Network static evaluation | Clearance | Classical static evaluation | Classical's clearance |
|---|---|---|---|---|---|---|---|
| 3 | -342 | 2 | 160 | -32 | +150 | -347 | -165 |
| 4 | -330 | 3 | 240 | -64 | +26 | -347 | -257 |
| 5 | -437 | 4 | 320 | -64 | +53 | -347 | -230 |
| 6 | -511, -486, -507 | 5 | 400 | -64 | +47, +22, +43 | -347 | -236, -261, -240 |

With reverse futility off, this node is expanded at iteration 3 and returns the mate. A cuts the same node with the same values in iterations 3 to 7 (at 7: depth 6, margin 480, clearance +35) and still finds the mate, in iteration 8: there the node's depth is 7, above `RFP_MAX_DEPTH` (6), so reverse futility no longer applies, the node is expanded and `d8b7` returns mate in 2. C cuts the node in iteration 7 as well (clearance +36), and its 10,000,000-node budget ends before iteration 8 completes. So A finds `src-3` and C does not because of how far each search gets within the budget. Both cut this node the same way (separate traces of iterations 7 and 8, `A78-src3` and `C7-src3` in `traces.zip`).

**`mates-60`.** A zugzwang. After `c3c4` the network scores black's position at +2.56 (+2.55 raw) and Classical at +1.94; the truth is a forced mate for white. In iteration 3 both evaluations clear the margin, a shared cut. In iteration 4 the network clears it by 23 to 55 cp in C's three windows and Classical's evaluation would miss it by 7 to 39 cp in the same windows, so Classical expands the node, finds `c3c4` best (169) and proves the mate in iteration 5. C cuts the node in iteration 4. From iteration 5 on, null move cuts it (null score 850, then 132), the known weakness of null move in zugzwang. The decisive reverse futility decision is in iteration 4, below Classical's mate depth, and it turns on a 62 cp difference between two evaluations that are both wrong in sign.

**What this says about calibration.** In `mates-438` the network's evaluation of the mated side is 16 to 27 pawns milder than Classical's, in a position its own search scores at +20 to +24. That fits a network whose scores compress at extreme material, as a network trained on game outcomes would. In `src-3` the difference is 2.8 to 3.2 pawns in a heavy-piece position with an exposed king. Neither observation is a measured property of the network's scale. The static scale measured in the short-mates investigation (ratio 1.00) was taken on ordinary positions. Whether these cuts stand for a general calibration effect behind more than these three misses is not shown.

## Corrections considered

None is proposed. Each candidate fails the plan's condition (a node-testable condition, not fitted to these positions, on the network path only) or covers one position:

- A wider reverse futility margin on the network path would need a constant fitted to these positions, and it is search retuning the owner's instruction excludes.
- Switching reverse futility off where the static evaluation is extreme would only touch `mates-438`.
- Nothing in `mates-60` is specific to the network: both evaluations are wrong in sign, and null move takes over from iteration 5.
- Cutting only where Classical's static evaluation also clears the margin would combine the two evaluators at every eligible node. It costs a Classical evaluation per node and needs semantics the plan does not define, so it is not the smallest change.

## Records

In `2026-12-19-empyrean-1-rfp-trace-data/`:

- `instrumentation-C.diff`, `instrumentation-A.diff`: the record-only instrumentation as applied.
- `trace_run.py`, `compare.py`, `classify.py`, `BothEvals.java`: the trace runner, the identity check, the classifier and the evaluation helper.
- `traces.zip`: every trace (`*.err`) and UCI output (`*.out`) for C, C without reverse futility (`Crfpoff`), Classical (`Cl`) and A.
- `cls-60.tsv`, `cls-438.tsv`, `cls-src3.tsv`: one row per reverse futility exit with its classification.
- `recordonly-*.txt`: the identity checks.
- `SHA256SUMS`.
