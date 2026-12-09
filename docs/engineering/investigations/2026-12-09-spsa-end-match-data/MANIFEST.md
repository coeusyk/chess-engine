# Manifest of the SPSA end vector match (#410, stage 4)

Run of 2026-12-09 on qualified WSL2 (threads 1), played through `tools/spsa_tune.py match --label end` from the worktree and run folder of stages 2 and 3 (tools of develop `9007e11`). It ran after the native cumulative SPRT of the same day had ended, alone on the shared lock. Paths are relative to the run folder. The SHA-256 of every file is in `SHA256SUMS` (SHA-256 of that file `1a90d6f44df17b6bfeb80dc746382ef7bc6cb93cf1e7ebd8c0c9e106145ec693`).

## Result

| Item | Value |
|---|---|
| NEW (the final vector of stage 3) | `LMR_LOG_DIVISOR_X100` 176, `RFP_MARGIN` 86 (`end/plus.txt`) |
| OLD (production) | `LMR_LOG_DIVISOR_X100` 170, `RFP_MARGIN` 80 (`end/minus.txt`) |
| Games | 400, 200 complete colour-reversed pairs, 0 abandoned, 0 unterminated, 0 time forfeits, 0 illegal moves, validation state `COMPLETE_CAP` |
| Score of NEW | 120 wins, 124 losses, 156 draws, 49.5 percent; 104 of 200 points as White, 94 of 200 as Black |
| Elo of NEW | -3.5 +/- 26.6 (Cute Chess, LOS 39.9 percent, draw ratio 39.0 percent) |
| Rule (preregistered, `tuning_qualification.planted_defect_verdict`) | recovered = confirmed deficit + end Elo must be at least half the deficit, and the end Elo must be at least -2 standard errors of 285 / sqrt(400) |
| Verdict, as printed (`verdict.txt`) | `PASS defect confirmation: defect deficit 127.0 Elo over 100 games, needs at least 99.8 (3.5 standard errors)` and `PASS end vector -3.5 Elo against production over 400 games; recovered 123.5 of 127.0 (needs 63.5, met); floor -28.5 (met)` |
| First game | 2026-12-09T17:26:41Z |
| End | wrapper exit 17:43:17Z, 16.6 min after the first game; the 0.4 h hard stop was not reached |
| Preflight | mean CPU 3.35 percent, free host RAM minimum 16,866 MiB, passed (floor 4,096 MiB) |
| Host during the match (31 samples) | mean CPU 42.4 percent, free host RAM at least 12,264 MiB, VM available at least 9,112.7 MiB, no swap |

The match is reported as "WSL, qualified".

## Setup

Match seed 20261203, 5+0.05, Threads=1, Hash 16 on both sides, concurrency 6, `tools/noob_3moves.epd` (`2011193b...3347`), jar `vex.jar` (`02b2c2d80d38...`, develop `9007e11`) on both sides, config `f0c06b19...` of stages 2 and 3. The `final` vector is read by `spsa_tune.py` from the `run_end` record of stage 3's log; nothing was edited by hand. Command (`launch-stage4.sh`):

```
flock <lock> python3 tools/run_with_monitor.py --out-dir RUN/monitor-end -- python3 tools/spsa_tune.py match \
  --config RUN/config-defect.json --jar RUN/vex.jar --openings-file tools/noob_3moves.epd --run-dir RUN \
  --label end --games 400 --seed 20261203 --new final --old production
python3 tools/tuning_qualification.py planted --confirm-log RUN/confirm/match.log --confirm-pgn RUN/confirm/match.pgn \
  --end-log RUN/end/match.log --end-pgn RUN/end/match.pgn --confirm-candidate NEW --end-candidate NEW
```

## Files

- `end/`: Cute Chess log, gzip PGN, both override files, launcher provenance, and the light post-processing outputs kept for stage 2 (engine summary, manifest, diagnostics summary, phase coverage, status, validation report).
- `monitor-end/`: host gate record, pressure samples, summary.
- `launch-stage4.sh`, `launch-stage4.out`, `watch-stage4.out`: launcher with the hard stop watcher and its output.
- `verdict.txt`: the harness output for the planted-defect rule.
