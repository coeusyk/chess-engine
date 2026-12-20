# Exact king and pawn against king knowledge

The [retained-state study](2026-12-15-retained-state-endgames.md) showed that Vex scores drawn and won king and pawn endings almost alike. This change gives the Classical evaluator the exact outcome of that ending.

**Result.** The table agrees with Syzygy on every legal position. Wrong first moves fell from 10 to 0 in 300 new random positions, and from 7 to 0 in the 286 of them that do not repeat an earlier position. In games from the 166 won ones, all were converted into a won ending, against 147 and 158 before. Startup time and time to depth did not get worse. No strength match was played and no Elo gain is claimed.

## Design

`Kpk` holds one bit per position: does the side with the pawn win. It is read when exactly three pieces are on the board and one is a pawn. Everywhere else it costs one piece count.

- **Draw:** the evaluation is 0.
- **Win:** 400 cp are added to the ordinary terms, so king placement and pawn rank still count. The value is bounded by two conditions that a test checks on all positions. A won ending must stay above 0, which needs more than 65 cp, and below every queen ending, which allows at most 444. The earlier offline probe used 600 and broke the second one.

**What the table does not know.** It stores win or draw and no distances (neither DTZ nor DTM). It ignores the fifty-move clock and earlier positions. A position marked as won can still end in a draw when the clock is already high. The search decides that: it checks the fifty-move rule and repetition before it evaluates, and finds mate and stalemate from the legal moves. Two tests cover this, one with the clock at 99 and one with a third repetition.

**Embedded file or solving at startup.** The file `kpk.bin` has 24,576 bytes. Reading it takes 3.5 ms in a fresh JVM. The solver of the offline probe needs 306 to 408 ms, about as long as the whole engine start. The file is therefore embedded, and the generator lives in `KpkTest`. A test solves the ending again and compares the bytes.

The tuner copies the term, as it does for mop-up. A drawn ending has no gradient there, and a win is a fixed offset. `data/quiet-labeled.epd` has 565 such positions among 725,000.

## Correctness

| Check | Result |
|---|---|
| File built from Syzygy, byte by byte | identical |
| File built by `kpk_solve.py`, byte by byte | identical |
| Legal positions, both sides to move, all files | 331,352, of which 222,564 won |
| Lookup for white and black pawns against a solver without symmetry | all 662,704 equal |
| Each entry against its successors under the engine's move generator | all 165,676 consistent |
| Static evaluation of 892,681 positions with other material | unchanged |

The last row compares checksums of the old and new evaluator over three position files.

Twelve of the 13 search tests fail when the knowledge is switched off. The other one checks that promotion is still preferred.

## Moves and games

First moves from empty tables, judged by Syzygy:

| Positions | Nodes | Wrong before | Wrong now |
|---|---:|---:|---:|
| 300 new random, one saving move | 200,000 | 10 | 0 |
| 286 of these, disjoint from the earlier study | 200,000 | 7 | 0 |
| 240 new with four pieces and a capture into the ending | 200,000 | 0 | 0 |
| 300 of the earlier study | 2,000,000 | 8 | 0 |
| 200 lines of the earlier study, five starting states | 2,000,000 | 12 to 17 | 0 |

In the four-piece positions the moves were right before as well. The scores were not: drawn positions reached 283 cp, and all 33 are now 0.

The 300 new positions were sampled without checking them against the earlier study. Up to colour reversal and file mirroring, 12 of them had been seen there: draws 1, 72 and 113 and wins 194, 228 and 255 among its 300 positions, and draws 62 and 243 and wins 52, 92, 103 and 134 somewhere in its 200 lines. Draws 186 and 250 repeat draws 74 and 163. Without these 14 rows, 286 positions remain, 127 draws and 159 wins. The 240 positions with four pieces do not overlap. Neither the table nor the bonus was fitted to any of them.

The 300 new positions were then played to the end against a Syzygy opponent that chooses the longest resistance.

| Nodes per move | Engine | Draws held | Left the pawn ending with a win | Mated |
|---:|---|---:|---:|---:|
| 20,000 | before | 134 of 134 | 147 of 166 | 146 |
| 20,000 | now | 134 of 134 | 166 of 166 | 165 |
| 200,000 | before | 134 of 134 | 158 of 166 | 157 |
| 200,000 | now | 134 of 134 | 166 of 166 | 166 |

In the 286 disjoint positions all 127 draws were held in every run. Of the 159 wins, 142 left the pawn ending with a win before and 159 now at 20,000 nodes, and 152 and 159 at 200,000 nodes. These counts come from the same recorded games.

The one game that was not mated at 20,000 nodes ended by the fifty-move rule with queen against king. Both engines have such a case.

## The four pilot failures

| Position | Wrong states of five, before | Wrong now |
|---|---:|---:|
| Pawn opposition | 3 | 0 |
| Philidor position | 2 | 2, one of them another state |
| Side defence | 2 | 0 |
| Bishop and knight mate | 1 | 1, the same |

Only the first one is repaired by the table. The rook endings change because the tree changes, and the probe with 600 cp had made them worse. No conclusion is drawn from them.

## Cost

Native Windows, paired, seven rounds, depth 13, against develop `09be3182`. Both runs passed the host check.

| Build | Median time ratio | Rounds | Nodes |
|---|---:|---:|---:|
| With the knowledge | 0.990 | 0.981 to 1.040 | 4,393,349 against 4,360,731 |
| Lookup only, old scores | 1.000 | 0.954 to 1.058 | identical |

The second build does the full lookup and returns the old score, so its tree is the same. It shows no measurable cost per node.

The node count changed in 5 of the 31 bench positions. The largest change is a lost king against king and two pawns, from 16,930 to 71,551 nodes. The exact scores raise the margin one or two iterations earlier, and the search widens with it. In another one Vex now finds from depth 9 the move that it chose only from depth 14 before.

| Cold start, native, median | Before | Now |
|---|---:|---:|
| Process start to `readyok` | 343.1 ms | 345.0 ms |
| First `go depth 1` from the start position | 6.9 ms | 6.9 ms |
| First search to depth 10 in a pawn ending | 31.6 ms | 26.1 ms |

The table is loaded before `readyok`, so the first search does not wait for it.

## Changed expectations in existing tests

- **Pinned moves.** Eight moves in `SearchRegressionTest` changed. Syzygy confirms that each new move keeps the outcome. Five of the positions are draws, where every saving move now scores 0.
- **Node count.** One row in `NodeCountRegressionTest` changed. The old move e2e4 gave the win away and the new move Kd2 keeps it.
- **Mate after a warm search.** In `MateTtRepetitionRegressionTest` the first and the cold search still find mate in six. The repeated search now stops at a mate in seven. The line is played out and ends in mate, and the trap that the test guards against is still avoided. The limit for this search went from 11 to 13 half-moves. This is where the search stops and not what the table hides: from the same warm state, a repeat that goes on until it has a mate in six finds it at depth 12, and the test now requires that. The distance at which a warm search stops also varies on develop. Over 17 settings of hash size, warm-up length and contempt, 8 of 51 warm searches there stopped at the mate in seven, against 11 of 51 with the table. All 17 cold searches of each build found the mate in six, and no search chose the trap.

## Limits

- In a drawn ending all safe moves score 0. The side with the pawn no longer prefers the move that sets the most problems.
- The effect on game results was not measured. The ending was rare in recorded matches, 177 of 6,364 games.
- NNUE does not use the table.

## Files

The [data folder](2026-12-15-kpk-bitbase-data/) has the reference check, the positions, the results and the scripts. `python verify_table.py KPK_BIN SYZYGY_DIR KPK_SOLVE_PY` repeats the comparison with both references.
