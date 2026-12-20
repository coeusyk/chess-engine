# Which external losses reproduce at the recorded depth? (#414)

**Investigate how Vex chooses its final move under the game clock first.** A fresh search at the reported depth played a different move in 18 of 27 consequential cases, across both opponents. That limits what we can learn from adding six plies. Five positions did reproduce and improve with depth. They give us specific search tests while we investigate the larger mismatch.

[30 frozen decisions](2026-12-15-external-assessment-data/selected.json) · [Per-position results](2026-12-15-external-diagnostic-replay-data/decisions.csv) · [Search records](2026-12-15-external-diagnostic-replay-data/records.zip)

## Coverage

All 30 decisions matched the recorded starting FEN, intervening legal moves, decision FEN and played move before searching. All 30 reference searches finished at depth 24. Three chose the game move. The other 27 scored it at least 50 cp below the reference leader in a fresh search restricted to that move. Scores here are from the mover's perspective and differences are within Stockfish 19. They are bounded estimates.

| Exclusive outcome | chess22k | Carballo | Total |
|---|---:|---:|---:|
| Reference chose game move | 1 | 2 | 3 |
| Deeper Vex capped, unresolved | 0 | 4 | 4 |
| Both depths finished, game move did not reproduce at recorded depth | 8 | 8 | 16 |
| Reproduced, deeper choice within 50 cp | 4 | 1 | 5 |
| Reproduced, deeper choice still the game move | 1 | 0 | 1 |
| Reproduced, changed but still outside 50 cp | 1 | 0 | 1 |
| **Total** | **15** | **15** | **30** |

No mate scores at the requested depths, no unvisited positions and no restricted score above the unrestricted best. Of 120 searches, 116 finished (62/62 chess22k, 54/58 Carballo). Four Vex searches hit the 180 s timeout (rows 5, 11, 13, 19). The cap takes precedence in the table. Two of those four already differed at the shallower depth. Thus 8/14 chess22k and 10/13 Carballo choices differed at that depth. Only seven decisions reproduced with both searches complete. The five recoveries are 5/30 of this sample, with no two-thirds priority signal.

**Reference sensitivity.** Stockfish changed its leading move between depths 23 and 24 on rows 13, 15 and 20. Rows 1 and 12 crossed the 50 cp threshold (both 47 cp at 23, then 53 and 61 cp). Treat these five cases as unstable in a sensitivity check. They overlap four non-reproductions and one cap. They do not change the five recoveries. Row 22 is marginal for a different reason. The new move was 49 cp behind the reference leader. Only four recoveries matched it exactly. Agreement across adjacent iterations is a check on sensitivity, not independent confirmation.

## Positions worth keeping

Row numbers index the frozen selection from one. The lines below distinguish game continuations from analysis.

| Row, game and ply | What happened | What the searches showed |
|---|---|---|
| 3, Carballo 13, ply 73 | After Rc1 Black took the knight with Kxg6. The rook-line counterplay did not save it. | Vex chose Rc1 at 12 (+211), Nxh4 at 18. Stockfish scored Nxh4 +67 and Rc1 −737. Its Rc1 line instead starts Rxc6 Rxc6 Rb1+ Kh2 Kxg6. |
| 8, chess22k 7, ply 13 | O-O h5 f3 exf3 Bxf3 Ng4 Bxg4 hxg4 exposed the king. | Vex's depth-13 line expected Bg7 after castling. Depth 19 chose Bf1. Reference −93 vs −560. Bf1 also led at depth 12 and castling at 18, so the recovery itself was unstable. |
| 18, chess22k 25, ply 23 | Bxh6 Bxh6 Rxh6 Qf6 left the rook exposed. The game continued f3 Qg5 Rh3 Qe3+. | At depth 12 Vex scored Bxh6 +91. At 18 it preferred Be3. Reference +17 vs −533. |
| 24, chess22k 34, ply 44 | Ne5 Ra4 Qf5 Rxa5 lost the a-pawn. Neither replay led with Ra4 as White's reply. | Vex retained Ne5 at 12 and 18 (−4, −42). Reference Nf6 −161 vs Ne5 −306. This is one persistent disagreement in an already difficult position. |
| 27, Carballo 85, ply 105 | Rd7 gave Black time for c3 before Rb7+. | The immediate Rb7+ led in both fresh Vex searches (8 and 14). Reference 0 vs −567. The clocked game took 78 ms, the fresh depth-8 search 273 ms. |
| 28, chess22k 37, ply 23 | Be2 Rfb8 Qxc7 Ra7 Qxb8+ Nxb8 trapped the queen. | Vex changed from Be2 at 11 to Bd5 at 17. Reference Qb3 −134, Bd5 −219, Be2 −679. The improvement was substantial but missed the registered cutoff. |

Two patterns recur. First, the game and cold search can choose different rook moves even at the same nominal depth. In Carballo 4 and chess22k 15, Vex moved the f-rook in play and the a-rook in replay. Both are borderline reference cases. Stronger examples are Carballo 85 and chess22k 36 (Rb8 in play, Nc4 at both replay depths, 324 cp reference loss). Second, forcing replies change the value of apparently active moves, as in rows 3, 8 and 18. These examples justify tests for specific continuations. They do not identify a pruning rule or a static term.

Fourteen reference leaders already scored at or below −150 cp. A better move there might only prolong a loss. The sample was selected for score disagreement in losses, with no exposure denominator by phase. It cannot measure a middlegame defect, the frequency of these motifs in all games, or the strength gain from fixing one.

## Work I would prioritize for v0.9.0

1. Trace the last completed iteration, aborted iteration, actual bestmove, PV and clock budget on the game path. Check that the score and depth attached to the decision correspond to the move sent. In four of the 18 mismatches the prior cold iteration led with the played move. That alone cannot explain the rest.
2. Separate cold versus retained search state and fixed depth versus clock stopping on the same histories. Start with rows 26 and 27, and keep 29 as a counterexample where the extra depth went back to the inferior game move. Record when the leader first diverges. The original PGNs cannot reconstruct the exact hash contents or stop instant.
3. Keep rows 3, 8, 18, 24 and 28 as regression candidates. Trace the missed reply and its search cost before proposing a pruning or evaluation change. The successful depths in rows 3, 8 and 18 took 8.74, 32.12 and 24.36 seconds. Simply searching six plies deeper is not a viable clock policy.

These are proposed investigations. The evidence does not choose SMP, NNUE or a new tuning campaign.

## Execution and reproduction

The [driver](../../../tools/external_replay.py) imports the historical [X1](2026-12-06-v070-parameter-quality-assessment-data/x1_probe.py) client and parser unchanged. It uses fresh native Windows processes, one thread, Hash 64, published v0.8.1 with Classical and book and online tablebases off, and pinned Stockfish 19. The depth-24 reference cap was 60 s. Vex searched the game depth and six more plies with a 180 s cap each. A distinct new leader got its own restricted reference search. Timed-out probes have no score or PV. The largest observed timer overshoot was 15 ms. The first check finished at 37.549 s against 600 s. Elapsed time including interruptions was 2,318.688 s against 7,200 s.

The shared host lock covered each preflight and run. The WSL monitor sampled native Windows counters. The first gate rejected 7,983 MiB free. Attempts 3 and 6 passed the monitor but failed the driver's freshness check before any search. Windows was observed about 0.2 s behind WSL. The final driver waits for small future timestamps and rechecks. The 8,192 MiB check stopped work between positions three times. Each continuation required a fresh 30-sample gate, an untouched suffix and the original deadline. Minimum sampled free memory during search was 7,512 MiB. No private process records are included.

| Attempt | Driver | New rows | Mean preflight CPU | Minimum preflight MiB |
|---|---|---|---:|---:|
| 2 | `7106dc5` | 1–11 | 5.134% | 8,893 |
| 4 | `d0d7eba7` | 12–23 | 4.166% | 8,600 |
| 5 | `d0d7eba7` | 24–27 | 14.171% | 8,594 |
| 7 | `52066c47` | 28–30 | 12.819% | 8,791 |

After review I bounded setup and handshake waits by the remaining time and tested that an expired setup still records untouched rows. This change came after the run. No search was repeated.

Archive SHA-256 `b008e8a2548a51769a7594dcad1f6b11e4c14f5e0ae5a4ac4d60fc9155cfe5b5`. Use only `7/replay.jsonl` for totals. Earlier files are cumulative checkpoints. The first line records hashes and options. The remaining lines correspond to the selection in order. The CSV gives mover-relative centipawns. Blank deeper scores mean no completed search. Use `python3 -m unittest tools.tests.test_external_replay` from the repository root to verify the record chain and recompute classifications offline. No search is required.

For an independently approved reproduction, run from a WSL checkout with Windows Python, Java and Stockfish available. Use a new directory visible to both systems. The jar and executable arguments are Windows paths. The wrapper owns the lock, counters and preflight. For a memory stop only, pass the previous JSONL to the driver with `--resume` in a fresh output directory.

```sh
flock -n /dev/shm/vex-coord/vex.lock python3 tools/run_with_monitor.py \
  --out-dir "$OUT" --min-free-mib 8192 --preflight-samples 30 --process-top 10 --process-interval 300 \
  -- python.exe -B tools/external_replay.py --vex "$VEX_JAR" --stockfish "$SF19" --out "$OUT"
```
