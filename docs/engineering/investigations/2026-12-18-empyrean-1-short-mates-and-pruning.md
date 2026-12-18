# Empyrean I: the missed short mates and the network's scores in search pruning

Date: 2026-12-18. Plan: section 3 of `docs/superpowers/plans/2026-12-18-empyrean-1-reliability-investigations.md`. The failures come from `docs/engineering/investigations/2026-12-18-empyrean-1-qualification.md`.

Status: investigation only. No search or evaluation decision was changed, in any build. No experiment was run. The two experiments proposed at the end wait for an owner decision.

## Summary

The four mates in 3 or less that Empyrean I missed at 10,000,000 nodes, and Classical found, have two causes. Neither is the one the qualification report suspected.

- **The mate is pruned at shallow depth.** In `mates-438`, `mates-443` and `mates-704` the network's static evaluation of white's depth 1 and 2 nodes on the mating line sits far below alpha inside the null-window probe of the mating root move: at least 300 centipawns (up to 945) in 45 of the 49 such nodes traced in iterations 3 to 8. Razoring (margins 300 and 600) replaces those nodes with a quiescence search that cannot see a quiet mating move. Late move pruning skips some quiet mating moves outright. At the iteration where Classical finds each mate, its static evaluation at the same kind of node is at most 235 centipawns below alpha, so razoring never fires on its mating line, and the mate is found at depth 4 or 5.
- **The iteration that finds the mate cannot finish.** The network sees the mate only at depth 6, 8 or 9, in a full-window pass. Once one root move has a mate score, every later root move is searched with the margin-based pruning switched off (the mate-window guard). Those probes cost typically 0.2 to 1.3 million nodes each and up to 4.85 million, and the budget ran out at the 3rd, 19th and 31st root move. A mate found in an unfinished iteration is never adopted, so the search returns the previous depth's centipawn score.
- **`mates-60` is different.** The network searches the mating move `c3c4` second or third from depth 3 on, at or just below alpha. Black's reply node is cut by reverse futility at node depths 2 and 3 and by null-move pruning from node depth 4 on, in a zugzwang that null move cannot see. The network's larger static score for the defender at that node (+256 against Classical's +195) is what lets reverse futility fire at node depth 3, which is where Classical's search goes another way.

Two findings revise earlier readings:
- **The quiescence ratio measures frontier branching.** The ratio of about 25 quiescence nodes per main-search node is the number of horizon entries per expanded node. Quiescence costs the same per horizon entry for both evaluators.
- **The 1.3 scale factor does not hold for static scores.** On 2,861 fixed positions the network's static scores have a median ratio of 1.00 to Classical's. The absolute disagreement between the two evaluators grows with the size of the advantage and reaches several hundred centipawns, more than the pruning margins.

The difference between the UCI search and the engine-API measurement of `mates-704` comes from a setting: the transposition table holds 64 MB in UCI and 1 MB in a fresh `Searcher`. With Hash 1, UCI reproduces the API result exactly.

## What is measured, what is explained, what is open

Measured (deterministic, repeatable from the records):
- the iterations, scores and node counts of all four positions under each UCI setting and through the engine API;
- the engine's own node accounting per position and evaluator;
- for each traced node on the mating line, its window, static evaluation, exit and the fate of each move;
- the static scores of both evaluators on 2,861 positions.

Supported explanations, each resting on those traces:
- razoring and late move pruning remove the mating line at shallow depth in `mates-438`, `mates-443` and `mates-704`;
- the pruning-free search of the iteration that finds the mate runs out of budget;
- the table size explains the UCI and API difference for `mates-704`;
- reverse futility and null move cut the zugzwang in `mates-60`.

Open hypotheses, not tested:
- why the network scores these mating lines low;
- whether the two mechanisms explain the other 64 mates that only Classical found;
- whether stored bounds in mate windows cost mates elsewhere;
- what either proposed experiment would change.

Budget and stop: the stop condition of the plan was met, since S1 is measured and all four positions are attributed to named rules or a setting. No tablebase request was made. CPU use was not metered. It is estimated at 1 to 1.5 hours, within the 3 hours allowed, from the several dozen searches of 10,000,000 nodes that were run (each under a minute) and two builds.

## Setup and verification

- Engine: the develop jar at `bfc08c9b`, the same jar as the qualification's step 1, with Empyrean I (`empyrean-1.nnue`, SHA-256 `490f8216...38bb8748`). Searches ran on WSL and were limited by nodes, as the registered check was.
- Positions: the four FENs of `positions.tsv`, taken from `misses.tsv` of the qualification. The mating root moves were confirmed with python-chess (`mate_moves.py`): `e8c6` and `g7g8q` (438), `a7a8q` (443), `c3c4` (60), and `c5d6` and `b3e6` (704).
- **The registered searches reproduce.** The registered UCI command (`ucinewgame`, Hash 64, `go nodes 10000000 movetime 120000`) was run twice. Both runs gave exactly the qualification's records: `mates-438` depth 7 at +23.37 with 2,957 nodes, `mates-443` depth 5 at +37.38 with 9,031, `mates-60` depth 16 at +0.58 with 98,629, and `mates-704` depth 8 at +31.84 with 52,060.
- **The API replica matches UCI.** `MateProbe.java` sets up a `Searcher` through the engine API as the UCI layer does for one thread after `ucinewgame`: a fresh `Searcher`, a 64 MB table, contempt 0, a 1 MB pawn hash, an empty quiet history, a node budget and no time manager. It prints every iteration and the engine's own node accounting (`-Dvex.nodeAccounting=true`). Its iterations equal the UCI iterations position for position.
- **The instrumented build decides nothing differently.** The record-only instrumentation is in `instrumentation.diff`: 80 lines in `Searcher.java`, writing to stderr only and read from properties under `diag.trace.*`. It was built in a scratch worktree of develop and is not committed anywhere. With tracing off and with tracing on, it gave output byte for byte equal to the unchanged jar in the API replica at 64 MB and at 1 MB, and for Classical. Through UCI it gave equal iterations and best moves at Hash 64 and at Hash 1. All searches below are deterministic: every repeat matched.

## Where the search budget goes (S2)

The node budget is charged at every entry of the main search and of quiescence. The counts reported as nodes are only the main-search nodes that reach move generation. The engine's own counters on the registered table size:

| Position | Evaluator | Main nodes | Horizon entries | Quiescence nodes | Quiescence per main node | Quiescence per horizon entry | Delta-pruned captures |
|---|---|---|---|---|---|---|---|
| `mates-438` | network | 347,829 | 4,464,248 | 5,141,616 | 14.8 | 1.15 | 1,933 |
| `mates-438` | Classical | 10,554 | 182,576 | 203,585 | 19.3 | 1.12 | 32 |
| `mates-443` | network | 233,991 | 3,755,347 | 5,955,834 | 25.5 | 1.59 | 4,330 |
| `mates-443` | Classical | 7,597 | 32,412 | 47,934 | 6.3 | 1.48 | 129 |
| `mates-60` | network | 1,039,650 | 3,913,898 | 4,352,012 | 4.2 | 1.11 | 10,070 |
| `mates-60` | Classical | 751 | 2,933 | 3,057 | 4.1 | 1.04 | 4 |
| `mates-704` | network | 456,060 | 4,505,945 | 4,890,635 | 10.7 | 1.09 | 10,410 |
| `mates-704` | Classical | 10,768 | 117,139 | 127,168 | 11.8 | 1.09 | 67 |

Classical stops early because it finds each mate, so its totals are small. The ratio that matters is per horizon entry, and it is the same for both evaluators within each position. A horizon entry costs about one quiescence node on average, and delta pruning skips are a small fraction of all quiescence nodes for both. With the 1 MB table the counts are those of the qualification report (`mates-438`: 212,503 main and 5,237,582 quiescence nodes, ratio 24.6). Three of the report's counts are one node higher (5,237,583, 5,953,502 and 3,047,690); the cause of that one-node difference was not examined.

The ratio of about 25 quiescence nodes per main node is the number of horizon entries per expanded node, which is the branching factor at the frontier. The budget is spent in the main search's tree. Hypothesis S2, a quiescence explosion bounded by a centipawn margin such as delta pruning, is refuted for these positions.

## Why the mate is not found at shallow depth (stage A)

### The mating move is ranked low

Score of the mating root move when it was searched, against alpha at that moment (the best root score so far in the pass), from the root trace (`roots.txt`):

| Depth | `mates-443` network `a7a8q` | `mates-443` Classical | `mates-704` network `c5d6` | `mates-704` Classical | `mates-438` network `e8c6` |
|---|---|---|---|---|---|
| 1 | 2,572 / 3,480 | 3,039 / 3,136 | 2,077 / 2,600 | 1,749 / 1,790 | 1,709 (searched first, full window) |
| 2 | 2,996 / 3,477 | 3,136 / 3,136 | 2,400 / 2,651 | 1,801 / 1,830 | 1,495 / 1,840 |
| 3 | 2,996 / 3,517 | 3,208, re-searched and best | 2,543 / 2,669 | 1,780 / 1,839 | 1,789 / 2,062 |
| 4 | 3,206 / 3,537 | mate | 2,606 / 2,775 | 1,836 / 1,886 | 1,983 / 2,057 |
| 5 | 3,340 / 3,812 | | 2,611 / 2,793 | mate | 2,046 / 2,107 |

Classical searches `e8c6` first at every depth in `mates-438` and finds the mate at depth 4. The network keeps the mating move 60 to 900 centipawns below its best line at depths 1 to 5. It finds the mate only at depth 6 for 443, 8 for 438 and 9 for 704.

### The rules that remove the mating line

The trace records, for the subtree of the mating root move, every node up to ply 5: its window, its static evaluation, how it ended, and what happened to each move. `attribute.py` checks every traced node exactly with python-chess and keeps the white nodes from which a mate is still forced within the plies left ("on track"). The last column covers the on-track nodes at depth 1 and 2 whose alpha is a finite, non-mate score. Rows are the iteration where Classical found each mate, for both evaluators, plus three more network iterations (`mates-443` depth 5, `mates-704` depths 4 and 8):

| Position, depth | Evaluator | White on-track nodes | Razored | Ended with a mate | Mating moves skipped | Alpha minus static evaluation, depth 1 and 2 nodes |
|---|---|---|---|---|---|---|
| `mates-443`, 4 | network | 17 | 11 | 0 | futility 1, late move pruning 5 | median 415, 13 of 17 at 300 or more |
| `mates-443`, 4 | Classical | 62 | 0 | 36 | none | median 101, 0 of 29 at 300 or more |
| `mates-443`, 5 | network | 39 | 14 | 1 | late move pruning 1 | median 671, 24 of 24 at 300 or more |
| `mates-438`, 4 | network | 4 | 1 | 2 | none | 582 and 722 |
| `mates-438`, 4 | Classical | 23 | 0 | 11 | none | median -62, 0 of 8 at 300 or more |
| `mates-704`, 4 | network | 2 | 1 | 0 | late move pruning 1 (`b3e6`) | 343 and 485 |
| `mates-704`, 5 | network | 3 | 0 | 2 | late move pruning 1 (`b3e6`) | 503 |
| `mates-704`, 5 | Classical | 37 | 0 | 37 | none | median 120, 0 of 17 at 300 or more |
| `mates-704`, 8 | network | 2 | 1 | 0 | none | 836 |

Example from `mates-443` at depth 4. After `a7a8q e7d7` white has nine moves that mate in 2: `h8f8`, `h8e8`, `h8d8`, `h8g7`, `h8f6`, `h8e5`, `a8c8`, `a8d5` and `e3c5`. The node is not a PV node: it has depth 2, static evaluation 2,963 and alpha 3,537.
- The five checks among them (`a8d5`, `h8g7`, `h8d8`, `a8c8`, `h8e8`) were searched. Each led, after black's reply, to a white node at depth 1 whose static evaluation (3,024 to 3,233) plus 300 stayed below alpha. Razoring sent each of them to quiescence, which never generates the quiet mating move.
- The four quiet ones (`h8f8`, `h8f6`, `h8e5`, `e3c5`) were skipped by late move pruning. Six other quiet moves had been skipped by futility pruning (2,963 + 300 is at most 3,537).
- The node returned 3,206 instead of a mate, and `a7a8q` failed low.

Example from `mates-438` at depth 4. After `e8c6 a8b8 g7g8q b8a7` the network's static evaluation for white is 1,335 against alpha 2,057, and razoring at depth 2 (margin 600) fires.

Supported explanation: in these lopsided positions (the network's own search scores are +23 to +37 pawns) the network scores the positions on the mating line several hundred centipawns below its preferred line. The search's margins compare exactly that difference with 150, 300 and 600 centipawns, so the mating line is pruned in null-window probes. Late move pruning exempts moves that give check (`Searcher.java:1672-1674`), and the final mating move always gives check, so in these traces it is razoring that hides the last move, and late move pruning that hides quiet first moves such as `b3e6`.

The traces show two routes by which the mate is found later. Both switch these rules off:
- `mates-438`, depth 8: `e8c6` is searched first in the full-window pass, so the nodes along its first line are PV nodes, where razoring, futility and late move pruning never apply.
- `mates-443`, depth 6: `a7a8q` is probed after `h8g7` has already scored a mate in 4. Its window is in the mate range, so the mate-window guard switches those rules off. A mate in 3 still has white's last move at node depth 2 here, inside razoring's reach.
- `mates-704`, depth 9: the first mate (`b3d5`, a mate in 4) came from an ordinary null-window probe. How that line escaped the rules was not traced, since the trace followed `c5d6`.

The gap is visible from depth 1: `a7a8q`, the promotion to a second queen, returns 2,572 while the best root move so far returns 3,480. Why the network scores these lines low is not established here. Positions this far out of balance may be rare in its training data, but that is untested. The network's scores right after a promotion in king and pawn endings belong to the KPK investigation.

## Why the iteration that finds the mate does not finish (stage B)

The deepest iteration of each stalling position, in its full-window pass, from the root trace with the budget consumed per root move:

| Position, depth | First mate score | Later root moves searched | Cost per later probe | Where the budget ran out |
|---|---|---|---|---|
| `mates-443`, 6 | `h8g7`, mate in 4, after 419,942 nodes | 29 finished, all with mate scores; `a7a8q` proved the mate in 3 at 1,959,948 nodes | 11,668 to 1,959,948, typically 225,000 to 420,000 | at the 31st root move |
| `mates-438`, 8 | `e8c6`, mate in 3, after 4,432,799 nodes | `e5c7` (mate in 3) | 4,849,154 | at the 3rd root move |
| `mates-704`, 9 | `b3d5`, mate in 4, at the 4th root move | 14 finished, 12 with mate scores | 174,684 to 1,285,878, except two answered from the table in 1 node | at the 19th root move |

With alpha at a mate score, the guard `isMateWindow` (`Searcher.java:2071`) switches off reverse futility, razoring, futility, late move pruning, null move and singular extensions in every node of the probe. Nothing else bounds a line by the distance to the mate: `alphaBeta` has no mate distance pruning. Each later root move is therefore searched almost full-width to the iteration's depth.

Two things stay on in a mate window. Late move reductions have no mate-window test (`canApplyLmr`, `Searcher.java:2091-2108`), and the transposition table answers probes with bounds that earlier, pruned searches stored. Both are visible in `mates-704` at depth 9. In the probe of `c5d6` (alpha at mate in 4), after `c5d6 h6h5` the mating move `b3e6` was searched with a reduction of 3 plies. Black's node after it, at depth 3, was cut at once by a stored lower bound of -2,319 for black at depth 3. That is the score the razored line of the depth-8 iteration returned (quiescence 2,319 after `c5d6 h6h5 b3e6 d8e8`); which search stored the entry was not traced. So `c5d6`, a mate in 3, returned 99,993 (not better than the mate in 4) instead of 99,995.

When the budget runs out, the iteration is unfinished, and `isExactRootScore` (`Searcher.java:1369-1370`) does not let a mate score replace the previous iteration's answer. So the search reports the last completed depth's centipawn score while it has already proven a mate. The 1M-node tactical run printed one more "depth" for `mates-60` and `mates-704` than the 10M run, because an aborted iteration is printed only when its pass already has a root move. The search course itself does not depend on the budget.

## The settings behind the UCI and API difference (S3)

UCI searches of the four positions on the unchanged develop jar, one setting changed at a time (`uci-settings.jsonl`):

| Setting | `mates-438` | `mates-443` | `mates-60` | `mates-704` |
|---|---|---|---|---|
| Registered: Hash 64, `go nodes 10000000 movetime 120000` | depth 7, +23.37 | depth 5, +37.38 | depth 16, +0.58 | depth 8, +31.84 |
| Same, with the `eval` command before the search | same | same | same | same |
| Same, `go nodes 10000000` without movetime | same | same | same | same |
| Tactical run: Hash 64, `eval` first, `go nodes 1000000 movetime 20000` | same | same | depth 17*, +0.57 | depth 9*, +31.14 |
| Hash 1 MB, registered go command | depth 8, +25.37 | depth 5, +37.38 | depth 21, +0.31 | depth 8, **mate in 3**, 193,830 nodes |

\* An unfinished iteration that was printed (see stage B). The search course is the same as in the registered row.

The API measurement in the qualification report used a fresh `Searcher`, whose own table is 1 MB (`Searcher.java:252`), while UCI uses the shared 64 MB table (`UciApplication.java:96`). UCI at Hash 1 gives exactly the API's result for `mates-704`: the same node count and a mate in 3 at depth 8. The other settings in the table leave the search unchanged.

What the table size changes is the course of the search. With 1 MB, the depth-8 iteration fails high twice (window 2,930 to 2,980, then to 3,005) and falls back to a full window, and the re-search of `c5d6` finds the mate within budget. With 64 MB, the depth-8 iteration fails low once (window 3,187 to 3,237) and finishes in its second pass without a mate. In the first pass the mating line is razored (static evaluation 2,351 against alpha 3,187 after `c5d6 h6h5 b3e6 d8e8`). In the second, the probe of `c5d6` is answered from the table. The mate appears only at depth 9, which runs out of budget.

S3 is supported: the difference is the table size, a setting. The evaluator is still the precondition. Classical finds the mate at depth 5 with the registered table, because its scores do not put the mating line below the margins.

## `mates-60`: a mate that does not stall (S4)

Here the network searches `c3c4` second or third from depth 3 on and scores it at or just below alpha (27 against 27 at depth 5, 50 against 50 at depth 8). The mate is a zugzwang. After `c3c4` black has seven legal moves (six bishop moves and `b6b5`), and each allows a mate in 2.

From iteration 3 on, in every probe of `c3c4`, black's reply node at ply 1 was cut before any of its moves was searched:

| Depth of black's node | Network: static evaluation for black | Cut |
|---|---|---|
| 2 and 3 (iterations 3 and 4) | +256 against beta -64 to -7 | reverse futility (at depth 3: 256 - 240 = 16 is at least beta) |
| 4 to 11 (iterations 5 to 12) | +264 to +287 against beta -61 to -6 | null move (black passes; the null-move search returns from +850 down to -53, always at least beta) |

Classical's static evaluation at the same node is +194 at depths 1 and 2, where reverse futility cuts it too. At depth 3 (iteration 4) it is +195, and reverse futility does not fire (195 - 240 = -45 is below beta -13). The node is expanded, `c3c4` returns 134 against alpha 13 and fails high, and its full-window re-search returns 169, so `c3c4` becomes Classical's best move. In iteration 5 the two aspiration passes cut the node by null move too, although it is now searched first with a PV window (null move has no PV test). The full-window fallback, where beta is infinite and null move cannot apply, then proves the mate.

S4 is supported in part. The mating line is removed by reverse futility and null-move pruning at the first reply. Reductions and move ordering below that node play no part, since the node is never expanded. The network's larger static score for the defender at that node is what lets reverse futility fire at depth 3. Null move cuts a zugzwang because its guard needs only a non-pawn piece for the side to move, and black has a bishop. Classical gets past the null-move cut only through the full-window pass that follows its failed aspiration passes, with `c3c4` already its best move.

## The network's score scale against Classical's (S1)

Static evaluations of both evaluators from the side to move, on two fixed sets (`StaticScale.java`, `static-scale.tsv`, `scale-stats.txt`): the 1,070 tactical positions of step 1 and the 2,000 parity positions of the 2026-12-17 records (`par.fens`, SHA-256 `ea31b556e07e3b79...`). Positions in check are left out (50 and 159), since the search never uses a static score there. The tactical scores equal the ones the step 1 harness read through UCI on all 1,020 positions compared. The slope is a least-squares fit of the network's score on Classical's; the residuals are taken around a line through the origin.

| Set | Positions | Correlation | Slope | Median ratio, quartiles (where \|Classical\| is 100 or more, same sign) | Residual SD |
|---|---|---|---|---|---|
| Parity | 1,841 | 0.85 | 0.76 | 0.85 (0.58 to 1.35) | 222 |
| Tactical | 1,020 | 0.86 | 0.78 | 1.14 (0.75 to 1.54) | 499 |
| Both | 2,861 | 0.87 | 0.86 | 1.00 (0.63 to 1.49) | 374 |

By size of Classical's score, both sets together:

| \|Classical\| | Positions | Median ratio | Residual SD | 90th percentile of \|residual\| |
|---|---|---|---|---|
| 0 to 100 | 1,076 | not computed | 148 | 203 |
| 100 to 300 | 631 | 1.18 | 266 | 521 |
| 300 to 600 | 335 | 1.09 | 365 | 689 |
| 600 to 1,000 | 320 | 0.89 | 438 | 847 |
| 1,000 to 2,000 | 410 | 0.97 | 535 | 894 |
| 2,000 and up | 89 | 0.86 | 896 | 1,417 |

By piece count the median ratio ranges from 0.70 (25 to 32 pieces) to 1.30 (9 to 16 pieces).

S1 as a uniform factor is not supported for static scores. The network's static scores are about Classical's size: median ratio 1.00, slope 0.86. The 1.3 figure comes from the fitted logistic constant on labelled game positions (K 0.98 against 1.30, `2026-12-17-first-own-network.md`). That constant describes how scores map to results, which is a different quantity. The measurement shows a disagreement between the two evaluators that grows with the advantage in absolute centipawns, the unit the margins compare. Its standard deviation is 266 at 100 to 300 centipawns and 535 at 1,000 to 2,000, beyond every pruning margin of the search. In relative terms it does not grow: the ratio's interquartile range is 0.61 to 2.02 at 100 to 300 and 0.66 to 1.32 at 1,000 to 2,000. The mating lines above sit in the range where the absolute disagreement is largest.

## Every search rule that compares a score with a margin

Code at `bfc08c9b`. Constants in `EvalParams.java`.

| Rule | Condition | Constants | Where |
|---|---|---|---|
| Reverse futility pruning | `staticEval - 80 x depth >= beta` (one ply less when improving), depth 6 or less, not PV, not in check, not in a mate or tablebase window, side to move has a non-pawn piece | `RFP_MARGIN` 80 (`:123`), `RFP_MAX_DEPTH` 6 (`:121`) | `Searcher.java:1944-1963`, `1978-1986` |
| Razoring | `staticEval + margin <= alpha` at depth 1 or 2, then quiescence, returned when at most alpha; not PV, not in check or a mate window | `RAZOR_MARGIN_DEPTH_1` 300 (`:129`), `_2` 600 (`:131`) | `Searcher.java:1993-2010`, `1536-1552` |
| Futility pruning | quiet, non-checking move skipped when `staticEval + margin <= alpha`, depth 1 or 2, not PV, not in check or a mate window | `FUTILITY_MARGIN_DEPTH_1` 150 (`:125`), `_2` 300 (`:127`) | `Searcher.java:2012-2033`, `2075-2081` |
| Null-move pruning | `staticEval >= beta` (no margin), depth 4 or more, side to move has a non-pawn piece, no mate window, no PV test | `NULL_MOVE_DEPTH_THRESHOLD` 4 (`:143`) | `Searcher.java:1921-1934`, `1554-1585` |
| Late move pruning | quiet-move count above 2, 3, 5 (improving 5, 7, 11) at depth 3 or less; `improving` compares static evaluations two plies apart | `LMP_*` (`:133-141`) | `Searcher.java:2042-2052`, `1520-1521` |
| Late move reductions | one ply more when not improving (static evaluation comparison) | none | `Searcher.java:1724-1729` |
| Quiescence stand pat and delta pruning | `standPat >= beta`; node level `standPat + 900 + 200 (+800 with a pawn on the seventh) < alpha`; per capture `standPat + value + 200 <= alpha`; more than 6 pieces, no mate window | `DELTA_MARGIN` 200 (`:155`), `DELTA_MIN_PIECE_COUNT` 6 (`:157`), piece values `Searcher.java:96` | `Searcher.java:2483-2509`, `2534-2540`, `2597-2603` |
| Aspiration windows | previous score plus or minus 25, the failing side widened to 50, full window after two failures | `ASPIRATION_INITIAL_DELTA_CP` 25 (`:147`) | `Searcher.java:1110-1164` |
| Singular extension | `ttScore - (8 x depth - 10)` at depth 8 or more | `SINGULAR_*` (`:149-153`) | `Searcher.java:2150`, `2256-2258` |
| Correction history | adds up to 32 centipawns per pawn structure to the static evaluation | `CORRECTION_HISTORY_*` | `Searcher.java:83-85`, `1513-1516`, `1907-1915` |
| Contempt | draw score from the board's incremental material and piece-square score (Classical's terms) against a threshold, also when the network evaluates; inactive at the default contempt 0 | `CONTEMPT_THRESHOLD` 150 (`:102`) | `Searcher.java:2694-2700` |

Two further rules have no margin and still decide the behaviour above: the mate-window guard that switches the pruning rules off (`Searcher.java:2071`), and the exclusion of mate scores from the partial root result (`Searcher.java:1369-1370`). Capture pruning by static exchange works in material units and is left out.

## Verdicts

| Hypothesis | Verdict | Evidence |
|---|---|---|
| S1, network scores about 1.3 times Classical's | Not supported for static scores (median ratio 1.00, slope 0.86). The absolute disagreement between the evaluators grows with the advantage, to several hundred centipawns | Scale tables |
| S2, a quiescence stall bounded by a centipawn margin | Refuted. Quiescence per horizon entry is the same for both evaluators, and delta pruning skips are a small fraction. The stall is in the main search: stage A and stage B | Budget table |
| S3, the UCI and API difference for `mates-704` comes from a setting | Supported: table size, 64 MB in UCI against 1 MB in a fresh `Searcher`. Hash 1 in UCI reproduces the API exactly | Settings table |
| S4, `mates-60` loses the mating line to a reduction, a pruning rule or ordering | Supported for pruning: reverse futility (depths 2 and 3) and null move in a zugzwang (depth 4 and up) at the first reply. Ordering and reductions play no part | `mates-60` table |

Attribution per position:
- `mates-443`: razoring, with late move pruning and one futility skip, then stage B.
- `mates-438`: razoring, then stage B.
- `mates-704`: late move pruning and razoring, then stage B. The table size decides the depth at which the mate appears, and a stored bound answered the reduced mating move in the depth-9 probe.
- `mates-60`: reverse futility and null-move pruning.

## Proposed experiments (not run)

Each would be run once. No margin value is searched, and no other switch is changed.

### Experiment 1: razoring off for the network, tactical check only

- **Hypothesis.** In lopsided positions the network's static evaluation on the mating line sits far below alpha. Measured at white's depth 1 and 2 nodes on the mating line: 136 to 945 centipawns, 300 or more in 45 of 49 nodes. Classical, at the iteration where it finds each mate, has medians of -62, 101 and 120 and at most 235. Razoring therefore replaces those nodes with a quiescence search that cannot see a quiet mate, and the mate is found only in a PV line or a mate window, at depth 6 to 9.
- **Single change.** `-Dvex.off=razoring`, an existing switch of the production jar, for the network's process only. Classical's registered results stay the reference, so no code changes.
- **Judged by** the registered tactical rules, unchanged: the 1,070 positions at `go nodes 1000000`, the net missed-mate gap at most 2 percent or the sign test at p of 0.05 or more, and every mate only Classical finds searched again at 10,000,000 nodes with no mate in 3 or less missed.
- **Budget.** One network pass over the 1,070 positions, the same work as the network half of step 1, and its 10,000,000-node re-search. No time-control games.
- **Stop.** After that one run, whatever the result.
- **Supports the hypothesis:** `mates-438` and `mates-443` found at 1,000,000 nodes, the net gap smaller, and no position that the network found before now missed. `mates-704` may stay missed even if the hypothesis holds, because its quiet key move `b3e6` was also skipped by late move pruning at depths 4 and 5, and that rule stays on. `mates-60` is expected to stay missed, because razoring is not its cause.
- **Refutes it:** `mates-438` and `mates-443` still missed, or the gap unchanged.
- **After a positive result.** Switching razoring off changes strength and node counts, so a production change would still need an SPRT and the performance gate before any decision.

### Experiment 2: mate distance pruning for the iteration that finds a mate

- **Hypothesis.** Once a root move has a mate score, the null-window probe of each later root move runs with every margin-based rule switched off and with nothing that bounds a line by the distance to the mate. A deep iteration that finds a mate then cannot finish: typically 0.2 to 1.3 million and up to 4.85 million nodes per probe, budget exhausted at root moves 3, 19 and 31, and the mate is discarded.
- **Single change.** Mate distance pruning at the entry of `alphaBeta`: alpha raised to `-MATE_SCORE + ply`, beta lowered to `MATE_SCORE - ply - 1`, and a return when alpha reaches beta. It changes no score outside the mate range, but it changes node counts for both evaluators.
- **Judged by** the registered tactical rules, unchanged, with both evaluators re-run because the change affects both. Classical's new results are compared with its registered ones, and any position it now misses is reported.
- **Budget.** One pass of both evaluators over the 1,070 positions, the same work as step 1, and the 10,000,000-node re-search.
- **Stop.** After that one run.
- **Supports the hypothesis:** the deep iterations that found a mate finish within the budget and report it for `mates-438`, `mates-443` and `mates-704`.
- **Refutes it:** those iterations still abort.
- **Scope.** This experiment does not address stage A (the network still needs depth 6 to 9 where Classical needs 4 or 5) or `mates-60`. As a production change it would need the full gates, since Classical's bench node count would change.

Not proposed, and left to the owner:
- A change to null-move pruning for `mates-60`, for example a verification search or a stricter zugzwang guard. It is a third rule, and the limit was two experiments.
- Any retuning of margins. The scale measurement does not support a uniform factor, so scaling the margins by 1.3 would have no basis.

## Open questions

- **Why the low scores.** The network scores the mating lines of these positions several hundred centipawns below its preferred lines: the promotion `a7a8q` returns 908 less than the best root move at depth 1 in `mates-443`, and white's node after `e8c6 a8b8 g7g8q b8a7` in `mates-438` has a static score of 1,335 against alpha 2,057. Whether this comes from the training data's coverage of very lopsided positions is not tested.
- **Stored bounds in a mate window.** In `mates-704` a bound that a pruned search stored answered a reduced probe inside a mate window, so a mate in 3 was reported as no better than a mate in 4. How often this happens, and whether it costs mates elsewhere, is not measured. Changing it would be a third experiment, outside the limit of two.
- **Coverage.** Only the four short mates were traced. Whether stages A and B also explain the other 64 mates that only Classical found at 1,000,000 nodes, and so the 2.10 percent gap as a whole, is not shown.
- **The record left as it was.** The qualification report reads its quiescence figures as a stall in quiescence. The counts are right. This investigation shows they measure frontier branching, and the report was not edited.

## Records

`2026-12-18-empyrean-1-short-mates-and-pruning-data/`, with checksums in `SHA256SUMS`:

- `positions.tsv`: the four positions.
- `uci_trace.py`: UCI searches under named settings, every info line kept. It uses the qualification's `step1.py` unchanged. Records in `uci-settings.jsonl` (the unchanged jar) and `uci-instrumented.jsonl` (the instrumented jar, which equals it).
- `MateProbe.java`: the API replica of the UCI search, with the engine's node accounting. Records in `accounting.txt`: the network at 64 MB and 1 MB, Classical at 64 MB, and the instrumented jar's identical runs.
- `instrumentation.diff`: the record-only trace patch against `bfc08c9b`, never committed to a branch. `traces.zip` holds its traces of the mating root move's subtree for both evaluators, including `mates-704` at 1 MB.
- `mate_moves.py`, `attribute.py`, `attribute_all.sh`, `roots.sh`: the exact mate checks and the attribution. Outputs in `attribution.txt` and `roots.txt`; unzip `traces.zip` before running the scripts.
- `StaticScale.java`, `scale_stats.py`: the scale measurement. Records in `static-scale.tsv` and `scale-stats.txt`. `par.fens` is not copied; it is part of the 2026-12-17 training work folder and its SHA-256 is given above.
