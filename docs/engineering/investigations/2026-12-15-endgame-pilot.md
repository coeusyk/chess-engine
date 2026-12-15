# Endgame proficiency pilot

Run on 2026-12-15 with the [plan](../2026-12-15-endgame-proficiency-plan.md) and `tools/endgame_assessment.py`. Twenty independently built positions, Vex from develop `47a2a951` (jar SHA-256 `1c6ec6e6...`), its book and tablebase access off. The work stops here until the remainder is approved.

## Result

Vex converted 8 of 9 verified wins and held 6 of 9 verified draws. All 18 first moves were correct. The four failures came later in the games.

| Group | Positions | Completed | Preserved at the cap | Degraded | Unresolved |
|---|---:|---:|---:|---:|---:|
| Verified win | 9 | 8 | 0 | 1 | 0 |
| Verified draw | 9 | 6 | 0 | 3 | 0 |
| More than seven pieces | 2 | 1 win | 0 | 0 | 1 |

The two larger positions are the pawn breakthrough, which Vex won, and four pawns against three in a rook ending. The second ended in a threefold repetition with nine pieces on the board. Its outcome was never verified, so it counts as unresolved, although a draw was the goal.

| Family | Completed | Degraded | Unresolved |
|---|---:|---:|---:|
| Elementary mates | 1 | 1 | 0 |
| Pawn | 3 | 1 | 0 |
| Rook | 2 | 2 | 1 |
| Minor piece | 3 | 0 | 0 |
| Queen | 3 | 0 | 0 |
| Material imbalance | 3 | 0 | 0 |

These are counts from a few positions each. They show failures and give no rate for an ending type.

## The four failures

| Position | Before the move | Vex played | Outcome |
|---|---|---|---|
| Bishop and knight mate | `8/2BK4/k2N4/8/8/8/8/8 w - - 56 29` | Ke6 | win to cursed win, no mate within the fifty-move rule |
| Pawn opposition | `8/8/8/3k4/8/2K5/3P4/8 b - - 2 2` | Kc6 | draw to loss |
| Philidor position | `8/2k5/4K3/4P3/6R1/8/8/4r3 b - - 10 6` | Re3 | draw to loss |
| Side defence against a rook pawn | `R7/6k1/P7/1K6/4r3/8/8/8 b - - 20 11` | Re2 | draw to loss |

In the bishop and knight mate 56 of the 100 half-moves were already used. The last move only made the loss of the win final.

**The errors depend on what the search kept from earlier moves.** Each position was searched again with the same history from an empty table, at 2,000,000, 20,000,000 and 60,000,000 nodes. In each of them exactly one move keeps the outcome, out of 18, 6, 17 and 19 legal moves. From an empty table Vex found that move in all four positions at every limit (Kc6, Kc5, Kd8 and Re5). Replayed in one process from the start of the game, it repeated all 48 of its moves, the four errors included. The result is therefore reproducible.

**Correction (2026-12-15).** The [follow-up](2026-12-15-retained-state-endgames.md) searched every position of these games both ways. The search from an empty table loses the outcome in two other positions where the game search was right. The retained state is therefore not the cause of the failures. Vex scores the right and the wrong moves almost alike, and the choice between them is unstable.

**The scores hardly show the difference.** At the limit used for play the wrong and the right move were scored within 12 cp of each other in every case: -216 and -207 in the pawn ending, -188 and -200 in the Philidor position, -306 and -305 in the side defence, 893 and 886 in the mate. Vex gives no sign that it has lost the draw.

**What is not known.** The retained state contains the transposition table and the move ordering histories, and the pilot does not separate them. These four positions were looked at because Vex failed in them, so they give no rate. How often Vex errs from an empty table on moves it got right in the games was not measured. The next step would be a comparison of the two kinds of search over all positions of the games, followed by a trace of one case. The pawn ending is the smallest, with three pieces and two moves of history.

## Reference

- All 18 positions with at most seven pieces got a settled category, and every goal agreed with it.
- The cached answers for at most four pieces were compared with local Syzygy files through python-chess, clock included: 297 positions and 2,431 moves, no difference. The answers for five to seven pieces have no such second source here.
- None of the positions occurs in the three EPD corpora used for tuning, colour-mirrored as well. The historical NNUE training shards were not checked, so the set is not fully verified as held out.

## Cost

| Item | Value |
|---|---|
| Run time | 22 min 13 s, 67 s per position |
| Tablebase requests | 456, with 18 answers from the cache, no failure and no rate limit |
| Time spent in requests | 12 min 33 s, 56 percent of the run |
| Host preflight | mean CPU 7.7 percent, 4,722 MiB free |
| Host during the run | mean CPU 18.7 percent, lowest free memory 2,973 MiB, no swap growth |

A light offline trace ran on the same host during part of the pilot. Fixed node counts keep the moves independent of it, and the run time may include a small effect.

Trials of the tool and the checks above took about 8 minutes. Roughly 90 of the 120 approved minutes are left, enough for about 80 more positions at the same cost. Sixty would leave a margin.

## Files

The [data folder](2026-12-15-endgame-pilot-data/) holds the results with all moves, the summary, the tablebase answers, the host records and `followup.py`, which repeats both checks.
