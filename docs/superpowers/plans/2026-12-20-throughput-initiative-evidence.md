# Evidence inventory for a new computational-throughput initiative (read-only research, 2026-12-20)

Evidence inventory for the plan `2026-12-20-throughput-after-empyrean.md`, prepared read-only. Checkout read: develop at a2955e28 (merge of PR #544). All paths are relative to the repository root. Line numbers are the ones read in that checkout. Nothing was built, run, benchmarked or played for this inventory. Anything marked UNVERIFIED could not be confirmed from the records, and anything marked DERIVED is arithmetic on recorded numbers, not a measurement.

Short version of what the records say, before the detail:

- The Classical evaluator path has already had about 36 percent of its time-to-depth removed with identical search trees (paired native ratio 0.639 against v0.7.0 at depth 13, issue #400), then another 3 percent (#471 and #473 combined, 0.9681). The same-tree throughput items that were cheap and well understood are mostly done.
- Every CPU profile on record is of the Classical evaluator. No CPU profile of the Empyrean I (NNUE) path exists. The only NNUE profile on record is a JFR allocation profile for the memory investigation.
- The only claim-level estimate for what is left under identical trees is the closed tenfold study: a favourable Java-only ledger of 1.32x, a second critic's central 1.15x (docs/engineering/investigations/2026-12-15-tenfold-efficiency-research.md, section "Combination", lines 147 to 163). A target of about 20 percent (1.2x speed, time ratio about 0.83) sits inside that range and is not supported by any single measured item.
- Two tested ideas in the area of hypotheses 1 and 2 were rejected on the gate: staged TT-first move generation (#474, 0.9943) and cheap-first attack tests (B2a, 1.004). A third family, bucketed TT layouts, was a null result (no width selected).

---

## 1. The closed tenfold research: what it learned (do not reopen)

Status: closed permanently on 2026-12-17 by the owner. It is a decision to stop on evidence, not a proof of impossibility (docs/engineering/investigations/2026-12-15-tenfold-efficiency-research.md lines 5 and 69 to 77; docs/superpowers/plans/2026-12-15-tenfold-efficiency-research.md line 3). Look-again signals (lines 71 to 75) include "new evidence shows a design that could finish the same tree several times faster, beyond the 3.2x component bound". None of them is a task.

What transfers to a 20 percent throughput initiative:

1. Metric. Reported NPS cannot be used for same-tree throughput. Vex counts a node only when it reaches move generation (after TT, RFP, razoring, null-move exits) and leaves quiescence out. Moves made per counted node is 4.39 (#473; tenfold report lines 102 to 111). The judge is time to complete the same logical tree (paired native time to fixed depth). NPS is only a diagnostic when both builds search the same node count (docs/engineering/performance-regression-gates.md, section "NPS is diagnostic").
2. "Same tree" has three levels (tenfold plan lines 19 and report lines 104 to 110): (1) equal node totals and results on the 31-position signature (necessary, weak); (2) equal hash of the ordered node trace over a broad corpus; (3) an argument from the source that every decision reads the same inputs. Past Vex work reached only level 1 in the gate (plus differential oracles per item, see section 6). The TT contents and history tables feed back into the tree, so changing how they are sized or filled is a tree change.
3. Component bound. The 20 largest self times are 69.2 percent of samples, so deleting them entirely gives 3.2x. Largest single self time: alphaBeta 11.0 percent (1.12x if it vanished). All evaluation inclusive 21.1 percent (1.27x) (report lines 124 to 141; plan lines 27 to 41).
4. Java-only ledger (illustrative scenario, most favourable defensible values, report lines 147 to 163): early TT loads 6.0, table/draw exits without a make 0.5, position in a vector register 4.0, incremental attack state 9.0, evaluation memo net 5.0, quiescence memo 0 (overlap). Total 24.5 of 100 time units removed, so 1.32x, and the report says it "leans high" because the removals come from overlapping inclusive pools. Multiplying stand-alone factors would give 1.46x. A second critic using central values got 1.15x. A native port adds 1.3 to 1.48x (one reported Java to C ratio for a move generator, H10) with the caveat that it creates a second implementation to prove equal.
5. Per-hypothesis factors (report table, lines 284 to 308): H01 table memory stalls 1.05 (bound 1.09); H02 resolve exiting children at the parent 1.06 (bound 1.12); H03 incremental attack state 1.15; H04 position in a vector register 1.04 (bound 1.12); H05 exact subtree replay, quiescence only 1.06 (bound 1.17); H06 evaluation memo 1.10 (bound 1.27, hit rate unmeasured); H07 table move before generation, duplicate, 1.006 measured (#474); H08 evaluation cascade 1.12 (changes the tree if it returns a substitute score); H10 native build 1.5; H13 predict the child's bound 1.15. These factors are estimates built on the profile of 2026-12-07 and on other engines' reports.
6. Price of speed in Elo (measured, not transferred): Vex 0.8.1 loses 410 Elo (370 to 459, 400 games) at 6+0.06 against itself at 60+0.6, which is 123.4 Elo per doubling averaged (report lines 15 to 20). At that slope a build 10 percent faster is worth about 17 Elo and 1.3x about 49 Elo (report line 52). A 20 percent speedup is therefore worth roughly 30 Elo at the average slope (DERIVED: 123.4 x log2(1.2) = 32). The local slope at a given clock was not measured.
7. Limits the study itself states (report lines 323 to 330): its profile is 717 samples from one 2026-12-07 recording, "small and out of date"; no hardware-counter data (cache misses, branch mispredictions, IPC) was found, so stall costs are inferred from published latencies; investigators were one model family.
8. External-methods addendum (docs/engineering/investigations/2026-12-17-tenfold-external-methods.md): found no mechanism that makes Vex ten times more efficient. It says nothing that changes a 20 percent search-preserving target. Relevant side facts: self-adjusting-computation style reuse of earlier iterations is bounded at 1.75x if everything were reusable (line 93: earlier iterations hold 43 percent of reported nodes at both clocks); machine-found instruction sequences and early-stopping cascades are bounded by the 11 percent and 21.1 percent shares (lines 99 to 100). Three directions had no usable result: vectorized search on one core, learned control of alpha-beta, interval or dual bounds (lines 103 to 109).
9. Smaller findings the study kept (report lines 314 to 321): correction-history key XORs white and black pawns (Searcher.java:1511 at that time), TT `store` makes two volatile `AtomicLongArray.set` calls (TranspositionTable.java:287), large pages for the table need only a JVM flag and are untested, and "one pass counting evaluation repeats and quiescence repeats would price H05 and H06 together" (never run).

---

## 2. Benchmark tooling and gates (exact commands)

### 2.1 The gate (docs/engineering/performance-regression-gates.md)

- Workload: production jar, `--bench`, 31 positions, depth 13, fixed 16 MB hash, one thread, default JVM flags (tools/native-bench-pairs.ps1 line 66: `java --add-modules jdk.incubator.vector @jvm -jar <jar> --bench <Depth> @app`). `--bench` passes a constant false stop supplier, so the timed-search clock poll is invisible to it (docs/engineering/investigations/2026-12-05-post-v070-performance-research.md section 2.7).
- Commands (gate doc lines 20 to 23):
  - `pwsh tools/native-bench-pairs.ps1 -Variants variants.json -OutDir out -Pairs 7 -MinFreeMiB 4096`
  - `python tools/bench_gate.py out/runs.json --reference develop-<sha> --candidate <name>`
- `variants.json`: array of `{ "name", "jar", "jvmArgs": [..], "appArgs": [..] }`; jar paths are relative to the file (tools/native-bench-pairs.ps1 lines 5 to 13). Order of variants rotates every round (script lines 55 to 58).
- Script parameters (tools/native-bench-pairs.ps1 lines 18 to 25): `-Variants` (required), `-OutDir` (required, must not already hold `summary.json`), `-Pairs` (default 7), `-Depth` (1 to 64, default 13), `-MaxCpuPercent` (default 15), `-MinFreeMiB` (default 8192; the gate doc and all Phase 22 and later runs pass 4096). Preflight samples CPU 6 times 5 s and free physical memory, and throws when CPU mean exceeds the limit or memory is below the floor (lines 34 to 43). Outputs: `preflight.json`, `jar-sha256.json`, `raw-runs.txt`, `runs.json`, `summary.json`. It parses `Nodes searched:`, `Time : ... ms` and `NPS :` from bench output.
- `tools/bench_gate.py` (lines 36 to 38 and docstring lines 9 to 23): median over rounds of candidate time / reference time. Above 1.05 is FAIL (exit 1), above 1.03 is WARN (exit 0), at most 1.03 is PASS. Needs at least 5 rounds. INVALID (exit 2) when rounds are fewer than 5, a variant's node count changes between rounds, a variant is missing, a (variant, round) record is duplicated, a time, node count or NPS is not a positive finite number, or reference and candidate share a name. `nps_ratio` and `same_nodes` are reported and never enforced.
- Thresholds are "empirical initial defaults": identical-search ratios had per-round sd 1.5 to 1.9 percent and worst round 2.7 percent (gate doc lines 48 to 57). The gate only detects slowdowns. It says a build was not slower and "does not show that it sped anything up" (gate doc lines 27 and 67). A speedup claim therefore needs the median ratio and its round range, and a preregistered keep rule.
- Keep rules that were preregistered and enforced in practice: #474 required a median of 0.97 or better and was rejected at 0.9943 without relaxing the threshold (issue #474 comments 2026-12-10); #440 lazy move selection had a kill criterion of 0.97 or better and failed at 1.060 (issue #434 body).
- Tiers (gate doc lines 29 to 46): routine depth 13 (4,466,430 nodes at v0.7.0, "about 15 s", now about 10 s); extended depth 16, 5 rounds, 36,863,295 nodes at v0.7.0, 112 to 118 s per run, paired session about 20 minutes; milestone depth 20 only as a single profiling run (65.6 min), paired depth 20 impractical (about 11 hours). At depth 16 the fixed 16 MB table is under pressure (with 64 MB the same jar searches 23 percent fewer nodes and 10 of 31 best moves change), and the workload stays deterministic so paired timing remains valid.
- Noise facts: one build's single-run coefficient of variation is 0.8 to 1.4 percent (gate doc line 57); medians of different sessions differ by several percent (docs/engineering/investigations/2026-12-07-flux-baseline-and-candidates-data/MANIFEST.md line 143: v0.7.0 14,557 ms against 15,485 ms); the v0.8.0 jar drifted 5.3 percent between sessions (443,481 NPS on 2026-12-09, 466,994 in the v0.8.1 qualification; tenfold report line 118); in the Empyrean sessions Classical read 488,041 NPS (docs/engineering/investigations/2026-12-19-empyrean-1-reliability-fixes.md line 32) and 428,410 NPS (v8-full-engine.md line 68) on the same host, about 12 percent apart across sessions and builds. Only ratios paired inside one session are used. Single-round ratios inside a paired session ranged 0.877 to 1.027 in one identical-search pair (flux manifest line 28), so the median over 7 rounds is the only usable statistic.
- Other recorded gate facts: the host preflight CPU floor of 15 percent and 4,096 MiB is a benchmark floor and not the 8,192 MiB match floor (gate doc lines 69 to 73; memory note says pass `-MinFreeMiB 4096` for native benchmarks). Native Windows host is a Ryzen 7 7700X (docs/engineering/investigations/2026-12-05-post-v070-performance-research.md line 33; dev-entries/phase-20.md line 126), Windows JDK Azul Zulu 21.0.10+7 (dev-entries/phase-20.md line 126; docs/engineering/investigations/2026-12-09-chess22k-comparative-assessment.md line 391).

### 2.2 Other bench and measurement entry points

- `--bench [depth]` (UciApplication.java lines 266 to 290): reports Nodes searched, Time, NPS. `--bench-raw [depth]` (no per-eval timing instrumentation). `--bench-timing` (search-only nanoseconds, discards a depth-8 warmup per post-v070 research section 8.1 item 4). `--eval-type NNUE` and `--eval-file <path>` select the evaluator (UciApplication.java lines 258 to 264; engine-uci BenchRunner.java line 23). `--param-overrides <file>` (line 226).
- `--bench-node-accounting` (with `--bench` or `--bench-raw`): compiled out of a default JVM by `Board.NODE_ACCOUNTING` (a `static final` from `-Dvex.nodeAccounting`, issue #473). Prints `Node-accounting:`, `Node-accounting-exits:` and `Node-accounting-ratios:`. Example command (issue #473): `java --add-modules jdk.incubator.vector -jar engine-uci-0.7.0.jar --bench-raw 13 --bench-node-accounting`.
- Per-position signature harness: `tools/ReleaseComparisonHarness.java` (usage: `java --add-modules jdk.incubator.vector -cp <jar> tools/ReleaseComparisonHarness.java corpus.txt <depth> <hashMb> [warmupDepth]`, TSV columns index, depth, move, score, nodes, qnodes, tt_hits, elapsed_ns, pv; fresh Searcher and empty table per position). Committed signature: docs/engineering/investigations/2026-12-07-flux-baseline-and-candidates-data/sig-v070.tsv (v0.7.0 era counts). Also tools/release-comparison.ps1, and `TimedSignature.java` for the timed path (flux data folder).
- Profiling recipe: JFR needs `-XX:+UnlockDiagnosticVMOptions -XX:+DebugNonSafepoints`, otherwise samples are mis-attributed (the first recording charged 15.9 percent to a trivial castling method and was discarded). Report script: docs/engineering/investigations/2026-12-07-flux-baseline-and-candidates-data/jfr_report.py; driver `flux.ps1 -Mode jfr`. A `jdk.ExecutionSample#period=2ms` override gave about 1,000 samples, fewer than the period implies (flux manifest lines 138 to 143). Inlining skid is real: a leaf frame's share is not the share of that function's work (post-v070 research section 2.9, "JVM inlining and JFR attribution hazard"; the `updateCastlingAvailabilityForMove` 9.6 percent case).
- Timed-path measurement tools: tools/measure-307/timed_uci.py and the flux data folder drivers (`TimedDepth.java`, `PollCount.java`, `PollCost.java`, `timed.ps1`).
- Accumulator update timing hook exists in the NNUE evaluator (`enableAccumulatorTiming()`, `accumulatorUpdateNanos()`, NnueEvaluator.java lines 133 to 141), for opt-in measurement. No record shows it run on Empyrean I.
- Memory and start-up scripts for the network path (native): docs/engineering/investigations/2026-12-18-empyrean-1-qualification-data/native-startup-memory.ps1 (start-up to first `bestmove` of `go depth 1`, peak working set at depth 13), and `mem-series.ps1` (30-second working-set series), both used in docs/engineering/investigations/2026-12-19-empyrean-1-v8-full-engine.md lines 55 to 79.
- NNUE paired bench recipe actually used (docs/engineering/investigations/2026-12-19-empyrean-1-v8-full-engine-data/m3/variants-r5-nnue.json and run-step4-r5.sh): variants `classical` and `nnue` on the same bundled jar, the NNUE variant with `"appArgs": ["--eval-type", "NNUE"]`, run with `native-bench-pairs.ps1 ... -Pairs 7 -Depth 13 -MinFreeMiB 4096`. The gate run on Classical used variants `develop-bfc08c9b` and `v8` and returned 0.9955 PASS (m3/gate-verdict.json).

### 2.3 Host constraints (CLAUDE.md sections 4 and 6, plus records)

- Timing gate and thread scaling: native Windows only. CLAUDE.md section 4: the paired native time-to-depth gate (production `--bench`, 31 positions, depth 13) judged by `tools/bench_gate.py`; median ratio above 1.05 fails and above 1.03 warns; NPS is diagnostic; the old absolute NPS floor of 301,116 is retired. Section 6: SPRTs run on native Windows by default; threads=1 SPRTs may run on qualified WSL2 with its controls (docs/engineering/investigations/2026-11-24-wsl2-operational-qualification.md); time to depth gate, release comparisons, Lazy SMP and thread scaling stay native only. Relative NPS comparisons of two builds in one session on one host are allowed on qualified WSL2 as diagnostics.
- WSL2 runs about 18 percent lower in nodes per second than native (docs/engineering/investigations/2026-12-09-chess22k-comparative-assessment.md line 345; memory note). WSL2 `clock_gettime` vs Windows QPC differs for `System.nanoTime()` (post-v070 research section 8.1 item 2), which matters for the clock-poll cost. WSL reproduces only about half of the native memory difference of the network path (dev-entries/misc.md line 397).
- Never run two matches or a benchmark beside a match. A benchmark, profile or build needs a native window the owner approves (issue #400 "Compute and approval boundaries").
- JVM flags differ between the gate and matches: the gate uses default flags plus `--add-modules jdk.incubator.vector` (tools/native-bench-pairs.ps1 line 66); the Phase 20 SMP runs used `-Xms512m -Xmx512m -XX:+UseG1GC --add-modules jdk.incubator.vector` (dev-entries/phase-20.md lines 48 and 172). No record of a systematic JVM-flag comparison (GC choice, large pages, AlwaysPreTouch) was found. UNVERIFIED that none exists outside the files searched (docs, dev-entries, tools).

### 2.4 Node-count signatures (verify before planning; these differ across eras)

| Signature (31 positions, depth 13, Hash 16, 1 thread) | Nodes | Where |
|---|---:|---|
| v0.7.0 and the whole Flux first phase (sig-v070.tsv); the gate doc still names this as the reference signature | 4,466,430 | docs/engineering/performance-regression-gates.md line 31; issue #434 |
| After #419 (stale single-move score) through v0.8.0 and the #471, #473, #474 qualifications (called "the develop signature") | 4,439,253 | issues #471, #473, #474; docs/engineering/investigations/2026-12-10-runtime-candidates-time-to-depth-data/MANIFEST.md. That #419 caused the change from 4,466,430 is INFERRED, not read |
| Native bench at the #489 baseline (51a56af) | 4,363,463 | docs/engineering/investigations/2026-12-09-chess22k-comparative-assessment.md line 107 |
| Before the KPK bitbase | 4,360,731 | docs/engineering/investigations/2026-12-15-kpk-bitbase.md line 81 |
| Classical on develop after the KPK bitbase (v0.8.1) and on every Empyrean build and bundled jar | **4,393,349** | docs/engineering/investigations/2026-12-15-kpk-bitbase.md line 81; dev-entries/misc.md lines 381, 397, 426, 535; v8-full-engine.md line 44; distribution-readiness.md line 80; m3/gate-verdict.json |
| Empyrean I network (bundled, `--eval-type NNUE`, V8 output layer, `EvalFile` empty or `<empty>`) | **4,511,289** | docs/engineering/investigations/2026-12-19-empyrean-1-v8-full-engine.md line 44; distribution-readiness.md lines 78 to 79; dev-entries/misc.md line 535 |
| Network on the older jars of b0591ede | 3,791,685 (and 3,776,737 in another record) | distribution-readiness.md line 95; dev-entries/misc.md line 381. The change to 4,511,289 comes from the network path's search (razoring now follows the scoring evaluator, and the endgame handover), not from speed work |

The Classical value 4,393,349 matches the task's expectation and is recorded on every build up to the V8 merge. It was NOT re-run on a2955e28 for this inventory (no benchmarks allowed). PRs #543 and #544 after the V8 merge are build, licence and tooling changes per their titles in `git log`; whether they leave the bench unchanged is UNVERIFIED.

Recorded depth-16 signature (v0.7.0 era only): 36,863,295 nodes (gate doc line 35). No post-v0.8.1 depth-16 signature found.

### 2.5 Gates for tree equivalence and correctness that exist today

Tree identity (all level 1 or per-item differential oracles; none is a level 2 ordered node trace on develop):
- 31-position signature compared with the per-position `ReleaseComparisonHarness` TSV (move, score, nodes, qnodes, tt_hits, pv). Used in #425, #431, #434, #471, #474 ("all 31 rows equal on move, score, nodes, quiescence nodes, table hits, principal variation").
- `NodeCountRegressionTest` (pins depth 8 node counts at 16 MB for five FENs; FEN[2] is 9,579) and `SearchSwitchEffectTest` (pins the same 9,579) at engine-core test level (docs/engineering/investigations/2026-12-09-chess22k-comparative-assessment.md lines 72 to 93).
- `SearchRegressionTest` and `SearchRegressionSuite` (3 of 3), mate suite (50 positions at depth 8: "42 solved", issue #422), `MateTtRepetitionRegressionTest` (ply 109 warm mate distance, unstable even on develop per the memory note).
- Per-item differential oracles that already exist and can be reused: `GivesCheckDifferentialTest` (#420), `SquareLookupDifferentialTest` (#434, 149,611 moves checked inside searches), `BoardPawnHashIncrementalTest`, `PawnCacheConsistencyTest`, `PawnCacheAllocationTest` (#471), `NodeAccountingTest` with three exact identities (abEntries equals nodesVisited plus early exits; quiescenceNodes equals qMakes plus horizonToQ plus razorQCalls; abEntries equals the sum of makes and re-searches) (#473).
- A trace-hash equivalence test (ordered (ply, move index, move) hash plus a seeded-TT-move set) existed for #474 as `StagedTtMoveEquivalenceTest`, but only on the archived branch (tag archive/staged-tt-move-474). It is not on develop (no matching file in `git ls-files`).

Correctness:
- `PerftHarnessTest` (perft counts must pass before any Board or MoveGenerator commit, CLAUDE.md section 4), `MovesGeneratorLegalityTest`, `HasLegalMoveTest`.
- `EvalMirrorSymmetryPropertyTest` (100,000 positions per #471; required after every Evaluator change, CLAUDE.md section 4), `CoreTunerParityTest` (engine-tuner parity).
- Full regression: `mvn -pl engine-core,engine-tuner -am test` (CLAUDE.md section 3); CI groups `regression`, `nnue-mode`, `nnue-golden` (.github/workflows/ci.yml, nightly-nnue.yml).

NNUE parity and accumulator exactness:
- JUnit: `NnueIncrementalVsRebuildFuzzTest` (widths 8, 256, 264), `NnueAccumulatorVectorOpsEquivalenceTest` (scalar against vector `dotCrelu`, widths 8 to 264 and QA 127, 255, 1016), `NnueGoldenEvalTest`, `NnueFixtureGoldenEvalTest` (bench/nnue-corpus/*golden-evals.csv), `NnueOracleTest`, `NnueColorFlipSymmetryTest`, `NnueEvaluatorRebuildComparatorTest`, `NnueModeSearchRegressionTest`, `NnueEndgameKnowledgeTest`, `StrictNnueIntegrationTest`, `BundledNetworkTest`.
- Scripted: parity of the network's scores on 2,000 positions and colour flips (docs/engineering/investigations/2026-12-17-first-own-network-data/parity.py) and 100 searches with `NnueDebug` and 0 desync (accumulators.sh in the same folder). Recorded 2,000 of 2,000 exact and 100 of 100 (dev-entries/misc.md line 397).
- For a bit-exact NNUE speed change the natural identity gates are: bench nodes stay 4,511,289 with the same per-position vector, the parity script, the accumulator script, and `NnueIncrementalVsRebuildFuzzTest`. Issue #272 states the same acceptance (zero evaluation diffs against rebuild over 100k plies, widths 256 and 264).

---

## 3. Per-hypothesis findings

### Hypothesis 1: transposition-table access and memory latency (prefetch, bucket layout, entry size)

What the code is (engine-core/src/main/java/coeusyk/game/chess/core/search/TranspositionTable.java): two `AtomicLongArray` words per entry (check word `key ^ data`, then data word), 16 bytes per entry, entry count `sizeMb` over 16 rounded to a power of two capped at 2^24 (lines 62 to 67, 120 to 130). Data word packs score 30 bits, best move 16, depth 8, bound 2, generation 8 (header comment lines 15 to 21). Reads use `get` (volatile) and stores make two volatile `set` calls (lines 152 to 153, 272 to 288). There is no static evaluation in the entry and quiescence does not probe the table (chess22k assessment line 28; tt-architecture-research.md line 499).

Recorded measurements and conclusions:
- Profile share: `TranspositionTable.probeData` is 8.4 percent self and 8.9 percent inclusive (Classical, native, 717 samples, 2026-12-07; docs/engineering/investigations/2026-12-07-square-indexed-piece-lookup-data/jfr-lookup.txt lines 5 and 31). A probe happens at about every alpha-beta entry that is not a draw or horizon exit, DERIVED roughly 12 to 17 million probes per bench from the #473 counters (17,265,848 alpha-beta entries; 4,198,270 horizon hand-offs go straight to quiescence).
- Never measured: any prefetch or early-load variant (no Java prefetch API exists; docs/architecture/research/2026-12-10-tt-architecture-prior-art.md lines 117 and 130). Tenfold H01 prices an "early table load" at 1.05, bound 1.09, resting on "real prefetching gained 0.6 to 2.8 percent elsewhere (reported)" (tenfold report line 286). The 2026-12-05 research (section 4.2) rules out `__builtin_prefetch`-style intrinsics and says JNI or FFM per-node downcalls would cost more than the lookup.
- Never measured: large pages (`-XX:+UseLargePages`, `-XX:+UseTransparentHugePages`) for the table (tenfold report line 317; prior-art file line 118 says "whether they back a specific large long[] was not tested").
- Never measured: weaker memory ordering. Post-v0.7.0 research Category D / W2-5 proposes `getOpaque`/`setOpaque` for the table but "requires an independent JMM and publication analysis" (publication of `table`, `entryCount`, `mask` across `resize()`, `clear()` visibility, generation ordering on ARM64, SMPDIAG epochs) and is "Uncertain (1T small? / SMP medium)" (section 6.1 row W2-5). Status: not started, no issue found. Two volatile stores per `store()` is a fact of the code; the cost is not recorded.
- Tested, null: bucketed layouts. Four-way associative table, widths 1, 2, 4 at equal memory, native Windows, 2026-12-11 (docs/engineering/investigations/2026-12-09-chess22k-comparative-assessment.md section "Qualification results, S0 to S2", lines 95 to 192; archive tags archive/tt-four-way-bucket-on-407a1b4 and archive/tt-bucket-width-qualification-20261211). Outcome under a preregistered rule: no width selected, direct-mapped kept. Relevant numbers: paired gate reference vs width 1 scaffolding 0.9893; width 2 vs reference 1.0020, width 4 vs reference 1.0024; width 4 vs width 1 median time ratio 1.0136 with NPS ratio 0.9368 (about 6.3 percent more cost per node for the 64-byte bucket scan, with 4.8 percent fewer nodes at Hash 16). Warm timing at Hash 16: width 4 ratio 1.5502 (nodes +46.5 percent); at Hash 64: 0.3897 (nodes -58.4 percent). The study states the node swing across Hash sizes for one layout is as large as the layout effect, so node-count based conclusions are not stable (lines 182 to 189). This is a tree-changing experiment (bench signature changes by construction), not a same-tree throughput item.
- Entry size and cache-line alignment: width 2 and 4 buckets straddle cache lines in a Java `long[]` (data starts 16 bytes into the array, "Known costs" lines 240 to 241; D10 in the prior-art file lines 106 to 108); alignment is not controllable on the heap; an off-heap layout would be a separate design. Never measured.
- Workload caveat for any TT-latency work: the gate uses a fixed 16 MB table (gate doc line 31), the default Hash is 64 MB and external matches used Hash 64 or 256 (v8-full-engine.md line 92; chess22k assessment line 7). A 16 MB table is small beside the 7700X's last-level cache (L3 size is not in any record read, UNVERIFIED here, vendor spec of the 7700X is 32 MB), so the gate may understate DRAM latency effects of a larger table. No record compares probe cost at Hash 16 against Hash 64 or 256 for the same tree.
- Quotient coding and in-entry static eval: examined and "not recommended", predicted gain one or two percent (docs/architecture/research/2026-12-10-tt-architecture-research.md line 499; hypothesis H6 at line 83).

Credible remainder: an early-load or reordering trick to overlap the probe with make or evaluation (H01) and opaque or plain-ordering stores (W2-5) are the only untested same-tree TT items. Expected size per the records: at most 1.05 to 1.09 for the former (estimate), unmeasured for the latter. Needs a different probe workload (Hash 64 or larger) to be representative.

### Hypothesis 2: avoiding unnecessary make/unmake and position updates

Mostly already done. Merged, same tree, native paired time ratios:
- RFP stalemate check without generating all moves (`hasLegalMove`), #371: 0.766 (docs/engineering/investigations/2026-12-05-post-v070-performance-research.md line 44).
- Prune before making the move (`Board.givesCheck` decides LMP, futility and losing-capture prunes before `makeMove` and `onMake`), #420: median 0.944, every round below 0.95 (issue #271 comment 2026-12-07; issue #400).
- Clock read once in 1024 polls (timed path only), #421: 0.981 on the timed path (issue #271).
- Direct legal move filtering from bitboards, #425: 0.854 against develop bc9fd94 (issue #400). A separate B2b local candidate on top of #420 measured 0.872 (issue #422).
- Direct static exchange evaluation without make and unmake, #431 (issue #400; ratio not stated there).
- Square-indexed piece lookup, #434: 0.897 at depth 13 and 0.899 at depth 16.
- Incremental pawn key and single-array pawn cache, #471: 0.9739. #471 plus #473 integrated: 0.9681.

Tested and rejected:
- B2a cheap-first `isSquareAttackedBy`: 1.004 although the method held 4.6 percent inclusive in the v0.7.0 profile (docs/engineering/investigations/2026-12-07-flux-baseline-and-candidates-data/MANIFEST.md lines 20 to 30; archive/square-attacked-cheap-first). Lesson recorded: an inclusive share is an upper bound, not an expectation.
- Staged TT-first move generation, #474: 0.9943, same nodes, keep rule was 0.97. The records measured the opportunity exactly: 4,424,348 nodes reach move generation, 945,151 (21.4 percent) hold a legal table move, the table move cuts as first move in 540,434 (58.2 percent of eligible nodes), saving 23.4 generated moves and 2.15 SEE calls per such node; the 7 by 64 quiet-history snapshot paid at every eligible node is the suspected offset (an inference, not measured) (issue #474 and its comment of 2026-12-10; archive/staged-tt-move-474 at 273f262).
- Lazy move selection, #440: 1.060 against the square-lookup build (issue #434 final section; archive manifest in the 2026-12-07-lazy-move-selection-rejected-data folder).
- Allocation-only wins do not show in time: #368 cut TT.Entry allocation 32.15 to 13.63 B/node and measured 1.008 (post-v070 research line 68).

Counts that bound what is left (issue #473, 31 positions, depth 13, Classical, WSL, counts not speed): 4,439,253 reported nodes, 17,265,848 alpha-beta entries (3.889 per node), makes 16,767,257 in the move loop plus 2,620,899 in quiescence plus 98,978 singularity plus 13,471 root, so 19,500,605 (4.39 per node), 339,566 null makes, 402,913 legality make/unmake pairs still run by the generator (en passant and castling in the packed generator, king, pinned, special or in-check moves in the list generator). Early exits per reported node: RFP 1.579 (7,010,248), horizon hand-off to quiescence 0.946, TT cutoff 0.207 (919,555), razoring 0.117, null-move cutoff 0.038. These counts predate the KPK bitbase and #489 (so they are for the 4,439,253 tree, not 4,393,349) and are counts, not time. So per made move DERIVED: about 0.36 to 0.42 reach an RFP exit at the child (7.0M of 16.8M to 19.5M) and about 5 percent exit on TT or draw alone. The tenfold study reached the same number independently: "only 4.8 percent of made moves exit on the key alone" (report line 287) and "reverse futility exits are 0.36 per made move" (line 298).

Credible remainder:
- H02 "resolve exiting children at the parent" (1.06, bound 1.12): the 4.8 percent key-only exits are cheap to skip, but most exits (RFP at the child) need the child's exact evaluation, so a pre-make decision needs the child's evaluation. The tenfold coord-1 range was falsified.
- H13 predicting the child's bound (1.15 estimate) changes pruning inputs unless exact. It is the only item that attacks the 0.36 RFP-exit share and it was priced on an assumption the study itself corrected (0.66 assumed, 0.36 measured).
- Null moves (339,566 makes) and singularity (98,978) are small beside the 19.5M.
- The 402,913 legality make/unmake pairs are about 2 percent of makes. Replacing them is bounded by that.
- NNUE only: lazy accumulator materialization (issue #272 step 4) is bounded by the share of made plies never evaluated. DERIVED from the #473 counters: draw/ply exits (9,329) plus TT cutoffs (919,555) are about 0.93M of 19.5M makes (4.8 percent), and the RFP, razoring, null-cutoff and horizon children all do evaluate. The doc 2026-11-24-272-nnue-vector-candidates.md line 16 already says to count how many updated plies are never evaluated before building it; that count is derivable but was not recorded as such.

### Hypothesis 3: position copying and board-state manipulation (copy-make versus make-unmake, Board size)

What the code is (engine-core/src/main/java/coeusyk/game/chess/core/models/Board.java, 1,460 lines): 12 `long` piece bitboards plus three occupancy fields (lines 109 to 113), a private `int[64]` `pieceOn` array (line 118, from #434), `boolean[4]` castling availability (line 137, still), an `UnmakeInfo` pool of 768 entries each owning a `boolean[4]` copy (post-v070 research section 2.3 item 3), a lazily recomputed `attackedByWhite/Black` cache invalidated on each make (lines 124, 596 to 605, 954, 1033), `makeNullMove()` allocating a `NullMoveState` record (line 1108), zobrist stack arrays, incremental material and PST score (`incAdjust`) and the pawn key (line 149). Search boards are created from a FEN snapshot per `go` (`snapshotForSearch`, lines 150 to 187, allocating the full undo pool).

Measurements:
- Make plus unmake inclusive: `Board.makeMove` 6.8 percent and `unmakeMove` 4.0 percent (10.8 percent combined, tenfold report line 131 gives 10.8), `Board.incAdjust` 1.5 percent self, `Board.getBitboard` 1.5 percent self (jfr-lookup.txt lines 15 to 18, 34 and 38). All Classical, native, after #434, before #471 and #473.
- Piece lookup replaced: mailbox is done (#434, 0.897).
- Never tried or never measured: 4-bit castling rights with a `CASTLING_MASK[64]` (W2-2 second half), flat `long[13]` bitboards with incremental occupancy (W2-6, "Low-Medium, conditional on post-Batch-1 JFR"), eliminating the `NullMoveState` allocation, vector-register board copy-make (tenfold H04: 1.04, bound 1.12). No prototype or profile re-run exists after #434 for these. The 2026-12-05 research expected W2-6 to be "diminished after B1/B2b" (section 6.1) and the post-#434 profile shows `Board.getBitboard` and `Board.incAdjust` at 1.5 percent self each.
- Pooling and copy-per-ply on the NNUE side: accumulator stack is copy-per-ply (ADR-003: docs/adr/ADR-003-copy-per-ply-accumulator-stack.md; NnueEvaluator.java lines 116 to 131 and 195 to 203: two `System.arraycopy` of `width` shorts per make and per null move, then add or subtract feature columns in place). With a 256-wide network that is 1,024 bytes copied per make (DERIVED: 2 x 256 shorts x 2 bytes), then the delta is read and written again per changed feature. Issue #272 open items: O(1) `onMakeNull()` through an index stack, fused copy-and-delta in `onMake()`, lazy dirty-ply materialization (revisits ADR-003 and ADR-004). Candidates ranked in docs/engineering/investigations/2026-11-24-272-nnue-vector-candidates.md (written before Empyrean I existed, never timed). Issue #272 was un-deferred on 2026-12-18 and kept at P2 on 2026-12-19, with scope unchanged and "No work starts without the owner's approval of a native measurement window".
- No time breakdown of the accumulator update on Empyrean I exists (the documents say so: 2026-11-24-272-nnue-vector-candidates.md line 3, "there is no NNUE-mode timing breakdown on file", and the 12-19 and 12-20 records contain no accumulator share).

Credible remainder: board-state manipulation is about 10.8 percent inclusive on Classical, so even removing all of it is 1.12x (bound). Realistic fractions were priced at 1.04 (H04). The more promising copy-versus-delta question is on the NNUE path where each make copies 1 KB, but its share has not been measured on the network.

### Hypothesis 4: incremental attack information (maintained versus computed)

What exists:
- Classical evaluation computes mobility and attack sets inside `Evaluator.computeMobilityAndAttack` every evaluation: 5.3 percent self and 7.1 percent inclusive (jfr-lookup.txt lines 7 and 35). #349 (+7.09 percent median native NPS, identical nodes) already reused attack masks to remove `Board.recomputeAttackedSquares()` calls from evaluation (post-v070 research section 1.3 table). #145 and #147 merged mobility with king safety and filtered `hangingPenalty` (issue list).
- Attack tests for legality, check detection and SEE: `Board.isSquareAttackedBy` 3.8 percent self and 5.0 percent inclusive; `MagicBitboards.getBishopAttacks` 2.6 and `getRookAttacks` 2.2 percent self (jfr-lookup.txt). A cheap-first reordering (B2a) measured 1.004. `Board.givesCheck` 1.4 percent self (already pre-make since #420).
- `Board` keeps a lazily recomputed attacked-square bitboard pair (lines 596 to 605); it is invalidated on every make (lines 954, 1033), so it is recomputed from scratch per position, not maintained incrementally.

Never tried: true incremental attack maps (maintaining per-square or per-piece attack sets across make and unmake). Priced only on paper: H03 1.15 in the tenfold report (line 288), 9.0 time units in the ledger (line 156), "attack sets are rebuilt several times per position but the work involved is under a fifth of the time". The second critic's central total was 1.15x for the whole ledger.

Evaluator-dependence caveat: the Classical attack work in `evaluate` (about 7 to 21 percent of samples, depending on how it is counted) is not used by the NNUE path except where `classicalOwns` hands pawnless-with-bare-king and KPK endings to Classical (NnueEvaluator.java lines 229 to 249). NnueEvaluator holds a `ClassicalEvaluator` for that. So an incremental-attack program targeting evaluation helps Classical only; the legality, check and SEE attack tests are shared. The NNUE_PRD notes pawn hash and eval caches are classical-only (docs/NNUE_PRD.md line 187).

### Hypothesis 5: evaluation memoization (eval cache, pawn cache, static eval reuse via TT)

What exists:
- Pawn cache: single `long[]` with key and data adjacent, 16 bytes per entry, caches mg, eg and connected-pawn difference (#471). Hit rates on record are old Classical numbers: 96.1 percent (dev-entries/phase-13.md line 74) and 94.2 percent (dev-entries/phase-9.md line 471). No current hit rate. Classical only; NNUE does not share it.
- Correction history applies to the static eval (Searcher.java lines 1508 to 1528) and uses a key (`(whitePawns ^ blackPawns) * C >>> 52`) that the tenfold report calls lossy (it loses which side owns each pawn).
- Static evaluation is NOT stored in the TT and there is no position-keyed evaluation cache and no lazy evaluation (docs/architecture/research/2026-12-02-playing-strength-roadmap.md line 48, "Static eval in TT: not stored"; docs/engineering/investigations/2026-12-07-equilibrium-classical-eval-assessment.md section 5.2 line 213, "There is no TT static-eval cache and no lazy eval"). The singularity-search static-eval reuse idea was disproven by source reading (singularity search never re-enters the parent; post-v070 research section 3 table last rows).
- Evaluation call counts: DERIVED from the #473 counters, alpha-beta evaluates at most 17,265,848 minus 9,329 minus 4,198,270 minus 919,555, about 12.14M positions, plus quiescence stand-pat evaluations bounded above by 7,371,014 quiescence entries. This is an upper-bound style estimate and does not subtract in-check nodes. The older measured identity on 7b6cb75 was 20,234,639 static evaluations for 5,001,063 counted nodes (post-v070 research section 1.2).
- Evaluation share: `Evaluator.evaluate` 21.1 percent inclusive; `Searcher.evaluate` 18.3 percent inclusive (jfr-lookup.txt lines 25 to 27). Tenfold ledger: evaluation memo net 5.0 units after the incremental-attack step (report line 157). H06 factor 1.10, bound 1.27, "hit rate is unmeasured". H05 (quiescence-only exact replay) 1.06, bound 1.17; one earlier-iteration reuse bound of 1.75x if everything repeated (external-methods line 93).
- TT-stored static eval: "the candidate examined was the static evaluation, 16 bits, reused on a hit that does not cut ... only a fraction of those calls follow such a hit. Quiescence ... does not probe. The prediction is a gain of one or two percent ... This form is not recommended." (docs/architecture/research/2026-12-10-tt-architecture-research.md line 499). It would also change TT entry layout, hence bucket or quotient redesign.
- Single-pass instrumentation proposed but never run: count evaluation repeats and quiescence repeats to price H05 and H06 together (tenfold report line 319). Not found in any later record.

For NNUE the economics differ: per-call output-layer cost is about 33 ns (V8 kernel 32.7 ns per call, v8-full-engine.md line 51) against a DERIVED Classical evaluation cost near 100 ns per evaluation (2.1 s evaluation share in a 10 s bench over roughly 19.5M evaluations; both numbers rest on the 2026-12-07 Classical profile and the older counters, treat as order of magnitude only). The accumulator is already incremental, so a position-keyed cache saves less on the network path. UNVERIFIED for the network; no measurement exists.

---

## 4. Other hypotheses the records rank, and what is known about each

From the 2026-12-05 post-v0.7.0 research (docs/engineering/investigations/2026-12-05-post-v070-performance-research.md, section 6.1 ranked shortlist, status as of 2026-12-20):

| Id | Item | Status from issues and merged work |
|---|---|---|
| Pre-1 | stale `moveCount <= 1` score at MoveOrderer.java:164 | correctness fix #419, ratio 0.998, search behaviour change |
| B1 | pre-prune givesCheck before make | done, #420, 0.944 |
| B2a | cheap-first `isSquareAttackedBy` | rejected, 1.004 |
| B2b | direct legality | done, #425, 0.854 |
| B3 | direct SEE | done, #431 |
| B4 | timed-poll throttling | done, #421, 0.981 timed path |
| W2-1 | staged TT-first | rejected, #474, 0.9943 |
| W2-2 | mailbox (done, #434, 0.897) and 4-bit `castlingRights` (not done) | half done |
| W2-3 | incremental pawn key, pawn cache, classical cleanups | pawn key and cache done (#471, 0.9739). Not done: `KingSafety` shield masks, king-square reuse, incremental phase. Unmeasured |
| W2-4 | UCI per-`go` lifecycle: `new Searcher()` per `go` (about 3.6 MB Classical, 4.1 MB NNUE of allocation, throwaway 1 MB TT and pawn hash, warm pawn hash flushed each move), `position` replay building `getCurrentFEN()` per move, `snapshotForSearch()` FEN round trip, `parseSearchMoves` generating moves on every `go`, `lmrReductions` table rebuilt per Searcher | never measured, moved to #406 and #400 as deferred residuals (issues #270 comment 2026-12-10, #400 second phase). Effect only in timed play, invisible to `--bench`. DERIVED flags: `NullMoveState` and `Integer` boxing in `applyTtBound` remain (0.8 B/node), judged "minor hygiene" by #368's null result |
| W2-5 | TT opaque access | see hypothesis 1, not started |
| W2-6 | flat `long[13]` bitboards | conditional, not started |
| W2-7 | Lazy SMP polish | deferred, under #406 Confluence (deferred, P2, no children) |
| Cat-E | NNUE fused `onMake`, O(1) null, lazy accumulators | #272 open, unmeasured on Empyrean I |
| Cat-B | pin-blind SEE, staged full move ordering, quiescence MVV-LVA, lazy eval cutoff | tree-changing, require SPRT, not done. Staged ordering (TT first) was the rejected #474, lazy selection #440 rejected |

Other mechanisms with a number attached:
- Native build or AOT: H10 1.5 (reported one same-algorithm ratio 1.48 for a move generator), "a second engine to prove equal" (tenfold report line 295). The 2026-12-05 research puts native, JNI and FFM in "Do not pursue" (Category F item 3). Never prototyped.
- Warm-up and JIT: the owner's matches at 5+0.05 and 6+0.06 may be affected by cold JIT. "Whether Java warm-up still matters there has not been measured" (tenfold report line 250). Cold-start search data exists in the flux folder (coldstart-search.tsv, coldstart-short-limits.tsv, ColdStart.java) and the Flux manifest records that a fresh process given 1000 ms on the clock completes no iteration (lines 90 to 96, develop behaviour found while testing). Empyrean adds start-up +91 ms (v8-full-engine.md line 69) and Vector API allocation until C2 compiles `dotCrelu` (nnue-memory.md), both of which hit short games. Not a same-tree throughput item in the gate's sense, but a real throughput effect for fast controls.
- Time allocation H16 (2.0, speculative), table pressure and Hash (see hypothesis 1), and quiescence table probe (tree-changing, later candidate, chess22k assessment line 28).
- #489 stale-root-entry ordering fix saved 775,520 to 597,621 nodes with a planted stale entry at depth 10; it is a tree change already merged in the 51a56af baseline (issue #401 comment 2026-12-10).
- Search-tree shaping is the larger lever by the study's own numbers: node growth 1.89 per ply for Vex against 1.51 for Stockfish 19 (issue #401 rationale), null move 3.22x, reverse futility 3.75x, LMR at least 10.8x in the depth-16 ablation (issue #401 status). That is Horizon (#401) and needs SPRT, not this initiative's gate. Two recent tree-shaping attempts failed: adaptive null-move reduction (archive/493-adaptive-nmp-rejected, mate-discovery delay 69.2x nodes) and PV-aware LMR (archive/pv-aware-lmr-494, three test failures).

---

## 5. Profiling data on record (dates, evaluator)

All CPU profiles below are of the CLASSICAL evaluator. None is of the network.

| Date | Source | Build and condition | What it shows |
|---|---|---|---|
| 2026-11 (Phase 16) | docs/architecture/research/phase16-p16-2-canonical-1t-baseline.md; cited in post-v070 research line 76 | bc64c2a native JFR, 13,086 leaf samples, 73.1M nodes (pre-RFP) | makeMove and unmakeMove 37.6 percent, Evaluator 18.5 percent, MoveOrderer 14.5, MovesGenerator 14.2. Obsolete shape |
| 2026-11 (Phase 18) | cited post-v070 research line 77 | 6afc523 WSL2 JFR | makeMove 23.11, MoveOrderer 11.79, unmakeMove 9.95. Obsolete |
| 2026-12-03 | cited in issue #270 and post-v070 research | develop JFR allocation profile of depth-13 bench | TT.Entry 17.3 of 22 sampled B/node (fixed by #368), `Integer` boxing 0.8 B/node |
| 2026-12-04 | docs/engineering/investigations/2026-12-04-throughput-after-rfp-and-history.md; post-v070 research line 78 | 7b6cb75 WSL2 JFR, 2,524 samples, post-RFP pre-#371 | MovesGenerator.generate 35.2 percent (hasLegalMove 21.8), quiescence 19.4, evaluate 16.2, orderMoves 13.7, SEE 12.0, makeMove about 21.0. Obsolete after #371 and #372 |
| 2026-12-07 | flux data folder (v070.jfr, b1.jfr hashes only; jfr_report.py) | v0.7.0 and b1 native, with DebugNonSafepoints | isSquareAttackedBy 4.6 percent inclusive (basis for B2a); make and unmake from `filterLegal` 13.3 percent against 11.4 for those from SEE (issue #400 comment) |
| 2026-12-07 | docs/engineering/investigations/2026-12-07-square-indexed-piece-lookup-data/jfr-lookup.txt and jfr-develop.txt | native, 717 samples (lookup build) and 791 (develop), depth 13, after #425, #431 and #434, before #471, #473 | Latest CPU profile on record. Self: alphaBeta 11.0, orderMoves 9.2, probeData 8.4, Evaluator.evaluate 6.1, computeMobilityAndAttack 5.3, isSquareAttackedBy 3.8, filterLegal 2.8, getBishopAttacks 2.6, scoreMove 2.4, getRookAttacks 2.2. Inclusive: alphaBeta 83.8, Evaluator.evaluate 21.1, Searcher.evaluate 18.3, quiescence 14.8, orderMoves 14.5, generate 12.7, probeData 8.9, filterLegal 7.8, makeMove 6.8, unmakeMove 4.0, SEE 3.9. Also in docs/engineering/investigations/2026-12-15-tenfold-efficiency-research.md lines 124 to 135 |
| 2026-12-07 | direct SEE, direct legality and lazy-selection data folders (jfr-see.txt, jfr-legality.txt, jfr-lazy.txt) | Classical, candidate builds | per-candidate re-profiles |
| 2026-12-19 | docs/engineering/investigations/2026-12-19-empyrean-1-nnue-memory-data/jfr-summary.txt and nnue-memory.md | WSL, OpenJDK 21.0.13, one JFR per evaluator, ALLOCATION samples only | vector `dotCrelu` allocates about 156 MiB (sampled estimate) before C2 compiles it; a memory result, not a CPU profile |

Gaps stated by the records themselves:
- No post-#471, #473, #474 CPU profile. The tenfold study's profile has 717 samples, "one recording ... provisional", before #471, #473 and #475 (report line 124). A sampling error of about 2 points applies to shares near 11 percent (plan line 39).
- No hardware counter data (cache misses, branch mispredictions, IPC) anywhere (tenfold plan line 103; report line 325).
- No JFR CPU profile or time breakdown for the NNUE path (no accumulator-update share, no output-layer share, no eval share). Any plan that quotes a Classical share for "evaluation" must not carry it to Empyrean I.
- Classical evaluation share of 21.1 percent inclusive is at the top of the table even though self-time shares are only 6.1 percent plus 5.3 percent; the difference is its callees (pawn structure, king safety, mobility), so a profile-based ceiling depends on counting method.

Network path timing facts (native, same session, from v8-full-engine.md lines 65 to 79 and reliability-fixes.md line 32):
- Network NPS against Classical NPS on the same jar: 0.863 (369,808 against 428,410) for V8; 0.841 (410,303 against 488,041) for candidate C. Time to depth 13 of V8 against C: 0.984 (0.966 to 0.997). Classical on V8's jar against develop bfc08c9b: 0.9955 same nodes.
- Bench times DERIVED: Classical 4,393,349 nodes / 428,410 NPS about 10.3 s; network 4,511,289 / 369,808 about 12.2 s.
- Start-up +91 ms (402 against 311) and peak working set +53.3 MiB at depth 13 (222.3 against 169.0), sustained about 56 MiB at 30 s. The memory rule (32 MB) failed and was accepted by the owner as an opt-in cost. The #272 output-layer step is already in (V8 is merged via #541 as `NnueAccumulatorVectorOps` with int output weights; `git log` shows e178d26f and e5db07c7 on develop).

---

## 6. Where the same-tree room still looks credible, and how credible

Ordered by what the records support. "Bound" means the record gives a ceiling from a profile share.

1. Classical evaluation internals and attack information (H03, H06, W2-3 remainder): bound 1.27x if evaluation vanished (21.1 percent), tenfold factors 1.10 to 1.15 each, central combined 1.15x for the whole ledger. Evidence is old (2026-12-07 profile) and ignores #471. Applies to the Classical default only. Credible but each item needs a fresh profile and, for any cache, a hit-rate count first.
2. NNUE accumulator mechanics (#272 steps 2 to 4): size unknown. Network NPS is 0.863 of Classical, so raising network NPS to Classical's would be 1/0.863 = 1.16x (DERIVED), if the entire gap is accumulator and output-layer cost. (Amended 2026-12-20: this is a comparison with Classical's measured throughput, not an upper bound on network-path optimization; the network path also shares search, move generation and table costs with Classical, and its evaluator cost can fall below today's. Network-path work is measured against its own baseline.) The issue itself says "the recoverable throughput is bounded" (issue #272 comment 2026-12-18). This is the only hypothesis family that affects the evaluator Vex may ship.
3. TT early load and ordering (H01, W2-5): bound 1.05 to 1.09, never measured, no prefetch API, probe workload at Hash 16 may not represent play.
4. Board-state manipulation (H04, W2-2 castling int, W2-6): 10.8 percent inclusive; priced 1.04. Low priority per the records themselves.
5. Timed-play lifecycle (W2-4: per-`go` allocations, warm pawn hash flush, `position` replay FEN churn) and JIT warm-up: never measured, invisible to the gate, but affects every timed game. Needs a timed UCI measurement, tools exist (measure-307 `timed_uci.py`, flux `timed.ps1`).
6. Native port (H10): 1.3 to 1.48x (one reported ratio), second implementation to prove equal, and the 2026-12-05 research lists it as "do not pursue". Excluded from a Java initiative unless the owner decides otherwise.
7. Not same-tree and out of this gate: any change that alters pruning inputs (H08 evaluation cascade, H13 child-bound prediction when inexact, TT-stored static eval refinement under #287, quiescence TT probe, associative TT). These need SPRT under docs/engineering/strength-testing-policy.md (kind 2 to 4) and are Horizon's (#401).

A 20 percent same-tree target is therefore about the size of the study's favourable Java ledger (1.32x) with a margin for overlap, and larger than any single measured candidate other than the already-merged ones (0.854, 0.897, 0.944). Items 1 and 2 are the two with an identifiable share larger than 10 percent.

---

## 7. Gaps worth knowing before planning (not measured in any record read)

- A current CPU profile of Classical after #471 and #473, and any CPU profile at all of Empyrean I (use DebugNonSafepoints, see section 2.2).
- Share of NNUE time in accumulator copy and update, in the output layer, in move generation and legality; the `enableAccumulatorTiming()` hook exists but no result is recorded.
- Evaluation call count and repeat rate (cache hit potential) for either evaluator; the 12.14M figure above is derived, the older 20.2M figure is from a different tree.
- Probe latency as a function of Hash size on the same tree (Hash 16 against 64 or 256).
- Timed-play overheads on develop after #421: per-`go` Searcher construction, `position` replay, G1 humongous allocation, cold pawn cache each move, JIT warm-up at 5+0.05.
- Whether Vex's local Elo slope near the target time controls matches the 123.4 average (a 20 percent speedup's Elo value is DERIVED at about 32 Elo only if the slope is the average).
- Whether the Classical bench signature is still 4,393,349 on a2955e28 after #543 and #544 (expected yes, UNVERIFIED).
- Whether the gate doc's references to the 4,466,430 signature are stale: the doc still names `sig-v070.tsv` as unchanged. The identity reference for new work is the per-position vector of the chosen reference jar, which is how the Flux items were gated (issue #400 acceptance criterion 2; post-v070 research section 8.1 item 5 forbids hardcoding a total).

## 8. Sources read (all repository-relative)

- docs/superpowers/plans/2026-12-15-tenfold-efficiency-research.md
- docs/engineering/investigations/2026-12-15-tenfold-efficiency-research.md
- docs/engineering/investigations/2026-12-17-tenfold-external-methods.md
- docs/engineering/investigations/2026-12-05-post-v070-performance-research.md
- docs/engineering/investigations/2026-12-09-chess22k-comparative-assessment.md
- docs/engineering/performance-regression-gates.md
- tools/native-bench-pairs.ps1, tools/bench_gate.py, tools/ReleaseComparisonHarness.java
- docs/engineering/investigations/2026-12-07-square-indexed-piece-lookup-data/jfr-lookup.txt and MANIFEST.md
- docs/engineering/investigations/2026-12-07-flux-baseline-and-candidates-data/MANIFEST.md
- docs/engineering/investigations/2026-12-10-runtime-candidates-time-to-depth-data/MANIFEST.md
- docs/engineering/investigations/2026-11-24-272-nnue-vector-candidates.md
- docs/engineering/investigations/2026-12-19-empyrean-1-v8-full-engine.md, 2026-12-19-empyrean-1-reliability-fixes.md, 2026-12-19-empyrean-1-nnue-memory.md, 2026-12-20-empyrean-1-distribution-readiness.md, 2026-12-20-empyrean-1-adoption-recommendation.md, 2026-12-15-kpk-bitbase.md
- docs/architecture/research/2026-12-10-tt-architecture-research.md and 2026-12-10-tt-architecture-prior-art.md; docs/architecture/research/2026-12-02-playing-strength-roadmap.md; docs/engineering/investigations/2026-12-07-equilibrium-classical-eval-assessment.md
- dev-entries/misc.md (lines 370 to 445, 525 to 545), dev-entries/phase-23.md (lines 475 to 487), dev-entries/phase-20.md
- engine-core: TranspositionTable.java, NnueEvaluator.java, Board.java (line scans); engine-uci UciApplication.java (argument parsing)
- GitHub issues (repo coeusyk/chess-engine): #400 (body and 2 comments), #401, #405 (title only), #406, #422, #434, #270, #271, #272, #471, #473, #474, #535 and #541 (titles only)
- Annotated archive tags: archive/staged-tt-move-474, archive/tt-bucket-width-qualification-20261211, archive/tt-four-way-bucket-on-407a1b4, archive/square-attacked-cheap-first, archive/phase-28-search-overhead-307, archive/493-adaptive-nmp-rejected, archive/pv-aware-lmr-494, archive/tt-collision-policy

Not read in full, and so not relied on beyond what is cited: the tenfold study's data folder (it has none beside the report), docs/engineering/investigations/2026-12-04-throughput-after-rfp-and-history.md (only cited second-hand), the Phase 16 and Phase 18 profile documents, dev-entries/phase-22.md and the Lazy SMP records.
