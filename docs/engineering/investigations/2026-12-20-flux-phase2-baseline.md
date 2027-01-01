# Flux second phase: Slice 0 and Slice 1 baseline, profiles, counts, and hypothesis ranking

Date: 2026-12-20. Tracked in #545 under Flux (#400). Plan: `docs/superpowers/plans/2026-12-20-throughput-after-empyrean.md` (revision 2, merged in #549 at `1bce639f`).

## 1. Frozen baseline (Slice 0)

| Item | Value |
|---|---|
| Baseline commit | `af6c507f` (`origin/develop`, after the v0.9.0 back-merge `7b2815cd`; zero `engine-core` or `engine-uci` changes between `7b2815cd` and `af6c507f`) |
| Reference jar | `engine-uci-0.9.0.jar` built with `-Dvex.networkDir` pointing at a local network folder outside the repository (its network file is byte-identical to `networks/empyrean-1/empyrean-1.nnue`, SHA-256 below), SHA-256 `400df79efaaf431d0966a2042389b841b55d70d3d1a00e904789bed313876725` |
| Bundled network | Empyrean I (`vex-own-1`), SHA-256 `490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748` |
| Classical bench 13 signature | `4,393,349` nodes (31 positions, depth 13, Hash 16, 1 thread) |
| Empyrean I bench 13 signature | `4,511,289` nodes (`--eval-type NNUE`, 31 positions, depth 13, Hash 16, 1 thread) |
| 31-row reference vector (Classical) | `2026-12-20-flux-phase2-baseline-data/sig-ref-classical.tsv`, SHA-256 `300c2877a3e728fcfb5d0fd29a6a578040dcb3160abe43c63ab02fb44cfbda97` |
| 31-row reference vector (Empyrean I) | `2026-12-20-flux-phase2-baseline-data/sig-ref-nnue.tsv`, SHA-256 `3798f9a6a9d0b2e45557024b9e24d212ed8027de6625e7dc261a8ca7a95f9fb0` |
| Level-2 trace baseline (Classical, 364 pos, d7, Hash 16) | `trace-ref-classical-d7.tsv`, `3,695,786` nodes, `42,994,697` makes, combined hash `f834fdd08b22a92e`, SHA-256 `b59e2c15acee3cabcf50053436ca7099cd46033e49ecf2aa16814ca5608a3f0c` |
| Level-2 trace baseline (Empyrean I, 364 pos, d7, Hash 16) | `trace-ref-nnue-d7.tsv`, `2,193,115` nodes, `22,870,429` makes, combined hash `700861f6df60173b`, SHA-256 `463efd69dcdc2fcde341a89e6b297021431ab0678fa853a900df4a497195b4e6` |

Level-2 trace check: added `Searcher.TRACE_HASH` (read once from `-Dvex.traceHash`, registered in `SearchSwitches`, false by default so production builds fold it away), `OrderedNodeTraceHashTest` (direct swap test plus planted TT-move reordering tests on Startpos and Kiwipete, 2/2 pass when enabled), and `NodeTraceCorpusRunner.java`. Both 31-row reference vectors matched byte-for-byte with `TRACE_HASH` disabled. This instrumentation is not part of `develop`; it is preserved by the annotated tag `archive/flux2-baseline-and-profiles` (the `Searcher` `TRACE_HASH` switch and `OrderedNodeTraceHashTest`).

## 2. Native Windows JFR profiles (Slice 1, frozen baseline jar)

Host: Ryzen 7 7700X, Windows native Azul Zulu `21.0.10+7-LTS`.
Exclusive reservation: `2026-12-20T12:05:18Z` to `2026-12-20T12:08:11Z` (2 m 52 s, exit 0), holding the exclusive host lock named by `VEX_LOCK` (`docs/engineering/host-reservation.md`).
Preflight inside lock: mean CPU `4.23%`, free physical memory `9,497.6 MiB`.
Flags: `--add-modules jdk.incubator.vector -XX:+UnlockDiagnosticVMOptions -XX:+DebugNonSafepoints -XX:StartFlightRecording=...,settings=profile,jdk.ExecutionSample#period=1ms -jar ref-af6c507f-bundled.jar --bench-raw 16 --bench-timing` (plus `--eval-type NNUE` for Empyrean I).
Hardware counter tools present: `AMDuProfCLI=false`, `intel_pcm=false`, `perf` (WSL) absent; `wpr=true`, `typeperf=true` (OS utilities only, not direct per-function PMU cache/branch profilers). Recorded and proceeding with JFR plus exact counters.

Recordings:
- `classical-d16.jfr` (`1,452,645` bytes, SHA-256 `1b29d84e03a0f9621362c8da836542c113ba266831b92c5be46995f3063b14ee`): `30,226,777` nodes, `55,078 ms` (NPS diagnostic: `548,799`), `3,638` samples, `0` truncated stacks (SE at 5% share: `0.36` percentage points).
- `nnue-d16.jfr` (`1,848,987` bytes, SHA-256 `2fbe30444b2fce52ee79b6b9004d714c484f505863fddda54426c1b7cbc0f9e9`): `40,574,232` nodes, `76,299 ms` (NPS diagnostic: `531,779`), `4,817` samples, `0` truncated stacks (SE at 5% share: `0.31` percentage points).

Each evaluator is reported separately; no ratio is formed across evaluators.

### Classical depth 16 cost table (`3,638` samples)

| Method | Self % | Inclusive % | Notes |
|---|---:|---:|---|
| `MoveOrderer.orderMoves` | 9.3% | 15.2% | Lines 182 (115), 184 (76), 187 (38): insertion-sort shifting loop |
| `Searcher.alphaBeta` | 8.0% | 82.0% | Core search loop |
| `TranspositionTable.probeData` | 6.4% | 6.9% | Line 153 (`table.get(idx * 2)`): 224 of 233 self samples (96%) |
| `Evaluator.computeMobilityAndAttack` | 4.8% | 7.3% | Classical only |
| `Board.isSquareAttackedBy` | 4.0% | 5.2% | Shared legality/check attack test |
| `Evaluator.evaluate` | 3.8% | 20.5% | Classical only (`ClassicalEvaluator.evaluate` 19.7%) |
| `MagicBitboards.getRookAttacks` | 3.6% | 3.6% | Shared sliding lookups |
| `MoveOrderer.scoreMove` | 3.4% | 6.5% | Lines 262 (42), 250 (40), 243 (15) |
| `Piece.type` | 2.5% | 2.5% | |
| `MovesGenerator.filterLegal` | 2.3% | 7.6% | Shared (`MovesGenerator.generate` 14.6% incl) |
| `MovesGenerator.genPawn` | 2.2% | 2.9% | |
| `MagicBitboards.getBishopAttacks` | 2.0% | 2.0% | |
| `Board.getBitboard` | 1.8% | 1.8% | |
| `Board.makeMove` | 1.7% | 10.3% | `Board.unmakeMove` 1.6% self / 4.5% incl |
| `Board.getPiece` | 1.7% | 1.7% | |
| `Board.incAdjust` | 1.6% | 2.5% | |
| `StaticExchangeEvaluator.leastValuableAttacker` | 1.2% | | `StaticExchangeEvaluator.evaluate` 4.1% incl |
| `Evaluator.rookBehindPasserPacked` | 1.2% | | Classical only |
| `KingSafety.evaluatePawnShieldAndFiles` | | 2.4% | Classical only |
| `TranspositionTable.store` | | 0.7% | |

### Empyrean I (NNUE) depth 16 cost table (`4,817` samples)

| Method | Self % | Inclusive % | Notes |
|---|---:|---:|---|
| `ShortVector.intoArray` | 14.1% | 14.1% | Line 3377; 409 (8.5%) from `subtractFeature` in capture `remove` (line 140), 147 (3.0%) mover `remove`, 105 (2.2%) mover `add` |
| `MoveOrderer.orderMoves` | 8.0% | 14.2% | Lines 182 (146), 184 (84), 174 (42), 187 (37): insertion-sort shifting loop |
| `TranspositionTable.probeData` | 7.6% | 8.1% | Line 153 (`table.get(idx * 2)`): 356 of 368 self samples (97%) |
| `Searcher.alphaBeta` | 6.2% | 72.5% | Core search loop |
| `IntVector.reduceLanesTemplate` | 5.3% | 5.3% | Line 2789 via `Int512Vector.reduceLanes:337 <- dotHalf:104`: 255 of ~298 `dotHalf` samples (86% of output layer!) |
| `MovesGenerator.filterLegal` | 3.5% | 8.0% | Shared (`MovesGenerator.generate` 16.1% incl) |
| `Board.isSquareAttackedBy` | 3.5% | 4.4% | Shared legality/check attack test |
| `MoveOrderer.scoreMove` | 3.3% | 6.9% | Lines 262 (62), 250 (45), 259 (16) |
| `Piece.type` | 2.8% | 2.8% | |
| `MagicBitboards.getRookAttacks` | 2.4% | 2.4% | |
| `MovesGenerator.genPawn` | 2.2% | 2.2% | |
| `Board.givesCheck` | 2.1% | 2.1% | |
| `Board.incAdjust` | 2.0% | 2.0% | |
| `Board.getPiece` | 1.6% | 1.6% | |
| `MagicBitboards.getBishopAttacks` | 1.4% | 1.4% | |
| `Board.makeMove` | 1.3% | 9.2% | `Board.unmakeMove` 1.1% self / 4.0% incl |
| `NnueEvaluator.onMake` | | 1.4% | Caller frames of `add`/`remove` sit under `FeatureExtractor.forEachChange` (15.3% incl) |
| `NnueEvaluator.onMakeNull` | | 0.0% | Negligible in JFR |
| `NnueAccumulatorVectorOps.dotHalf` | | 6.2% | `networkScore` / `dotCrelu` 5.7% incl |
| `StaticExchangeEvaluator.evaluate` | | 3.8% | |

Key structural finding on Empyrean I: **~22.5% of total runtime** sits in two NNUE kernels:
1. `FeatureExtractor.forEachChange` + `onMake` (~16.7%): every move runs 2x `System.arraycopy` (1 KB total) followed by 2 to 4 separate `ShortVector` read/modify/write passes over the same 512-byte accumulator arrays. Captures (`32.4%` of all moves) pay **4 full writes per perspective** and show `8.5%` of total runtime on the final `blackAcc` capture `intoArray`.
2. `Int512Vector.reduceLanes` inside `dotHalf` (**5.3% self**, 86% of the entire output layer): horizontal lane reduction is called twice per evaluation (`us` and `them`).

## 3. Exact counts (Slice 1, depth 13, Hash 16, 31 positions, WSL diagnostic)

Node accounting (frozen jar, zero residuals):
- **Classical**: `nodes=4,393,349`, `qnodes=7,021,969`, `ab-entries=16,859,475`, `root-makes=13,573`, `ab-makes=16,366,482`, `singular-makes=96,285`, `null-makes=333,157`, `q-makes=2,438,852`, `legality-makes=362,334`, `tt-cuts=955,518`, `rfp=6,783,912`, `razor-q-calls=544,678`, `null-cuts=163,471`, `horizon-to-q=4,038,439`, `draw-or-boundary=9,514`.
- **Empyrean I**: `nodes=4,511,289`, `qnodes=6,839,549`, `ab-entries=17,626,332`, `root-makes=15,281`, `ab-makes=17,134,286`, `singular-makes=98,607`, `null-makes=327,423`, `q-makes=2,143,945`, `legality-makes=349,004`, `tt-cuts=755,519`, `rfp=7,504,352`, `razor-q-calls=1,416`, `null-cuts=150,524`, `horizon-to-q=4,694,188`, `draw-or-boundary=9,045`.

One-pass repeat and NNUE breakdown counters (`slice1-counts-d13.txt`, temporary detached worktree removed immediately after collection):
- **Classical**: `tt_probes=12,812,059`, `tt_hits=2,016,218` (`15.74%`), `pawn_hits=18,084,654`, `pawn_misses=560,746` (`96.99%` hit rate), `eval_calls=18,552,189`, `eval_repeats=6,071,632` (**`32.73%`**), `qeval_calls=6,696,185`, `qeval_repeats=1,253,970` (**`18.73%`**).
- **Empyrean I**: `tt_probes=12,923,759`, `tt_hits=1,835,111` (`14.20%`), `eval_calls=18,704,281`, `eval_repeats=5,717,132` (`30.57%`), `qeval_calls=6,536,701`, `qeval_repeats=1,083,901` (`16.58%`).
  - `nnue_onMake=19,392,119`, `nnue_onMakeNull=327,423`
  - `read_plies=18,681,902`, `unread_plies=1,037,640` (**`5.26%`** unread)
  - Move types: `quiet=12,817,862` (`66.1%`), `capture=6,278,766` (`32.4%`), `promo=191,252` (`1.0%`), `castle=99,346` (`0.5%`), `ep=4,893` (`0.03%`)
  - `nnue_network_calls=18,730,461`, `nnue_classical_owns=31,145` (`0.17%`)
  - Diagnostic `nanoTime` breakdown (includes per-call `nanoTime` overhead; shares come from JFR): `acc_hook=2,861.8 ms`, `make=1,876.3 ms` (`copy=535.7 ms`, `delta=1,340.6 ms`), `null=9.1 ms`, `score=780.3 ms`, `classical=16.8 ms`.

## 4. Timed-play lifecycle diagnostic (WSL, Hash 64, `MoveOverhead=30`)

- **Classical**: `startup=292.5 ms`, `cold_d1=5.4 ms`, `cold_d6=14.6 ms`, `cold_50ms_wall=17.3 ms`, `replay_44ply_median=1.13 ms`, `warm_d1_median=1.28 ms`, `pos_fen_median=0.24 ms`.
- **Empyrean I**: `startup=316.9 ms`, `cold_d1=55.0 ms`, `cold_d6=51.2 ms`, `cold_50ms_wall=21.3 ms`, `replay_44ply_median=0.88 ms`, `warm_d1_median=1.49 ms`, `pos_fen_median=0.22 ms`.

Warm per-`go` lifecycle overhead is ~1 ms; cold NNUE `d1=55 ms` reflects the already-documented Vector API cold compilation cost.

## 5. Committed hypothesis ranking (before any Slice 2 implementation)

Ranked by expected verified gain, evaluator impact, and simplicity (retention rule unchanged per plan revision 2; 3 percent is a prioritization guideline, confirmation requires two independent 7-round native paired sessions with 95% bootstrap CI on pooled per-round log ratios entirely below 1.00).

| Rank | Hypothesis | Measured share | Plausible fraction removed | Predicted time ratio | Evaluators | Complexity | Correctness risk | Isolating experiment |
|---:|---|---|---:|---:|---|---|---|---|
| 1 | Fused copy-and-delta NNUE `onMake` (replace 2x `System.arraycopy` + separate `remove`/`add` loops with single-pass fused `dst[i] = src[i] - wRem + wAdd (- wRem2)`) | 16.7% (NNUE `forEachChange` 15.3% + `onMake` 1.4%) | 45% to 65% | 0.89 to 0.93 | Empyrean I only | Low-Medium | Low (bit-exact short wraparound) | Branch `perf/nnue-fused-onmake`; differential test vs scalar rebuild + fuzz + parity + accumulators + 31-row + 364-pos trace |
| 2 | NNUE output-layer reduction (`dotCrelu` / `Int512Vector.reduceLanes` 5.3% self: fuse `us` + `them` accumulation, test single reduction / 256-bit / manual or `LongVector` reduction to avoid JDK 21 `Int512Vector.reduceLanesTemplate` bottleneck) | 5.3% to 6.2% (NNUE) | 50% to 80% | 0.958 to 0.974 | Empyrean I only | Low | Low (bit-exact int sum) | Branch `perf/nnue-dot-reduce`; unit test vs `dotCreluScalar` across widths 8..264 + parity + 31-row + 364-pos trace |
| 3 | Classical exact evaluation memoization (direct-mapped position-keyed `long[]` cache, exploiting measured 32.73% repeat rate) | 20.5% (Classical `Evaluator.evaluate`) | 15% to 24% net after probe overhead | 0.951 to 0.970 | Classical only | Low-Medium | Medium (verify exact key equality / no dependence on halfmove, castling, EP) | Branch `perf/classical-eval-cache`; differential test against uncached eval on 100k positions + mirror symmetry + 31-row + 364-pos trace |
| 4 | `MoveOrderer.orderMoves` stable fast-path (skip shifting zero-score quiet moves when no negative scores exist, or reduce work inside lines 182 to 187 without altering tie-breaking) | 9.3% self Classical / 8.0% self NNUE (lines 182-187 ~6.3% / ~5.5%) | 15% to 35% | 0.978 to 0.991 | Both | Low | Low (exact identical ordering) | Branch `perf/order-moves-fastpath`; differential test against reference `orderMoves` on random tied/untied inputs + 31-row + 364-pos trace for both evaluators |
| 5 | Classical `Evaluator` micro-cleanups (`rookBehindPasserPacked` 1.2% self, `KingSafety.evaluatePawnShieldAndFiles` 2.4% incl: reuse king squares and precompute shield/file masks) | 3.6% (Classical) | 30% to 50% | 0.982 to 0.989 | Classical only | Low | Low | Branch `perf/classical-eval-micro`; differential test vs reference + mirror symmetry + 31-row + 364-pos trace |
| 6 | `TranspositionTable` memory ordering (`getOpaque`/`setOpaque`, W2-5) | `probeData` 6.4% Classical / 7.6% NNUE (96%+ at line 153 cache miss); `store` ~0.7% | 5% to 20% (likely small: line 153 is DRAM/L3 miss, not fence) | 0.985 to 0.997 | Both | High (concurrency/JMM) | High (requires JMM publication proof + owner escalation before retention) | Defer behind ranks 1 to 5; escalate before retaining |

Explicitly deprioritized or dropped on Slice 1 evidence:
- **NNUE lazy accumulator materialization (#272 step 4)**: unread plies are `5.26%` (`1,037,640 / 19,719,542`), which after fused `onMake` shrinks to ~0.4% to 0.5% (below measurement uncertainty of ~1%). Dropped unless re-profile after rank 1 shows larger residual.
- **NNUE `onMakeNull` O(1) index stack (#272 step 3)**: `0.0%` in JFR (`9.1 ms` diagnostic, `327,423` calls). Standalone gain is negligible (<0.2%). Dropped as standalone.
- **Board state (`castlingAvailability` 4-bit mask, `NullMoveState` removal, flat `long[13]` bitboards)**: `makeMove` self is `1.3%` to `1.7%`, `getBitboard` `1.3%` to `1.8%`. Low expected gain; revisit only if ranks 1 to 5 leave room inside budget.
- **Timed-play lifecycle (W2-4)**: warm per-`go` overhead is ~1 ms (`pos_fen` 0.23 ms, `replay_44ply` ~1 ms). Invisible to `--bench`.
- **Previously rejected**: staged TT-first (#474), cheap-first `isSquareAttackedBy` (B2a), lazy move selection (#440), bucketed TT layouts, TT-stored static eval. Not retried.
