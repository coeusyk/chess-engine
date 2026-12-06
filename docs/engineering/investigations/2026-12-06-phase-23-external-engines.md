# Phase 23 external opponents: setup, compatibility and the proposed ladder

Written 2026-12-06. Nothing here is a strength result. No calibration game has been played. The only games were two-game smoke runs at 2+0.02 to prove the launcher works, and I did not read anything into their scores.

Vex has never been measured against an engine it was not derived from. Every strength number so far is self-play against an earlier Vex (`docs/architecture/research/2026-12-02-playing-strength-roadmap.md` says so in its own words), and the only absolute figure I found is the estimate of 2800 to 2900 in `docs/ccrl-submission.md`, which has no match behind it. Phase 23 is about getting a real anchor. This note covers the setup I did first: the fixed Vex baseline, seven opponents, the Cute Chess configuration, a reusable match launcher, and a proposal for how to spend games.

## The Vex baseline

The baseline is the published v0.7.0 release asset, `engine-uci-0.7.0.jar`, SHA-256 `6897300de233f46d6f2649a3fa026c01acb443f2265fe8fa31711afa97a4574e`, tag `v0.7.0`, source commit `94cf0ed6d1346d05bd4198d83332a9fccdc0e369`. I downloaded it from the release and the hash equals both the `.sha256` asset and `release-manifest-0.7.0.json`.

The play folder did not hold that jar. `vex-current.jar` was the release candidate built from `493ef8d` (SHA-256 `fab27bfb...`). I extracted both jars and compared them by content. Each holds 827 files (801 class files) in 110 directories, which is the 937 entries the zip listing shows, directory entries included. All 801 class files are byte-identical. Of the other 26 files, 23 are identical and three differ: `META-INF/MANIFEST.MF` and the `pom.properties` of `engine-core` and `engine-uci`, which carry build metadata. This agrees with the comparison done when the candidate was pinned (827 files, 801 byte-identical class files). I first wrote 937 and "equal CRCs" here from the zip listing, and that was a miscount of what an entry is, not a different result. The two commits differ only in the changelog, the dev entries and the release docs. So the candidate was the same bytecode, but the pinned artifact is the released one, and I made the play folder match it:

- the release jar was added as `vex-94cf0ed.jar`, following the folder's `vex-<commit>.jar` naming
- `vex-current.jar` now points to it (the launchers read that name)
- every older jar is still there, and `VERSIONS.txt` records the change

A handshake of the release jar shows the options I expected, including `Ponder` and `StrictNnue`, which the Cute Chess Vex entry predates. I left that entry as it was.

## The opponents

| Engine | Binary | Provenance | CCRL 40/15 (1 CPU) |
|---|---|---|---|
| Carballo 1.8 | `carballo-1.8.jar` | official, `carballo-uci-1.8.tgz` in git tag `1.8` | not rated (1.7 is 2739) |
| chess22k 1.14 | `chess22k-1.14.jar` | official GitHub release | 3115, 1,854 games |
| Stockfish 4 | `stockfish-4-x86-64-modern.exe` | **local build** of official tag `sf_4` | 3155, 1,215 games |
| Stockfish 8 | `stockfish-8-x86-64-bmi2.exe` | **local build** of official tag `sf_8` | 3358, 3,886 games |
| Bagatur 5.5c | `BagaturEngine.jar` | official GitHub release | not rated at 40/15 (5.3 is 3409, 5.4 is 3391) |
| Stockfish 11 | `stockfish_20011801_x64_bmi2.exe` | official, recovered from the Internet Archive | 3491, 1,847 games |
| Stockfish 19 | `stockfish-windows-x86-64-universal.exe` | official GitHub release | 3628, 1,687 games |

Where each one came from, and what I could and could not verify:

**Stockfish 19** is the current stable release (2026-09-05). The Stockfish 18 install that was already on the machine is the previous release, so it was not the current one. Its GitHub asset digest equals the zip I downloaded. The Windows download is a "universal" build that picks its instruction set at run time, and on the 7700X it reports `x86-64-avx512icl`. The network is inside the executable.

**Bagatur** had no version in the request. I took the newest, 5.5c (2026-05-30), because the 40/15 list is thin for Bagatur at the top: 5.3, 5.4 and 5.1c are rated there, 5.5c is rated only on the Blitz list (3484, against 3473 for 5.3). The zip hash equals GitHub's digest. If the owner would rather compare against a version CCRL rated at the long time control, 5.3 is on the GitHub releases page and is the better anchor.

**Carballo 1.8** exists only as a git tag, which has the official `carballo-uci-1.8.tgz` at its root and no release assets. SourceForge, where the project also publishes, refuses automated access, so I used the tag. The author publishes no checksum. Carballo 1.8 is also not on the CCRL list at all (the newest rated version is 1.7), so its anchor is indirect. There is a Carballo 1.9 (2026-07-27) and I did not use it.

**chess22k 1.14** is the official release jar. GitHub shows no digest for it and the author publishes none. I used the Java 14 jar, which runs on the machine's Java 21. The Java 11 jar is in the downloads folder and is not used.

**Stockfish 11** needed a detour. stockfishchess.org no longer serves its old files: `/files/stockfish-11-win.zip` now returns the site's HTML page with status 200, so I discarded my first download after seeing a 26,709 byte page where a zip should be. The Internet Archive has three captures of the real zip (2020, 2021, 2022) with the same content digest. I downloaded the first and its SHA-1 equals that digest. So the file is what the official site served, and it carries the usual Stockfish 11 builds, of which I use the BMI2 one. Stockfish never published checksums for it.

**Stockfish 4 and 8** are not official binaries. Neither the site nor the archive has them, so I built the official tags `sf_4` (`4d120ee`) and `sf_8` (`369eff4`) from source with Zig 0.17.1 as a cross compiler, after the owner chose that route. The source is untouched, with build flags passed through the Makefile's own `EXTRACXXFLAGS` and `COMPCXX` hooks. The full command lines, flags and hashes are in the manifest next to the engines. I used `x86-64-bmi2` for Stockfish 8 (Zen 4 has fast PEXT) and `x86-64-modern` for Stockfish 4, which has no BMI2 path. Three deviations from the Makefile defaults were needed: `-Wno-date-time` (Zig makes `__DATE__` an error), `-std=gnu++11` for Stockfish 4 (its source uses `std::auto_ptr`, removed in C++17) and no `-flto` for Stockfish 8 (the Makefile enables it for mingw on a Linux host and the link failed against Zig's libc). A GCC build with LTO would probably be a few percent faster. It cannot search differently, and I checked that: the default `bench` returns the node signature printed in each tag's commit message, 4,132,374 for Stockfish 4 and 5,926,706 for Stockfish 8, and my builds return exactly those. The compiler was unpacked in a scratch directory and was never installed.

The engines live in an external folder, outside the repository, and nothing third-party is committed. The folder has its own manifest (versions, sources, hashes, build records) and the original archives with a `SHA256SUMS` file.

## UCI compatibility

Each engine answered `uci`, `isready`, `ucinewgame`, a position and `go movetime 300` with a legal move, and exited on `quit` with no leftover process. These are the facts that matter for fairness:

| Engine | Threads | Hash | Book default | Limit-strength options present | Other notes |
|---|---|---|---|---|---|
| Carballo 1.8 | none | 16 to 1024, default 64 | `OwnBook` true | `UCI_LimitStrength`, `UCI_Elo` | single thread only |
| chess22k 1.14 | yes | yes, default 128 | none | none | |
| Stockfish 4 | yes | yes, default 32 | `OwnBook` false | `Skill Level` | `Ponder` defaults true |
| Stockfish 8 | yes | yes, default 16 | none | `Skill Level` | |
| Bagatur 5.5c | none (1-core entry point) | **none** | `OwnBook` true | none | tries to raise its own process priority, non-UCI log lines on stdout, **bundled tablebases on by default** (see below) |
| Stockfish 11 | yes | yes, default 16 | none | `UCI_LimitStrength`, `UCI_Elo`, `Skill Level` | `Contempt` defaults to 24 |
| Stockfish 19 | yes | yes, default 16 | none | `UCI_LimitStrength`, `UCI_Elo`, `Skill Level` | `NumaPolicy`, embedded network |

Two probes changed what I do. Carballo and Bagatur both answered my first `go` instantly with a book move, because their books default to on. With `OwnBook` set to false both search normally (Carballo reached depth 9 in 266 ms, Bagatur depth 7). And Bagatur has no Hash option at all: its table follows the JVM heap and `MemoryUsagePercent`, so the 64 MB requirement cannot be applied to it. I run it with `-Xmx1G`, the readme's default, and 64 MB is not enforced for that engine. Search at these time controls rarely fills even that table, so I expect the effect to be small, but I have not measured it.

What is sent to each engine, and nothing else: `Hash` 64 and `Threads` 1 where they exist, `OwnBook` false for Carballo and Bagatur, and an empty `SyzygyPath` for Bagatur. Cute Chess never forwards `Ponder`, so pondering is off for all of them (I first tried to send it for Carballo and Stockfish 4, and Cute Chess warned the option was not there and ignored it, so I removed those). The match tooling refuses `UCI_LimitStrength`, `UCI_Elo`, `Skill Level` and `nodestime`, and refuses any option the engine did not list in its handshake. Skill Level is 20 and limiting is off in every default, so full strength is also the default state. I did not send `Hash` or `Threads` blindly: the launcher checks them against each engine's advertised list.

### Bagatur: tablebases

Bagatur ships `data/egtb` with 44 Syzygy files, which are 22 tables of 3 to 5 pieces (12 MB), and its advertised default `SyzygyPath` is that folder. So with no option sent, the engine does use tablebases. I probed one position (`8/8/8/4k3/8/8/4P3/4K3 w`, a pawn ending) for 600 ms with the same launch command as the launcher:

| `SyzygyPath` sent | `tbhits` field in `info` | Result |
|---|---|---|
| nothing (the default folder) | present, 99,104 hits in 224,251 nodes | depth 32, best move `e1f1` |
| `<empty>` | absent | depth 30, best move `e1f2` |
| empty string | absent | depth 32, best move `e1f2` |
| a folder that does not exist | absent | depth 31, best move `e1f2` |

The source in the engine's own `src.zip` agrees (read only, not modified). The tables are loaded only if the configured directory exists, and `probeTB` runs only if the loader produced a table set that covers the piece count. `SyzygyOnline`, which would query a web service, defaults to false in the source and in the handshake, and the launcher does not send it.

So `SyzygyPath <empty>` does disable the bundled tablebases, and it has to be sent, because the default is on. The match configuration sends it. I also noticed that my first `engines.json` entry recorded the default as `<empty>`, which is not what the engine advertises, so I corrected the recorded default to the real folder. If Cute Chess skips an option whose stored value equals the stored default, the entry would otherwise have sent nothing and left the tables on. What I have not verified is what Cute Chess puts on the wire for the value `<empty>`, because `cutechess-cli -debug` does not work in this build. Both the literal `<empty>` and an empty string disable the tables in the probe above, so either form is fine, but the end-to-end confirmation (one short game with the engine's own log or a recording wrapper) is pending and needs a window where I am allowed to play a game.

### Bagatur: process priority

`Boot.main` calls `setHighPriority()` once, at start-up, and ignores the result. On Windows it runs `cmd /c wmic process where processid=<pid> CALL setpriority 256`. The comment beside it says "HIGH_PRIORITY_CLASS = 128, and 256 is realtime", so the value it sets is the realtime class. On Linux it runs `renice -n -20`. It logs "priority set successfully" without looking at whether the command worked.

On this host it does nothing. `wmic` is not installed on this Windows build (11, 10.0.26300; `where wmic` finds nothing), so the command fails inside `cmd`, and I measured the java process of a running Bagatur at `Normal` (base priority 8) after the handshake. I then repeated the measurement for all eight engines (Vex, Carballo, chess22k, Bagatur and the four Stockfish builds), 0.8 s into a 1.5 s search each, one engine at a time: every process was `Normal`. So on this host as it is today, Bagatur has no priority advantage.

The fairness consequence is conditional. On a machine that still has `wmic`, Bagatur would raise itself above every other process, including the other engine in its own game and Cute Chess, and a single-threaded engine at realtime or high priority takes CPU time from them whenever the host is busy. Whether Windows grants realtime to a non-elevated process, or caps it at high, I did not test here, and I would not rely on the cap. So the rule for Bagatur is: before any run that includes it, check that the java process stays at `Normal`, and treat a different class as a reason to stop and discuss. `wmic` can be re-added as an optional Windows feature, so the host state is worth rechecking whenever the machine changes. I did not change the engine or its launcher for this.

## Cute Chess

I backed up `engines.json` and `cutechess.ini` into a dated folder next to them before each round of edits and compared the copies by hash. For the second round (the 8-thread entries) I confirmed first that no Cute Chess or engine process was running. The Vex entry is unchanged (JSON-equal to the first backup), including the settings I take to be the owner's choices for watching games: `Hash` 256 and `Threads` 8.

The file now has 13 entries. These are the names to pick in the New Game dialog:

| Name | Threads | Hash | Meant for |
|---|---|---|---|
| `Vex` | 8 | 256 MB | the owner's existing entry, unchanged |
| `Carballo 1.8` | 1 (no Threads option) | 64 MB | single thread only |
| `Bagatur 5.5c` | 1 (single-core entry point) | not settable (`-Xmx1G`) | single thread only |
| `chess22k 1.14` | 1 | 64 MB | matched, as in the calibration matches |
| `Stockfish 19`, `Stockfish 11`, `Stockfish 8`, `Stockfish 4` | 1 | 64 MB | matched |
| `chess22k 1.14 8T-256MB` | 8 | 256 MB | manual games against Vex's 8-thread entry |
| `Stockfish 19 8T-256MB`, `Stockfish 11 8T-256MB`, `Stockfish 8 8T-256MB`, `Stockfish 4 8T-256MB` | 8 | 256 MB | manual games against Vex's 8-thread entry |

The 8-thread entries use the same launchers, working directories and binaries as the single-thread ones and differ only in the two values. Carballo and Bagatur have no 8-thread entry, as asked: Carballo advertises no `Threads` option and Bagatur's entry point is the one-core class. The 8-thread entries are for watching and playing. The calibration matches never use them, and `tools/external_match.py` does not read this file.

Every entry sends only `Hash`, `Threads` and, for Carballo and Bagatur, `OwnBook` false, plus the empty `SyzygyPath` for Bagatur. None sends `Ponder`, `UCI_LimitStrength`, `UCI_Elo`, `Skill Level` or a depth or node limit, and I checked this by reading the saved file and not only by what I intended to write.

How it was checked, and what was not. The four launchers I was asked about (`vex-classical.bat`, and the three under `launchers`) each start with the working directory the entry names, answer `uci` and `isready`, and use relative paths only (`%~dp0` for the Vex jar, `cd /d "%~dp0..\<engine>"` for the other three, `java --add-modules jdk.incubator.vector` for Vex and Bagatur, plain `java -jar` for Carballo and chess22k). `vex-nnue.bat` is byte-for-byte the same command as `vex-classical.bat`, because the evaluation is chosen with the `EvalType` option, and only `vex-classical.bat` is used by the entry. The five new entries each took `Threads` 8 and `Hash` 256 without an option error and played a real 300 ms search (depth 13 for chess22k, 17 to 21 for the Stockfish builds) before quitting. `cutechess-cli -engines`, which reads the same `engines.json`, lists all 13. I did not open the GUI itself, because the owner was watching games, so that the entries show in the dialog is inferred from the shared file and not seen. The owner can confirm it in Tools, Settings, Engines.

The configuration needs absolute paths for the engines (the GUI has no other way to find them), so it is the one place on disk where they appear. It is outside the repository.

The configuration needs absolute paths for the engines (the GUI has no other way to find them), so it is the one place on disk where they appear. It is outside the repository.

## The reusable match configuration

`tools/external-engines.json` holds the seven engines: pinned SHA-256, launch command, the option names each one advertises, the options it receives, and its CCRL row. `tools/external_match.py` builds on `tools/sprt_linux.py` the way `tools/fixed_count_match.py` does, and reuses its opening book resolution, Cute Chess lookup, hashing, provenance record, streaming, stop handling and completion validator. It adds only the engine side.

The match defaults in the file are the ones asked for: one thread each, `Hash` 64 where supported, no book, no pondering, no tablebases, no `-resign` or `-draw` adjudication, equal time control (10+0.1 from the revised ladder below, instead of the 5+0.05 of the existing Vex matches), paired openings from `tools/noob_3moves.epd` in random order with a recorded seed, six concurrent games, one match at a time. The engines folder is named by `VEX_EXTERNAL_ENGINES`, so no machine path is in the repository. The launcher refuses to start unless the Vex jar and the opponent both match their pinned hashes.

I ran `--prepare-only` for all seven engines, which checked every pin against the installed files, and ran the real launcher natively on Windows once per engine with one opening pair at 2+0.02. All seven finished as COMPLETE_CAP with no abandoned or unterminated games. The first attempt failed for a reason worth recording: the existing completion validator parses `Finished game N (A vs B)` with `\S+` names, so a display name with a space such as `chess22k 1.14` made it call the run invalid. The launcher now uses the config id (`chess22k-1.14`) as the match name. I did not touch the validator.

The unit tests (`tools/tests/test_external_match.py`, 20 tests) cover the config pins, the option guard and its variants, the launch check, output aliasing, player binding, the gates and the argument shape. They launch nothing.

### Independent review of the launcher

A fresh read-only reviewer (Codex, `gpt-6.1-terra`, medium effort) read `tools/external_match.py`, the config, the tests and the shared helpers statically, with instructions not to start any engine or match. It confirmed eight defects, and I checked each against the code before acting:

| # | Finding | What I did |
|---|---|---|
| 1 | The pin was on `artifact`, but the launch command could start a different file | Fixed: `check_launch_starts_artifact` requires the launch command to resolve to the pinned artifact, with relative arguments resolved against the engine's directory |
| 2 | A file could change between the hash check and the engine starting | Reduced, not removable: the pins are checked again right before Cute Chess starts and once more after it ends, and a changed file makes the run invalid (`pin_recheck` in the record). A change in that window cannot be prevented by a launcher that hands the paths to another process |
| 3 | An output path could be a verified input (`--provenance-path` set to the jar) | Fixed: `refuse_aliases` for the log, PGN, provenance and manifest against the Vex jar, the artifact, the config, the book and Cute Chess |
| 4 | The option guard was exact-match, covered only the opponent, and let `Threads` change | Fixed: names compare ignoring case and spacing, the Vex options are guarded too, duplicates are refused, and `Hash` and `Threads` must equal the match values |
| 5 | A relative `VEX_EXTERNAL_ENGINES` meant different files to the check and to Cute Chess | Fixed: the root is made absolute |
| 6 | If Cute Chess itself crashes, an engine process it started can survive, because the cleanup in `tools/sprt_linux.py` only kills a tree whose root is still alive | Not changed. This is the shared helper that the SPRT and fixed-count launchers use as well, so it is not part of this change. It stays an open item |
| 7 | The validator checks that the evidence agrees with itself, and nothing compared the names with Vex and the selected engine | Fixed: ids must be one word and not `Vex`, and the PGN's players must be exactly Vex and the selected id, or the run is rejected |
| 8 | The host gates and one-match-at-a-time were not enforced by the launcher | Partly fixed: a real run now refuses to start while any Cute Chess process (a match or the GUI) is running or when free memory is below 8,192 MiB. The mean CPU gate is still checked by the operator, as it is for the other launchers, and the module says so |

The reviewer found no defect in opening pairing (an even game count, `-repeat`, random order and `-srand`, with the seed and the opening file hash recorded). It could not establish what files the engines load beyond the pinned artifact: Bagatur loads its native libraries and `data` folder from its own directory, and none of those are pinned. Whether a replay with the same seed reproduces the same openings in Cute Chess was not tested. The reviewer also did not check what Cute Chess forwards for `<empty>`, which is the open item above.

I checked the new guards offline: 20 unit tests, `--prepare-only` for all seven engines against the installed files, an attempt to write the provenance over the Vex jar (refused, jar unchanged), and the free-memory and Cute Chess detection functions under native Windows Python (14,409 MiB free, Cute Chess not running, and the `tasklist` filter finds a known process). The post-run recheck, the player check and the refusal while Cute Chess runs are covered by unit tests with injected values, and have not run in a real match, since no match was approved.

Gates before the smoke runs: mean host CPU 3.73 percent (limit 15), free memory 12,351 MiB (limit 8,192), no engine, Cute Chess or match process running, and one match at a time. I used the existing thresholds without changing them.

## What CCRL's numbers can and cannot tell us

I read the CCRL 40/15 list computed on 2026-12-04, single CPU rows. CCRL's conditions: 40 moves in 15 minutes scaled to an i7-4770k with Stockfish 10 as the benchmark, ponder off, a general book up to 12 moves, 3-4-5 piece tablebases, hash 256 or 512 MB, repeating time control. Mine differ in four ways, and each could shift a gap between two engines:

- **Time per move.** 40 moves in 15 minutes is about 22 seconds a move on that reference machine. 10+0.1 is a few tenths of a second a move at most. Engines do not gain from time equally, and a gap measured at 0.3 s is not the gap at 20 s.
- **Java warm-up.** Carballo, chess22k and Bagatur are Java, and so is Vex. At a few seconds a game, JIT compilation is a real fraction of the game, and Bagatur's first 300 ms search in my probe ran at 11,576 nodes a second, which looks like warm-up (I did not isolate it). This probably hurts the Java engines, Vex included, more than it hurts the Stockfish builds.
- **Books and tablebases.** CCRL played from a book and with 5 piece tables. These matches use neither. That is the cleaner test, and it also means the numbers are not strictly comparable.
- **The rating pool.** CCRL ratings come from a pool in which these engines played mostly each other and engines of similar strength. A measured gap to one opponent gives Vex a rating on CCRL's scale only as that opponent's CCRL rating plus the gap, with the opponent's own error (plus or minus 11 to 16) added on.

For these reasons I use the CCRL numbers for one job only: choosing which opponent to play next. They say which engines are probably stronger or weaker than which, and roughly by how much, and that is enough to pick an opponent whose score against Vex will land in a range where a match is informative. They are not a measurement of Vex and I do not add a measured gap to an opponent's CCRL rating to produce a Vex rating. The result Phase 23 reports is "Vex scored X against engine Y at this time control, with this interval". Whether that can be translated onto CCRL's scale at all is a separate question, which the longer-time check below gives some evidence on, and which I would not answer from a single time control.

## Proposed ladder (revised, not approved)

I do not think the ladder should play all seven opponents thousands of games each. Seven opponents at 2,000 games is 14,000 games, and most of them would be wasted: an engine that scores below 20 or above 80 percent against Vex tells us the gap is large and not much more about its size. I have no throughput figure for this setup. The only one on record (about 1,500 games an hour) is Vex against Vex at 5+0.05 with adjudication, and these games are longer (10+0.1), unadjudicated and against engines that think differently, so they will be slower by an amount I have not measured. The probe below measures it.

My first version of this proposal fixed all the sizes up front (400, then 600, then 1,400 games). That committed to numbers that depend on results nobody has seen. This revision specifies only the first step and a rule for choosing each later one.

The standard error of an Elo estimate over N games is about 284 / sqrt(N) when the draw rate is near 33 percent (the policy document's figure), and it grows as the score moves toward 0 or 1. That is about 28 Elo at 100 games and 20 at 200, so a 95 percent interval of roughly plus or minus 55 Elo at 100 games. A 100-game match is a screen. It says whether an opponent is far above, far below or within reach of Vex, and it does not rank anything finely. Taking the expected score as 1 / (1 + 10^(-d / 400)) for a rating gap d, a match is only informative for a gap of about 240 Elo either way.

The proposal is adaptive and uses the data to choose the next opponent:

1. **Probe: 100 games each at 10+0.1, 200 in total.** chess22k 1.14 and Carballo 1.8, 50 opening pairs each, seed recorded. These two are the cheapest opponents, they are Java like Vex so the JIT warm-up cost is shared, and CCRL puts them far apart (3115 for chess22k 1.14 and 2739 for Carballo 1.7), so between them they cover a wide range of where Vex could be. The old guess of 2800 to 2900 for Vex has no match behind it, so I take no prior from it. The probe reports two scores with their intervals and the measured games per hour, and nothing else. It is also the first run of the setup under real load, so it is where abandoned or unterminated games and the host gates would show up first. Neither opponent raised its process priority in the check described above, so the Bagatur condition does not come up in this step.
2. **Adaptive opponent selection, 100 games a step.** After each result, the numbers go into the Phase 23 log, and the next opponent is the one whose CCRL reference lies closest to the level the results so far suggest, so that the expected score is near 50 percent. The candidates, from the CCRL 40/15 list, are Stockfish 4 (3155), Stockfish 8 (3358), Bagatur (3409, for 5.3), Stockfish 11 (3491) and Stockfish 19 (3628). CCRL is used here only to order the opponents, as set out above. An opponent whose score, interval included, falls outside 20 to 80 percent is skipped unless the owner asks for it. How many steps this takes depends on the probe, and each step needs the owner's go-ahead for the opponent and the window. Bagatur needs the priority check described above before it plays.
3. **Longer-time validation.** Once one or two opponents give a score between roughly 30 and 70 percent, repeat the closest one at a longer control. I suggest 60+0.6, six times the probe's control, with 100 games to start. The probe's throughput turns that into hours before anyone commits, and the control and size are for the owner to set after seeing it. If the score moves by more than the two intervals combined, the 10+0.1 results show a time-control effect and any comparison with CCRL needs that said next to it.
4. **Refinement is conditional and not planned.** A tight interval costs a lot: plus or minus 15 Elo (a standard error of 7.6) needs N = (284 / 7.6)^2, about 1,400 games, and more when the score is lopsided. I would only propose it if the earlier steps show a score between about 35 and 65 percent against some opponent and the owner wants a tight interval for a decision. Nothing in this plan commits to it, and the result of steps 1 to 3 may make it unnecessary.

If the probe, three or four selection steps and one longer check run, that is on the order of 700 games, against 14,000 for the full grid. That count is an estimate and not a commitment, since the steps depend on what the games show.

One rule applies throughout: no step starts without the previous step's numbers written into the Phase 23 log first, because the choice of the next opponent depends on them.

None of this is approved. It is a proposal, and no calibration game is played until the owner approves a step.

## chess22k and fixed move time (suspected, not reproduced)

On 2026-12-06 the owner reported that chess22k 1.14 with 8 threads and 256 MB did not return a move inside a 15 second fixed move time in Cute Chess. I read the 1.14 source (tag `1.14`, commit `189434c`) and ran nothing live. The status is a suspected limitation of fixed movetime handling, based on the source only.

What the source does. In `go movetime N`, `TimeUtil.isTimeLeft()` is always true, so the search never ends by itself. It ends when a separate timer thread sleeps N ms and clears the search-running flag. That sleep starts after the `go` line has been handled, and nothing is reserved for stopping the search threads, joining them (`invokeAll` waits for every search thread before `bestmove` is sent) or printing the move. The engine has no move overhead option. In clock mode it stops at an iteration boundary after about a fortieth of the remaining time and keeps a 200 ms reserve when one move is left, so it does not run into its hard limit. A game with fixed move time therefore always ends at the hard abort, and Cute Chess counts from the moment it sent `go`, with `timemargin` available and its default not confirmed. There is no upstream issue about it, and the 1.14 release notes only mention a fix for crashes with many threads. No `chess22k_*.log` exception file or JVM crash file exists on the host.

What is not established. That the overshoot is what happened (the message Cute Chess gave and the move it happened on were not collected), and whether 8 threads make it worse. I first suggested contention between 16 busy search threads as an amplifier. That is not established: pondering is off, so only one engine searches at a time. The flag the stop depends on is a plain non-volatile static, which I could not show to be a problem in practice. A real stall is not excluded either.

Decision: no probes, no change to the engine or to any timeout margin, and nothing for Vex. The calibration matches use clock time controls, which the source suggests are not affected. If conventional clock games against chess22k also fail, the investigation resumes with single-engine movetime and clock probes at 1 and 8 threads, planned with the owner first.

## What is not done

No calibration match has run. Stockfish 4 and 8 are my builds, not official binaries. Carballo 1.8 and Bagatur 5.5c have no 40/15 rating, so their anchors are indirect (1.7 at 2739, 5.3 at 3409). Bagatur's hash is not 64 MB. For Bagatur, the effect of `SyzygyPath <empty>` was verified at the engine, and what Cute Chess sends for it has not been confirmed end to end. The GUI dialog was not opened, so the 13 entries are confirmed from the shared file and the CLI only. The Stockfish 11 archive copy is authenticated by digest equality across captures, since no checksum was ever published. The old guess of Vex at 2800 to 2900 is still the only prior, and I have not tested it.

The first smoke attempt left a folder of throwaway output (`_smoke-2026-12-06`) in the external engines folder that I could not delete, because the delete was blocked by a safety check. The second set of runs is in `_smoke-run2`. Both are outside the repository and safe to remove.
