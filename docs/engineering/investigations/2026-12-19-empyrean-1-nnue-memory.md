# Empyrean I: where the network path's extra memory comes from

Date: 2026-12-19. Plan: revision 3 of `docs/superpowers/plans/2026-12-18-empyrean-1-reliability-investigations.md`, slice M, committed (`f2f6b09f`) before any measurement. Tracking: #535.

## Summary

Step 4's peak memory rule ("Peak working set at most 32 MB more at one thread") fails on candidate C: 280.3 against 170.1 MiB. All measurements here are native Windows unless marked WSL.

- **The failure reproduces.** The registered script, rerun unchanged on the same jar, gives +108.2 MiB (step 4: +110.2). A five-round comparison gives +101.0 MiB.
- **It is not only a start-up peak.** Over a 30-second search, the network path's working set stays about 79 MiB above Classical's from 10 to 30 seconds.
- **About 83 of the 101 MiB are Java heap pages.** With the whole heap touched at start for both evaluators (`-XX:+AlwaysPreTouch`, a diagnostic), the gap falls to 18.0 MiB. Committed memory is the same for both evaluators; the network path touches more of it.
- **The source is the vector output layer.** `NnueAccumulatorVectorOps.dotCrelu`, called once per evaluation, builds Vector API objects on the heap until C2 compiles it with the vector intrinsics. JFR samples put about 156 MiB of allocation there within a fraction of a second, and only the vector path triggers young collections, after which G1 enlarges the young generation. Replacing that one kernel with an allocation-free loop cuts the gap from +102.1 to +24.5 MiB, which confirms the source.
- **No engine change passes both conditions.** The two allocation-free output layers tested are exact, but they search 1.50 and 2.15 times slower to the same depth (WSL screen). The preregistered condition allows 1.05. The rule stays failed, and the trade-off between memory and speed is left to the owner.
- **Refuted:** the clearing of the transposition table, which only the network run performs in the registered protocol, adds nothing measurable.

## Method check (M1)

- **Units.** The registered script reads `PeakWorkingSet64 / 1MB`, which is MiB. The rule says MB, so its limit is 30.5 MiB. Every gap reported here is far from that limit, so the unit question decides nothing in this report. It would matter for a result within about 1.5 MiB of the limit.
- **What the rule measures.** Each memory run is one fresh process that searches the start position to depth 13 at one thread, Hash 64, and is read at `bestmove`. That process lives 0.7 to 1.1 seconds including JVM start, so the rule's peak is the start-up and warm-up peak by construction. The rule was registered that way and is unchanged.
- **Java.** The registered script uses `java` from the path: Zulu 21.0.10 (OpenJDK 21.0.10+7), G1, initial heap 500 MiB (524,288,000 bytes), maximum 7,980 MiB, 4 MiB regions, 12 compiler threads. The WSL JVM used earlier (OpenJDK 21.0.13) starts with a 188 MiB heap and 2 MiB regions. That may be why WSL reproduced only about half of the native gap. This was not tested separately.
- **Host.** The owner's game kept running during every native measurement. Before each batch, the mean CPU over 5 seconds was 11.1 to 15.0 percent, with 12,725 to 13,544 MiB free. These runs judge no timing gate. Start-up times under that load (291 against 243.5 ms for Classical) are higher than in step 4 and are not used.
- **Reproducibility.** The registered script, rerun unchanged on `assets/candidate-6c6ade41.jar` (SHA-256 `5e97f8ea...5c4a`): Classical 171.0, network 279.2 MiB (+108.2). Five rounds of the same protocol through `mem-series.ps1`, which starts the process the same way and also samples it every 100 ms: Classical 171.6 (166.6 to 172.8), network 272.6 (271.7 to 276.9).

## Results

Medians over rounds, peak working set in MiB at `bestmove` of `go depth 13` unless stated. The jar is `candidate-6c6ade41.jar` except in the last table.

**Protocol and evaluator paths** (`results-e1.json`, 5 rounds):

| Variant | Peak | Over Classical |
|---|---|---|
| Classical | 171.6 | |
| Network, vector path (the registered protocol) | 272.6 | +101.0 |
| Classical with `ucinewgame` (clears the table) | 169.9 | |
| Network with `ucinewgame` | 271.8 | +101.9 |
| Network, scalar path (no vector module) | 185.8 | +14.2 |
| Network, scalar path with `ucinewgame` | 185.7 | +15.8 |

In the registered protocol only the network run clears the 64 MiB transposition table, because the evaluator identity changes at its first `go`. A GUI sends `ucinewgame` before every game, and that clears the table for both evaluators. Making both clear it changes neither peak, so the clearing is not the cause: the table's pages are touched either way.

**Over 30 seconds** (`results-e2.json`, `go movetime 30000`, 2 rounds, working set in MiB at the time shown):

| Variant | 0.5 s | 1 s | 2 s | 5 s | 10 s | 20 s | 29 s | Median from 10 to 30 s | Private bytes at the end |
|---|---|---|---|---|---|---|---|---|---|
| Classical | 127 | 168 | 165 | 176 | 154 | 155 | 162 | 156.1, 155.9 | 612.5, 612.4 |
| Network, vector | 130 | 271 | 265 | 265 | 239 | 232 | 239 | 233.9, 236.1 | 617.4, 617.6 |
| Network, scalar | 129 | 180 | 177 | 182 | 157 | 153 | 158 | 152.1, 153.2 | 635.9, 637.1 |

The vector path jumps by about 100 MiB within the first second and keeps about 79 MiB of it. Private bytes, which include the committed heap, barely differ: the extra memory is committed pages that the vector path has touched, not more committed memory.

**Heap or not** (`results-e5.json`, `-XX:+AlwaysPreTouch`, 3 rounds): Classical 601.8, network 619.8, a gap of 18.0 MiB. Touching the whole heap at start removes about 83 of the 101 MiB, so that much of the gap lies in heap pages.

**Native memory tracking** (`results-e3.json`, `-XX:NativeMemoryTracking=summary`, read at exit, 3 rounds): the committed Java heap is 500 MiB in every run. Outside it, the vector path differs from Classical by about 5 MiB: code cache +1.5, metaspace +2.6, symbols +0.8, classes +0.2. Peak compiler arenas are 33.3 MiB for Classical, 35.8 for the vector path and 42.2 for the scalar path, so C2's own memory is not the difference. The peak working sets of these runs (170.3, 273.9, 185.6) equal the plain runs.

**Garbage collection** (`gc-logs.zip`, `-Xlog:gc*`, 3 rounds, round 1 quoted): Classical and the scalar path never collect. The vector path collects three times: heap 92 to 74, 94 to 75 and 167 to 75 MiB. At exit it uses 123.1 MiB of heap against 88.5 (Classical) and 91.4 (scalar), with 13 young regions against 6. The heap left after each collection is about 75 MiB, most of it the 64 MiB table, so what the vector path adds is garbage, not live data. G1 answers it by enlarging the young generation.

**Allocation** (`jfr-summary.txt`, one JFR recording per evaluator, `settings=profile`; weights are JFR's sampled estimates): the vector path's samples total 269.4 MiB, against 99.5 MiB for Classical. Both include the table's 64 MiB `long[]`. About 156 MiB is attributed to `dotCrelu` and its `product` helper under `NnueEvaluator.networkScore`, almost all of it `short[]` (140.3 MiB in total) from the vector loads' non-intrinsic path (`ShortVector.fromArray` to `ldOp`), and most of it in one burst 0.6 s after the first sample. Classical's recording has nothing comparable. No allocation samples follow the burst in this recording, which fits the JIT having compiled the kernel with the intrinsics by then, the point after which the Vector API's objects no longer reach the heap. Whether the burst comes from the first compilations or from a recompilation was not traced.

**Launch options, diagnostics only** (`results-e4.json`, 3 rounds, none adopted, since a jar cannot set them and they would move or hide the cost):

| Option | Classical | Network, vector | Gap |
|---|---|---|---|
| none (`results-e1.json`) | 171.6 | 272.6 | 101.0 |
| `-XX:TieredStopAtLevel=1` (no C2) | 133.7 | 295.1, and 46 s to reach depth 13 | 161.4 |
| `-Xmn32m` (young generation fixed at 32 MiB) | 170.9 | 240.6 | 69.7 |
| `-Xms188m` (the WSL JVM's initial heap) | 169.7 | 270.1 | 100.4 |

Without C2, Classical's peak is 38 MiB lower, which suggests C2's compilations account for about that much of it. The vector path never gets its intrinsics at that level, allocates throughout, and becomes unusably slow. A smaller fixed young generation takes 32 MiB off the gap, consistent with the young generation's growth.

**Output layer replaced** (`results-e6.json`, plain jars of the production head `0a1abb9d`, network named by `EvalFile`, 3 rounds; `output-layer-variants.diff`):

| Build | Peak | Over Classical |
|---|---|---|
| Classical | 171.1 | |
| Network, vector output layer (unchanged) | 273.2 | +102.1 |
| Network, `int` loop output layer, vector accumulator updates kept | 195.6 | +24.5 (25.7 MB) |

With an allocation-free output layer the gap falls within the rule. The remaining 24.5 MiB is about the off-heap share (18.0 MiB with the heap pre-touched) plus about 6 MiB that was not attributed, possibly the accumulator kernels' own allocations before compilation.

**Speed of the replacements** (`wsl-output-layer-screen.txt`, WSL, the production head against each variant, network bench to depth 13, 3 alternating rounds; every run searched 4,511,289 nodes, so both variants are exact):

| Variant | Median time | Ratio to the vector kernel |
|---|---|---|
| `long` reference loop (`dotCreluScalar`) | 24,720 ms against 11,516 | 2.15 |
| `int` loop (exact under the same `dotFitsInt` bound the vector kernel needs) | 18,402 ms against 12,281 | 1.50 |

The plan keeps an engine change only if the network's native time to depth is not worse than C's beyond 1.05. Both variants fail that by a wide margin on WSL, so no native timing was run, and neither change was kept.

## What is established and what is not

Established natively: the network path's excess is about 101 MiB. About 83 MiB of it is Java heap pages, touched because the vector output layer creates garbage until C2 compiles it with the intrinsics, and that excess persists for the life of the process (about 79 MiB from 10 to 30 seconds). About 18 MiB lies outside the heap. Replacing the output layer alone removes 77.6 MiB of the 102.1.

Not established: the split of the 18 MiB outside the heap beyond the native memory tracking categories (which account for about 5 MiB at exit; the rest is transient), the roughly 6 MiB left with the `int` loop, and how much of the native-versus-WSL difference comes from the heap defaults.

## Consequences and open decisions

- Step 4's peak memory rule stays failed on C.
- Excluding the start-up peak would not change the result: the sustained excess (about 79 MiB) is above the limit as well.
- Within the tested options there is a choice between memory and speed, which the plan leaves to the owner: keep the vector output layer and its memory (a rule decision), or take an exact allocation-free output layer that passes the memory rule but searches 1.5 times slower and would very probably also fail step 4's 0.80 NPS rule. A faster allocation-free kernel would be new performance work, outside this bounded investigation.

## Records

In `2026-12-19-empyrean-1-nnue-memory-data/`:

- `mem-series.ps1`: the sampling launcher, which starts the jar as the registered script does.
- `variants-*.json` and `results-*.json`: every variant and every run with its 100 ms samples; `results-registered-rerun.json` is the registered script's own output.
- `gc-logs.zip`: the GC logs of `results-e3.json`.
- `jfr_summary.py` and `jfr-summary.txt`: the allocation summary. The raw recordings are not kept, because they embed the host's paths and properties.
- `analyze_mem.py`: the per-variant summaries quoted above.
- `output-layer-variants.diff` (the `int` loop variant; the `long` variant is the first of its two edits alone) and `wsl-output-layer-screen.txt`.
- `SHA256SUMS`.
