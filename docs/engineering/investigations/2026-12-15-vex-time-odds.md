# Vex 0.8.1 on a tenth of its clock (played 2026-12-17)

The published Vex 0.8.1 played 400 games against itself, at 6+0.06 against 60+0.6. The short-clock side scored 8.6 percent, a loss of **410 Elo** (95 percent interval 370 to 459). Averaged over the range, that is about 123 Elo for each halving of the clock.

The match is valid under the rules fixed before the first game, and the owner accepted it as complete. The protocol is `docs/superpowers/plans/2026-12-15-vex-time-odds-match.md`. The data is in `2026-12-15-vex-time-odds-data/`.

## Result

| | Value |
|---|---|
| Short side (6+0.06): wins / draws / losses | 6 / 57 / 337 |
| Score | 0.08625 |
| Pair scores 0, 0.25, 0.5, 0.75, 1 | 140, 52, 7, 1, 0 |
| Elo, short minus long | -410.0 (-459.1 to -370.3) |

The interval uses the variance between the 200 opening pairs and a normal approximation. At so one-sided a score the Elo scale is steep, so the interval is wider on the side of the larger loss.

| Doublings counted by | Ratio | Doublings | Average loss per doubling |
|---|---|---|---|
| Nominal clock | 10.00 | 3.32 | 123.4 (111.5 to 138.2) |
| Measured time per move | 10.12 | 3.34 | 122.8 (110.9 to 137.5) |
| Reported nodes per search | 9.86 | 3.30 | 124.2 (112.2 to 139.1) |

| Per searched move | Short side | Long side |
|---|---|---|
| Moves searched | 24,147 | 24,850 |
| Time | 0.1429 s | 1.4462 s |
| Depth | 11.84 | 15.29 |
| Reported nodes (quiescence left out) | 58,178 | 573,519 |
| Reported nodes per second | 408,285 | 396,661 |
| Time outside the search | 0.4 ms | 0.3 ms |

Moves played without a search carry no time and are left out of these figures. There were 676 of them.

## Validity

| Rule | Observed |
|---|---|
| 400 games, every opening twice with colours reversed | `COMPLETE_CAP`, 200 complete pairs |
| Clock tags match the engines | all games |
| No illegal move, disconnect or adjudication | none |
| At most 4 time losses | 0 |
| Free host memory at least 2,048 MiB | lowest 6,808 MiB |
| Finished within 3.5 hours | 1 h 51 min |

Free memory fell below the 8,192 MiB caveat line in 5 of the 201 samples. Host CPU averaged 47.3 percent, with a peak of 85.1.

The planned sensitivity analysis without the first 12 games gives -404.2 (-453.2 to -364.5). No pair had a time loss, so the other planned analysis equals the main result.

## Other load on the host

The protocol asked for a host without other heavy work. Two things departed from that, and neither broke a validity rule.

**A desktop application.** A separate Java application stayed open for the whole match, as an approved condition. It used 0.73 cores on average. It was almost idle until 05:42 UTC and then used more than half a core in all but a few minutes, with a peak of 1.70.

**Another development session.** Single-threaded search probes, a short Stockfish run and three Maven test runs took place in WSL from 05:12 to 05:36 UTC. The session did not know about the match. This was not planned. The lowest free memory falls in this window.

The engines kept their CPU time. They used 5.96 cores on average, and no full minute before the last games ended was below 5.86. Depth and time in the first 60 plies also stayed close:

| Games | Count | Depth, short / long | Time per move, short / long |
|---|---|---|---|
| Finished before 05:12 | 34 | 12.02 / 16.09 | 0.180 / 1.940 s |
| Overlapping the other session | 96 | 12.02 / 16.11 | 0.180 / 1.949 s |
| Started after it | 270 | 11.84 / 15.96 | 0.180 / 1.952 s |

Without the games that overlapped the other session, 152 complete pairs remain and give -404.4 (-462.3 to -359.1). This check was added after the event was reported and is not part of the protocol.

Both sides ran under the same load. Reported speed was about 20 percent lower than in the two-game smoke pair, which ran with far fewer engines at once. The match cannot say how much of that came from its own six games and how much from the other work.

## The analysis script was corrected before the match

The smoke pair first failed its check on time per move. The script reported a ratio of 4.41, and the accepted range is 8 to 15.

Cute Chess writes no comment for a move that Vex plays without a search. The script found the side to move by counting comments, so each such move swapped the two sides for the rest of that game. The smoke pair had three. One sign of the defect was that the short side appeared to use 187 percent of its clock without losing on time.

The script now counts the moves themselves. A regression check covers a missing comment by either colour, with either colour moving first. It also requires the preserved smoke games to give one timed move per search in the engine logs. The check failed on the old parser and passes on the new one. The smoke games were analysed again without being replayed. The ratio became 9.95, with 120 and 124 moves against the same numbers of logged searches, and every original criterion passed.

This was a fault in reading the games. The games, the clocks and the validity rules did not change. The correction affects time per move and depth per side, and the figures derived from them. The score, the Elo estimate and the count of time losses never used the faulty code. In the match, the corrected move counts equal the logged searches on both sides.

Both versions of the script and both smoke results are kept with the data.

## What this establishes

- On this host, in self-play at these settings, Vex 0.8.1 loses between about 370 and 459 Elo when its clock is cut to a tenth.
- The average over the range is about 123 Elo per doubling. The three ways of counting doublings agree within 2 Elo.
- The loss is far above 10 Elo.

## What stays open

- **The local slope.** One match gives one average. The gain from a doubling usually shrinks as time grows, so the loss near 6+0.06 is probably above 123 and the loss near 60+0.6 below it. This match did not measure either. Pricing a small speedup with the average assumes a straight line.
- **Other opponents.** Self-play usually exaggerates differences, so the same cut against other engines may cost less.
- **Causes.** Search time cannot be separated here from table pressure at Hash 64 or from JVM effects.
- **Other conditions.** Hash size, thread count, clocks outside this range and other hosts were not tested. The result is not a general measure of how efficiently Vex uses computation.

## Data

`python3 -B reproduce.py` in the data folder rebuilds the statistics from committed files. It checks the hashes and reruns the unchanged analysis script on the match and the smoke pair. The output must equal the committed results. It also repeats the failed smoke result with the original script, and prints the exclusion added after the match and the split by period. The share of the work in earlier iterations, which the addendum on outside methods uses, is printed as well. The opening book and two helper modules are read from `tools/`, at the versions used for the run.

`SHA256SUMS` covers the copied files. `result.json` is the output of the corrected script, `pressure.jsonl` has the host samples every 30 seconds, and `contention.csv` has the samples once a minute, where `javaw` is that desktop application and `java` the engines. `records.zip` holds the Cute Chess logs and the engine time records of both runs. `time_odds.py` is a copy for reading, because launching needs the local run folder `time-odds-20261215`.

Left out are the file with the largest processes on the host and the argument manifests, which contain local paths. The argument array is printed in the protocol, and its hash is in `provenance.json`.
