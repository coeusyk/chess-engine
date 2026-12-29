# Native benchmark of develop a13cfa2e, and a host with two speeds

2026-12-29. The benchmark of the build that holds #608, #609 and #624, taken after these were integrated. Data: [folder](2026-12-29-develop-benchmark-data).

## Result

Third of three runs. Medians of seven rounds, each run of the engine in a process of its own, the four kinds in rotating order, exclusive host, native Windows.

| `--bench-raw 13` | Classical | Empyrean I |
|---|---|---|
| Nodes, all 31 positions | 4,119,334 | 4,010,286 |
| Search time | 7.96 s (7.84 to 8.04) | 7.12 s (7.06 to 7.22) |
| Reported NPS, which is nodes over time | 517,374 | 563,400 |
| Moves made | 13,914,028 | 12,458,537 |
| Moves made per second | 1,747,554 | 1,750,286 |

- Vex counts as a node a call of the search that reaches move generation, on the main thread. Other engines count moves made. [Node counts](../node-counting.md) says how the two relate. The two lines are different units and are never set against each other.
- Moves made were counted in a separate run with `--bench-node-accounting` and divided by the time of the plain runs.
- `--bench 13`, the form of the regression gate, has timers inside the search. It takes 8.25 s with Classical (499,313 NPS) and 8.36 s with Empyrean I (479,641 NPS). The timers cost Empyrean I more, so the two evaluators are compared with `--bench-raw`.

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

**Choosing the third run is a choice after the fact.** It was made because it agrees with the timing session and with the end of the test. All three are in the data folder. In the slow state the NPS of `--bench-raw 13` were 449,218 and 452,723 with Classical, and 485,624 and 482,353 with Empyrean I.

**What follows:**

- An absolute speed of this host is good to about 15 percent. Two sessions must not be compared by it, not even with the same jar.
- The regression gate is safe from this, because it compares runs that alternate and takes the median of seven ratios. A change of speed can spoil one of the seven.
- A benchmark that has to stand by itself needs a reference build that runs in turns with it.
