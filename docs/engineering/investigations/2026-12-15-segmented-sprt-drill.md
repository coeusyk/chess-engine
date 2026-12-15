# Native interruption drill of the segmented SPRT supervisor (#403)

The drill passed on 2026-12-15. All three interruption scenarios behaved as planned, every scheduled opening pair was counted once, and the cumulative LLR was reproduced by separate code. It tests the tool and says nothing about strength, because both sides are the same jar.

## Configuration

| Item | Value |
|---|---|
| Supervisor and match tools | commit `1552b69`, the head of #514 at the time, with CI passed |
| Engines | published `engine-uci-0.8.1.jar` on both sides, SHA-256 `360c6b38178b38878960a28550e3e1341d5eca85698c3c11cbcfcb08c9663843` |
| Match | native Windows, 384 counted games in 6 segments of 64, 5+0.05, concurrency 6, Hash 16, 1 thread, no time loss allowed |
| Openings | `8moves_v3.epd`, SHA-256 `1f055af431656f09ee6a09d2448e0b876125f78bb7b404fca2031c403a1541e5`, seed 20261701 |
| Host gate before each session | mean CPU at most 15 percent, at least 8,192 MiB free. The monitor is the one of `develop` at `6262c60`, with the process sampler on |

## Interruptions

| Scenario | Result |
|---|---|
| Graceful pause, requested with 20 of 64 games of segment 2 finished | The other 44 games were played and the segment was counted. Exit status 2, no discard |
| Supervisor process ended in segment 4, with 20 games finished | The match went on by itself. A resume was refused with status 1 while it was alive, and the ledger and the match were unchanged. After the match had ended, the resume committed segment 4 with `recovered: true` |
| Match stopped in segment 5, with 20 games finished | Exit status 2 and one discard. The same openings were replayed and counted as attempt 2 |

### Pause latency and deadline

| Request | Time to exit | What happened to the games |
|---|---|---|
| `pause` | 107.3 s: 106.8 s until the segment was counted and 0.5 s more to exit | all counted |
| `match_stop.py` on the log of the segment | 2.1 s | the segment was discarded and replayed |

`pause` is a soft request. It takes up to one whole segment, which was 151 to 162 s here, and it sets no upper limit if a match hangs. A hard deadline needs `match_stop.py`. Each time was measured once.

## Statistic

The check (`verify.py`) imports no tool of the repository. It takes the results from the PGNs, rebuilds the schedule from the book and the seed, and computes the LLR with its own implementation of the model.

| Segment | Attempt counted | Wins | Losses | Draws | Cumulative LLR, recomputed | Ledger |
|---|---|---|---|---|---|---|
| 1 | 1 | 15 | 22 | 27 | -0.187189237 | -0.187189237 |
| 2 | 1 | 21 | 14 | 29 | -0.023788567 | -0.023788567 |
| 3 | 1 | 23 | 14 | 27 | 0.193004513 | 0.193004513 |
| 4 | 1 | 16 | 23 | 25 | 0.003660486 | 0.003660486 |
| 5 | 2 | 19 | 18 | 27 | 0.017082375 | 0.017082375 |
| 6 | 1 | 16 | 20 | 28 | -0.094307971 | -0.094307971 |
| Total | | 110 | 111 | 163 | | |

The largest difference is 7.3e-14. No boundary reached +/-2.944, and the run ended in `CAP`. Each of the 192 openings was counted exactly twice, once with each colour.

## Counted and physically played games

| | Started | Finished | Counted |
|---|---|---|---|
| Six counted attempts | 384 | 384 | 384 |
| Segment 5, attempt 1 (discarded) | 26 | 20 | 0 |
| All attempts | 410 | 404 | 384 |

The 20 finished games of the discarded attempt scored 6 wins, 6 losses and 8 draws. With them the LLR after segment 4 would have been 0.000081. The ledger stayed at 0.003660, and the discard record holds no score. There was no illegal move, disconnect or time loss in any attempt.

The drill had no invalid segment of its own. To test that path on a real archive, one result in a copy of the log of segment 6 was changed to an illegal move and the copy was resumed at that point. The segment was quarantined with exit status 3, the LLR stayed at the value after segment 5, no match was started, and the summary did not show the score of the segment. The copy was deleted afterwards.

## Host

- Four of the five host gates passed. The first gate of session 4 failed on CPU (26.4 percent mean) and passed when it was repeated. The cause was not looked into.
- Free host memory was 9,566 to 10,684 MiB at its lowest in the gates and fell to 4,161 MiB during play. Swap in the WSL VM stayed at 0.
- The monitor belongs to a session, so the roughly 100 seconds in which the match ran without a supervisor were not sampled.
- The five segments that were not interrupted by a process end took 2.36 to 2.53 s per game, 2.44 on average. An ordinary SPRT took 2.30 (#480, another pair of engines), so the cost of segments looks like about 6 percent, from one observation.

## Not shown

- A real power loss, a full disk, a quarantine in live play, or a second interruption of the same segment. These rest on the unit tests.
- A resume while only the launcher is alive, without Cute Chess. The unit test covers it, and the file check it uses was verified on native Windows.

## Data

`2026-12-15-segmented-sprt-drill-data/` holds the run folder, the events, the gates and pressure samples of each session, both scripts and the output of the check, with `SHA256SUMS`. `arguments.json` and `launcher.out` contain local paths and are left out. The ledger keeps the hash of each `arguments.json`. The process samples name unrelated programs and stay on the host. To repeat the check: `python3 -I verify.py run BOOK`, with the opening book named above.
