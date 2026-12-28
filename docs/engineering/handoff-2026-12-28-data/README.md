# Data of the handoff of 2026-12-28

Three things that no other place in the repository holds, for [the handoff](../handoff-2026-12-28.md). They were saved before the container of the session was given up. Nothing here is a new measurement, and none of it was run again to be saved.

| File | What it is |
|---|---|
| `mates-first-1000.tsv` | The first 1,000 rows of the mate list of the Empyrean I qualification: position, mate length, source row. `step1.py tactics` reads no more than these, so the file can stand as its `MATES.tsv`. Copied from `lab/mates.tsv` of `lab/mate-distance-a417664c`. The full list of 3,000 rows, SHA-256 `4074329b...`, is written by `pick9.py` and is not here, and its checksum was not checked again. The 1,000 row ids of this copy are the 1,000 ids of the committed screens, for example `2026-12-25-mate-verification-data/tactical-1m.tsv` |
| `actions-runs.tsv` | The 75 runs of the `lab/` branches whose artifacts expire: branch, run, commit, number of artifacts, bytes, first expiry. Every commit was on its branch on 2026-12-28 |
| `container-evidence.tar.xz` | Scripts, logs and result tables that existed only in the container, by pull request |

## What the archive holds

| Folder | Content |
|---|---|
| `trial-merges-fc9ab02f/` | The script that made the trial merges with `fc9ab02f`, the commits it gave, the full logs of the suites (`p*.log`), the second runs of the classes that failed (`p*-rerun.log`) and their short lists (`r*.txt`, `rr*.txt`) |
| `jar-identity/` | The build script behind the jar checksums. It printed the checksums, which are in section 7 of the handoff |
| `pr597-long-game/`, `pr604-tomcat/` | The checks of #597 and #604: fixed depth comparisons, long game sessions, dependency trees |
| `pr605-mated-window/` | The solver written with python-chess, the probes and the planted wrong searches behind the split of 42 and 8 nodes, for #605, #606 and #599 |
| `pr607-clock/` | The second model of the clock rule (`derive.py`), the counter of clock polls the record of #607 calls not committed, the harness that compared the model with `TimeManager`, simulators and the dry runs of the overhead driver |
| `pr608-fallback/` | The first study of the fallback, with its 678 positions, which the record says is not in the repository (`clock-603/`), the reviews of the exposure count, the check of the exclusion of examined positions (`gate608/`, `rev-pos608/`) and the recount and replay of the 1,400 position study (`recount608/`) |
| `pr609-fail-high/` | The planted faults, the fixed depth lines and the replay of #609 on `a417664c` |
| `pr612-mate-distance/` | The checks of the claims of #598 and #612, the bound audit, the probe that classified the interruptions, and a second set of planted faults written by the review of the interruption tests |
| `pr613-mating-moves/` | The cases, the second prover and the planted faults of the reviews of the checker. `vmm2/agree.py` with `vmm2/fuzz.tsv` gives the 176 positions at the edge of the fifty-move rule that the record of #613 calls not committed: the first 176 it draws with its fixed seed |

## How far to trust it

- These are working files. They are as the scripts left them, with superseded and failed attempts among them. Where a file and a committed record disagree, the record holds.
- `$S` stands for the working folder of the container, `$REPO` for the checkout and `$HOME` for the home folder. The lines in which the JVM printed its options were removed, because they held proxy settings. The scripts do not run from here without setting those paths.
- Left out: jars, class files, checkouts, Python environments, Stockfish, copies of engine sources, empty files, and 18 files of 1.5 to 49 MB of intermediate output (limit grids, clock tables of recorded games, two fuzz runs, shards of the exposure count). The scripts beside them should write them again, which was not tried.
- The reports of the internal reviews are not here. What they found is in the pull requests and records.

Unpack with `tar -xf container-evidence.tar.xz`. `SHA256SUMS` covers the other files of this folder.
