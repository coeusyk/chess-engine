# Host reservation contract

One machine runs Vex's measurements, training and matches: a Ryzen 7 7700X with an RTX 4060, Windows with WSL2. Two workstreams can be active at once (for example the throughput plan, #545, and the Empyrean successor research, #546). This contract keeps a measurement from running beside work that would contaminate it, and stops two agents from both seeing an idle machine and starting at the same moment.

It reuses the shared host lock already used by earlier runs (`arm_offline_checks.py` and `ablation_probe.py` in `docs/engineering/investigations/2026-12-07-horizon-ablation-arms-data/`, `tools/endgame_assessment.py`, `tools/external_replay.py`): an advisory `flock(2)` lock on one file, named by the environment variable `VEX_LOCK`. It adds no scheduler.

## The lock file

- One file for the whole host: `vex-host.lock` in the folder that contains the repository checkout (`../vex-host.lock` from the main checkout's root, on the WSL filesystem). Every worktree and every agent sets `VEX_LOCK` to the absolute path of that same file. A worktree's own folder is never used, because two worktrees would then hold two different locks.
- The file is created by the first `flock` and never deleted. Its content does not matter.

## Two kinds of reservation

`flock` itself is atomic, so a reservation is either granted or waited for. No agent decides from an observation that the host is idle.

| Reservation | Command form | Who needs it |
|---|---|---|
| Exclusive | `flock -x "$VEX_LOCK" <command>` | Native Windows benchmarks and profiles (launched from WSL with `pwsh`, which holds the lock while the native process runs), JFR profiling, GPU training, heavy data preparation (more than two cores or more than 4 GB of memory for more than a minute), matches and SPRTs, and any timing measurement |
| Shared | `flock -s "$VEX_LOCK" <command>` | Light CPU work that must not overlap a measurement but may overlap other light work: Maven builds, unit and tool test suites, WSL diagnostics, small offline evaluation scripts |
| None | | Reading, editing, writing records, git, `gh` |

An exclusive holder waits until every shared holder has finished, and while it holds the lock no shared or exclusive reservation is granted. Shared holders run beside each other.

## Rules

1. Hold the reservation for the whole workload, including its preflight. A benchmark session takes the exclusive lock once around `native-bench-pairs.ps1` and its preflight, not per round.
2. Never nest: a script that takes the lock must not be launched inside another `flock` on the same file. That deadlocks (the outer holder waits for the inner one, which waits for the outer one).
3. Use a bounded wait for interactive agents, for example `flock -x -w 3600 "$VEX_LOCK" ...`, and report a timeout instead of retrying in a loop.
4. Record each exclusive reservation in the workstream's own run record: purpose, start and end time, and the command.
5. A crashed holder releases the lock when its process exits, because `flock` is tied to the open file. A process stuck while holding it must be stopped by its own owner, by PID. One workstream never kills the other's processes.
6. The existing host checks stay in force inside the reservation: the preflight of `tools/native-bench-pairs.ps1` (CPU at most 15 percent, at least 4,096 MiB free for benchmarks) and the match floor and pressure monitoring of `tools/run_with_monitor.py`.
7. Work started outside WSL (by hand in Windows) cannot see the lock. Owner-started native work is announced to both workstreams before it starts.

## Examples

```bash
export VEX_LOCK="$(cd .. && pwd)/vex-host.lock"   # from the main checkout's root
# exclusive: a paired native benchmark session
# ($VEX_PWSH names the Windows PowerShell executable, as for tools/run_with_monitor.py; the script and variant
#  paths must be ones Windows can open, for example in the native checkout)
flock -x -w 3600 "$VEX_LOCK" "$VEX_PWSH" tools/native-bench-pairs.ps1 -Variants variants.json -OutDir out -Pairs 7 -MinFreeMiB 4096
# exclusive: a GPU training run
flock -x -w 3600 "$VEX_LOCK" python run.py ...
# shared: a build and the unit tests
flock -s -w 3600 "$VEX_LOCK" mvn -B -pl engine-core -am test
```
