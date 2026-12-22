# Launch note: `s_screlu_ob8` against `s512_base` (#563)

**Status: approved by the owner and played on 2026-12-22, verdict rejected.** The result is in section 11 of `docs/engineering/investigations/2026-12-21-vnue-v2-stage-b.md`. Everything below was written before the match and is unchanged.

## The six items of `docs/engineering/strength-testing-policy.md`

1. **New engine.** `NEW`, the first `-engine` block, is `s_screlu_ob8.nnue`. `OLD` is `s512_base.nnue`. Both run on the same jar. Cute Chess prints `Score of NEW vs OLD`, so a positive Elo favors `s_screlu_ob8`.
2. **Test.** `-sprt elo0=0 elo1=10 alpha=0.05 beta=0.05`, one candidate, LLR bounds -2.944 and +2.944.
   - H0: `s_screlu_ob8` is not stronger than `s512_base` (0 Elo).
   - H1: it is 10 Elo stronger.
3. **Cap.** `-games 10000`, and at most 8 hours. A match that ends at either is undecided. It is not extended, restarted or pooled.
4. **Identities.** Checked in the run folder on the Windows drive when the manifest was made. They are checked again before a start.

   | File | SHA-256 |
   |---|---|
   | `engine-under-test.jar`, both sides, commit `1a8822d6` | `4d7e7a8dc9e3b5d9a26b5c7e84a66f735edeab9e217847ece4c78c54aee61dda` |
   | `s_screlu_ob8.nnue`, uuid `s_screlu_ob8` | `37e38957bbe71bda1b5dd951d81e4586e2941b7b9d3189770c8071048135827d` |
   | `s512_base.nnue`, uuid `s512_base` | `177ec9ae48d26f47f094231d115a75deb4d93420ea5b5376abf186acc0ca0f07` |
   | `noob_3moves.epd`, random order, 4 plies, `-srand 2026122103` | `2011193b4854e9a8cfdc05312ca2dbaffa6ceae3abbdee20e2ead2a18a603347` |
   | `arguments.json` with local paths, not committed | `ea65e5befef8c92b3345f536564ea430e3e1f04a2706bcc976e66818876ff9da` |

   Options on both sides: `Threads=1`, `Hash=16`, `EvalType=NNUE`, `StrictNnue=true`. Only `EvalFile` differs. JVM: `--add-modules jdk.incubator.vector`, OpenJDK 21.0.10 (Zulu 21.48+17). Cute Chess 1.5.1.
5. **Unchanged constraints.** `tc=5+0.05`, concurrency 6, `-repeat`, `-recover`, `-resign movecount=5 score=400 twosided=true`, `-draw movenumber=40 movecount=8 score=10`. Host gate: at least 8,192 MiB free and a mean CPU of at most 15 percent.
6. **Prediction.**
   - Speed favors the candidate. It needs 0.88 times the time per node of `s512_base`. If a doubling of speed is worth about 60 Elo at this time control, which is an assumption, that is roughly +11 Elo.
   - Offline fit favors `s512_base`: 6.9 percent less holdout error than `s0a`, against 4.0 percent for the candidate. What that is worth in games is not known.
   - The larger offline gap is expected to weigh more. A rejection is the more likely outcome.
   - Expected games, simulated with independent games (`sprt_sim.txt` of #562, 4,000 runs per row):

   | True difference | Draw rate | Accepted | Rejected | Undecided | Mean games |
   |---:|---:|---:|---:|---:|---:|
   | -10 | 0.33 | 0.000 | 1.000 | 0.000 | 1,616 |
   | 0 | 0.33 | 0.042 | 0.895 | 0.062 | 4,149 |
   | +5 | 0.33 | 0.378 | 0.378 | 0.245 | 5,947 |
   | +10 | 0.33 | 0.899 | 0.041 | 0.061 | 4,213 |
   | +15 | 0.33 | 0.998 | 0.002 | 0.000 | 2,398 |
   | +20 | 0.33 | 1.000 | 0.000 | 0.000 | 1,629 |

   At about 1,500 games an hour the longest of these rows is 4 hours. The match plays paired openings, so the rates are approximate. In #562 the variance of the pairs was 1.085 times that of independent games, which makes both error rates somewhat larger than shown.

## Adjudication rule

`docs/engineering/investigations/2026-12-21-empyrean-candidate-qualification-data/adjudication_check.py`, SHA-256 `b45bbc589706be93a786917e53e88877c36f3b01f930f9f01450b9a0f44a82d4`, unchanged since #562, run with `--alpha 0.05`. Every adjudicated game is judged. A verdict needs the recorded LLR at 2.944 and the corrected LLR at 2.197 in the same direction. Otherwise the match is undecided.

## Reading the result

| Outcome | What may be said | What may not be said |
|---|---|---|
| +2.944 reached, corrected LLR at least +2.197 | Accepted: `s_screlu_ob8` is stronger than `s512_base` at 5+0.05, one thread, Hash 16 | That the gain is 10 Elo, that it holds at longer time controls or with more threads, or that the network is ready for release |
| -2.944 reached, corrected LLR at most -2.197 | Rejected: a gain of 10 Elo over `s512_base` is rejected | That it is weaker than `s512_base` or than Empyrean I, or that SCReLU and buckets do not help |
| A bound is reached and the corrected LLR falls short | Undecided, with both LLRs | Either verdict |
| 10,000 games or 8 hours without a bound | Undecided: no demonstrated gain | That the networks are equally strong |
| Invalid match | Nothing | Anything about strength |

The match is invalid after a crash, an illegal move, a disconnect or more than 10 losses on time. The validity checks are those of Task 6 of the candidate qualification plan, with the pins above.

## Launch command

From WSL, in the folder of the run that holds `tools/`. `VEX_LOCK` and `VEX_PWSH` are set as in `docs/engineering/host-reservation.md`, `RUN` is the WSL path of the `match` folder, and `VEX_STAGEB_DIR`, `JAVA` and `CUTECHESS` are passed on through `WSLENV`.

```bash
flock -x -w 3600 "$VEX_LOCK" python3 tools/run_with_monitor.py --out-dir "$RUN/monitor" --min-free-mib 8192 --process-top 15 -- \
  "$VEX_PWSH" -NoProfile -File "$(wslpath -w "$RUN/launch.ps1")"
```

Exit status 97 means that the host gate failed and nothing started. `launch.ps1` checks the SHA-256 of the jar and of the opening book before anything else and ends with status 2 when one differs. The preflight of `sprt.ps1` checks both networks against their digests. Without `-Prepare` the script also refuses to play when the arguments differ from `arguments.json`.

## Stop after 8 hours

The command above has no time limit of its own, so whoever starts the match also watches the time.

1. Record the start time. The limit is 8 hours after it. Until then only faults and the elapsed time are looked at, and nobody reads the interim score for a decision.
2. If the match still runs at the limit, find the PID of its own `cutechess-cli.exe`. That is the process whose command line has the `-pgnout` path of this match. A process is never stopped by its name alone.

   ```powershell
   Get-CimInstance Win32_Process -Filter "Name='cutechess-cli.exe'" |
     Where-Object { $_.CommandLine -like '*vnue2-stage-b-20261221*match.pgn*' } | Select-Object ProcessId, CommandLine
   ```
3. End that process tree with `taskkill /PID <pid> /T /F`.
4. Run `python tools/match_validation.py --log match.log --pgn match.pgn --expected-games 10000 --sprt --stop-requested`. The state is `INTERRUPTED`. A stop for the time limit is recorded as undecided, and a stop for a fault as invalid.
