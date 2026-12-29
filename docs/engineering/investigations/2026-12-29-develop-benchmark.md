# Native benchmark of develop a13cfa2e, and a host with two speeds

2026-12-29. The benchmark of the build that holds #608, #609 and #624, taken after these were integrated. Data: [folder](2026-12-29-develop-benchmark-data).

## Result

Three runs were made in 20 minutes, each with seven rounds, every engine start in a process of its own, the four kinds in rotating order, on an exclusive host with native Windows. **All three count.** The host ran at two speeds (below), so the median is that of the slower state and the range spans both.

**`--bench-raw 13`, all 21 rounds, median (lowest to highest):**

| | Classical | Empyrean I |
|---|---|---|
| Reported nodes, all 31 positions, the same in every round | 4,119,334 | 4,010,286 |
| Search time | 9.08 s (7.84 to 9.43) | 8.16 s (7.06 to 8.40) |
| Reported NPS, reported nodes over time | 453,871 (436,832 to 525,760) | 491,456 (477,528 to 568,109) |
| Moves made, the same in every count | 13,914,028 | 12,458,537 |
| Moves made per second | 1,533,057 (1,475,507 to 1,775,881) | 1,526,781 (1,483,512 to 1,764,915) |

**By run, median of seven rounds (lowest to highest time):**

| Run | Classical, time | Reported NPS | Moves made per second | Empyrean I, time | Reported NPS | Moves made per second |
|---|---|---|---|---|---|---|
| 1, 12:45 PM IST | 9.17 s (8.94 to 9.24) | 449,218 | 1,517,342 | 8.26 s (8.07 to 8.40) | 485,624 | 1,508,663 |
| 2, 12:54 PM | 9.10 s (8.97 to 9.43) | 452,723 | 1,529,182 | 8.31 s (8.13 to 8.38) | 482,353 | 1,498,501 |
| 3, 1:01 PM | 7.96 s (7.84 to 8.04) | 517,374 | 1,747,554 | 7.12 s (7.06 to 7.22) | 563,400 | 1,750,286 |

- **Reported nodes and moves made are different units.** A reported node is a call of the search that reaches move generation, on the main thread. A move made is a move played on the board, which is what other engines count as a node. [Node counts](../node-counting.md) says how the two relate. Reported NPS is never set beside another engine's figure or beside moves made per second.
- Moves made were counted in runs of their own with `--bench-node-accounting` and divided by the time of the plain runs.
- `--bench 13`, the form of the regression gate, has timers inside the search. Over the 21 rounds it takes 9.46 s with Classical (8.11 to 9.69) and 9.51 s with Empyrean I (8.06 to 9.73). The timers cost Empyrean I more, so the two evaluators are compared with `--bench-raw`.

| Setting | Value |
|---|---|
| Commit and jar | `a13cfa2e`, SHA-256 `87c3978e5cc3512da96959c89ddac5cc0e2b93649f2485cb2d4ae87940e212a0` |
| Depth, threads, hash | 13, 1, 16 MB, with an empty table for every position |
| Network | `empyrean-1.nnue`, `490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748` |
| Java | Zulu 21.0.10, 64-bit server VM, `--add-modules jdk.incubator.vector` and no other option. Its own choices: G1, heap 500 MiB at the start and 7,980 MiB at most, AVX level 3 |
| Host | Ryzen 7 7700X, 8 cores and 16 threads, Windows 11 Pro build 26300, power plan Balanced |

## The host had two speeds

The first run was 15 percent slower than the same jar had been half an hour earlier in the [timing of #624](https://github.com/coeusyk/chess-engine/pull/624#issuecomment-8177413801). It was repeated with the load of the processor recorded, and was slow again.

| `--bench 13`, Classical, the same engine code | Time |
|---|---|
| Timing session, 12:11 to 12:24 PM IST | 8.27 s |
| Run 1, 12:45 to 12:50 PM | 9.51 s |
| Run 2, 12:54 to 12:59 PM | 9.51 s |
| Test of the cause, 12:59 to 1:00 PM | six starts at 9.32 to 9.49 s, then three at 8.12 to 8.24 s |
| Run 3, 1:01 to 1:05 PM | 8.25 s |

The test started the jar in the way of both scripts, and develop `da1ae749` as well, in turns. All of them changed together after the sixth start, so neither the build nor the script is the cause. The host changed.

**What it was is not known.** In run 2 no process but Java used more than 36 percent of one thread in a sample, the highest being the service that reads the counters, and WSL was idle. The mean clock was 112.6 to 114.6 percent of the base clock in run 2 and 114.3 to 115.9 in run 3. That is far too little to explain 15 percent. The counter is a mean over all threads, so the clock of the one busy core could have differed more.

**Run 3 matches the timing session of the same day, and the end of the test.** That does not make it the representative one: which of the two states is the usual one of this host is not known, and two of three runs were in the other.

**What follows:**

- An absolute speed of this host is good to about 15 percent. Two sessions must not be compared by it, not even with the same jar.
- The regression gate is safe from this, because it compares runs that alternate and takes the median of seven ratios. A change of speed can spoil one of the seven.
- A benchmark that has to stand by itself needs a reference build that runs in turns with it.
