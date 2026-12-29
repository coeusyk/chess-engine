# The fifty-move rule in quiescence

2026-12-29. Refs #495. A correctness correction on develop `7b347c2b`. It is qualified together with two other draw corrections, see [the combined candidate](2026-12-29-draw-rules-candidate.md), which has the independent check, the native cost and the registered match.

## What happens

At a halfmove clock of 96 to 98 the engine could announce a mate that the fifty-move rule forbids, and play the drawing check instead of a winning move. The smallest case found has four men:

```
8/8/8/3r2Q1/8/1K6/8/1k6 w - - 98 1
```

Develop plays `g5g1` with `score mate 2`, with Classical and with Empyrean I. Black's only reply to `Qg1+` is `Rd1`, a quiet move and the 100th half move, so the game is drawn. `g5d5` wins. A case with ten men, `6k1/5ppp/8/8/8/8/1r3PPP/Q5K1 w - - 98 80`, fails the same way with Classical: `a1a8` with `score mate 2`, although `Rb8` is the only reply and it is the 100th half move.

A normal clock does not help. The mate appears at depth 1, and a mate score ends iterative deepening.

The record of [2026-12-25](2026-12-25-unproven-mated-scores.md) named the gap from reading the code and had no position for it.

## Cause

`alphaBeta` tests the rule on every node it enters. Quiescence did not. Outside check it searches captures and queen promotions, which reset the clock, but in check it searches every evasion, and a quiet one leaves the clock running. In the four-man case `Qg1+` takes the clock to 99. At depth 1 there is no check extension, so the node after it goes to quiescence in check. The quiet reply reaches 100, and quiescence went on to White's mating capture.

## Fix

A quiescence node below the entry node with a halfmove clock of 100 is now drawn, with contempt. It first looks for a legal move. Without one it is mate or stalemate and keeps that score, since a mate given by the 100th half move stands. The entry node is not tested again, because `alphaBeta` has done that. Nothing is allocated.

`fiftyMoveSensitive` stays as it was, see [the wider guard](#the-wider-guard-that-was-tried).

## How it was checked

- `QuiescenceFiftyMoveTest` has six tests. Four fail on develop: the four-man case with both evaluators, the ten-man case, the draw and its contempt sign, and the test that the rule comes before any move. Two pass on both and hold what must not change: a mate given by an evasion on the 100th half move, and mate and stalemate at clock 100.
- `reproduce.py` plays 13 positions. Develop answers all 13 with a drawing move with Classical and 12 of 13 with Empyrean I. The corrected build answers none that way. For the twelve four-man positions the verdict is exact (legal moves and Syzygy). For the ten-man one the drawing move is exact and the winning move is not proved.
- `--bench-raw 13` node lines equal develop: 4,119,334 nodes with Classical and 4,010,286 with Empyrean I.
- `fuzz.py` searches random positions of 4 to 10 men at clocks 94 to 99, and `verify.py` checks every `score mate` line with `tools/MateProver.java` under the rule. A winning claim holds only when the printed move forces mate within the distance.

| Evaluator and seed | Searches | Mate lines, develop and fix | False claims, develop | False claims, fix |
|---|---|---|---|---|
| Classical, 21 | 16,997 | 1,354 and 1,343 | 17 | 0 |
| Empyrean I, 22 | 11,035 | 916 and 904 | 15 | 0 |
| Classical, 121 | 10,000 | 782 and 772 | 10 | 0 |
| Empyrean I, 122 | 10,000 | 904 and 888 | 19 | 0 |

No claim stayed unresolved and no printed line contradicted its claim.

`fuzz_history.py` plays random late positions on with their game history and without clearing the table, at clocks from 70 to 99. On the build merged with develop `ea35fde3`, before #609, it recorded 519 mate claims in 2,508 searches with both evaluators, and `verify_history.py` proved all of them. The output was not kept and the run was not repeated on `da1ae749`. An independent fuzz of the build on `da1ae749` is in the record of the combined candidate.

## What it changes elsewhere

Quiescence nodes below the entry node compare the clock with 100. Only a node that reaches it looks for a legal move. `compare.py` searches 400 positions to depth 8 in each band of clocks, develop against this build:

| Halfmove clocks | Best move differs, Classical and Empyrean I | Any info line differs | Nodes, Classical | Nodes, Empyrean I |
|---|---|---|---|---|
| 0 to 30 | 0 and 0 | 0 and 0 | unchanged | unchanged |
| 40 to 65 | 0 and 0 | 0 and 0 | unchanged | unchanged |
| 66 to 83 | 0 and 0 | 0 and 0 | unchanged | unchanged |
| 84 to 99 | 5 and 12 | 31 and 37 | -0.5 % | -2.5 % |

Only lines that can reach a clock of 100 inside quiescence change.

Nothing was timed. The time to depth gate is advisory for a correctness correction and still has to be measured on native Windows.

## The wider guard that was tried

`fiftyMoveSensitive` decides which table scores and reverse futility cuts the rule could have shaped. It counts the depth and 16 check extensions, and it was written when quiescence did not test the rule. Quiescence can now add quiet plies of its own. It searches no quiet check, so they are check evasions, and a second one in a row needs the evasion before it to give check. The most it can add is 9 plies, `MAX_Q_DEPTH + MAX_Q_CHECK_EXTENSION`.

A build with 9 more plies in the guard was measured. The bench does not change, but nodes to depth 8 rise a lot in the middle of the count:

| Halfmove clocks | Best move differs, Classical and Empyrean I | Any info line differs | Nodes, Classical | Nodes, Empyrean I |
|---|---|---|---|---|
| 0 to 30 | 0 and 0 | 0 and 0 | unchanged | unchanged |
| 40 to 65 | 1 and 1 | 33 and 33 | +0.5 % | +0.9 % |
| 66 to 83 | 36 and 39 | 320 and 320 | +24.0 % | +22.6 % |
| 84 to 99 | 5 and 12 | 31 and 37 | -0.5 % | -2.5 % |

It was dropped. The old allowance covers every entry stored by an iteration of depth 15 or less, where at most 7 extensions and 9 quiet plies come together. A stored score can depend on the clock only when the extensions below its node and the quiet evasions of quiescence reach 17 together. An iteration of depth 16 needs 8 extensions and 9 evasions in a chain of cross-checks for that, and one of depth 32 or more needs 16 extensions and a single evasion. No position for that is known. In the independent check none of about 52 million stored scores had such a line below it. The false mates are gone without the wider guard. The comment at the guard says that these plies are not counted. A guard that knew how many extensions the storing search allowed could be tight, and would need that number in the table entry.

## Limits

- A node at the quiescence depth cap below clock 100 still returns the static value when it is in check, also if it is mate.
- Quiescence still does not test insufficient material, and below clock 100 it still misses some stalemates.
- The fuzz runs one thread. MultiPV and helper threads are not exercised.

## Files

[Data folder](2026-12-29-quiescence-fifty-move-data): the positions with their outcome (`positions.tsv`), `reproduce.py` with `oracle.py`, `fuzz.py`, `verify.py`, `fuzz_history.py`, `verify_history.py` and `compare.py`, and the results before and after (`reproduce.txt`, `fuzz-summary.tsv`, `false-claims-develop.jsonl`, `bench-nodes.txt`, `compare.txt`), with `SHA256SUMS`. The scripts take every path as an argument. For the Empyrean I half the jar has to contain the network: build it with `-Dvex.networkDir` set to the absolute path of `networks/empyrean-1`.
