# #287 repetition taint replay data (2026-12-07)

Produced by `TtRepetitionTaintReplay` (engine-core test, off unless `-Dvex.ttRepReplay=true`) on the research branch `research/tt-repetition-reproduction`, WSL, single thread, hash 16 MB, classical evaluator, contempt 0, default Searcher flags, the 141 history-bearing positions of the eight archived manual games. The Phase 23 dev entry of the same date has the table of results and the reading.

| File | Content |
|---|---|
| `summary-warm.txt` | Summary lines of the warm run (tables kept across the positions of a game), depths 8 and 10, seeds 1 and 2, event sampling every 1st and 100th differing-context cutoff, control sample every 20th and 400th untainted cutoff. Includes the per-stratum target and actual refusal counts. |
| `summary-cold.txt` | The same for the cold run (fresh tables per position), event sampling every 1st and 10th, control every 20th and 100th. |
| `invalid-confirmed-events-warm.tsv` | Every `INVALID_CONFIRMED` event among the verified (sampled) events of the warm run, one per line: game, root ply, depth, event index, node ply, alphaBeta depth argument, entry depth, bound, stored score, window, returned score, verdict, the cold scores (probing window, event window, no history, storing window), whether a null move is on the path, the moves from the root to the node, and the node FEN. The root position is the game prefix of that ply in `docs/engineering/investigations/2026-11-27-manual-games/games`. |
| `invalid-confirmed-events-cold.tsv` | The same for the cold run. |

Commands (environment variables read by the driver): `VEX_TT_REP_REPLAY_DEPTHS=8,10 VEX_TT_REP_REPLAY_SEEDS=1,2 VEX_TT_REP_REPLAY_EVENT_MODS=1,100 VEX_TT_REP_REPLAY_CLEAN_MODS=20,400` for the warm run, and the same with `VEX_TT_REP_REPLAY_MODE=cold VEX_TT_REP_REPLAY_EVENT_MODS=1,10 VEX_TT_REP_REPLAY_CLEAN_MODS=20,100` for the cold run, through `mvn -pl engine-core test -Dtest=TtRepetitionTaintReplay -Dvex.ttRepReplay=true`. Events that were not sampled were not verified. The full per-position rows and the unconfirmed events were printed to the run log and are not kept here.
