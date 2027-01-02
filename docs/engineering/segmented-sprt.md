# Segmented SPRT (#403)

Script: `tools/segmented_sprt.py`. Tests: `tools/tests/test_segmented_sprt.py`, with the match double `tools/tests/sim_cutechess.py`. Plan: `docs/superpowers/plans/2026-12-15-segmented-sprt-supervisor.md`. Assessment: `docs/engineering/investigations/2026-12-15-resumable-sprt-feasibility.md`, with its correction of the same day.

Status: the native interruption drill passed on 2026-12-15 (`docs/engineering/investigations/2026-12-15-segmented-sprt-drill.md`), and `CLAUDE.md` section 6 allows the supervisor as an option beside the ordinary SPRT. It is limited to native Windows, bounds [0, 5], 64-game segments and a cap of at most 10,000 games, and each campaign needs its own approval. The script does not enforce these limits, so the preregistration has to. The preregistration of such a run names the supervisor, the schedule hash, the segment size and the time-loss limit before the first game. A running ordinary SPRT is never converted.

## 1. What it does

An SPRT is played as a fixed sequence of short matches called segments. The default segment is 32 opening pairs (64 games), and the default cap is 10,000 games, which is 156 segments of 64 games and one of 16. Cute Chess 1.5.1 has no resume, so the supervisor stops between matches, where nothing is in flight, and continues from a ledger.

- `prepare` orders the opening book once with the run seed into `schedule.epd` and writes `manifest.json`. Each segment plays its own slice of that schedule, written to `openings.epd` in the attempt folder and played with the existing `--opening-order sequential`. Every opening pair is therefore played once.
- `run` plays segment after segment through the unchanged `tools/fixed_count_match.py`. A segment is counted only after its archive has been validated, by one fsynced line in `ledger.jsonl`. The ledger is the only state.
- The statistic is the Cute Chess LLR of `tools/release-sprt-analyze.py` evaluated on the summed counts of the committed segments. The bounds are inclusive. A bound beats the cap.

`prepare` needs `--new-option EvalType=Classical --old-option EvalType=Classical`. Every campaign is registered, so it names its evaluators, and a segmented run cannot play a network yet: the preflight checks a network through `EvalFile`, and `prepare` refuses options that name a local file.

The defaults are elo0 0, elo1 5, alpha and beta 0.05 (bounds +/-2.9444), 5+0.05, concurrency 6, Hash 16 and Threads 1. Everything given to `prepare` is fixed from then on and recorded in the manifest, together with the SHA-256 of both jars, the optional parameter files, the book, the schedule, the Cute Chess executable, the Java version line, the argument array (with every local path replaced by a placeholder) and each tool the run depends on. A session whose files differ from the manifest is refused, and the message names every item that changed.

`prepare` requires `--max-time-losses N`, the limit for the whole run from its preregistration. There is no default. The SPRTs and screens of Phase 24 registered no time loss (0), and the SPSA loop allowed one per iteration.

## 2. What may be claimed

State these limits next to any number from a segmented run. Do not write "statistically equivalent" without them.

| Situation | What holds |
|---|---|
| Same counts | The LLR is the function Cute Chess 1.5.1 evaluates (trinomial, Jeffreys +0.5, estimated draw Elo). It matches the printed value to its two decimals on the archived runs |
| Checking every 64 games and not every game | Simulated only: true Elo 0 and +5, bounds [0, 5], cap 10,000, independent pairs drawn from the #475 distribution, 2,000 trials per cell. Wrong decisions were about 0.02 in both cases, against a nominal 0.05. Other bounds, caps or draw rates are not covered |
| Pause at a segment boundary | Adds no selection, because the segment in flight is finished and counted. Holds while segments are independent and the run is later continued |
| Abrupt interruption, discard, replay | Not exactly unbiased. The expected committed total shifts by -Cov(score, duration) / E[duration] per interruption, estimated at 0.004 score points and 0.0002 LLR on the #475 data (`length_bias.py`) |
| Quarantined segment | Not in the statistic. A replay is valid only when the cause lies outside both engines. If the engines caused it, the run is invalid and is not read, because replaying would hide a defect that may depend on the opening |
| Paused and never continued | Not a result. It is reported as `INTERRUPTED` with its counts and LLR |
| Host conditions | Not modelled. Sessions on different days can differ in load and memory. Counts are reported per session so that a difference is visible |
| Test conditions | Not identical to one long match. Engine JVMs restart with every segment, so more games start on a cold JIT. This affects both sides, but its effect on a given candidate is not measured. A segmented run is never pooled with an ordinary one |

Expect a lower game rate. #480 took 2.57 s per game in its 64-game tuning matches on WSL2 and 2.30 s per game in its 10,000-game SPRT on native Windows. The 12 percent gap mixes the platform with the cost of segments, so the drill has to measure the cost on one platform.

## 3. Commands

Every command takes `--run-dir`.

| Command | Effect |
|---|---|
| `prepare` | Needs `--new`, `--old`, `--openings-file`, `--seed` and `--max-time-losses`. Writes the schedule, the manifest and the first ledger record. Never overwrites a prepared folder. Plays nothing |
| `run [--resume]` | Plays segments until a bound or the cap is reached, a pause is requested, a segment is stopped from outside, or a segment is quarantined. Takes the same `--new`, `--old` and `--openings-file` files again, because the manifest holds names and hashes and no path. `--resume` is needed once the ledger holds a session |
| `pause` | Creates `PAUSE`. The segment in play is finished and counted, then the run stops with status 2 |
| `resolve (--replay \| --invalid) --reason TEXT` | Records the decision on an open quarantine |
| `abandon --reason TEXT` | Ends a run that will not be continued. It is reported as `INTERRUPTED` and cannot be resumed |
| `summary` | Prints and writes `summary.json` |

Exit status of `run`: 0 decided (or already ended), 2 paused or stopped, 3 halted on a quarantined segment, 1 refused. A decision at a boundary wins over a pending pause, so a `PAUSE` requested during the segment that reaches a bound does not pause the run.

## 4. Running a session

Each session goes through `tools/run_with_monitor.py` with its own `--out-dir`, because a reused one overwrites `preflight.json`, and with the match memory floor of 8,192 MiB.

`pause` is a soft request and not a deadline. The segment in play is finished first, which takes up to one whole segment (about 160 s for 64 games at 5+0.05 and concurrency 6), and nothing limits the wait if a match hangs. `launch.sh` therefore needs two steps at the end of its window:

1. At the planned end, call `pause`. All games played so far are counted.
2. If the supervisor still runs after a grace time of at least two segments, call `match_stop.py` on the log of the segment in play. In the drill this ended the session in about 2 s. The segment is discarded and replayed on the next resume. A second interruption of the same segment is quarantined.

A hard deadline that must not be passed is the end of step 2, so the pause has to be requested earlier by the grace time.

A native run keeps today's layout. `launch.sh` and `run_with_monitor.py` run under WSL, and the command they wrap is the Windows Python running `segmented_sprt.py run` on a Windows path, so the ledger is written by Windows on its own file system. Under WSL, the commands that write the ledger (`prepare`, `run`, `resolve`, `abandon`) refuse a run folder below `/mnt`, because locking and fsync there are not verified. `pause` and `summary` accept it. `pause` only creates the `PAUSE` file, and `summary` prints without writing `summary.json`.

Only one supervisor holds a run at a time (a lock on the ledger), and nothing is ever played beside another match.

## 5. After an interruption

A resume does the following in this order and refuses at the first failure: takes the lock, checks the identity of every file against the manifest, refuses while any `cutechess-cli` is alive (the process list is read with `pgrep` on Linux and `tasklist` on Windows, and under WSL both; a list that cannot be read counts as alive; nothing is ever signalled or stopped), sets aside a torn last ledger line as `ledger.jsonl.torn-N`, checks the recorded hash of every committed file, checks every committed record against its archive (it must name every evidence file, and its wins, losses, draws and time losses must be what the hash-verified archive gives), refuses while the launcher of the segment in flight still holds its `launcher.out`, and then settles the segment that was started and has no outcome.

A launcher in preflight or finalizing has no `cutechess-cli`, so the process list cannot show it. The launcher inherits `launcher.out` as its stdout, and that file is the interlock. On POSIX the supervisor locks it (`flock`) before it starts the launcher. The lock belongs to the open file description, which the launcher and its children share, so it outlives the supervisor and ends when the last of them has exited. On Windows a file that another process has open cannot be renamed, so a rename onto itself that raises `PermissionError` means the file is held (checked on Windows Python 3.13 with a sleeping child that outlived its parent). A held file refuses the resume without launching, signalling or writing anything. A missing `launcher.out` means that no launcher was started.

The schedule is hash-checked at every read, so a `schedule.epd` that changes during a session stops it. After a match and before its segment is counted, the jars and parameter files are hashed again, and a segment is quarantined when one differs from the manifest, because the launcher hashed them only before the match.

| Archive of the segment in flight | Action |
|---|---|
| Valid and complete | Committed with `recovered: true`. Its finished games are not discarded |
| Cut short, no validity problem | Discarded with its reason and file hashes, then the same slice is replayed as the next attempt in a new folder |
| Any validity problem, complete or cut short | Quarantined |
| Complete, but failing another check | Quarantined |
| Cut short, and already discarded once | Quarantined as "interrupted twice" |

A stop delivered to the launcher during a segment (`match_stop.py` on that segment's log) discards the segment in the same way and exits with status 2.

No attempt folder is ever deleted, overwritten or reused.

## 6. Quarantine

A segment is valid evidence only when it is a complete match of exactly its slice, played with exactly the registered files and arguments, with no illegal move, no abandoned or disconnected game and no time loss that takes the run above its registered limit. A time loss within the limit is an ordinary result. Anything else is quarantined: the evidence is kept, the segment is not counted, and nothing more is played until it is resolved.

The halt message, the ledger and the summary give the reasons and the files. They never give the score of a quarantined segment, so that the resolution is not made on the result.

The owner resolves a quarantine, on the cause shown by the logs.

- `--replay` needs a cause outside both engines, for example the host shutting down. It also needs the evidence of the quarantined attempt to be what was quarantined: every file is compared with the hash in the `segment_quarantined` record, and a changed or missing file refuses the replay. The same openings are played again in a new attempt folder.
- An illegal move or a crash of either engine with no such cause means `--invalid`, which stays possible whatever the state of the files. The run ends as `INVALID`, is reported as such and its counts are not read. The run counts as `INVALID` from the moment of the resolution: if the process died before `run_end`, `summary` and the halt message of `run` already give no counts, `abandon` is refused, and running `resolve --invalid` again completes the `run_end`.

A host shutdown can kill the engines before Cute Chess, so that the archive shows disconnects that look like an engine crash (#296). Such a segment is quarantined, and only a written external cause allows its replay. There is no resolution that counts a quarantined segment.

## 7. Report

`summary` gives the state, the counts, the LLR, the bounds, the games per session, and every discard, quarantine, resolution and recovered segment. Only `H1`, `H0` and `CAP` are results. A run that was paused and never continued, or abandoned, is `INTERRUPTED` whatever its LLR. An `INVALID` run is reported as such, without counts.

At the end of a decided run the committed PGNs are joined in segment order into `match.pgn` for the existing reporting scripts. `match_validation.py` cannot classify the joined file, because there is no single log, so the per-segment verdicts are the evidence.

## 8. Run folder

`manifest.json`, `schedule.epd`, `ledger.jsonl`, `PAUSE` (only while a pause is requested), `segments/NNNN-attempt-M/` (`openings.epd`, `match.log`, `match.pgn`, `provenance.json`, `arguments.json`, `launcher.out`), and at the end `match.pgn` and `summary.json`. The manifest, the ledger and the summary hold no absolute path. `arguments.json`, `match.log` and `launcher.out` are written by the launcher and Cute Chess and do hold local paths, as they do in every other run folder.

## 9. Not covered

- A real power loss is not part of the drill. Its handling rests on fsync and the torn-tail tests.
- The host can end a session without telling the supervisor. The ledger shows the gap as a segment that was started and has no outcome.
- Fastchess and pair-based SPRT models are out of scope. The assessment explains why.
- A jar or parameter file that is replaced and then restored within one segment is not detected. The same holds if it is replaced, the supervisor dies before it writes the quarantine, and the file is restored before the resume. The review proposed private copies of the jars. Hashing before and after every segment was chosen as the smaller change, so do not build into the folder of a jar under test.
- A joined `match.pgn` that is lost after the run has ended is not rebuilt. The PGNs of the segments are the evidence and stay in place.

### Review findings accepted without a fix

The independent review of 2026-12-15 rated both as medium. Neither can make the supervisor count a segment twice or count an invalid one.

| Finding | Effect | Severity here | Why it is accepted |
|---|---|---|---|
| `RunLog.append` in `spsa_tune.py` does not check how many bytes `os.write` wrote | On a full disk a ledger line can be cut. The next read of the ledger refuses, also during the session. A cut `segment_end` is set aside on resume and the segment is committed again from its archive. A cut `segment_start` leaves an attempt folder that the resume refuses to reuse, so a person has to look at it | Low: it stops the run and does not change a count | `RunLog` is shared with the SPSA loop, which the plan leaves unchanged. The fix belongs to that tool, with its own tests |
| The guard against writing a ledger on a Windows drive from WSL knows only `/mnt` | With another automount root in `wsl.conf`, the Linux Python could write a ledger on a Windows drive, where locking and fsync are not verified | Low: it needs a changed WSL setting and a run started against this guide | `/mnt` is the default and the setting of the measurement host. Native runs use the Windows Python, which the guard does not concern |

### Running the tests on Windows

The unit tests run on Linux, in CI as well. Their fake Java and Cute Chess are shell scripts, so on native Windows the tests that need them are skipped. This is a limit of the fixture. With `.exe` stand-ins the tests run there, and the test of the WSL guard is skipped because it does not apply. `test_release_workflow` needs PyYAML, which CI installs. Without it that module fails to import, which says nothing about the supervisor.
