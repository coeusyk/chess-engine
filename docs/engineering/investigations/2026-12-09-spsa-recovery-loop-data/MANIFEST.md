# Manifest of the SPSA recovery loop data (#410, stage 3)

Run of 2026-12-09 on qualified WSL2 (threads 1), played by `tools/spsa_tune.py run` from the worktree of stage 2 (tools of develop `9007e11`, same run folder, jar, config and opening book as stage 2). Paths in this folder are relative to the run folder. `preflight-1/arguments.json` is not kept because it holds absolute paths; the range preflight's own provenance and its two override files are kept. The SHA-256 of every file here is in `SHA256SUMS` (166 files, SHA-256 of `SHA256SUMS` itself `f801b98d1e0d7f6cd4ed863ea9e1fef4ccf5181f221b2c72da3641fde1bd298c`). PGNs are gzip-compressed without a timestamp (`gzip -n`).

## Result

| Item | Value |
|---|---|
| Outcome | `run_end` with `complete: true`, launcher wrapper exit 0 |
| Iterations | 31 of 31, each 64 games (32 complete colour-reversed opening pairs) |
| Games | 1,984 counted, 0 discarded, 16 unspent of the 2,000 cap; 1,984 games in the PGNs |
| Time forfeits, illegal moves | 0 and 0 in every iteration |
| Final vector (mean of the iterates after the first 80 percent) | `LMR_LOG_DIVISOR_X100` 176, `RFP_MARGIN` 86 (final theta 0.0496 and 0.2904) |
| Start | `LMR_LOG_DIVISOR_X100` 50 (the planted defect), `RFP_MARGIN` 80 |
| Production | `LMR_LOG_DIVISOR_X100` 170, `RFP_MARGIN` 80 |
| First game | 2026-12-09T15:38:24Z |
| End of the loop | 2026-12-09T17:02:12Z (`run_end`); wrapper exit 17:02:16Z |
| Wall time | 83.8 min from the first game; the 2.4 h hard stop was not reached |
| Host free memory minimum (`monitor-loop/monitor-summary.json`, 156 samples) | 6,742 MiB |
| VM available memory minimum | 9,083.2 MiB |
| Swap | 0 kB in use at every sample, pswpin and pswpout deltas 0 |
| Host CPU during the loop | mean 42.2 percent, maximum 93.3 percent |
| Preflight | mean CPU 2.12 percent, free host RAM minimum 11,501 MiB, passed (floor 4,096 MiB) |

This stage records a complete run of the loop on real games. It does not judge recovery. Under #410 recovery is judged by stage 4 only: a fresh 400 game match of the final vector against production.

## Setup

| Item | Value |
|---|---|
| Config (`config.json`) | SHA-256 `f0c06b191673abf6950a3ee4bd6a3d02a055ede372f4d04d3fe7047ca0941a4f`, byte-identical to stage 2; config hash in the log `60239091b034...` |
| Parameters | `RFP_MARGIN` production 80, radius 20; `LMR_LOG_DIVISOR_X100` production 170, radius 120 (widened in the qualification config only); `start` `LMR_LOG_DIVISOR_X100` 50 |
| SPSA settings | defaults: a 0.002, c 0.5, alpha 0.602, gamma 0.101, A = 0.1 x 31, tail fraction 0.2; seed 410 |
| Budget | 2,000 games, 64 per iteration, at most 1 time forfeit per iteration |
| Match | 5+0.05, Threads=1, Hash 16 on both sides, concurrency 6, `tools/noob_3moves.epd` (`2011193b...3347`) |
| Jar | `vex.jar`, SHA-256 `02b2c2d80d38ea07bb3f2c7c1bc5d4e970f6f1bdf43ba5a7675f04cb5d659a78` (develop `9007e11`), one copy for both sides |
| Lock and monitor | `flock` on the shared coordination lock, `tools/run_with_monitor.py` around the loop, 30 s samples |
| Hard stop | `launch-stage3.sh`: 8,640 s after the first game, the stop file of the newest iteration log every 10 s |
| Cute Chess | 1.5.1, the binary of stages 1 and 2 (`271f9a3a...dd43`) |

## Iterations

Plus and minus are the integer values actually applied (LMR, RFP). W-L-D is for the plus side. Theta is (RFP, LMR) in units of the radius around production.

| k | plus | minus | W-L-D | Elo diff | theta after |
|---|---|---|---|---|---|
| 1 | 50, 90 | 110, 70 | 19-25-20 | -32.7 | -0.028, -0.944 |
| 2 | 113, 70 | 50, 89 | 28-18-18 | +54.7 | -0.071, -0.866 |
| 3 | 50, 70 | 120, 88 | 10-24-30 | -77.2 | -0.013, -0.777 |
| 4 | 129, 88 | 50, 71 | 30-13-21 | +94.6 | +0.055, -0.688 |
| 5 | 138, 90 | 50, 73 | 28-16-20 | +65.9 | +0.099, -0.637 |
| 6 | 50, 74 | 144, 90 | 15-36-13 | -118.4 | +0.177, -0.557 |
| 7 | 54, 75 | 152, 92 | 19-31-14 | -65.9 | +0.216, -0.517 |
| 8 | 59, 76 | 157, 92 | 11-32-21 | -118.4 | +0.285, -0.449 |
| 9 | 68, 94 | 164, 78 | 14-26-24 | -65.9 | +0.249, -0.413 |
| 10 | 168, 93 | 73, 77 | 28-17-19 | +60.3 | +0.281, -0.380 |
| 11 | 171, 78 | 77, 93 | 29-15-20 | +77.2 | +0.239, -0.340 |
| 12 | 83, 77 | 176, 93 | 17-25-22 | -43.7 | +0.260, -0.318 |
| 13 | 86, 77 | 178, 93 | 14-28-22 | -77.2 | +0.296, -0.280 |
| 14 | 90, 94 | 182, 78 | 18-28-18 | -54.7 | +0.272, -0.254 |
| 15 | 94, 78 | 185, 93 | 16-24-24 | -43.7 | +0.292, -0.234 |
| 16 | 97, 78 | 187, 93 | 14-28-22 | -77.2 | +0.327, -0.199 |
| 17 | 101, 79 | 191, 94 | 17-22-25 | -27.2 | +0.339, -0.187 |
| 18 | 192, 79 | 103, 94 | 30-14-20 | +88.7 | +0.301, -0.149 |
| 19 | 197, 93 | 108, 79 | 28-15-21 | +71.6 | +0.333, -0.119 |
| 20 | 200, 94 | 111, 79 | 22-9-33 | +71.6 | +0.362, -0.090 |
| 21 | 115, 95 | 203, 80 | 15-28-21 | -71.6 | +0.333, -0.061 |
| 22 | 207, 79 | 119, 94 | 24-16-24 | +43.7 | +0.317, -0.044 |
| 23 | 208, 79 | 121, 94 | 25-15-24 | +54.7 | +0.296, -0.023 |
| 24 | 124, 93 | 211, 79 | 22-20-22 | +10.9 | +0.301, -0.027 |
| 25 | 210, 93 | 123, 79 | 24-15-25 | +49.2 | +0.319, -0.009 |
| 26 | 126, 94 | 212, 79 | 16-29-19 | -71.6 | +0.294, +0.017 |
| 27 | 129, 93 | 215, 79 | 12-23-29 | -60.3 | +0.272, +0.039 |
| 28 | 218, 93 | 132, 78 | 24-14-26 | +54.7 | +0.291, +0.058 |
| 29 | 220, 93 | 134, 79 | 19-15-30 | +21.7 | +0.298, +0.066 |
| 30 | 220, 79 | 135, 93 | 28-17-19 | +60.3 | +0.277, +0.086 |
| 31 | 138, 78 | 223, 93 | 21-23-20 | -10.9 | +0.281, +0.090 |

## Files

- `config.json`: the qualification config of stages 2 to 4.
- `spsa-log.jsonl`: the append-only loop log (`run_start`, 31 `iteration_start` and `iteration_end` records, `run_end`), SHA-256 `284a7a46ff9e916da69e7aaadc8c6994c202399d505b32fd1e0c99709aa753e7`.
- `iter-NNNN-attempt-1/`: per iteration the Cute Chess log, the gzip PGN, both override files and the launcher provenance.
- `preflight-1/`: the range preflight (every lower bound on one side, every upper bound on the other).
- `monitor-loop/`: host gate record, 30 s pressure samples and the summary.
- `launch-stage3.sh`, `launch-stage3.out`, `watch-stage3.out`: the launcher with the hard stop watcher and its output.
