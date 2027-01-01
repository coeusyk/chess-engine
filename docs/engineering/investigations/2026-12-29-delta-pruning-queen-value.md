# Quiescence delta pruning valued the queen at 900

Measured on 2026-12-28 and 29: develop `7b347c2b` against a build with `fix.patch`, called the branch below, with Classical and Empyrean I. **The correction was tested and is not recommended.** The numbers are counts only. No speed or strength was measured. Scripts, positions and tables are in [2026-12-29-delta-pruning-queen-value-data](2026-12-29-delta-pruning-queen-value-data/).

## What happens

Quiescence returns the stand-pat score without generating a move when even the most valuable piece plus `DELTA_MARGIN` (200) cannot raise alpha, and it skips a capture on the same kind of test with the piece taken. The table it used, `DELTA_PIECE_VALUES`, had the queen at 900, so the first bound was 1,100. Classical's middlegame queen is 1,200. When the side to move is a queen behind and can take it back, the recapture was never generated.

- `6k1/5ppp/8/8/8/8/3q1PPP/3R2K1 w - - 0 1`: the rook takes an undefended queen and the value is 650. Develop returns -640, the stand-pat score, for every alpha from 460 to 649.
- After 1.d4 Nf6 2.c4 g6 3.Nc3 Bg7 4.e4 d6 5.Nf3 O-O 6.Be2 e5 7.dxe5 dxe5, develop at `go depth 2` plays f3e5 with cp 94 instead of d1d8. The branch plays d1d8 with cp 21. Stockfish 17.1 at depth 18 scores f3e5 -63 and d1d8 +6. Develop gives up f3e5 at depth 3.

## Since when

`a0bab525` (2026-03-28) added the pruning when Classical's queen was worth 1025, so the bound of 1,100 held. The retune in `4eaa7b2a` (2026-04-02) raised the middlegame queen to 1,200 and the endgame queen from 936 to 991 (1,040 today), and the delta table did not follow. Develop had the two together by 2026-04-03. Every release from v0.4.8 to v0.9.0 ships them. The tags v0.4.10 to v0.5.0 point to a commit with the 1,025 queen, but the published jars hold 1,200. Section 4.2 of the [Equilibrium assessment](2026-12-07-equilibrium-classical-eval-assessment.md) recorded the mismatch as a hazard that needed a reproduction.

## The change that was tested

The queen entry is read from `PieceSquareTables`, the larger of the middlegame and endgame values, 1,200 today. Reading it means a retune moves it. The node bound goes from 1,100 to 1,400, the bound with a pawn on the seventh from 1,900 to 2,500 (its allowance is queen minus pawn), and the per-move bound for a queen capture from 1,100 to 1,400.

The other entries stay. Classical's knight, bishop and rook exceed them by 71, 98 and 58 cp in the middlegame, inside the margin. The exchange evaluation and move ordering tables are untouched.

`QuiescenceQueenDeltaTest` fails when the entry is below either Classical queen value, and on all three of its positions with the old 900. `theNodePruneStillFiresWhenNothingCanPromote` had no capture in its position, so it could not fail; it now has one and counts the skips. Node count pins moved in `NodeCountRegressionTest` and `SearchSwitchEffectTest`, and one pinned score with continuation history off moved from -51 to -48 with the same move. `SearchRegressionTest` and the WAC suite (20 of 20, no depth flips) did not change.

## Scan of queen captures

1,689 positions after a queen capture, taken from seeded positions in which a queen trade is on offer. The reference is the quiescence value with delta pruning off on a full window. A false fail low is a null window 100 below the reference that does not fail high.

| | Classical develop | Classical branch | Empyrean I develop | Empyrean I branch |
|---|---|---|---|---|
| False fail lows | 69 | 4 | 4 | 4 |
| Mean shortfall, cp | 1,206 | 574 | 366 | 366 |

The four left with Classical are knight forks: the capture takes a pawn and wins more on the next move, which a test on the piece taken cannot see. Those of Empyrean I were not examined. None of the 1,689 returns another value with Empyrean I.

## Bench

31 positions, totals. Moves made and qnodes are the counters of `--bench-node-accounting`. Moves made here include null moves, which the moves figure of `docs/engineering/node-counting.md` leaves out (326,276 of them for develop with Classical at depth 13); the harness that lists them per position (`bench-per-position.tsv`) gives the same totals.

| | Classical, depth 11 | Classical, depth 13 | Empyrean I, depth 11 | Empyrean I, depth 13 |
|---|---|---|---|---|
| Nodes, develop | 1,162,666 | 4,119,334 | 1,244,530 | 4,010,286 |
| Nodes, branch | 1,181,799 (+1.65%) | 4,494,393 (+9.10%) | 1,224,280 (-1.63%) | 4,068,095 (+1.44%) |
| Qnodes, develop | 1,870,864 | 6,653,924 | 1,599,667 | 5,023,856 |
| Qnodes, branch | 1,930,597 (+3.19%) | 7,429,829 (+11.66%) | 1,576,459 (-1.45%) | 5,079,696 (+1.11%) |
| Moves made, develop | 4,015,193 | 14,240,304 | 4,012,288 | 12,765,579 |
| Moves made, branch | 4,110,110 (+2.36%) | 15,654,866 (+9.93%) | 3,954,963 (-1.43%) | 12,926,759 (+1.26%) |
| Nodes, geometric mean of position ratios | +2.59% | +6.18% | -0.73% | +0.39% |

With Classical at depth 13 the cost sits in the 19 positions with both queens (+12.1% nodes against -0.6% on the 12 without a queen). 13 positions grow, 8 shrink, 10 are equal, and 8 have another best move.

## Root moves at depth 8

Two position sets: 200 game positions (`real200.fen`, 75 with both queens) and 1,000 with both queens (`queens1000.fen`). Stockfish 17.1 searched each changed move alone at depth 16, and a move counts as better from 30 cp.

| | Classical develop | Classical branch | Empyrean I develop | Empyrean I branch |
|---|---|---|---|---|
| 200: moves that differ from delta pruning off | 34 | 29 | 37 | 37 |
| 200: scores that differ from delta pruning off | 92 | 80 | 95 | 91 |

| Moves changed from develop to branch | Changed | Branch better | Develop better | Within 30 cp |
|---|---|---|---|---|
| Classical, 200 | 22 | 4 | 9 | 9 |
| Classical, 1,000 | 200 | 54 | 68 | 78 |
| Empyrean I, 200 | 2 | 2 | 0 | 0 |
| Empyrean I, 1,000 | 57 | 13 | 10 | 34 |

On the 200 positions the Classical branch is closer to the unpruned search than develop is, but Stockfish does not prefer its moves. The count leans to develop, and 68 against 54 is not separable from an even split (two-sided sign test, p = 0.24).

The node totals of these two sets are not usable as a cost figure. With Classical on the 1,000 set they are up 17.8%, yet one position (`q4r1k/p6p/6b1/2pN4/2Pn4/3n2pP/PP4K1/1R1Q2R1 b`, a mate search) accounts for more than the whole difference, and the geometric mean of the position ratios is -0.9%. `summary.txt` has all of them.

## Empyrean I

The table is shared by both evaluators. Empyrean I gains nothing that the scan can see, its changed moves split about evenly, and its node cost is small and not of one sign (+1.44% at depth 13, -1.63% at depth 11). No evaluator switch was added. Whether the network should keep its own queen bound is an open question for the owner; the cost at stake is about the size of those two figures.

## At equal nodes

An independent check gave both builds 100,000 nodes on positions with both queens and let Stockfish 17.1 judge every changed move, as above (depth 16, 30 cp). The builds are `7b347c2b` and the same with `fix.patch`, each asked `go nodes 100000` with `Hash` 16. In the judged files `first` is develop and `second` the correction. These settings were missing from the first version of this record. With them a later check got all 505 changed Classical moves of both builds again, and with the default table size only about 80 percent.

| Positions | Changed | Branch better | Develop better | Within 30 cp | Two-sided sign test |
|---|---|---|---|---|---|
| Classical, `queens1000.fen` | 255 | 59 | 86 | 110 | p = 0.03 |
| Classical, 1,000 others (seed 7) | 250 | 70 | 85 | 95 | p = 0.26 |
| Empyrean I, `queens1000.fen` | 69 | 13 | 16 | 40 | p = 0.71 |

Together the two Classical rows are 129 against 171, p = 0.018, with 205 of the 505 positions within 30 cp and counted for neither. Pooling them was decided after both were seen. The same judging repeated with Stockfish 18 gives 128 against 159, p = 0.076: the same lean, weaker. Two positions of seed 7 are also in the first set. This is one judge on positions chosen for their queens, and no match. It leans the same way as the count at depth 8.

## Decision

**Not recommended, and not opened as a candidate.** The bound is wrong for Classical and the correction does what it says, but every count of the resulting Classical moves leans to develop, and the tree is 9.1 percent larger at depth 13. The likely reason (not tested) is that the rest of the search was tuned with the tighter bound.

By "What binds a change" in the [strength testing policy](../strength-testing-policy.md) this changes a pruning condition and is an improvement when in doubt, so it would need a registered match with Classical. If the owner classes it as a correction, the growth of the tree is very likely material under the same section, which means the screen of 2,000 games and a decision that names the figure. The cost per node was not measured.

`fix.patch` in the data folder has the change with its tests, on develop `7b347c2b`. On develop `da1ae749` four recorded cuts of `FailHighAnswerTest` have to be captured again, because the tree changes. The patch also repairs `theNodePruneStillFiresWhenNothingCanPromote`, which cannot fail on develop because its position has no capture.

## Limits

- Neither fixed depth nor equal nodes say what happens at equal time.
- Stockfish is a judge at one depth, not the truth, and the judged samples are small.
- The entry is the larger phase value, so late in a game it allows up to 160 cp more than the queen's material.
- Delta pruning remains a heuristic: forks and other gains beyond the piece taken are still missed.

## Reproducing

Build both commits with `mvn -pl engine-core,engine-uci -am package -DskipTests`. The network is `networks/empyrean-1/empyrean-1.nnue` (SHA-256 `490f8216...`). Python needs python-chess (2.1.0 here). The scripts take their files as arguments, as listed at the top of each. With `RAW` an empty directory:

```
python3 measure.py bench JAR develop classical --depth 13 --fens bench31.fen --out RAW
python3 measure.py scan JAR develop classical --fens queen-capture-children.fen --out RAW
python3 measure.py moves JAR develop classical --fens real200.fen --out RAW
python3 measure.py moves JAR develop classical --fens real200.fen --delta-off --out RAW
python3 measure.py moves JAR develop-q1000 classical --fens queens1000.fen --out RAW
python3 judge.py STOCKFISH RAW/moves-d8-classical-develop.tsv RAW/moves-d8-classical-branch.tsv RAW/judged-classical.tsv
python3 judge.py STOCKFISH RAW/moves-d8-classical-develop-q1000.tsv RAW/moves-d8-classical-branch-q1000.tsv RAW/judged-classical-q1000.tsv
python3 summarize.py RAW OUT
```

Repeat for the branch jar with the labels `branch` and `branch-q1000`, for the network file in place of `classical` (the judged files are then `judged-nnue*`), and for the bench at depth 11. The position lists come from `sample_positions.py` (the 1,000), and from `make_queen_offers.py` followed by `measure.py children` on the develop jar (the 1,689). `real200.fen` is an input that no script here regenerates. It holds 160 positions of `data/quiet-labeled-augmented.epd` and 40 of `data/wdl-selfplay.epd`.
