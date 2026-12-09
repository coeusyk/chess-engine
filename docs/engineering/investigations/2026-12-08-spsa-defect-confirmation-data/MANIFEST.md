# Manifest of the SPSA defect confirmation data (#410, stage 2)

Run of 2026-12-08 on qualified WSL2 (threads 1), played through `tools/spsa_tune.py match --label confirm` from a worktree at develop `9007e11` (Hash 16 passed explicitly to both engines, absolute override path of PR #457). Paths in this folder are relative to the run folder. Every file below is a copy of a file of the run folder, with the changes listed under "Changes against the run folder". The files are listed with their SHA-256.

## Result

| Item | Value |
|---|---|
| Games | 100 (50 complete opening pairs, 0 abandoned, 0 unterminated, 0 time forfeits, 0 illegal moves; validation state COMPLETE_CAP, 0 quarantined, 0 skipped) |
| NEW (start, the planted defect) against OLD (production) | 18 wins, 53 losses, 29 draws |
| Score of NEW | 32.50 percent (32.5 of 100); as White 8 - 27 - 15, as Black 10 - 26 - 14 |
| Elo of NEW | -127.0 +/- 60.2 (Cute Chess, LOS 0.0 percent); 95 percent interval from the trinomial standard error of 3.83 points: -191.0 to -70.4 |
| Rule (preregistered) | the match is valid evidence and the measured deficit of start against production is at least 99.75 Elo (3.5 standard errors of 28.5 Elo) |
| Deficit against the rule | 127.0 Elo measured, 27.3 Elo above the 99.75 Elo threshold |
| Verdict, exactly as printed by `tuning_qualification.defect_confirmation_verdict` | `Verdict(passed=True, detail='defect deficit 127.0 Elo over 100 games, needs at least 99.8 (3.5 standard errors)')` (`verdict.txt`) |
| First game | 2026-12-08T16:41:20Z |
| Match finished | 2026-12-08T16:45:20Z (launcher exit 0), wrapper exit 16:45:25Z |
| Wall time | 240 s from the first game to the end of the match (4.0 min, 1,500 games per hour); 247 s for the wrapped command after the preflight (16:41:16Z to 16:45:23Z, `monitor-summary.json`). The hard stop of 0.2 h (720 s) was not reached |
| Host free memory minimum (`monitor-confirm/monitor-summary.json`) | 1,986 MiB (30 s samples of the Windows host counter, 8 samples) |
| VM available memory minimum | 6,003.2 MiB |
| Swap in use, maximum | 16 kB, no swap in or out during the match (pswpin and pswpout deltas 0) |
| Host CPU during the match | mean 51.9 percent, maximum 87.8 percent |
| Preflight of the accepted attempt | mean CPU 7.76 percent, free host RAM minimum 4,721 MiB, passed (floor 4,096 MiB) |

The match is reported as "WSL, qualified". The true size of the defect is not known from this match: the interval above is wide (about -191 to -70 Elo), so the 100 game measurement confirms that the planted defect is large and says little about its exact size.

## Setup

| Item | Value |
|---|---|
| Engine jar SHA-256 (both sides) | `02b2c2d80d38ea07bb3f2c7c1bc5d4e970f6f1bdf43ba5a7675f04cb5d659a78` (`vex.jar`, Implementation-Version 0.7.0, built with `mvn -o -pl engine-core,engine-uci -am package -DskipTests` in a worktree at develop `9007e11908d1fb4faa3da16c70cf52f4294e009a`; `new_commit` of `confirm/match.postprocess/validation_report.json`) |
| Jar not committed | the jar is a build product, its hash is recorded here and in the validation report |
| Defect (NEW side, `confirm/plus.txt`) | SHA-256 `123d8e51704a7b3ce98d36f5b047d400995a50810a3891443163c540568a42e2`: `RFP_MARGIN=80`, `LMR_LOG_DIVISOR_X100=50` (production 170) |
| Production (OLD side, `confirm/minus.txt`) | SHA-256 `7dc186b2c52a034a711573256e1b28e2d89ce5a021d146fa5f09df7a19f7441c` (the file of stage 1): `RFP_MARGIN=80`, `LMR_LOG_DIVISOR_X100=170`. Both engines echoed exactly their own file (`param_overrides_echo` in `confirm/provenance.json`) |
| Config | `config.json`, SHA-256 of the file `f0c06b191673abf6950a3ee4bd6a3d02a055ede372f4d04d3fe7047ca0941a4f`, canonical config hash `60239091b0342f5b12187a45c784800e3bdaf61f06a5925081d7582984cd2b5d` (it loads with `spsa_tune.load_config`: hash_mb 16, tc 5+0.05, concurrency 6, theta of the start 0.0 and -1.0). The radius of `LMR_LOG_DIVISOR_X100` is widened to 120 in this file only, so that 50 lies inside production 170 minus the radius. No engine default, `EvalParams` value or tuning config is changed |
| Engine options | Threads=1 and Hash=16 on both sides (`confirm/provenance.json`, `parameters.new_options` and `old_options`) |
| Time control, concurrency, openings | 5+0.05, 6, `tools/noob_3moves.epd` (SHA-256 `2011193b4854e9a8cfdc05312ca2dbaffa6ceae3abbdee20e2ead2a18a603347`, equal to stage 1, copied from the main checkout and not committed), `-repeat`, match seed 20261202 |
| Cute Chess | 1.5.1, `cutechess-cli` SHA-256 `271f9a3a526f0cbc69dd62be5ebef56d3101f5edd485179cd63e136acfc9dd43` (`confirm/provenance.json`), equal to stage 1 |
| Command | `python3 tools/run_with_monitor.py --out-dir RUN/monitor-confirm -- python3 tools/spsa_tune.py match --config RUN/config-defect.json --jar RUN/vex.jar --openings-file tools/noob_3moves.epd --run-dir RUN --label confirm --games 100 --seed 20261202 --new start --old production`, run under `flock /dev/shm/vex-coord/vex.lock` with `CUTECHESS` set to the Linux Cute Chess binary (`launch.sh`, which also holds the hard stop watcher) |
| Verdict command | `python3 -c "import sys; sys.path.insert(0, 'tools'); import tuning_qualification as tq; print(tq.defect_confirmation_verdict(tq._validate('RUN/confirm/match.log', 'RUN/confirm/match.pgn', 100, 'NEW')))"` (output in `verdict.txt`) |

The `match` subcommand writes an argument manifest (`arguments.json`) only for a null match, where the two engine groups are compared side against side, so this run has none and there is no scrubbed copy. The settings of the run are recorded in `confirm/provenance.json` and in the match log. The `match` subcommand does not write `spsa-log.jsonl` either. No file in this folder holds an absolute path.

## Attempts

1. Attempt 1 (2026-12-08T16:38Z): the monitor preflight passed (mean CPU and free host RAM within the gates), but `spsa_tune.py` stopped before any game because `cutechess-cli` was neither on `PATH` nor named by `CUTECHESS` in the launching shell (exit status 3, "NOT VALID EVIDENCE: the launcher exited with 1: error: cutechess-cli not found"). No engine started and no game was played. The binary is the one of stage 1 (same SHA-256). Files: `failed-attempts/attempt1-*`, `failed-attempts/launch-attempt1.out`, `failed-attempts/watch-attempt1.out`.
2. Attempt 2 (16:41:16Z): the accepted run with `CUTECHESS` set, all files outside `failed-attempts/`. The preflight passed at the first try, so the exit 97 retry rule was not used.

## Changes against the run folder

- `confirm/match.pgn.gz` is the PGN compressed with `gzip -9 -n`. SHA-256 of the uncompressed `confirm/match.pgn`: `b6f8ed6cb5ff65532a7b02f220b88707ad31b485c4cdd1169113993475ed06c1` (the hash the validation report records). It is 305,454 bytes uncompressed.
- Omitted from the post processing folder (large): `confirm/match.postprocess/pgn_diagnostics.jsonl` (840,606 bytes, SHA-256 `c7d6a90aa467beb00a5741dfb7b25c8bdc3f4a0da702c4ac373f4f1c9fbacfac`) and `confirm/match.postprocess/sprt_opening_stats.csv` (4,571 bytes, SHA-256 `fb39ef1ee3d54e9c69f2de0d3cc55870a384ba7d3bba32edb5b9f7dbdd1e75bc`).
- `watch.out` is the log of the hard stop watcher in `launch.sh` (first game and exit times). The hard stop was not reached.
- `launch.sh` is the launcher used for the run, copied unchanged from the scratch run folder.
- The failed attempt 1 folder `failed-attempt1/confirm` of the run folder held only the two override files written before the launcher stopped, and is not copied.

## Files and SHA-256

```
f0c06b191673abf6950a3ee4bd6a3d02a055ede372f4d04d3fe7047ca0941a4f  config.json
ddf9b1f730d483c84210c69a2a3519418168038a740a4b3aab2ab0123a0933fb  confirm/match.log
9e80c3cb6d1101d2c52e42bbae3db8b6d87594edfb692deaab74af21ce2063c6  confirm/match.pgn.gz
67d9bf73ee0e2800afff1fde35550dfb8cb81627a9fb2f3f6013a1e47cac7a90  confirm/match.postprocess/engine_summary.json
070db394876b16608baeaa4d10a95006e4aacdb21d72904bedce1825356f4973  confirm/match.postprocess/manifest.json
81450222879cb4713b6d863f7ee0105bd1fcd95f015f406df41167baa3cf56c9  confirm/match.postprocess/pgn_diagnostics_summary.json
d0266511baab0d5d5a14ccab58d65f0c4d764228e0ca00f57393ff08a7f1c7db  confirm/match.postprocess/phase_coverage.csv
b9564a7368814929080d1038370616dbff3cb68df8d82830036ccf363577dacc  confirm/match.postprocess/postprocess_status.json
fd94204922e9692afdd71b65429f08f9d58ac8050ad3863840d12eb3888757b9  confirm/match.postprocess/validation_report.json
7dc186b2c52a034a711573256e1b28e2d89ce5a021d146fa5f09df7a19f7441c  confirm/minus.txt
123d8e51704a7b3ce98d36f5b047d400995a50810a3891443163c540568a42e2  confirm/plus.txt
7f980f48672359fb19df757211f1bba8f4dd7d7f0939ab52ee28f340c7ed9166  confirm/provenance.json
273dcccfbddf001656c27a909c5efe664742291fa92d430e4ea1cd20dee16097  failed-attempts/attempt1-monitor-summary.json
d16955001bedf846300a833158b70fe2a4a5e6babbd2181d51d7ff2c10d86241  failed-attempts/attempt1-preflight.json
219758c21b017dae88cae8804a35611c89ea686636adf74bd3520b086a64bf74  failed-attempts/attempt1-pressure.jsonl
aa5cc025d0110ec621a9c182b9f6d091a49c0f1f6dcdc0e43aa30a8b8201998d  failed-attempts/launch-attempt1.out
976026bedff9bae698d4c7dd1dded991be8ce059a7d74cd14093154c23196797  failed-attempts/watch-attempt1.out
bc2d8a50f5a4325bd9779d939ab7eb728403df4d045cef45b5566186dc6f12d0  launch.out
c66fd2fcd118bb8738af713534d3e18d374ff8bb936d83d2e75e906d08bbc6d3  launch.sh
621e3a7a392225a21801c61f0685ce1683c604c6729eb16d3f903db041965e0f  monitor-confirm/monitor-summary.json
53483cb9c5d4879f4763a52c4a5a4a172e720da850e3b86bd82a4beec5cc3d2b  monitor-confirm/preflight.json
99c072267e2322b56759b6b1fa2a67e4013d7207a9fa5c1110797dcdbdf001a5  monitor-confirm/pressure.jsonl
c5f3d518a69f3fbc6059892dcc414dd03b0de0faad3a4ee6efb9a2394eb00084  verdict.txt
2d0975fd9b85cec00745790fd3b4fae64685f87d225e591af2edc9241ba49130  watch.out
```
