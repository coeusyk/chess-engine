# Engine Tools

This directory contains scripts and utilities for testing, SPRT matching, and profiling the chess engine.

---

## Directory Structure

```
tools/
  sprt.ps1         — SPRT match runner (wraps cutechess-cli)
  match.ps1        — Quick non-SPRT match (fixed game count)
  profiles/        — Profiling captures (.html, .jfr, heap/thread snapshots, GC logs)
  results/         — PGN output from SPRT/match runs
```

Scripts of finished phases (16, 20 and 21), the seed positions of phase 13, the A/B patches of #277 and #307 and some old corpus scripts were removed on 2026-12-30. A record that names a file which is missing here means the file as it was. `git show c6a06c81:tools/<file>` prints it, and a worktree of `c6a06c81` holds all of them in place. The list is in the entry of that date in [dev-entries/misc.md](../dev-entries/misc.md).

---

## Profiling Setup

### Linux / macOS — async-profiler (recommended)

async-profiler is the preferred profiling tool. It samples both JIT-compiled Java and
native code (including JVM internals), giving an accurate picture of where CPU time
is actually spent during a bench run.

**1. Download async-profiler**:
```bash
# Replace X.X with the latest release from https://github.com/async-profiler/async-profiler/releases
wget https://github.com/async-profiler/async-profiler/releases/download/vX.X/async-profiler-X.X-linux-x64.tar.gz
tar xzf async-profiler-X.X-linux-x64.tar.gz
```

**2. Profile a bench run** (saves flamegraph to tools/profiles/):
```bash
mkdir -p tools/profiles
java -agentpath:async-profiler-X.X-linux-x64/lib/libasyncProfiler.so=start,event=cpu,file=tools/profiles/profile_before.html \
  -jar engine-uci/target/engine-uci-0.2.0-SNAPSHOT.jar --bench 13
```

**3. Open the HTML** in a browser — it is a self-contained interactive flamegraph.

**What to look for:**
- If `MoveGenerator` or `Board.generateMoves()` is > 30% of CPU → move-gen is the bottleneck
- If evaluation methods are > 30% → evaluation caching (pawn hash) may need wider scope
- If `TranspositionTable` operations are > 20% → probe/store is hot (optimize hash function or layout)
- Q-search frame is clearly visible as a separate subtree — if it dwarfs main search, investigate Q-search horizon

**Before vs After captures:**
- Save `profile_before_<change>.html` and `profile_after_<change>.html` for each optimization
- Compare call-frame proportions, not absolute sizes (wall clock fluctuates)

---

### Windows — Java Mission Control (JMC)

async-profiler requires a Linux/macOS host. On Windows, use JMC instead:

**1. Start engine with JFR enabled**:
```powershell
java -XX:StartFlightRecording=duration=30s,filename=tools/profiles/bench.jfr `
  -jar engine-uci\target\engine-uci-0.2.0-SNAPSHOT.jar --bench 10
```

**2. Open `bench.jfr` in Java Mission Control** (`jmc` — ships with JDK or download from
  https://adoptium.net/jmc/). Use the "Method Profiling" view for hot methods.

### Windows — cutechess / engine-uci jar profiling

For profiling the real `engine-uci` jar under cutechess, use the dedicated Phase 8 helper:

```bat
tools\sprt_profile_phase8.bat
```

This does three things for the `Vex-new` JVM only:
- starts a tagged JVM and attaches `jcmd JFR.start settings=profile` after the engine process appears, so the UCI handshake stays clean
- enables Native Memory Tracking (`-XX:NativeMemoryTracking=summary`) for live `jcmd` memory snapshots
- writes a GC log alongside the `.jfr` recording

Artifacts are written to `tools/profiles/`:
- `sprt_phase8_new_<timestamp>.jfr` — CPU samples, allocation samples, lock and thread events
- `sprt_phase8_new_<timestamp>_gc.log` — GC / heap pressure timeline
- `tools/results/sprt_phase8_profiled_<timestamp>.pgn` — match output

While the match is still running, capture live JVM snapshots in another PowerShell window:

```powershell
powershell -ExecutionPolicy Bypass -File tools\capture_uci_jvm_snapshot.ps1 -Match "vex-sprt-phase8-<timestamp>"
```

The helper batch prints the exact `-Match` tag when it starts. The snapshot script writes:
- `VM.command_line`
- `GC.heap_info`
- `GC.class_histogram`
- `Thread.print`
- `VM.native_memory summary`

Use this workflow for the questions you care about:
- Method calling / hot paths: open the `.jfr` in JMC and inspect `Method Profiling`, `Hot Methods`, and the call tree under `jdk.ExecutionSample`
- Heap / allocation pressure: inspect `Allocation` and `Garbage Collections` in JMC, plus `GC.class_histogram` from the live snapshot
- Native / off-heap memory: inspect `VM.native_memory summary`
- Thread state during search: inspect `Thread.print`

For a quick text-only summary without opening JMC:

```powershell
jfr summary tools\profiles\sprt_phase8_new_<timestamp>.jfr
jfr print --events jdk.ExecutionSample tools\profiles\sprt_phase8_new_<timestamp>.jfr | more
```

If you want cleaner single-engine CPU samples, temporarily reduce cutechess concurrency to `1` in the profiling batch.

---

## Tactical screen (`mate_moves.py`)

`mate_moves.py` reads the rows that `step1.py tactics` writes for a reference and a candidate build, and says which
mating move each of them selected: the shortest, a longer one, a winning move with no proved mate, or unresolved.
It proves mates with `MateProver.java`, run on the reference jar's move generator, and checks every proof with
python-chess. A false mate report of the candidate blocks, a report of being mated included, and each one is marked as
new in the candidate, inherited from the reference, or of unresolved origin. The mark never lifts the block. A returned move that is mated sooner
than reported is listed and does not block. The protocol, the categories and the commands are in
[the tactical screen section](../docs/engineering/search-development.md#tactical-screen).

It needs Java 21 and python-chess 1.11.2 (CI's pin). `--judge` takes a UCI engine for the winning moves without a
proof. Its controls are `tools/tests/test_mate_moves.py`; the ones that run the prover need the engine-uci jar.

---

## Running SPRT

**Requirements:** `cutechess-cli` — install via:
- Ubuntu: `sudo apt install cutechess`
- Arch: `paru -S cutechess`
- macOS: `brew install cutechess`
- Windows: download from https://github.com/cutechess/cutechess/releases

**Usage (PowerShell):**
```powershell
.\tools\sprt.ps1 -New engine-uci\target\engine-uci-<version>.jar -Old path\to\baseline.jar -NewOptions 'EvalType=Classical' -OldOptions 'EvalType=Classical'
```

The bounds that fit a change are in [strength-testing-policy.md](../docs/engineering/strength-testing-policy.md), and [search-development.md](../docs/engineering/search-development.md) has the match conditions for search changes. A qualified run on WSL2 uses `tools/sprt_linux.py`.
Results are saved to `tools/results/sprt_<timestamp>.pgn`.

The PowerShell runner also accepts optional `-LogPath <path>` and
`-PgnPath <path>` arguments. Supply both to write authoritative artifacts to
exact paths; omit both to retain the timestamped defaults above. Callers must
not identify authoritative artifacts by selecting the newest matching file.

For new PowerShell runs, pass `-StrictInputs` and `-OpeningsFile <path>`.
`-AllowStartpos` explicitly selects the initial position for every game.
`-MaxGames` sets a cap. The legacy `-MinGames` option can raise the default
cap and does not delay a sequential stop.

**Verifying the actual Concurrency/Threads used for a run:** `tools/sprt.ps1` prints them as
the first line of both its console output and the run's own `.log` file
(`SPRT: new vs old ... concurrency=... threads/engine=...`) — check there rather than assuming
the script's defaults. `Hash` and any `-NewOptions`/`-OldOptions` are *not* logged anywhere by
the script; the only way to recover them is your own shell history. See
`docs/engineering/investigations/2026-07-17-sprt-throughput-investigation.md` for the full
throughput/concurrency investigation this was learned from, and `tools/benchmark_concurrency.ps1`
for empirically finding the concurrency that maximizes games/hour on your own machine.

**Completion is checked, not assumed (#319).** Cute Chess exits 0 under `-recover` even when its engines are killed,
so an exit code of 0 does not mean a run finished. `sprt.ps1` and `sprt_linux.py` now check the exit code first (a
non-zero exit fails on its own) and then run `tools/match_validation.py` on the log and PGN. They print
`SPRT complete` only for `COMPLETE_BOUNDARY` or `COMPLETE_CAP`, and otherwise print the state (`INTERRUPTED`,
`OVERRUN` or `INVALID_EVIDENCE`) with the reasons, keep all evidence and fail. `sprt.ps1` needs `python` and
`match_validation.py` next to it and refuses to launch without them. You can run the check on any finished run:
`python tools/match_validation.py --log RUN.log --pgn RUN.pgn --expected-games N [--sprt]`.

**Pinned NNUE configuration.** Select each engine independently with `-NewOptions` or `-OldOptions`
in PowerShell, or repeated `--new-option` or `--old-option` in Python. On each NNUE side, set
`EvalType=NNUE`, `EvalFile=<absolute path>` and `StrictNnue=true`. Supply that side's exported UUID
and SHA-256 with `-NewNnueUuid` and `-NewNnueSha256` (or their `Old` equivalents), or
`--new-nnue-uuid` and `--new-nnue-sha256` (or their `--old-` equivalents).
An omitted evaluator leaves each jar to its own default: NNUE with the bundled network since 2027-01-02, Classical up to
v0.10.0. Registered matches use `-StrictInputs` or `--strict-inputs`, which needs `EvalType` on both sides and always starts both
engines in the preflight. Other runs stay as they were: when only one side names it, the preflight refuses the other side if it loads a
network, and when neither does, the launchers print a warning. A test of a Classical change would then play two engines that never run it.
Evaluation parameters (`--new-param-overrides`) are refused for a side without `EvalType=Classical`, because no other evaluator reads them.

Use `-PrepareOnly -ArgumentManifestPath <path>` or `--prepare-only --argument-manifest-path <path>`
to verify the two exact engine configurations without starting a match. The preflight checks the engine's
advertised options, the strict NNUE handshake and the pinned network. It rechecks the network and JAR hashes
after writing the records. The `nnue_preflight` entries go into `<log-path>.provenance.json` by default.
The Python launcher's existing `--provenance-path` can select another location. If the network's sibling
manifest is absent, the record labels its provenance unverified even when the network pin matches.

**Seeded openings (opt-in).** `sprt.ps1 -Seed N` and `sprt_linux.py --seed N` add `-srand N` so the opening order
can be replayed. Without it the arguments are unchanged.

**Two-sided resign adjudication (opt-in).** `sprt.ps1 -ResignTwoSided` and `sprt_linux.py --resign-twosided` append
`twosided=true` to Cute Chess's `-resign` group so both engines must agree on the resign threshold. Without it the
arguments are unchanged.

**Explicit engine working directories (opt-in).** `sprt.ps1 -NewEngineDir <dir> -OldEngineDir <dir>` and
`sprt_linux.py --new-engine-dir <dir> --old-engine-dir <dir>` emit absolute `dir=<dir>` tokens in the corresponding
`-engine` blocks right before `proto=uci`, matching `external_match.py` and satisfying `evaluator_check.py`'s preflight.
Without them the arguments are unchanged.

**Checking two-network matches.** `tools/evaluator_check.py` accepts repeated `--network-sha256 SIDE=HEX` pins when both
sides play NNUE with different `EvalFile`s (for example `--network-sha256 NEW=<hex> --network-sha256 OLD=<hex>`). Each
side's contrast arm replays the other side's `EvalFile` under the side's own options and is reported under `opponent`.

**Fixed-count matches.** `tools/fixed_count_match.py` runs a fixed number of games with no SPRT stopping rule, a
required `--seed`, an argument manifest and a provenance record with the hashes of both JARs, the book, the launcher and
Cute Chess. `--prepare-only` writes them and launches nothing, and `--expected-provenance-path` refuses to launch
unless the arguments and every hash match the prepared record. Success means `COMPLETE_CAP` from the same validator.
It runs on native Windows and on Linux. The first use is the #260 characterization.

**External engine matches (Phase 23).** `tools/external_match.py` plays the pinned v0.7.0 jar against one engine from
`tools/external-engines.json` and builds on `sprt_linux.py` the way `fixed_count_match.py` does. The opponents are not in
this repository: `VEX_EXTERNAL_ENGINES` names the folder that holds them, and the launcher refuses to start unless the Vex
jar and the opponent match the SHA-256 pinned in the config. It never sends an option the engine did not advertise or one
that limits strength, plays one thread each with a 64 MB hash where the engine has the option, no book and no score
adjudication, and writes the same argument manifest, provenance record and `COMPLETE_CAP` validation. It also refuses to
start while any Cute Chess process is running or free memory is under 8,192 MiB, rechecks the pins after the run, and
rejects a PGN whose players are not Vex and the selected engine. The mean CPU gate stays an operator check. Example:
`python tools/external_match.py --engine chess22k-1.14 --vex <v0.7.0 jar> --games 200 --seed <n> --log-path <log> --pgn-path <pgn> --provenance-path <json> --argument-manifest-path <json> --prepare-only`.
`--vex-profile` selects another pinned Vex side from `vex_profiles`, for example the three evaluators of the v0.10.0 jar. A profile that names a
network file expects it beside the jar. `--opening-order sequential` plays a frozen opening file from its first line on, so
that several matches get the same openings. The default stays `random` with the recorded seed.
Engines are named by id in the match because `match_validation.py` needs names without spaces. Setup and the proposed
ladder: `docs/engineering/investigations/2026-12-06-phase-23-external-engines.md`.

**Stopping a match early.** Run `python tools/match_stop.py <the run's --log-path>` while `sprt_linux.py` or
`fixed_count_match.py` is running, or press Ctrl+C in the launcher's own console (SIGINT or SIGTERM to the launcher
works the same). The launcher starts Cute Chess in its own console (Windows) or session (POSIX), delivers one interrupt to
it, waits for it to exit (it kills it after 120 seconds if it does not), validates the log and PGN with
`match_validation.py --stop-requested`, writes the provenance record (a `stop` block with the source, times, Cute Chess
exit code and the accounting below) and exits with status 2. Status 2 means "stopped on request, archive valid"; it is
never a success, and a stopped run that does not validate exits 1 with its evidence kept. The accounting: Cute Chess
writes the PGN in game order, so games that finished behind a game still in flight are in the log and not in the
PGN. The validator names them by number (`finished_games_unrecorded_in_pgn`), names the games that were running and
discarded (`games_in_flight_discarded`) and checks the final `Score of` line against the PGN plus those games. A game
that finished before the first unfinished one and is missing from the PGN is still a contradiction. The stop never
changes the evidence of a run that had already finished (a stop that lost the race to completion leaves no `stop` block). If Cute Chess does not exit within the grace period, it is killed together with its engines, and an archive whose log has no closing statistics (no `Finished match` line) is not a valid interrupted run: it exits 1 with the evidence kept. A stop file written while the launcher is still in its preflight means the match is not launched at all. After a stop the launcher ignores further Ctrl+C or SIGTERM until it has validated and written the record. More started-and-unfinished games than the concurrency allows is a contradiction, not a valid stop. `sprt.ps1` has no stop path: it shares its console with Cute
Chess, so a Ctrl+C stops Cute Chess and also ends the script before it finalizes anything (2026-12-03, #267). Use
`sprt_linux.py` when a native SPRT may need an early stop.

---

## Benchmarking SPRT Concurrency

`tools/benchmark_concurrency.ps1` empirically finds the cutechess `-concurrency` value that
maximizes games/hour on the machine you run it on, instead of guessing or hardcoding a value.
It plays short, fixed-length, non-SPRT matches (same JAR on both sides, `Threads=1` on both
sides — engine strength is held constant throughout) at an increasing list of concurrency
values, and stops the moment RAM gets tight, a time forfeit/crash/disconnect appears, or
games/hour stops improving meaningfully.

```powershell
.\tools\benchmark_concurrency.ps1 -Jar engine-uci\target\engine-uci-X.Y.Z.jar
```

By default it tests concurrency 2, 4, 6, 8, 10, 12, 14 (20 games each) at TC=60+0.6 — override
`-ConcurrencyLevels`, `-GamesPerStep`, and `-TC` to match your own setup; **`-TC` must match
what you actually run in production, or the result won't be representative.** It prints a
summary table (games/hour, average game duration, CPU%, RAM%, JVM count, stability) and writes
it to `tools/results/concurrency_benchmark_<timestamp>.csv`, along with the recommended
concurrency and why the sweep stopped where it did.

This does not change `tools/sprt.ps1`'s default concurrency for you — it only measures. Treat
its recommendation as the starting point for that default, not a value to apply blindly without
reading the "why it stopped" line in its output.

---

## Tagging a New Baseline Release

After a new Elo gain is confirmed by SPRT, tag a release so future SPRT runs use this version
as the new baseline:

```bash
# strip -SNAPSHOT from poms, commit, tag, push
git tag v0.2.0
git push origin v0.2.0
# Attach engine-uci-0.2.0.jar to the GitHub Release via the web UI or gh CLI
gh release create v0.2.0 engine-uci/target/engine-uci-0.2.0.jar --title "v0.2.0" --notes "..."
# Immediately bump to next -SNAPSHOT in poms
```

The nightly CI workflow downloads the JAR attached to the latest release tag automatically.

---

## Bench Baseline Recording

For a relative performance comparison, add `--bench-timing` to `--bench-raw`
or `--bench`. It warms the JVM with one pass at depth at most 8, then reports
the usual wall-time metric and a search-only metric for the measured pass.
Search-only NPS divides total main-search nodes by the sum of the search
intervals. Quiescence nodes and achieved depths are reported separately.
Use a fresh `Searcher` for each position in both passes. The native NPS floor
still uses its original benchmark protocol.

After every significant performance change, run:
```bash
java --add-modules jdk.incubator.vector -jar engine-uci/target/engine-uci-<version>.jar --bench 13 --eval-type Classical
```
The recorded series is Classical's. `--bench` measures it without `--eval-type` too, whatever a session of the jar starts
with. `--eval-type NNUE` measures the default evaluator, and its node counts are a series of their own. `bench 13` typed
into a session measures the evaluator of that session, which was Classical up to v0.10.0 and is NNUE since. The first line of the output always names the evaluator.
and record the output in the log file that the logging rule in [`dev-entries/README.md`](../dev-entries/README.md) names, with the format:

```
Bench baseline — [date] — [description of change]

Position 1: nodes=X qnodes=Y ms=Z nps=N q_ratio=Rx
...
```

---

## Performance Budget Targets (post-magic-bitboards)

| Metric | Target | How to measure |
|--------|--------|----------------|
| Nodes/sec | > 5M nps at bench depth 13 | Bench `[BENCH]` stdout |
| Effective branching factor | < 4.0 at depth 10 | `ebf=` in bench output |
| TT hit rate | > 40% at depth 10 | `tt_hit=` in position summary |
| Q-search ratio | < 10× main nodes | `q_ratio=` in position summary |
| Move gen time % | < 30% of CPU | async-profiler flamegraph |

---

## Bench Baselines

### 2026-03-28 — Phase 7 after magic bitboards + NMP/LMR + pawn hash + fast check detection

Bench depth 8 | 6 positions | JVM: OpenJDK 21 | Hash: 16 MB

| Pos | FEN summary | nodes | qnodes | ms | nps | q_ratio | tt_hit% | fmc% | ebf |
|-----|-------------|-------|--------|----|-----|---------|---------|------|-----|
| 1 | startpos | 16,612 | 35,854 | 2,755 | 6,029 | 2.2x | 32.6% | 96.0% | 2.37 |
| 2 | Kiwipete | 67,340 | 1,050,002 | 121,136 | 555 | 15.6x ⚠️ | 34.6% | 97.9% | 2.78 |
| 3 | CPW pos3 | 10,278 | 22,869 | 596 | 17,244 | 2.2x | 37.5% | 94.7% | 1.91 |
| 4 | CPW pos4 | 30,428 | 487,601 | 41,474 | 733 | 16.0x ⚠️ | 27.4% | 96.6% | 2.67 |

Positions 5 & 6 not timed (bench depth 8 run exceeded wall time).

**⚠️ Q-search ratio on positions 2 and 4 exceeds the 10× limit. Follow-up issue filed.**

**Notes:**
- NPS on plain positions (pos3: ~17K) is within range, but Kiwipete/pos4 dominate bench time due
  to Q-search explosion — the "before magic bitboards" NPS baseline was not captured (magic was
  implemented in #68, before this tracking was established).
- FMC% and EBF targets are met. Q-search and depth/time targets are open.
