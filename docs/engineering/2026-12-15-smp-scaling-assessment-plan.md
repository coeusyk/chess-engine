# SMP scaling of v0.8.1 at 1, 2, 4 and 8 threads: qualification plan (#406)

Written 2026-12-15. This is a plan. It authorizes no benchmark, no match and no change to the search. `Threads=1` stays the default and its search stays as it is. No phase is allocated, and SMP is not chosen as the v0.9.0 direction by this document.

## Question

When v0.8.1 gets more threads, where does the extra CPU time go, and does enough of it reach the main thread to justify a strength test or later work on the helpers?

## What is known, and why it has to be measured again

Phase 20 (September 2026, native Windows, Ryzen 7 7700X, depth 13, Hash 16) measured:

| Threads | Total nodes per second against 1T | Main-thread speed kept | Speedup to depth 13, corpus (range over 7 passes) | Nodes to depth against 1T (derived) |
|---|---|---|---|---|
| 2 | 1.90 | 0.96 | 1.13 (0.73 to 1.36) | about 1.7 |
| 4 | 3.64 | 0.90 | 1.45 (1.06 to 1.57) | about 2.5 |

The last column is the first divided by the third. It is computed from pass medians, so it is approximate.

- **The processors were busy, and most of the extra nodes did not shorten the search.** Phase 20 did not establish why.
- **Strength was never measured.** The fixed-time stage gained 0.26 and 0.52 plies at 2 and 4 threads, but could not establish that the chosen moves were no worse.
- **The numbers are old.** The single-thread search then needed 24,780,049 nodes for this corpus, and v0.8.1 needs 4,360,731. Reverse futility pruning, quiet history and root ordering came later.
- **8 threads were never measured.** That is how the owner plays Vex by hand.

## Five quantities, reported separately

| Quantity | Definition | What it answers |
|---|---|---|
| **Hardware ceiling** | combined speed of N independent searches with nothing shared, against one | what this machine allows. Everything else is read against it |
| **Aggregate throughput** | (main + helper nodes) per second, against 1T | does sharing cost speed? Below the ceiling means contention or overhead |
| **Main-thread progress** | main-thread nodes per second kept, and main-thread nodes to depth, against 1T | does the main thread run slower, and does it need fewer nodes? |
| **Time to depth** | paired 1T time divided by N-thread time, per position | the useful speedup. It equals the node saving times the speed kept |
| **Extra search work** | total nodes to depth, against 1T | the price of that speedup |

Extra work is not the same as duplicated work. Helpers can spend nodes on positions the main thread also visits, or on different ones that turn out not to help. Counters cannot tell the two apart. That needs the visited positions of each thread to be compared, in a diagnostic build that does not exist. This assessment reports extra work and does not call it duplication. The overlap measurement is proposed only if stage 2 shows that the question matters.

## Stages

Every stage uses the published v0.8.1 jar (SHA-256 `360c6b38178b38878960a28550e3e1341d5eca85698c3c11cbcfcb08c9663843`), native Windows, no affinity, the recorded power plan, and the existing preflight. `-Dvex.smp.diagnostics=true` prints the node count and timing of every helper without any code change.

### Stage 0: validity

At 1 thread, the UCI path gives 4,360,731 nodes at depth 13 on the 31 bench positions, with diagnostics on and off. At 2, 4 and 8 threads, every search returns one legal move and every helper exits. Any mismatch stops the assessment.

### Stage 1: hardware ceiling

Run 1, 2, 4 and 8 independent searches in one JVM, each with its own table. Use one warm-up and five interleaved passes. The machine has 8 physical cores and 16 logical ones, so 8 busy threads leave no core for Windows. The ceiling at 8 may be well below 8, and no engine change could recover that.

### Stage 2: time to depth

| Item | Value |
|---|---|
| Depth | 16. At depth 13 one thread now needs about 0.3 s per position, so helper start-up and JIT compilation would weigh too much |
| Hash | 256 MB, the owner's setting for 8-thread play, so that capacity is not the first limit. Then 16 MB, the match setting. Each has its own 1T control |
| Passes | one warm-up and seven measured, the arms interleaved and rotated as in Phase 20 |
| JVM | one fixed heap size for every arm, large enough for the 256 MB table and 8 searchers |
| Summary | the geometric mean of the per-position ratios, and the corpus ratio, each with a 95 percent interval from resampling the 31 positions |

Thread timing makes these searches non-deterministic, and a few positions dominate corpus totals. This is why both summaries are reported. If they disagree on whether there is a speedup, the result is inconclusive.

Estimated host time for stages 0 to 2 is about 2 hours, with a hard stop at 3. It assumes roughly 70 s per single-thread pass at depth 16, taken from v0.7.0's 36.9 million nodes at current speed. Stage 0 measures the real figure.

### Reading of stages 1 and 2

The thresholds are proposals, fixed before the run. They guide the next decision and are not properties of Lazy SMP.

| Result | Meaning | Next step |
|---|---|---|
| Ceiling at N far below N | a limit of the machine | no engine work for that thread count |
| Throughput below 90 percent of the ceiling | sharing costs speed | profile the shared table and allocation before touching the search |
| Throughput at 90 percent or more, and 4T speedup below 2.0 | the threads run but the main search gains little | helper diversity is worth a separate proposal, starting with the overlap measurement |
| 4T speedup of 2.0 or more | Lazy SMP already works reasonably here | SMP is not a focus. Go to the strength question or stop |
| 8T not faster than 4T, intervals considered | 8 threads bring no speedup on this machine | tell the owner, since manual games use 8 |
| Clearly better at 256 MB than at 16 MB | table capacity limits the gain | recommend a larger Hash for multi-threaded play before any code change |

### Stage 3: strength (separate approval and registration)

Time to depth is a proxy. An N-thread search also sees a different tree, so equal depth does not mean equal quality. Only games settle that, and only after stage 2 shows a speedup whose interval lies above 1.

| Item | Proposal |
|---|---|
| Match | v0.8.1 with 4 threads against the same jar with 1 thread, a fixed count and no SPRT |
| Size | 400 games. The 95 percent interval is about +/-27 Elo, enough to separate a gain of 40 Elo from zero |
| Conditions | 10+0.1, Hash 64, `8moves_v3.epd`, concurrency 2, so at most 8 search threads run at once |
| Validity | complete pairs, no illegal move, no disconnect, no time loss |
| Estimated time | about 2 hours, from about 35 s per game. Not measured |
| Then | 8 against 4 threads at concurrency 1, only if stage 2 shows 8T faster than 4T |

A positive result says that 4 threads beat 1 at this control on this machine. It says nothing about single-thread strength, and it does not compare Vex's scaling with that of other engines.

## Tool changes needed first (not made, small, no engine code)

- `tools/Phase20Stage3Harness.java` fixes the thread counts at 1, 2 and 4, the depth at 13, the heap at 512 MB and the expected nodes at 24,780,049. It needs these as parameters, and an 8-thread arm. `tools/Phase20Stage2Harness.java` needs the 8-search arm in the same way.
- `tools/fixed_count_match.py` gives both engines the same thread count. An extra `Threads` option for one side would be sent next to the common one, and which of the two Cute Chess applies has not been verified. Stage 3 needs an explicit per-side setting.

## Decisions needed

1. The thresholds in the reading table.
2. Approval of the harness changes, as tooling only.
3. A native window of up to 3 hours for stages 0 to 2. Stage 3 is decided afterwards.
