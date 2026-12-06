# Shared-row quiet history: wider mate suite and the king and pawn ending (2026-12-02)

Issue #352 (persistent quiet history), roadmap section 3.3. This records the two checks that were open before a history SPRT: a mate-in-3-to-6 suite, and the king and pawn ending where the history candidate had played `e2e4` where develop plays `Kd2`. Nothing here is a strength result and no game was played.

Engines compared: develop at `c829941` (the merge of #357, jar `df0007ce...`), the shared-row candidate jar `d7646a28...` (`QuietHistory.SIDE_AWARE = false`, the tip of `feat/persistent-side-history` is `c09195f`; I did not rebuild from that commit to confirm the hash), and the side-aware candidate jar `62e17561...`, kept for the record. The two candidates were built on develop `9fd9266`. #357 does not change evaluation (depth 13 bench is 22,431,869 nodes on both), so I did not rebuild them on `c829941` for these checks.

## Mate suite

Suite: 100 positions, 25 each at mate in 3, 4, 5 and 6. They come from games that ended in checkmate, taken 5, 7, 9 and 11 plies before the mating move with the winner to move, so the first move is the start of a real forced line. Stockfish (one thread, depth 22 with a 3 second cap) gave the exact distance, and each position sits in the bucket of that distance. All 100 came from one source, the `mate-tt-sprt-2026-11-28` games (2,173 games scanned, 59 ended in mate), because that file filled every bucket first. That run is the SPRT for the #337 mate-score fix, so every position comes from games between builds around that change and from one opening book, and the suite is not a broad sample of mating positions. I did not correct for that.

Each position was searched in a fresh JVM (Threads=1, Hash 16, Classical) in two modes. Cold: `ucinewgame`, then the position. Warm: `ucinewgame`, then the same side's four earlier game positions searched at 300,000 nodes each so the history table is populated, then the position. The target search is `go depth 12` (and 14) with a 4,000,000 node cap, the same for every jar. A position counts as found when the final info line is `score mate K` with 0 < K at most Stockfish's N. I also report any mate score, since a longer mate is still a mate.

| jar | mode | mate no longer than Stockfish's | any mate score | longer mates |
|---|---|---|---|---|
| develop `c829941` | cold | 92/100 | 96/100 | 3 to 4, 3 to 4, 4 to 5, 5 to 6 |
| develop `c829941` | warm | 94/100 | 97/100 | 4 to 5, 4 to 5, 4 to 5 |
| shared-row `d7646a28` | cold | 90/100 | 93/100 | 3 to 4, 3 to 4, 4 to 5 |
| shared-row `d7646a28` | warm | 94/100 | 96/100 | 3 to 4, 5 to 6 |
| side-aware `62e17561` | cold | 90/100 | 93/100 | 3 to 4, 3 to 4, 4 to 5 |
| side-aware `62e17561` | warm | 95/100 | 96/100 | 3 to 4 |

(In the last column "a to b" is a mate in a moves that the engine reported as a mate in b.)

By mate length (no longer than Stockfish's, cold then warm): develop 23/24/24/21 and 25/22/25/22 for mate in 3, 4, 5, 6; shared-row 23/24/23/20 and 24/25/24/21. Paired by position, the shared-row jar found a mate that develop missed in 2 positions cold and lost 4, and in 3 and 3 warm. That is no detectable difference. No jar reported a mated score, and 2 positions were missed by every jar and mode.

What this does and does not show. It shows no regression in finding short mates on this suite, cold or with a warm table, within a 100 position sample where the largest gap is 2 positions. It does not reproduce the warm-table failure recorded in #352 (the plies 107 to 111 case), which depends on game-history entries from a specific long game, and the warm replay here is only four searches. Depth 14 gave the same records as depth 12 in 596 of 600 cases, because a found mate stops the search and an unfound one stops on the node cap, so depth 14 adds almost nothing. The node cap decides some misses: develop's missed cold positions reached depth 2 to 12 only. Those need a larger budget or a different cap before they say anything about a jar. The commit message of `c09195f` says it enforces the three mate regression tests that #352 had disabled for the side-aware commit, and I did not rerun them here.

## King and pawn ending

Position `4k3/8/8/8/8/8/4P3/4K3 w` (from `NodeCountRegressionTest`). Exact result from the public Syzygy tablebase, queried with the FEN only: a win for White (DTM 43, DTZ 9). After `Kd2` or `Kf2` Black is lost (DTM 42). After `e2e4`, `e2e3`, `Kd1` or `Kf1` the position is a draw. So `e2e4` throws the win away and `Kd2` is correct.

I also wrote a small independent retrograde solver (`kpk_solve.py`, 331,352 states, underpromotion handled, no en passant possible) and compared it with the tablebase on this position and 60 random white-to-move positions: 61 of 61 agree. A first cross-check against Stockfish's `eval` was invalid, because this Stockfish evaluates with NNUE and not an exact bitbase, so its 25 differences mean nothing, and I did not keep that script.

Move chosen by depth, cold, Hash 16, Threads=1:
- develop (`2ca86a43`): `Kd2` at every depth from 4 to 16.
- shared-row `d7646a28`: `Kd2` at depths 4 to 7, `e2e4` at depth 8 only, `Kf2` (also winning) at depths 9 to 16.
- side-aware `62e17561`: `e2e4` at depth 8, `Kf2` or `Kd2` at depth 11 and 13.

The earlier "plays `e2e4`" observation is therefore a one-depth blip at depth 8. It does mean the shared-row candidate picks a drawing move there, which develop does not, and it is accepted as documented evidence and not a blocker.

## Files

`2026-12-02-shared-row-history-mate-and-kpk-checks-data/`: `mate_suite_build.py` (needs `RUNS_ROOT` for the native run folders and Stockfish on the path, run with `uv run --no-project --with chess`), `mate_suite_run.py`, `mate-suite.json` (the 100 positions with Stockfish's lines and the warm replay positions), `mate-run-develop-c829941.json`, `mate-run-hist-sideblind.json` and `mate-run-hist-sideaware.json` (every search), `kpk_solve.py`, `kpk_tablebase_check.py` and its helper `kpk_crosscheck_fen.py`.
