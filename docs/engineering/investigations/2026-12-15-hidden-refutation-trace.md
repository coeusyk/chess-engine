# Why the full search misses Rfb8 after Be2 (#519)

Row 28 of the external loss selection (chess22k 1.14, game 37, ply 23) is a position where the full search at depths 11 to 13 plays Be2 (`c4e2`) at +6, +23 and +15 while a search restricted to `c4e2` finds the refutation `f8b8` (Rfb8) at about -380 on every depth. The trace shows that the refutation is not pruned and not cut by the table. It is searched, and it is reduced by late move reduction (LMR) to a depth at which it cannot be seen. The same thing happens a second time two plies later at the move that wins the queen (`a8a7`, Ra7). At depth 11 both reductions have to be removed for the score to flip. At depths 12 and 13 removing the first one is enough. No other single decision tried has this effect. The mechanism rarely matters elsewhere: in a survey of 53 positions (row 28 included) it produced one case of this size.

[Trace patch](2026-12-15-hidden-refutation-trace-data/trace-searcher.patch) | [Excerpt, ply 1](2026-12-15-hidden-refutation-trace-data/trace-excerpt-full-search-ply1.txt) | [Excerpt, ply 3 and restricted search](2026-12-15-hidden-refutation-trace-data/trace-excerpt-ply3-and-restricted.txt) | [Survey depth 12](2026-12-15-hidden-refutation-trace-data/survey-depth12.jsonl) | [Survey depth 13](2026-12-15-hidden-refutation-trace-data/survey-depth13.jsonl) | [Ablation](2026-12-15-hidden-refutation-trace-data/ablation-vex-off.txt)

## Position and reproduction

```
r4rk1/1Qp2pbp/p1n2qp1/4p3/2B1P1b1/P4N2/1P1P1PPP/R1B2RK1 w - - 1 12
```

The position is index 27 of `selected.json` (the FEN matches). Searches were run from `position fen <start_fen> moves <22 game moves>`, one thread, Hash 64, OwnBook false, Classical evaluator, a new process per search, on sources compiled with `javac` from the worktree (develop at c30db21f). The full and restricted searches and the nine counterfactuals of the final iteration were repeated with a separate Maven build of the same patch and gave the same scores and node counts.

| Depth | Full search | Nodes | `searchmoves c4e2` | Nodes |
|---|---|---:|---:|---:|
| 11 | Be2 +6 | 34,672 | -367 | 12,134 |
| 12 | Be2 +23 | 61,220 | -398 | 26,182 |
| 13 | Be2 +15 | 108,945 | -386 | 34,224 |

All six numbers match the issue, and the principal variations match it too (`c4e2 g4f3` at 11, `c4e2 f6d6` at 12 and 13, `c4e2 f8b8 b7c7 a8a7 c7b8 c6b8` restricted). In the restricted search iteration 9 does not see the refutation, iteration 10 returns 0 (a repetition line) and iteration 11 returns -367.

## Tracing method and the proof that it does not change the search

The temporary tracing in `Searcher.java` (kept only as a patch) logs, for every visit of a chosen node, the depth, window, node type, table entry (bound, depth, score, move), static eval, every return before the move loop (table cutoff, reverse futility, razoring, null move), the singular result, and for each move its index, ordering score, flags, the rule that skipped it, the LMR reduction, the reduced search result and any re-search. A node is selected by its move path (`-Dtrc.line=c4e2`, `-Dtrc.line=c4e2,f8b8,b7c7`). Counterfactual switches (`-Dtrc.cfSet`, `-Dtrc.cfIter`, `-Dtrc.cfRed`) exempt or reduce one named move at one named node. A shadow audit (`-Dtrc.shadow`) is the only part that does change the search, because the extra search writes the table, and it is used only in the survey.

Non-interference check, trace build with the node trace and root trace switched on against the plain build: iteration lines for row 28 are identical at depths 11, 12 and 13 in nodes (34,672, 61,220, 108,945), scores and PVs, and identical for two further positions (rows 18 and 1 at depth 12: 119,658 and 188,856 nodes, scores 91 and 56). With no `trc.*` property the extra code is inert.

## What happens at the node after c4e2

The root searches `c4e2` first in iteration 11 with a full window (-19, 31) and 1,200 nodes. The node after it (ply 1, Black to move) is a PV node, so the pruning that is restricted to non-PV nodes cannot apply: late move pruning (`Searcher.java:2046`), futility (`2022`), reverse futility (`1946`), razoring (`1995`) and the losing-capture prune (`2065`). The trace agrees. The only skips logged anywhere at this node are 37 and 36 late move pruning skips in iterations 2 and 3 (shallow depths) and none in iterations 4 to 13. There is no table cutoff (the entry is exact for `g4f3` at iteration 11 and `f6d6` at 12 and 13, and does not cut inside the window), no reverse futility, razoring or null move return at the node in iterations 10 to 13, and the singular test gives NOT_SINGULAR at 11 to 13.

`f8b8` is therefore searched. How it is searched:

| Iteration | Node depth | Window at the node | f8b8 index | Ordering score | LMR table + not improving | Reduced depth | Reduced result (Black) | Alpha | Re-search |
|---|---:|---|---:|---:|---|---:|---:|---:|---|
| 10 | 9 | (-39, 11) | 13 | -1017 | 4 + 1 = 5 | 3 | -161 | -6 | no |
| 11 | 10 | (-31, 19) | 10 | -1796 | 4 + 1 = 5 | 4 | -6 | -6 | no |
| 12 | 11 | (-31, 19) | 35 | -4765 | 6 + 1 = 7 | 3 | -53 | -23 | no |
| 13 | 12 | (-48, 2) | 34 | -5312 | 6 + 1 = 7 | 4 | -15 | -15 | no |

The reduced search is a zero window search at depth `childDepth - reduction`, and the move is searched again at full depth only when the reduced score is above alpha (`Searcher.java:1727` to `1729` and `1747`). Here the reduced search returns a value at or below alpha every time, so the full depth search never runs. The restricted search needs the move at full depth 9 (iteration 11, node depth 10) or deeper to see the queen trap.

Three rules combine to produce the reduction:

1. LMR applies to every quiet move from the fifth on that is not a killer or table move (`canApplyLmr`, `Searcher.java:2091` to `2108`), and the reduction is `floor(1 + ln(depth) * ln(index) / 1.70)` (`2192` to `2205`, divisor `EvalParams.java:145`), with no upper cap.
2. `improving` is never true at ply 1 (`Searcher.java:1520`, `ply >= 2`), so every reduction at the node after the root move gets one extra ply.
3. The index is decided by the quiet history, a table keyed by moving piece and target square only (`MoveOrderer.java:262`). Rfb8 and Rab8 share one entry, which is why `a8b8` shows the same -1796 as `f8b8` at iteration 11.

In the restricted search the same entry is positive at every iteration (3196 at iteration 5, 10611 at iteration 9, 4650 at iteration 10), `f8b8` is index 2 or 3 before iteration 10, so it is never reduced (reduction starts at index 4), and from iteration 10 it is the table move at index 0. The full search has the same entry at -1796, -4765 and -5312. The values are measured. That the sibling subtrees of the other 30 root moves push the entry down through the penalty applied to quiet moves tried before a cutoff (`Searcher.java:1875` to `1883`, `QuietHistory.java:73` to `85`) is the likely cause but was not traced move by move.

## The second reduction, two plies later

Exempting `f8b8` at ply 1 in iteration 11 gives a depth 9 search of `c4e2 f8b8` that still returns -6 (not above alpha). Following the line, White's table move `b7c7` scores 6 at depth 8 (beta cutoff), so the loss is at the next Black node, `c4e2 f8b8 b7c7` (window -6, -5, depth 8). There Black's `a8a7` has ordering score -2604, index 34, table 5 plus 1 = reduction 6, reduced depth 1, and returns -69 (alpha -6). The refutation is again reduced away. In the restricted search the same node at iteration 11 has `a8a7` at index 6 (ordering -1000), reduction 4, reduced depth 4, a reduced score of +1 against alpha 0, which triggers the re-search (score 17, then 25, then 50, then 367 in the full window pass).

With the first exemption at iterations 12 and 13 the same node reduces `a8a7` too (index 17 and 26, reductions 5 and 6, reduced depth 3), and the reduced result is -22 against alpha -23 and -14 against alpha -15. Both times the margin above alpha is 1 cp. The deeper node depth (9 and 10 instead of 8) is what lets the reduced search just reach it. This is a very thin margin.

## Counterfactuals

Each run exempts the named move from LMR at the named node, and only in the final iteration (the search up to that iteration is unchanged and byte for byte the baseline). The reported number is the root result of `c4e2` in the final iteration (an exact score when it falls inside the final window, otherwise a bound).

| Depth | ply 1 f8b8 exempt only | ply 3 a8a7 exempt only | both exempt |
|---|---|---|---|
| 11 | no flip, Be2 +6 (33,554 nodes) | no flip, Be2 +6 | flips: Be2 -381, best move Ne1 (f3e1) -46 |
| 12 | flips: Be2 -395, best move Ne1 -26 | no flip, Be2 +23 | flips: Be2 -395, Ne1 -26 |
| 13 | flips: Be2 -408, best move Bd5 (c4d5) -45 | no flip, Be2 +15 | flips: Be2 -393, Bd5 -42 |

The restricted search values are -367, -398 and -386, so the flipped scores are the restricted scores within 20 cp. Exempting at all iterations instead of the last one also flips at depths 11 to 13 for the pair (best moves Ne1, Ne1, Ne1 at -45, -44, -27).

A forced partial reduction does not do it. With the ply 1 reduction forced to 1, 3, 4, 5 or 6 at depths 12 and 13 (instead of 7), `c4e2` stays at +23 and +15. Only no reduction at all exposes the line, because the exempt search gives the node the extra depth (9 to 10 at ply 2 instead of 8 to 9) that the following reduced searches need.

At depth 11 a single exemption does not suffice. The statement to be made is therefore the following. The first decision that differs between the full and the restricted search and matters is the LMR of `f8b8` at ply 1, and at depth 11 the same rule applied to `a8a7` at ply 3 has to be switched off as well. A single "one decision flips it" claim would be false at depth 11.

## Why depth 14 finds a loss

In iteration 14 the full search does not find Rfb8 either. `f8b8` is index 6 then 24, reduced to depth 8 then 6 and not re-searched, and the root is not changed by it. Be2 is rejected because another reply, `g4f3`, now scores 161 for Black in the full window pass (root result -161, final best Ne1 -70). The restricted line is still hidden at depth 14. The depth 14 change of mind in the issue is therefore a different refutation, and it does not show that the full search sees Rfb8 at 14.

## Failed hypotheses

1. **A pruning rule skips f8b8** (late move pruning, futility, SEE, reverse futility, razoring, null move, table cutoff). Refuted. The node is a PV node, no skip occurs in iterations 4 to 13, the table does not cut, and `f8b8` is made and searched every time.
2. **f8b8 is searched at full depth and misses anyway.** Refuted. It is reduced by 5, 5, 7 and 7.
3. **The table or the order of root moves hides it.** Not supported. `c4e2` is the first root move in iterations 10 to 13 and gets the full window.
4. **The late position of f8b8 is the whole cause (ordering only).** Refuted as the sole cause. With the quiet history switched off (`-Dvex.off=quiet_hist`) `f8b8` is index 25 to 26, reduction 6, and Be2 stays at +8, +4, +4. With correction history off it is index 7 to 11, reduction 4 to 5, and Be2 still stays hidden (+4, -16, -8, the move is still played).
5. **Any reduction hides it, so a smaller one exposes it.** Refuted. Forced reductions of 1 to 6 at ply 1 leave Be2 at +23 and +15.
6. **One exemption suffices at every depth.** Refuted at depth 11, where both nodes must be exempt.
7. **The ply 3 move a8a7 alone is the cause.** Refuted. Exempting only it flips nothing at 11, 12 or 13.
8. **A single feature explains the earlier ablation.** The ablation (a baseline plus 12 single-switch runs, `ablation-vex-off.txt`; the index and reduction shown there are those of the last visit in each iteration) agrees with the mechanism but does not name one feature. Switching LMR off exposes it at all three depths. Null move, reverse futility, razoring, late move pruning and check extensions expose it at some depths and are suspected (not shown) to change the table, history and node counts enough to move the search across a threshold that is 1 cp wide at depths 12 and 13. Singular extensions, aspiration windows, futility, SEE, quiet history and correction history off leave it hidden. This was not tested one feature at a time past that table.

## Other positions

The positions are the 30 rows of `selected.json` plus 23 middlegame bench FENs (`bench-positions.lst`), searched at depths 12 and 13. For each position: the full search gives move m and score s, `searchmoves m` gives the restricted score, then the same run is repeated with every LMR at the ply 1 node under m exempt (all iterations), and once more with a shadow audit that runs the unreduced zero window search after each reduced search that failed low at that node and records whether it would have beaten alpha (this audit changes later nodes through the table, so its counts are diagnostic). Scripts: `survey.py`, `analyse.py`.

| | Depth 12 | Depth 13 |
|---|---:|---:|
| Positions searched, all complete | 53 | 53 |
| Full score at least 100 cp above restricted score | 1 (row 28) | 1 (row 28) |
| Full score at least 50 cp above restricted score | 6 (rows 1, 4, 6, 16, 18, 28) | 6 (rows 9, 16, 17, 25, 28, bench 25) |
| Of those, ply 1 LMR exemption brings m to the restricted score | 2 (rows 18, 28) | 2 (row 28, bench 25) |
| Reduced searches at ply 1 under m that failed low, all iterations (shadow) | 9,909 | 10,189 |
| Of those, unreduced search would have beaten alpha | 69 (0.70%) | 93 (0.91%) |
| Same, final iteration only | 4 of 1,494 (0.27%) | 6 of 1,227 (0.49%) |
| LMR exemptions at the final iteration, unreduced result above alpha | 7 of 1,743 | 2 of 1,323 |

Reading of the counts. Only row 28 passes the 100 cp bar, at both depths. At the 50 cp bar the set changes between depths (rows 16 and 28 appear at both), so most of these are not stable defects. The exemption restores the restricted score in two positions per depth: row 18 at depth 12 (91 against restricted 7, exempt 7), and bench 25 at depth 13 (1618 against 1544, exempt 1550) as well as row 28. In the remaining 50 cp cases the exemption either changes nothing (rows 6 and 25) or moves m only part of the way or changes the best move (rows 1, 4, 9, 16, 17). A changed best move is not evidence of recovery: the exemption changes the best move in 18 of 52 non-event positions at depth 12 and 20 of 52 at depth 13 with scores close to the original.

On the other side, the rule that hides f8b8 is right far more often than it is wrong at this node: 99.1% to 99.7% of reduced fail-lows (all iterations 99.30% and 99.09%, final iteration 99.73% and 99.51%) would also have failed low unreduced. Whether a wrong skip changes the root move is rarer still, since a hidden improvement at a ply 1 node only matters if it also beats the root alpha. Nothing here measures that rate beyond the single decisive cases above.

The sample is small and unbalanced. The 30 rows were picked from lost games, the bench positions are a fixed set, only one root move (the full search choice) and only ply 1 were audited, and ply 3 hiding (the second half of row 28 at depth 11) is not counted.

## What is proven and what is not

Proven by the traces and the counterfactuals at depths 11 to 13 in this position:
- `f8b8` is not pruned and not cut by the table. It is reduced by LMR (5, 5, 7, 7 plies at iterations 10 to 13) and the reduced search fails low, so there is no full depth search.
- Exempting that one decision at the last iteration flips Be2 to about -400 at depths 12 and 13. At depth 11 the second reduction (`a8a7`, reduction 6, reduced depth 1) also has to be removed, and then it flips to -381.
- No smaller reduction (1 to 6) and no exemption of `a8a7` alone exposes it at 12 or 13.
- At depth 14 the full search leaves Be2 for a different reason.

Not proven:
- Why the quiet history entry for rook to b8 is negative in the full search and positive in the restricted one. The likely cause is the penalty of quiet moves tried before cutoffs in the sibling root subtrees, which was inferred from the code and the measured values, not traced.
- Whether the 1 cp margins at depths 12 and 13 are the only reason the flip happens there or whether other reduced lines also sit at the edge.
- The wider rate. One in 53 positions at the 100 cp bar at two depths says the effect is rare in this sample, not that it is rare in play.

## No production change proposed

The step 5 counts do not support a general change. The rule is correct in over 99% of the audited decisions and exempting all ply 1 reductions changes the root move in about a third of the positions without a restricted search score to justify it. A change would need its own evidence, and none is proposed here. The regression test requested in the issue (Be2 must not score near zero at a chosen depth) would currently fail at depths 11 to 13 and pass at 14 only for the unrelated reason above, so a depth must be chosen with that in mind.

## Files, commands and limits

Everything is in [the data folder](2026-12-15-hidden-refutation-trace-data/): the trace patch (applies to develop c30db21f, `Searcher.java` itself was restored and is unchanged), the two trace excerpts, the two survey result files (one JSON line per position), the ablation table, `survey.py`, `analyse.py`, `ablate.py` and `bench-positions.lst`. The scripts take the work directory (compiled classes and class path) as an argument. Typical commands, run with the trace classes first on the class path:

```
java --add-modules jdk.incubator.vector -Dtrc.line=c4e2 -Dtrc.root=1 -cp <trace classes>:<plain classes>:<libs> coeusyk.game.chess.uci.UciApplication
-Dtrc.line=c4e2 -Dtrc.cfSet="c4e2>f8b8;c4e2,f8b8,b7c7>a8a7" -Dtrc.cfRed=0 -Dtrc.cfIter=11
```

The work used one engine process at a time, fixed depth only (no timing claim), under about 40 minutes of compute. `Searcher.java` is unchanged, and the patch applies cleanly to it.
