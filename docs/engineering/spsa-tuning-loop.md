# SPSA tuning loop (#410, Vertex #402)

Script: `tools/spsa_tune.py`. Tests: `tools/tests/test_spsa_tune.py`, with the match double `tools/tests/sim_cutechess.py`. Status: implemented and tested offline against simulated matches only. No real game has been played with it, so it is not qualified for tuning. Qualification needs the null match and the planted-defect run of #410, each approved separately (section 6).

## 1. Why SPSA and which settings

The choice rests on `docs/engineering/investigations/2026-12-07-tuning-optimizer-comparison.md` (#443). Both averaging estimators in that comparison recovered most of the assumed headroom with at most 4 percent of runs ending below the start, while the update rule of `tools/clop_tune.ps1` ended below the start in 43 to 79 percent of runs. SPSA was nominally ahead by 0.1 to 3.3 Elo, which the note itself treats as inside the effect of its settings grid. The decision for SPSA was taken by the owner on that basis, and no further comparison is planned.

Defaults are the settings of that comparison, fixed before any run of this loop and not searched again: `a = 0.002`, `c = 0.5`, `alpha = 0.602`, `gamma = 0.101`, `A = 0.1 * iterations`, final vector is the mean of the iterates after the first 80 percent. Two things differ from the simulated model.

- The comparison played the plus vector and the minus vector against production, 32 or 64 games each. This loop plays the plus vector against the minus vector in one match of `games_per_iteration` games, so the measured Elo difference has about half the variance for the same number of games. The step size `a` was not retuned for that.
- The `c = 0.5` value was the maximum of the comparison grid, and the response of a real parameter is unlikely to be the idealised quadratic of the model. The qualification runs measure what these settings do on the real engine. The simulated recovery in section 5 does not.

The old method, the update rule of `tools/clop_tune.ps1`, is unqualified and unsuitable for tuning. Its header says so and the script refuses to run without `-AcknowledgeUnqualified`, which exists only for the ingestion check of #423. It stays in the repository as history.

## 2. How a run works

One iteration is one fixed-count match of `tools/fixed_count_match.py` with the same engine jar on both sides. The plus side (NEW) and the minus side (OLD) differ only in their `--param-overrides` file. The match uses `-repeat`, so each opening is played twice with the colours reversed, and the opening seed is a function of the run seed and the iteration number. The launcher validates the match through `tools/match_validation.py`, and the loop validates it again independently and requires every opening pair to be complete. The measured Elo of the plus side is converted with the floored formula of the comparison, and theta moves by `a_k * elo / separation`, where the separation is the difference of the integer values actually applied (in units of the parameter radius).

A config file lists the tuned parameters as `name`, `production` and `radius`, plus `seed`, `budget_games` and `games_per_iteration` (and optionally `start`, which holds the planted defect, and any of the SPSA settings, `tc` and `concurrency`). Parameters are integers, so theta in [-1, 1] maps to `production +/- radius` and is rounded. Unknown config keys are refused.

## 3. The required properties and where each is enforced

- Fail-closed parameter application. The launcher (`fixed_count_match.verify_param_overrides`) starts each side's exact engine command, taken from the Cute Chess argument array, with the side's override file, and sends only `uci` and `quit`. It refuses the match unless the engine exits 0, prints `param-overrides applied: {...}` with a map equal to the file, and prints no `WARNING ... has no effect` line. An engine that rejects a key exits 2, an engine without the option prints no echo, and `CONTEMPT_VALUE`, which the engine accepts and ignores under UCI, is refused both by this check and by the config. The check runs before any game, and the launcher hashes the files again after the run. Tests: `LauncherParameterFiles`, and `test_a_crash_a_short_log_and_an_engine_that_ignores_the_file_each_discard_or_refuse`. A perturbation whose plus and minus values round to the same integer stops the run before any game (`test_a_perturbation_that_rounds_to_nothing_stops_the_run_before_any_game`), and the config refuses a radius below 4 so that this stays rare.
- Reproducible. The perturbation of iteration k is drawn from a generator seeded with the run seed and k, and the match seed is a function of the same two numbers, so no random state needs saving. The log `spsa-log.jsonl` (append-only, one fsynced line per record, sequence numbers checked on every read) holds for every iteration the theta before and after, delta, `a_k`, `c_k`, both integer vectors, the match seed, the plus side's wins, losses and draws, the Elo difference, the number of time forfeits and the archived files. The first record holds the config, the SHA-256 of the engine jar, of the opening book and of the config. Paths in the log are names or run-directory relative; no absolute path is written. Test: `test_a_run_is_reproducible_and_the_log_has_everything_the_issue_asks_for`.
- Paired openings. See section 2. The loop refuses an iteration whose match does not have `games / 2` complete opening pairs and no orphan opening.
- Exact budget accounting. `budget_games` is a hard cap, and the log always satisfies `counted + discarded + unspent = budget`. An iteration is charged in full when it starts. It is counted as a result only if its match is complete and normal. Anything else is a discard: it stays charged, adds nothing to the counts, leaves theta unchanged and stops the run. A discard covers a launcher failure, a crash, an incomplete log, an abandoned, disconnected or unterminated game, an overrun and an interruption before the result was written. A game lost on time is a finished game under `tools/match_validation.py` and is counted as a result; each iteration records its number of time forfeits and `summary` totals them, so the policy stays visible. The budget buys `budget_games // games_per_iteration` iterations, and the remainder is reported as unspent. A discard therefore uses up one iteration of the budget, and a run that suffered one ends with `complete: false` and one iteration fewer. Tests: `test_the_budget_is_hard_and_every_game_is_accounted_for` and `test_an_invalid_match_is_charged_never_counted_and_stops_the_run`.
- Resume without double counting. `--resume` rebuilds all state from the log, refuses a log that does not match the config, jar and book hashes, turns an iteration that started and never ended into a discard (charged, reason `interrupted`), and replays that iteration with the same vectors and seeds in a new folder (`iter-0004-attempt-2`), so the evidence of the discarded attempt is kept. A finished run resumes to a no-op, and a second process cannot hold the same log. Tests: `test_resume_replays_the_discarded_iteration_with_the_same_seeds_and_double_counts_nothing`, `test_an_interruption_between_start_and_end_becomes_a_discard_on_resume` and `test_a_finished_run_resumes_to_a_no_op`.

## 4. Commands

```
python3 tools/spsa_tune.py run --config CONFIG --jar JAR --openings-file tools/noob_3moves.epd --run-dir RUN [--resume]
python3 tools/spsa_tune.py match --config CONFIG --jar JAR --openings-file tools/noob_3moves.epd --run-dir RUN \
    --label LABEL --games N --seed S --new production|start|final --old production|start|final
python3 tools/spsa_tune.py summary --run-dir RUN
```

`match` plays one archived match between two vectors through the same parameter files, echo check, openings and colours as the loop, and refuses to overwrite a label. With the same vector on both sides it is the null match: both sides get the very same override file, and the launcher first prepares its argument manifest without playing (`--prepare-only`). The two engine groups of that manifest are compared with `tuning_qualification.engine_args_differences`, and the match then runs against the very same manifest (`--expected-argument-manifest-path`). Together with the equal jar hash, the equal parameter file hash and the two identical echo records in the provenance, this is the evidence that nothing was applied to one side only. The evidence matches (`match`) keep the light PGN pass of the launcher, and the iterations of `run` skip it. `final` is the final vector of the run's `run_end` record. The environment is the one of the other match tools (`CUTECHESS`, `JAVA`).

## 5. What was tested offline

`tools/tests/test_spsa_tune.py` runs 34 tests (35 with the optional real-engine test) with no engine and no Cute Chess. The simulated match writes a Cute Chess style log and PGN that `match_validation.py` accepts.

- Twenty seeds (1 to 20), fixed before the run, drive the loop on a simulated model with a 190 Elo defect on one parameter and a 2,000 game budget. Each of them recovers at least half of the defect in the model's true Elo. This shows the update rule, scaling and bookkeeping work on a surface where the answer is known. It says nothing about the real engine.
- `OfflineQualification` runs the #437 acceptance rules on simulated matches of the pre-registered sizes: a 1,000 game null match through the loop's own path, then a 100 game confirmation, the loop on 2,000 games (31 iterations of 64, 1,984 games counted) and a 400 game end match. The harness has no simulated mode of its own (it reads finished logs), so these runs feed it generated logs. Passing shows the plumbing and the rules fit together. It does not qualify the loop.
- The null criterion (within 2.6 points of 50 percent over 1,000 games) is two standard errors, so a correct loop fails it in about 5 percent of runs. A single failed null match is therefore a reason to look, not proof of a defect.

## 6. Prepared qualification runs (not launched)

None of these has been started. Each stage needs its own owner approval, runs alone on the host (no other match, native or WSL, at the same time), and starts only after the host gate: mean CPU at most 15 percent over 30 s, free host memory at least the match floor of the launcher, no swap. WSL2 threads=1 under the controls of `docs/engineering/investigations/2026-11-24-wsl2-operational-qualification.md` is allowed for a fixed-count run, and its result is recorded as "WSL, qualified". Time control 5+0.05, concurrency 6, Threads=1, Hash default, Classical.

Basis of the time estimates: the 1,000 game A/A of the WSL2 qualification at 5+0.05 took 2,352.5 s (1,530 games per hour), and its 4,000 game run 1,811 games per hour. The estimates use 1,500 games per hour. The per-iteration cost of the echo check and of starting Cute Chess has not been measured on the real engine and is assumed to be at most 30 s. The measured and assumed parts are separated in the table.

Monitoring is required and is not provided by `spsa_tune.py`. The qualified WSL2 setup asks for host pressure sampling and the minimum of free host memory recorded with each result (the 1,000 game A/A of the qualification dipped to 1,908 MiB). The loop runs about 31 matches back to back with only the start gate in force, so each stage needs sampling around it and the host memory minimum has to be written next to the stage's result.

There is no `tools/run_with_monitor.py` in the repository. The monitors that exist are per-run copies kept in the untracked `tools/output/` folders of past SPRTs (for example the one of the #267 run). They do take 30 one-second preflight samples, apply the gate of 15 percent mean CPU and 4,096 MiB free host RAM, sample the host every 30 s during the run (free host RAM, VM available memory, swap, load) and write the minimum free RAM and maximum swap into a summary. What they lack for this loop is generality: each one is hard-wired to launch `sprt.ps1` on native Windows with a fixed jar pair, seed and argument manifest, so none of them can wrap `spsa_tune.py run` or `spsa_tune.py match`. The missing piece is a generic wrapper that takes an arbitrary command, runs the preflight, samples while the command runs and writes the minimum free memory and pressure into a summary next to the stage's output. Nothing was built here. Until such a wrapper is chosen and the host memory floor for the loop is agreed, the commands are prepared and not ready to run.

Before the planted-defect stages, the owner fixes the tuned parameters (`production` values copied from the engine defaults at the jar's commit, never from `tools/clop_params.json`), their radii, and the planted defect in `start`. The defect has to be a true loss clearly above 100 Elo. The confirmation threshold is a measured deficit of 99.75 Elo over 100 games, so a true 100 Elo defect passes it only about half of the time. A defect of about 150 Elo or more is advisable, and its size has to be learned from a probe that is itself a match and needs its own approval.

| Stage | Command (shared flags omitted) | Games | Expected wall | Stop at |
|---|---|---|---|---|
| 1. Null match | `match --label null --games 1000 --seed 20261201 --new production --old production` | 1,000 | 0.65 to 0.7 h (measured basis) | 1.0 h |
| 2. Defect confirmation | `match --label confirm --games 100 --seed 20261202 --new start --old production` | 100 | about 0.1 h | 0.2 h |
| 3. Loop from the defect | `run`, config with `budget_games` 2000, `games_per_iteration` 64, `start` set | 1,984 counted (31 iterations), 2,000 cap | about 1.3 h of play plus up to 0.26 h of per-iteration overhead (assumed) | 2.4 h |
| 4. End vector against production | `match --label end --games 400 --seed 20261203 --new final --old production` | 400 | about 0.27 h | 0.4 h |

Total: 3,484 games expected and 3,500 at most (the cap of #410), about 2.5 h of expected wall time and a hard stop at 4 h for all stages together.

Verdicts, each through the #437 harness:

```
python3 tools/tuning_qualification.py null --log RUN/null/match.log --pgn RUN/null/match.pgn --candidate NEW
python3 tools/tuning_qualification.py planted --confirm-log RUN/confirm/match.log --confirm-pgn RUN/confirm/match.pgn \
    --end-log RUN/end/match.log --end-pgn RUN/end/match.pgn --confirm-candidate NEW --end-candidate NEW
```

Stopping rules:

- Stage 1 fails (score outside 50 +/- 2.6 points) or is not valid evidence: stop. Nothing proceeds until the cause is understood, and the budget is not raised. A single marginal failure is the expected 5 percent case, so the first step is to check the archive for an asymmetry (parameter files, colours, echo records) before any repeat.
- Stage 2 shows a deficit below 99.75 Elo: stop. The defect is too small to plant, and stage 3 is not run.
- Stage 3 ends in a discard (exit status 3): stop and read the discard reason before any `--resume`. A resumed run has one iteration fewer, and a second discard in the same run is a reason to stop and investigate.
- Stage 4 is judged only by the harness (at least half the defect recovered and an end vector within 28 Elo of equal or better). If it fails, the failure is written up and the issue stays open, per its third criterion.

The assumed overhead and the 1,500 games per hour are to be replaced by the figures of stage 1 once it has run, since the later wall times are estimates.

## 7. Known limits

- The loop has not played a real game. The echo check is tested against a double of the engine's output in the default suite. One extra test (`VEX_ENGINE_JAR` set to a built engine-uci jar) runs it against the real engine and was run once against a develop build at `72bfd58`: a valid file echoed exactly, an unknown key and an out-of-range value exited with 2, and `CONTEMPT_VALUE` produced the ignored-parameter warning. No search was run, only startup with `uci` and `quit`.
- The argument manifest and provenance files of `tools/fixed_count_match.py` (executable, arguments, jar paths) carry absolute paths of the run, as they did before this change. They sit in the run's archive folders and not in `spsa-log.jsonl`, and they are not rewritten here.
- Windows needs `msvcrt` for the log lock and has not been exercised.
- A wall-clock limit per iteration is not imposed by the loop. Cute Chess time controls bound each game, and the launcher's stop file (`<log>.stop`, `tools/match_stop.py`) stops a running match, which is then an interrupted match and a discard.
- Settings were taken from a simulation of a different measurement scheme (section 1) and have not been checked against a real response surface.
