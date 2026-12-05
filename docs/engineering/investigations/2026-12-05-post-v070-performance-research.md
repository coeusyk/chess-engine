# Post-v0.7.0 Performance Research Investigation

**Date:** 2026-12-05 (amended 2026-12-05 after implementation-readiness review)
**Baseline:** `develop` at `2ac3edc` (post-LMP; v0.7.0 release process still active, so all implementation gates below anchor to the final frozen v0.7.0 release baseline rather than a hardcoded intermediate node total)
**Scope:** Research-only throughput investigation covering `engine-core` and `engine-uci` (Java 21, Classical primary, NNUE secondary). No production code was modified and no profiling, builds, or matches were launched.

## Executive Summary

Between Phase 16 and the integrated LMP milestone, Vex cut its 31-position depth-13 benchmark workload from `73,089,246` counted nodes (`218.267 s` native) to `4,269,228` counted nodes (`~14.5 s` native). Most of that reduction came from search-tree fixes and pruning (Phase 18 repairs, Phase 21 PVS/window fixes, RFP `#360`, LMP `#372`), alongside three genuine per-node runtime wins: Classical quick wins (`#349`, `+7.09%` median native NPS), vectorized NNUE `dotCrelu` (`#313`, `+65.36%` median NNUE NPS on WSL2), and the RFP legal-move existence shortcut (`#371`, `-23.4%` native time-to-depth with identical nodes).

Those search changes reshaped the engine's cost profile. Post-RFP, `Searcher.alphaBeta` evaluates roughly four times as many positions as it counts as visited nodes (verified on `7b6cb75`: `20,234,639` static evals and `14,587,551` RFP exits for `5,001,063` counted nodes). Post-LMP, non-PV nodes at depths 1 to 3 prune large numbers of late quiet moves, yet `Searcher.alphaBeta` still runs full `board.makeMove`, `evaluator.onMake`, `board.isActiveColorInCheck`, `evaluator.onUnmake`, and `board.unmakeMove` on every pruned move solely to check whether it delivers check. Meanwhile, fixed-depth `--bench` masks timed-search overhead completely because `--bench` passes `() -> false` as `shouldStopHard`, whereas every timed UCI game polls `System.nanoTime()` and divides by `1_000_000L` on every `alphaBeta` and `quiescence` entry.

One major evidence gap governs implementation order: **no post-`#371` / post-LMP JFR profile exists**, and **no post-RFP native Windows timed-UCI baseline exists**. All published JFR shares (`Phase 16`, `Phase 18`, and the Dec 4 pre-`#371` WSL2 recording on `7b6cb75`) predate `#371` (`-23.4%` time) and `#372` (`-28.3%` time). Running the minimal baseline profiling plan in Section 8 against the final frozen v0.7.0 release artifact must precede code changes so fresh post-release shares confirm final implementation order.

### Highest-Value First Implementation Batch (After Phase 0 Baseline)

Broad multi-mechanism bundles have been split into single-purpose, independently measurable candidates that target genuine runtime savings (CPU work, cache pressure, and timed clock overhead) rather than allocation counts or reported NPS in isolation.

- **Prerequisite Correctness Fix (`Pre-1`): `MoveOrderer.java:164` (`moveCount <= 1`) stale-score hazard.** Separated from staged move ordering. Needs a deterministic reproduction (Section 2.5.1) establishing actual pruning impact and a per-position check across the 31 bench positions before any move-ordering work begins.
- **Batch Item 1 (`B1`): Pre-prune `givesCheck(board, move)` + pruning before `makeMove`/`onMake`** (`Searcher.java:1422-1504`). Eliminates full board mutation, check queries, and NNUE accumulator copies on moves pruned by LMP, futility, and losing-capture pruning, plus deduplicates repeated `isCapture`/`isQuietMove` calls. Policy Kind 1.
- **Batch Item 2 (`B2a` + `B2b`): `Board.isSquareAttackedBy` ray guards (`B2a`) and `MovesGenerator` direct legality (`B2b`)** (`Board.java:1126-1144`, `MovesGenerator.java:228-242, 605-641, 701-789, 832-1051`). Two independent Kind 1 PRs: `B2a` checks cheap attackers first and guards ~860 KB magic tables with `ROOK_RAYS`/`BISHOP_RAYS`; `B2b` eliminates `makeMove`/`unmakeMove` from `filterLegal` (king, castling, pins, EP, evasions), skips the redundant check call inside RFP `hasLegalMove`, adds `BETWEEN_BB[64][64]`, uses `AttackTables` in `genKnight`/`genKing`, and shares `pinnedBB` across Q-search stages.
- **Batch Item 3 (`B3`): Exact-pin local-bitboard SEE + cheap-attackers-first `bitboardLva` + lazy Q-search SEE** (`StaticExchangeEvaluator.java:40-203`, `Searcher.java:2261-2336`). Separated from staged TT-first; removes `Board.makeMove`/`unmakeMove` and eager dual magic lookups from SEE while keeping exact pin semantics (Kind 1), and skips post-cutoff SEE in Q-search.
- **Batch Item 4 (`B4`): Timed-search polling throttling + precomputed `hardDeadlineNanos`** (`Searcher.java:1209, 2172`, `TimeManager.java:148-169`). Separated from TT memory ordering and UCI reuse; throttles `shouldStopHard` while keeping `go nodes N` unthrottled and guarding slow paths (online Syzygy probes, tight budgets). Targets real timed UCI games and SPRT throughput.

Second-wave candidates (staged TT-first after 4-axis equivalence verification, `Board` mailbox + 4-bit castling, Classical `Evaluator` + incremental `pawnZobristHash` preserving all `EvalParams`/`EvalConfig`/tuner contracts, UCI per-`go` persistent `Searcher` reuse, and `TranspositionTable` opaque access after an independent JMM/publication proof) are sequenced cleanly in Section 7.

---

## 1. Current Performance Architecture and Verified Evidence

### 1.1 Historical Trajectory (31-Position `--bench`, Depth 13, 1T, Hash 16 MB, Classical)

All native timings below come from repository records on the owner's Windows Ryzen 7 7700X host; WSL2 figures are explicitly labeled and are never mixed into native comparisons.

| Milestone | Commit / PR | Counted Nodes | Median Time | Median NPS | Primary Source |
| :--- | :--- | ---: | ---: | ---: | :--- |
| Phase 16 baseline | `bc64c2a` | 73,089,246 | 218.267 s (native) | 334,861 | [phase16-p16-2-canonical-1t-baseline.md](../../architecture/research/phase16-p16-2-canonical-1t-baseline.md) |
| Phase 18 correctness repairs (P18-5) | `6afc523` | 24,780,049 | 73.471 s (P18-5; note WSL2 record, see footnote) | 337,276 | [phase-18.md](../../../dev-entries/phase-18.md), [phase18-search-contract-qualification.md](../../architecture/research/phase18-search-contract-qualification.md) |
| Phase 21 Stage 5 control (pre-PVS fix) | `d3a56ff` | 24,780,049 | 71.795 s (native) | 345,150 | [phase21-stage5-native-throughput-review.md](../../architecture/research/phase21-stage5-native-throughput-review.md) |
| Phase 21 PVS/window fixes (v0.6.0) | `e90d3d4` | 21,713,284 | 62.732 s (native; Dec 3 re-check: 63.875 s) | 346,127 (339,933) | [phase21-stage5-native-throughput-review.md](../../architecture/research/phase21-stage5-native-throughput-review.md), [phase-22.md](../../../dev-entries/phase-22.md) |
| Pre-RFP `develop` (post-`#349`) | `f74a264` | 22,431,869 | 62.6 s (native) | 358,159 | [phase-22.md](../../../dev-entries/phase-22.md) |
| Reverse futility pruning (RFP) | PR `#360` | 4,213,995 | 22.6 s (native) | ~186k | [phase-22.md](../../../dev-entries/phase-22.md) |
| RFP + persistent quiet history | `7b6cb75` (`#362`) | 5,001,063 | 26.6 s (native; Dec 4 pre-`#371` pair: 25.019 s) | ~188k (199,890) | [2026-12-04-throughput-after-rfp-and-history.md](2026-12-04-throughput-after-rfp-and-history.md) |
| RFP `hasLegalMove` shortcut | PR `#371` | 5,001,063 | 19.240 s (native; ratio `0.766`, `-23.4%`) | ~260k (`+30%`) | PR `#371`, [phase-22.md](../../../dev-entries/phase-22.md) |
| Late move pruning (LMP) | PR `#372` | 4,269,228 | ~14.5 s (native; ratio `0.717` vs base, `-28.3%`) | ~294k | PR `#372`, [phase-22.md](../../../dev-entries/phase-22.md) |

*Environment note on Phase 18:* P18-5 (`6afc523`) recorded `24,780,049` nodes, median `73,471 ms` (`73.471 s`), `337,276 NPS` across seven `--bench-raw` runs ([phase-18.md](../../../dev-entries/phase-18.md) L288-306; [phase18-search-contract-qualification.md](../../architecture/research/phase18-search-contract-qualification.md) L147-192 notes that closure run was executed on WSL2 Ubuntu 24.04.4 on the same Ryzen 7 7700X host). The subsequent native Windows measurement of the same `24,780,049`-node search (`d3a56ff`, Phase 21 Stage 5 control) recorded median `71.795 s` (`345,150 NPS`). Both rows are retained so no provenance is lost.

### 1.2 Why Reported NPS Dropped After RFP (and Why Node Accounting Stays Fixed)

In `Searcher.alphaBeta` (`Searcher.java:1203-1370`), `nodesVisited++` sits at line `1370`, after TT cutoffs, static evaluation, RFP (`L1319`), razoring (`L1325`), and NMP (`L1343`). On `7b6cb75`, the Dec 4 investigation established the exact counter identity across the 31-position bench:

- `20,234,639` `alphaBeta` static evaluations
- `14,587,551` RFP early exits (`2.9x` counted nodes)
- `493,699` razoring returns
- `152,326` null-move cutoffs
- `5,001,063` counted `nodesVisited`

Each RFP exit pays for TT probe, draw checks, `isActiveColorInCheck()`, `evaluate(board)`, correction-history lookup, and `hasLegalMove()` without incrementing `nodesVisited`. Consequently, reported NPS fell from `358k` to `~188k` even while time-to-depth dropped from `62.6 s` to `26.6 s`. Changing node accounting would corrupt cross-commit comparability without accelerating search by a single millisecond; fixed-depth native time-to-depth and realistic timed-search depth/nodes remain the true throughput metrics.

### 1.3 Already-Addressed Bottlenecks and Lessons Learned

| PR / Issue | Change | Measured Outcome | Takeaway for Post-v0.7.0 |
| :--- | :--- | :--- | :--- |
| PR `#313` (`#272` Step 1) | Vectorized NNUE `dotCrelu` (`ShortVector` + `IntVector`) | `+65.36%` median NNUE NPS (WSL2, identical `112,142,129` nodes) | Vector API pays off strongly on dense contiguous dot products; NNUE eval is no longer the main scalar bottleneck. |
| PR `#323` (`#270` terminal) | `evaluateTerminal` uses `board.isActiveColorInCheck()` instead of `Board.isCheckmate()` | Sampled allocation `-11%` Classical (`55.8 -> 49.5 B/node`), `-48.5%` NNUE (`24.85 -> 12.8 B/node`), young GC halved in NNUE | Eliminated hot-path `List<Move>` allocation on checkmates/stalemates. |
| PR `#349` (`#277` quick wins) | Zero-weight guard on `backwardPawnCount`, `AttackTables.KNIGHT_ATTACKS`, reuse attack masks to eliminate `Board.recomputeAttackedSquares()` in eval | `+7.09%` median native NPS (7/7 pairs, identical `23,222,204` nodes) | Removing redundant bitboard scans in `Evaluator` translates directly to native time-to-depth. |
| PR `#368` (`0d8886b`) | Allocation-free `TranspositionTable.probeData` returning packed `long` (`MISS = -1L`), removing `Entry` allocation on probe hits (explicitly leaving `Searcher.applyTtBound`'s boxed `Integer` return out of scope) | Exact allocation `32.15 -> 13.63 B/node`, native paired median time ratio `1.008` (no wall-time win; PASS under `#369` gate) | Reducing cheap TLAB short-lived allocation alone does not buy wall time on Java 21 G1GC. Optimize CPU instructions, branch mispredicts, memory barriers, and cache misses, not allocation counters in isolation. |
| PR `#371` | `MovesGenerator.hasLegalMove` short-circuit for RFP stalemate check | Native paired median `25,019 -> 19,240 ms` (ratio `0.766`, `-23.4%` time, identical `5,001,063` nodes) | Eliminating `makeMove`/`unmakeMove` and full move generation on high-frequency early-exit paths produces large, risk-free gains. |
| PR `#372` | Late Move Pruning (`LMP_MAX_DEPTH = 3`, counts `{{0,2,3,5},{0,5,7,11}}`) | SPRT H1 accepted `+30.7 Elo` (1,567 games); native paired time ratio `0.717` (`-28.3%` time, `4,269,228` nodes) | Shrinks the search tree further, but introduces a high-frequency pre-prune `makeMove`/`unmakeMove` loop inside `alphaBeta`. |

### 1.4 Historical Profiles and What Is Stale

Three historical JFR profiles exist in repository history:

- **Phase 16 native JFR** (`bc64c2a`, 13,086 leaf samples, 73.1M nodes): `Board.makeMove`/`unmakeMove` `37.6%`, `Evaluator` `18.5%` (`20.2%` nanoTime `eval_pct`), `MoveOrderer` `14.5%`, `MovesGenerator` `14.2%`, `MagicBitboards` `2.4%`, `SEE` `1.8%`.
- **Phase 18 WSL2 JFR** (`6afc523`, 24.8M nodes): `makeMove` `23.11%`, `MoveOrderer` `11.79%`, `unmakeMove` `9.95%`, eval `6.33%` + mobility/attack `5.12%`, `filterLegal` `5.19%`.
- **Dec 4 pre-`#371` WSL2 JFR** (`7b6cb75`, 2,524 samples, 5.0M nodes, post-RFP, pre-`#371`, pre-LMP): `MovesGenerator.generate` `35.2%` (`21.8%` inside `hasLegalMove`, `10.4%` in `filterLegal` outside `hasLegalMove`), `quiescence` `19.4%`, `Searcher.evaluate` `16.2%` (`8.8%` node entry + `7.4%` qsearch stand-pat), `MoveOrderer.orderMoves` `13.7%`, `StaticExchangeEvaluator.evaluate` `12.0%`, `Board.makeMove` `~21.0%` (`11.4%` self + `9.6%` attributed to inlined `updateCastlingAvailabilityForMove`), `runSingularitySearch` `7.6%`.

**None of these percentages represent current `develop` (`2ac3edc`).** `#371` removed most of the `21.8%` `hasLegalMove` cost, and `#372` (LMP) cut another `28.3%` of wall time while shifting a higher share of remaining work onto static evaluation, pre-prune move loops, move ordering/SEE, and `filterLegal`. Every ranking below relies on verified current source paths and structural work counts, with fresh JFR attribution required before implementation.

---

## 2. Current Hot-Path Trace on `develop` (`2ac3edc`)

### 2.1 `Searcher` (`engine-core/.../search/Searcher.java`)

1. **Pruning runs AFTER `board.makeMove`, `evaluator.onMake`, and `board.isActiveColorInCheck` (`Searcher.java:1422-1504`):**
   Inside the main move loop, `board.makeMove(move)` (`L1434`), `evaluator.onMake(board, move, board.lastCapturedPiece())` (`L1435`), `moveGivesCheck = board.isActiveColorInCheck()` (`L1437`), and `shouldApplyPawnPromotionExtension(...)` (`L1442`) all execute **before** three pruning gates:
   - `canPruneLosingCapture` (`L1455`, depths 1 to 2, non-PV, not in check)
   - `canPruneLateQuiet` / LMP (`L1474`, depths 1 to 3, non-PV, not in check, after 2 to 11 quiets depending on depth and `improving`)
   - `canApplyFutilityPruning` (`L1484`, depths 1 to 3, non-PV, not in check)

   When any of these three gates fires, Vex immediately executes `evaluator.onUnmake()` and `board.unmakeMove()` without ever recursing. In a post-LMP tree, a typical depth 1 to 3 non-PV node with 30 quiet moves performs full `makeMove` + `onMake` + `isActiveColorInCheck` + `onUnmake` + `unmakeMove` on 19 to 28 pruned quiet moves per node purely to obtain `moveGivesCheck`.
2. **Repeated capture/quiet classification (`Searcher.java:1424-1425, 1655`):**
   `isQuietMove(board, move)` calls `!moveOrderer.isCapture(board, move) && !Move.isPromotion(move)` (which calls `board.getPiece(to)`), line `1425` immediately calls `moveOrderer.isCapture(board, move)` a second time, and line `1655` calls `isQuietMove(board, move)` a third time on beta cutoffs despite `boolean isQuiet` already being in scope.
3. **Eager full move generation, sorting, and SEE before trying `ttMove` (`Searcher.java:1372-1379`):**
   Every counted node unconditionally calls `MovesGenerator.generate(board, moves)` and `moveOrderer.orderMoves(...)` (which runs `StaticExchangeEvaluator.evaluate` on every capture and insertion-sorts all legal moves) before searching `ttMoveInt`. On the majority of cut nodes where `ttMove` causes an immediate beta cutoff, all remaining move generation, legality filtering, SEE evaluations, and sorting are wasted.
4. **Eager SEE in `quiescence` (`Searcher.java:2261-2336`):**
   Stage 1 (`L2263-2271`) and Stage 2 (`L2312-2320`) evaluate `staticExchangeEvaluator.evaluate(board, qm)` on **every** generated capture before entering the search loop, even when the first capture immediately causes a beta cutoff (`L2301`). Also, the `<= 8`-piece stalemate guard (`L2327-2328`) still calls full `MovesGenerator.generate(board, allQMoves)` rather than `MovesGenerator.hasLegalMove(board, allQMoves)`.
5. **Remaining TT cutoff boxing (`Searcher.java:1276, 2134-2153`):**
   PR `#368` (`0d8886b`) removed `TranspositionTable.Entry` allocation on every probe hit, cutting allocation from `32.15` to `13.63 B/node`, and explicitly noted in its commit message that `Searcher.applyTtBound`'s boxed `Integer` return (`null` on no cutoff; boxes scores outside Java's `IntegerCache` `[-128, 127]`, ~`0.8 B/node`) remained out of scope. Replacing `Integer` with a sentinel `int` constant (e.g., `NO_TT_CUTOFF = Integer.MIN_VALUE`) is clean and trivial, but given `#368`'s `1.008` native time ratio on a 20x larger allocation cut, it should be treated as minor hygiene rather than a throughput candidate.
6. **Per-node `shouldStopHard.getAsBoolean()` (`Searcher.java:1209, 2172`):**
   Runs on every `alphaBeta` entry and every `quiescence` entry. In `--bench`, this is `() -> false`; in timed UCI search, it calls `stopRequested.get() || timeManager.shouldStopHard()`.
7. **Per-instance `lmrReductions` recomputation (`Searcher.java:214, 1968-1985`):**
   Every `new Searcher()` allocates `int[128][256]` (131 KB) and computes `32,385` `Math.log` calls to fill an immutable lookup table that has no instance state.
8. **Correction to Dec 4 note on `runSingularitySearch` (`Searcher.java:1911-1966`):**
   `runSingularitySearch` loops directly over `moves[0..moveCount)` (skipping `ttMoveInt`), calls `board.makeMove(move)`, and calls `alphaBeta` on **child positions** (`L1941`). It never re-enters `alphaBeta` on the parent position. Reusing parent `staticEval` in singularity search therefore saves zero evaluations in Vex.

### 2.2 `MovesGenerator` (`engine-core/.../movegen/MovesGenerator.java`)

1. **`filterLegal` uses full `board.makeMove`/`unmakeMove` (`MovesGenerator.java:1021-1051`):**
   Outside `hasLegalMove`, `filterLegal` accounted for `10.4%` of the pre-`#371` WSL2 JFR profile. It currently runs full `board.makeMove` + `board.isColorKingInCheck` + `board.unmakeMove` on:
   - Every king move (normal king moves only need `!board.isSquareAttackedBy(to, opp, allOcc ^ (1L << kingSq), enemyPawns)`).
   - Every castling move, even though `genKing` (`L980-1010`) already verified empty transit squares and `!isSquareAttackedBy` on start, through, and target squares.
   - Every move of a pinned piece (non-EP pinned moves only need `(LINE_BB[kingSq][from] & (1L << to)) != 0`).
   - Every en passant capture (which `Board.isEnPassantCapturePossible` at `Board.java:666-668` already checks without `makeMove` via `afterCapture = (allOcc & ~(pawn | captured)) | target`).
   - Every move when `inCheck` is true (double check allows only king moves; single check allows king moves, captures of the sole checker, or non-pinned interpositions on `BETWEEN_BB[kingSq][checkerSq]`, plus the rare EP capture of a checking pawn).
2. **`hasLegalMove` still pays avoidable work on all RFP exits (`MovesGenerator.java:605-641`):**
   - `hasLegalMove` calls `board.isColorKingInCheck(activeColor)` at `L613` even though `canApplyReverseFutility` (`Searcher.java:1724`) already guarantees `!inCheck`. Adding an overload `hasLegalMoveNotInCheck(Board, int[])` (or passing `inCheck`) removes ~14.6M redundant `isSquareAttackedBy` calls per bench run.
   - In the fast path (`!inCheck`), `hasLegalMove` tests king moves via `makeMove`/`unmakeMove` (`L617-627`) and tests knight/slider moves by writing moves into `dest[]` via `genKnight`/`genSliding` (`L629-637`) instead of checking `(attacks & ~friendlyOcc) != 0` directly for unpinned pieces.
3. **Staged Q-search duplicates check and pin detection (`MovesGenerator.java:701-789`):**
   `generateNonPawnCaptures` (`L701`) and `appendPawnCaptures` (`L751`) each recompute `board.isColorKingInCheck(color)` (guaranteed false in Q-search capture staging) and `computePinnedPiecesBBStatic` independently when Stage 1 does not cut off.
4. **Slow helper tables and piece loops (`MovesGenerator.java:228-242, 832-855, 945-967`):**
   - `getBetween(sq1, sq2)` (`L228-242`) runs up to four `MagicBitboards` calls per pinner instead of indexing a precomputed `long[64][64]` table (32 KB).
   - `genKnight`, `genKnightCaptures`, `genKing`, and `genKingCaptures` still iterate offset arrays and call `board.getPiece(target)` instead of using `AttackTables.KNIGHT_ATTACKS[sq]` and `AttackTables.KING_ATTACKS[sq]` with bitboard masks (`~friendlyOcc` or `enemyOcc`).

### 2.3 `Board` (`engine-core/.../models/Board.java`)

1. **No mailbox array (`Board.java:747-767`):**
   `Board.getPiece(sq)` checks up to 12 bitboards sequentially. It is called on every move in `makeMove` (`L790-791`), `unmakeMove` (`L935`), `MoveOrderer.scoreMove` and `isCapture`, `Searcher.isQuietMove`, `StaticExchangeEvaluator`, and `MovesGenerator`. Maintaining a `byte[64] mailbox` (one 64-byte cache line) turns every lookup into a single indexed load.
2. **`isSquareAttackedBy` queries ~860 KB magic tables first (`Board.java:1126-1144`):**
   Every call unconditionally invokes `MagicBitboards.getRookAttacks` (~819 KB jagged `long[][]`) and `MagicBitboards.getBishopAttacks` (~42 KB) **before** checking 512-byte `KNIGHT_ATTACKS`, `KING_ATTACKS`, or pawn attacks, and **without** checking whether any enemy rook/queen sits on the target square's rank/file (`ROOK_RAYS[sq]`, 512 bytes) or any enemy bishop/queen sits on its diagonals (`BISHOP_RAYS[sq]`, 512 bytes). It also shifts the entire pawn bitboard instead of indexing a 1 KB `PAWN_ATTACKERS[2][64]` table.
3. **Castling rights as `boolean[4]` with pooled array copies (`Board.java:107, 676-683, 798-808, 868-890`):**
   Each of the 768 `UnmakeInfo` objects owns a separate `boolean[4]` heap array. Every `makeMove` and `unmakeMove` executes `System.arraycopy`, two `castlingAvailabilityToInt()` scans, and a multi-branch `updateCastlingAvailabilityForMove`. A 4-bit `int castlingRights` updated via `castlingRights &= CASTLING_MASK[from] & CASTLING_MASK[to]` removes all array copies, scans, and object-graph indirections.
4. **Non-incremental `getPawnZobristHash()` (`Board.java:1290-1305`):**
   Rescans all white and black pawns via bit-scan loops and Zobrist lookups on every Classical `Evaluator.evaluate()` call (~20M+ calls per depth-13 bench). Maintaining `pawnZobristHash` incrementally in `makeMove` (and saving it in undo state) makes it O(1).
5. **12 individual bitboard fields and full occupancy recomputation (`Board.java:685-745, 520-524`):**
   `clearBit` and `setBit` each dispatch through two 6-branch `switch` statements (`getBitboard` + `setBitboard`), followed by a 12-field `recomputeOccupancies()` on every `makeMove` and `unmakeMove`. Storing `long[13]` (or `long[2][7]`) indexed directly by `piece` plus incremental `whiteOccupancy`/`blackOccupancy` updates removes all switch chains.
6. **`incAdjust` arithmetic (`Board.java:574-587`, `PieceSquareTables.java:18-39`):**
   Performs four array lookups, two multiplications, and a color branch per piece add/remove. A derived flat `(piece, sq)` packed table constructed inside `PieceSquareTables`'s static initializer from `MG_MATERIAL`/`EG_MATERIAL` and `mg()`/`eg()` turns each update into one lookup and one add/sub while keeping `PieceSquareTables` as the single source of truth rewritten by `apply-tuned-params.ps1` and verified by `CoreTunerParityTest`.
7. **`makeNullMove` allocation (`Board.java:1040-1076`):**
   Allocates `new NullMoveState(...)` on every null-move try (`1.4 B/node` in Dec 3 JFR). Replacing it with primitive fields on a tiny ply-indexed null-undo stack (or `UnmakeInfo` slot) removes the allocation.
8. **`snapshotForSearch()` FEN round-trip (`Board.java:150-174`):**
   Serializes the root board to a FEN string via `getCurrentFEN()` (allocating two anonymous `HashMap`s) and parses it back in `new Board(fen)` (allocating 768 `UnmakeInfo` + 768 `boolean[4]` objects) on every `go` for the main thread and every SMP helper.

### 2.4 Classical `Evaluator`, `PawnStructure`, and `KingSafety`

All Classical optimizations must preserve Vex's evaluator and tuner contracts: `EvalParams` (`EvalParams.java:22-189`) exposes mutable `public static int` / `int[]` parameters populated at startup via `--param-overrides` (`EvalParams.loadOverrides(Path)`); `EvalConfig` (`Evaluator.java:59-70`) is a per-instance configuration injected via `new Evaluator(EvalConfig)`; and `PieceSquareTables`, `Evaluator`, `PawnStructure`, and `KingSafety` mirror `engine-tuner` (`CoreTunerParityTest`, `apply-tuned-params.ps1`). Never hardcode mutable or tuner-coupled parameters into literals.

1. **`connectedPawnCount` runs outside the pawn hash (`Evaluator.java:237-240, 646-657`):**
   Depends exclusively on `(whitePawns, blackPawns)` and the owning `Evaluator` instance's immutable `EvalConfig`, yet executes on every `evaluate()` call instead of being cached inside that instance's pawn hash entry. (Because `PawnStructure.evaluate` reads startup-overrideable `EvalParams.PASSED_PAWN_RANK_BONUS_MG/EG`, caching follows `EvalParams`'s documented startup-before-search contract; a `clearPawnHash()` hook covers tests that mutate `EvalParams` after creating an `Evaluator`.)
2. **Three-array pawn hash layout (`Evaluator.java:18-20, 186-200`):**
   Probes three separate arrays (`pawnTableKeys`, `pawnTableMg`, `pawnTableEg`), causing up to three cache-line touches per probe. Packing `mg`, `eg`, and an explicit `VALID_BIT` (bit 63) into one 64-bit value word and interleaving `[fullKey64, packedScoreAndValid]` in a single `long[size * 2]` array cuts probes to a single cache line while preserving full 64-bit key identity with zero aliasing (see Section 6.2).
3. **Pawn-hash miss allocations and redundant Kogge-Stone fills (`PawnStructure.java`):**
   Each miss allocates three `int[2]` arrays (`2.9 B/node` in Dec 3 JFR) and runs separate Kogge-Stone file-fill operations inside `isolatedCount` and `doubledCount`. Packing `(mg, eg)` in a `long` and computing file fills once per color removes both allocations and duplicate work while still reading `EvalParams.PASSED_PAWN_RANK_BONUS_MG/EG` dynamically.
4. **Repeated king-square lookups and loop-based pawn shields (`Evaluator.java:165-166, 468-484`, `KingSafety.java:69-95, 115-134`):**
   `wKingSq` and `bKingSq` are extracted in `Evaluator.evaluate`, recomputed inside `KingSafety.evaluatePawnShieldAndFiles` (`L76-77`) and again inside `evaluateCheapSide` (`L93`), and recomputed once more in `hangingPenalty` (along with `KING_ATTACKS[kingSq]`, which `Evaluator.evaluate` already holds in `wKingRingExact` / `bKingRingExact`). `KingSafety.pawnShield` (`L115-134`) loops `df = -1..1`; precomputing **geometry-only** bitboard masks (`SHIELD_RANK2_MASK[64]`, `SHIELD_RANK3_MASK[64]`) and multiplying `Long.bitCount(friendlyPawns & mask)` by `EvalParams.SHIELD_RANK2` / `EvalParams.SHIELD_RANK3` at runtime removes the loop while keeping `EvalParams` overrides fully live.
5. **Phase computation (`Evaluator.java:623-632`):**
   `computePhase` runs four `Long.bitCount` calls per `evaluate()`; maintaining `phase` incrementally in `Board` (optional, only if fresh JFR shows it matters) avoids those scans. Do **not** hardcode `MG_MOBILITY`/`EG_MOBILITY`/`MOBILITY_BASELINE` or `EvalParams` fields as inline literals; keep them configurable and aligned with `engine-tuner`.

### 2.5 `StaticExchangeEvaluator` and `MoveOrderer`

1. **Full `Board.makeMove`/`unmakeMove` inside SEE (`StaticExchangeEvaluator.java:40-203`):**
   `evaluate(Board, int)` executes full `board.makeMove` and `board.unmakeMove` for the initial capture (`L46`) and for **every recapture ply** (`L121`), updating Zobrist hashes, castling rights, incremental PSQTs, occupancies, and undo stacks just to compute a static exchange score. Pre-`#371` WSL2 JFR showed `StaticExchangeEvaluator.evaluate` at `12.0%` of total CPU time.
2. **Eager dual magic lookups in `bitboardLva` (`StaticExchangeEvaluator.java:155-165`):**
   Before testing whether a pawn or knight attacks `toSq`, `bitboardLva` unconditionally calls **both** `MagicBitboards.getRookAttacks` and `MagicBitboards.getBishopAttacks`. Checking pawns, then knights, then bishops (with ray-alignment guard), then rooks, then queens, then king short-circuits the common cheap-recapture case without touching magic tables.
3. **Eager all-move SEE in `MoveOrderer.orderMoves` (`MoveOrderer.java:155-185, 225-271`):**
   Every capture in the position runs SEE up front during sorting, even if the TT move cuts off immediately or a high MVV-LVA winning capture cuts off before later captures are visited.
#### 2.5.1 Confirmed Standalone Correctness Hazard: `MoveOrderer.java:164` (`moveCount <= 1`)

Separate from move-ordering performance work, `MoveOrderer.orderMoves` (`MoveOrderer.java:164`) contains a confirmed stale-buffer defect:

```java
if (moveCount <= 1) return;
```

Because `scoringBuffers[ply]` is reused across DFS visits at the same `orderPly`, returning early when `moveCount == 1` leaves `scoringBuffers[orderPly][0]` holding whatever score an earlier sibling node wrote at that ply. In `MoveOrderer.scoreMove` (`L237-257`), both losing captures (`LOSING_CAPTURE_BASE + seeScore < 0`) and penalized quiet moves (`QuietHistory` range `[-16_384, +16_384]`) produce negative scores. Whenever an earlier visit to `orderPly` has `moveCount >= 2` and every legal move scores `< 0`, `scoringBuffers[orderPly][0]` ends up strictly negative.

**Deterministic reproduction proving actual pruning impact:**

1. Construct a root FEN searched at `depth = 3` (`searchRoot`, `Searcher.java:1075-1126`) with at least two root moves:
   - **Root Move 1** (searched first at `ply = 1`, `childDepth = 2`, full window) leads to a position with `moveCount >= 2` where every legal reply is a losing capture (e.g., opponent king boxed in with zero legal king moves and one heavy piece whose only legal moves are two losing captures onto defended squares). `MoveOrderer.orderMoves` writes `< 0` into `scoringBuffers[1][0]`.
   - **Root Move 2** (searched second by `searchRoot` at `Searcher.java:1091-1102` via zero-window PVS `-(alpha + 1), -alpha`, so `ply = 1`, `childDepth = 2`, `isPvNode = false`) leads to a position where the side to move is **not in check** (`!sideToMoveInCheck`) and has `moveCount == 1`, where that sole legal move is a **non-checking capture** (even a winning capture, such as `Kxg7` taking an undefended queen while all other king squares are attacked/occupied and no other piece can move).
2. At Root Move 2's `ply = 1` node, `orderMoves` exits at `L164`, leaving `scoringBuffers[1][0] < 0`. `Searcher.java:1432-1433` evaluates `isLosingCapture = true`, and `canPruneLosingCapture` (`L1455-1461`, active for `effectiveDepth <= 2 && !isPvNode && !sideToMoveInCheck && !moveGivesCheck`) prunes the **only legal move**. `bestScore` stays `-INF`, and `alphaBeta` returns `alpha` (`L1670`) without searching the forced capture or storing a TT entry.
3. **Establishing impact:** Run the FEN with `instrumentationEnabled = true` and verify (a) `phase21NonPvLosingCaptureSkips` increments by `+1` on the forced-capture node, and (b) the returned score/best move diverges from searching Root Move 2 standalone (clean `scoringBuffers[1][0] == 0`) or searching with `scoringBuffer[0]` cleared/scored on `moveCount == 1`. Also scan all 31 bench positions with a diagnostic assertion (`moveCount == 1 && isCapture && scoringBuffers[orderPly][0] < 0`) to establish whether fixing it changes any bench position's semantic vector.

### 2.6 `TranspositionTable` (`engine-core/.../search/TranspositionTable.java`)

`TranspositionTable` uses `AtomicLongArray` (`L67`) and calls `table.get(...)` (`L152-153, 272-273, 316, 318`) and `table.set(...)` (`L287-288, 364`). In Java, `AtomicLongArray.set` has full `volatile` semantics (`setVolatile`), emitting a store-load memory barrier (`lock addl` or `mfence` on x86-64) on every write (two barriers per `store()`, even at `Threads=1`).

Although `TranspositionTable`'s class documentation (`L24-52`) and line `288` comment (`(order no longer load-bearing; see class doc)`) note that slot pairing relies on the 64-bit XOR check (`check = key ^ data`), **weakening `get`/`set` to `getOpaque`/`setOpaque` is NOT automatically behavior-preserving and requires an independent Java Memory Model (JMM) and concurrent publication analysis**:

1. **No happens-before edges:** JDK 9+ `Opaque` mode guarantees per-element 64-bit word atomicity, coherence per array element, and forbids compiler tearing or hoisting out of loops, but provides **no happens-before ordering** across distinct variables.
2. **Non-volatile `table` reference publication (`TranspositionTable.java:67-69, 129-131`):** `table`, `entryCount`, and `mask` are plain non-volatile fields reassigned by `resize(int)`. Today `UciApplication` establishes happens-before via `drainSearch()` followed by `smpExecutor.submit(...)`, but `TranspositionTable` is public API and must explicitly verify publication safety across all callers (or hold `table` / metadata in a single immutable `volatile` holder).
3. **`clear()` (`L358-367`) and `resize()` visibility:** Clearing slots with `setOpaque(i, 0L)` gives no release edge to another thread unless paired with a synchronization boundary (`VarHandle.releaseFence()` or keeping `clear()` volatile, which costs nothing since `clear()` only runs on `ucinewgame`/resize).
4. **`currentGeneration` (`L90, L239-244`) and weak architectures:** On ARM64 (unlike x86-64 TSO), opaque slot accesses can reorder relative to surrounding non-volatile reads/writes; generation visibility relies on the search-start happens-before edge (`UciApplication.java:969` before `smpExecutor.submit`), which must be formally checked.
5. **`helperDiagnosticsEnabled` (`L91-95, 148-150, 268-270`):** `SMPDIAG` epoch checks (`after_abort`, `after_generation`, `after_clear`, `after_resize`) read volatile epochs before slot accesses; verify opaque accesses cannot reorder ahead of diagnostic recording in a way that skews `SMPDIAG` counters.

Accordingly, `TranspositionTable` opaque access is tracked as an **independent concurrent/JMM candidate**, not bundled into Kind 1 or timed-search changes.

### 2.7 `TimeManager` and Timed-Search Polling (`TimeManager.java`, `Searcher.java`)

In timed UCI games, every `alphaBeta` entry (`Searcher.java:1209`) and every `quiescence` entry (`Searcher.java:2172`) invokes `shouldStopHard.getAsBoolean()`. In `UciApplication`, that lambda evaluates `stopRequested.get() || timeManager.shouldStopHard()`. Inside `TimeManager.shouldStopHard()` (`TimeManager.java:148-169`), Vex reads two `volatile` fields, calls `System.nanoTime()`, and performs a 64-bit integer division `/ 1_000_000L` on **every `alphaBeta` and `quiescence` entry** (not merely every counted `nodesVisited`).

This cost is **completely invisible** to `--bench` and `tools/native-bench-pairs.ps1`, which pass `() -> false` (trivially inlined and eliminated by C2).

**Verified archived timed-search evidence** from `tools/measure-307/timed_uci.py` and the raw CSVs + `results.jsonl` in `tools/results/measure-307-313/20261125T0522Z/` (pre-RFP, WSL2, 10 interleaved rounds x 55 measured searches after 5 discarded warmups = **550 measured searches per variant**, comparing `base` against `03-stop-polling.patch` which polled every 1,024 search entries via `(++stopPollCounter & 1023) == 1`):

- **Units and aggregation (`timed_uci.py:49-61, 88-101, 128-132`):**
  - `wall_ms`: `(perf_counter_end - perf_counter_start) * 1000.0` per search (ms).
  - `overshoot_ms`: `wall_ms - movetime_ms` (ms; negative values around `-28.8 ms` reflect Vex's `moveOverhead` setting the internal hard limit below `100 ms`).
  - `nodes`: last UCI `info ... nodes N` reported before `bestmove` (omits work performed after the last emitted `info` line).
  - `nps_mean` (`results.jsonl`): unweighted arithmetic mean across the 55 positions of per-search `nodes / (wall_ms / 1000.0)`.
  - `agg_nps` (recomputed directly from all 550 CSV rows): `sum(nodes) / (sum(wall_ms) / 1000.0)`.

| Workload (10 rounds, 550 searches) | Comparison | 10-Round Total Nodes (Mean / Round) | 10-Round Total Wall Time (Mean / Round) | Aggregate CSV NPS | Paired `nps_mean` Round Wins & Median Ratio | Overshoot (`wall - 100 ms`) |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `m100t1` (100 ms, 1T) | `poll` vs `base` | `9,731,278` (`973,128`) vs `9,111,997` (`911,200`) (`+6.80%`) | `30,318.7 ms` (`3,031.9 ms`) vs `30,569.7 ms` (`3,057.0 ms`) (`-0.82%`) | `320,966` vs `298,073` (`+7.68%`) | 9 / 10 (median `1.0791`, range `0.9794..1.1753`) | med `-28.59` vs `-28.80 ms`; max `-24.95` vs `-23.81 ms`; `0/550` `> 0 ms` |
| `m100t1` (100 ms, 1T) | `all` vs `all_no_poll` | `9,834,437` (`983,444`) vs `9,263,162` (`926,316`) (`+6.17%`) | `30,217.4 ms` (`3,021.7 ms`) vs `30,455.1 ms` (`3,045.5 ms`) (`-0.78%`) | `325,456` vs `304,158` (`+7.00%`) | 10 / 10 (median `1.0704`, range `1.0193..1.1140`) | med `-28.57` vs `-28.73 ms`; max `-25.31` vs `-25.37 ms`; `0/550` `> 0 ms` |
| `m100t2` (100 ms, 2T) | `poll` vs `base` | `9,322,170` (`932,217`) vs `8,846,231` (`884,623`) (`+5.38%`) | `29,752.3 ms` (`2,975.2 ms`) vs `29,734.9 ms` (`2,973.5 ms`) (`+0.06%`) | `313,326` vs `297,504` (`+5.32%`) | 10 / 10 (median `1.0555`, range `1.0064..1.1614`) | med `-28.75` vs `-28.85 ms`; max `-25.38` vs `-25.12 ms`; `0/550` `> 0 ms` |
| `m100t2` (100 ms, 2T) | `all` vs `all_no_poll` | `9,141,624` (`914,162`) vs `8,865,782` (`886,578`) (`+3.11%`) | `29,538.9 ms` (`2,953.9 ms`) vs `29,534.4 ms` (`2,953.4 ms`) (`+0.02%`) | `309,477` vs `300,185` (`+3.10%`) | 7 / 10 (median `1.0629`, range `0.9613..1.1256`) | med `-28.69` vs `-28.88 ms`; max `-25.32` vs `-25.60 ms`; `0/550` `> 0 ms` |

**Caveats on this archived data:** it was recorded pre-RFP on WSL2 (where `clock_gettime` vs Windows QPC overhead can differ), the 2T run saw moderate background pressure (`mean 15.1%, max 19.7%` in `pressure.csv`), and `nodes` reflects the last `info` line before `bestmove`. It is strong directional evidence, not a native post-LMP measurement.

Also note `TimeManager.shouldStopHard()` can precompute `hardDeadlineNanos = startNanos + hardLimitMs * 1_000_000L` at search start (and update it on `configurePonderHit`), checking `System.nanoTime() - hardDeadlineNanos >= 0L` to remove the `/ 1_000_000L` division even on the throttled polling path.

### 2.8 `UciApplication`, Per-`go` Allocation, Pawn-Hash Lifetime, and Lazy SMP

1. **Solved `#270` `HashMap` / `getCurrentFEN` mystery:**
   `UciApplication.handlePosition` (`UciApplication.java:461-499`) replays every move in `position startpos moves ...` on a `Board` with `searchMode = false`. Every `board.makeMove(move)` executes `boardStates.add(getCurrentFEN())` (`Board.java:902`), and `getCurrentFEN()` (`Board.java:326-418`) allocates two anonymous-subclass `HashMap`s plus string builders per ply. In addition, `findLegalMoveByUci` (`UciApplication.java:1415-1423`) allocates a `MovesGenerator` and a `List<Move>` on every replayed ply. A repository-wide grep confirms **only** `ChessGameService` (the REST API) ever reads `movesPlayed` or `boardStates`; `engine-uci`, `GameLoop`, and `AnalysisService` never read them, while `zobristStack` for threefold repetition is updated unconditionally at `Board.java:904` regardless of `searchMode`.
2. **Per-`go` `new Searcher()` churn and cold pawn hash (`UciApplication.java:1010-1017, 1108-1115`):**
   Every `go` command constructs a brand-new `Searcher` for the main thread and for every SMP helper. Each `new Searcher()` allocates approximately **3.6 MB** in Classical mode (`4.1+ MB` in NNUE):
   - `transpositionTable = new TranspositionTable(1)` (`1,024 KB` `AtomicLongArray`, immediately discarded by `setSharedTranspositionTable`)
   - `new ClassicalEvaluator()` -> `new Evaluator()` -> `setPawnHashSizeMb(1)` (`1,024 KB`), immediately discarded and reallocated unconditionally by `searcher.setPawnHashSizeMb(pawnHashSizeMb)` (`Evaluator.java:121-134`, another `1,024 KB`)
   - `moveListPool` (`152 KB`), `moveOrderer.scoringBuffers` (`131 KB`), `lmrReductions` (`131 KB` + `32,385` `Math.log` calls), `pvTable` (`88 KB`), `quietsTried` (`32 KB`), `correctionHistory` (`32 KB`), and a discarded `QuietHistory` (`16 KB`).

   Under G1GC (typical 1 MB or 2 MB region sizes on small heaps), 512 KB to 1 MB arrays qualify as humongous allocations that bypass TLABs and trigger frequent young/humongous collection pauses. Worse, throwing away `Evaluator` on every `go` **flushes the warm pawn hash table between consecutive moves of the same game**, forcing cold pawn-structure recomputation at the start of every move (especially harmful in bullet/blitz).
3. **Unconditional `parseSearchMoves` move generation (`UciApplication.java:1127, 1496-1524`):**
   `parseSearchMoves` runs `new MovesGenerator(searchBoard).getActiveMoves(...)` on every `go`, even when the `go` command does not include `searchmoves`.
4. **Lazy SMP inefficiencies (`UciApplication.java:850, 981-1106`, `Searcher.java:613`):**
   - Helpers are submitted (`L981`) **before** probing `OwnBook` (`L1096`), spinning up helper searches only to abort them on book hits.
   - Even-indexed helpers (including Helper 2 in 3T/4T) start at `startDepth = 1` (`L988`), duplicating the main thread's depth-1 pass.
   - Every helper's `iterativeDeepening` calls `transpositionTable.resetStats()` (`Searcher.java:613`).
   - Every `go` spawns a fresh main worker `new Thread(...)` (`L850`) rather than reusing a persistent worker thread.
5. **Non-UCI callers missing `searchMode`:**
   `AnalysisService` (`L66, L223`) and `GameLoop` (`L129`) invoke search with `searchMode = false`, paying full FEN/HashMap allocation on every search node.

### 2.9 `EvaluatorStrategy`, `NnueEvaluator`, and JVM Microarchitecture

- **`NnueEvaluator.onMake` (`NnueEvaluator.java:107-122, 202-213, 267-281`):** copies both `width`-short accumulator halves via `System.arraycopy`, then makes two to four separate `ShortVector` passes per perspective (`subtractFeature`/`addFeature` for mover, optional capture, and optional castling rook). A fused single-pass `ShortVector` kernel (read parent once, apply add/sub weights in registers, write child once) cuts accumulator memory traffic substantially (the remaining core of `#272`).
- **`NnueEvaluator.onMakeNull` (`NnueEvaluator.java:186-198`):** copies both `width`-short accumulator halves via `System.arraycopy` even though a null move changes zero piece features. An indirection index stack (`int[] plyToSlot`) makes `onMakeNull`/`onUnmakeNull` O(1).
- **JVM inlining and JFR attribution hazard:** C2 aggressively inlines small callees into `Board.makeMove` and `Searcher.alphaBeta`. In the Dec 4 JFR trace, `9.6%` of samples attributed to `updateCastlingAvailabilityForMove` reflect sampling skid / safepoint-poll placement inside an inlined `makeMove` frame rather than `updateCastlingAvailabilityForMove` alone consuming 10% of the engine. Micro-optimizing a single JFR leaf frame without checking callers leads to misdirected effort.
- **Allocation vs wall time (`#368`):** Java 21's G1GC handles short-lived small objects via fast TLAB bump-pointer allocation (or scalar replacement via C2 escape analysis). Cutting `TT.Entry` allocation from `32.15` to `13.63 B/node` produced zero wall-time gain (`1.008` ratio). Allocation fixes only move wall time when they eliminate **real work** (e.g., `getCurrentFEN` `HashMap`s, `MovesGenerator` `List<Move>`), **humongous G1GC churn** (per-`go` 1 MB TT/pawn hash arrays), or **pointer-chasing cache misses** (`UnmakeInfo.castlingAvailability` `boolean[4]`, 3-array pawn hash).
- **Vector API suitability:** Well suited to dense, branchless, fixed-length SIMD loops in NNUE (`dotCrelu` in `#313`, fused `onMake` accumulator updates in `#272`). Unsuitable for Classical bitboards, move generation, SEE, or search tree control flow, which are dominated by scalar `tzcnt`/`blsr` bit-scan loops and irregular magic-table gathers.

---

## 3. Reassessment of Deferred and Rejected Candidates Against the Post-RFP / Post-LMP Search Shape

The jump from `22.43M` nodes / `62.6 s` (pre-RFP) to `4.27M` nodes / `~14.5 s` (post-`#371` + post-LMP) changed the relative value of earlier backlog items:

| Earlier Candidate / Issue | Original Status | Reassessment on Post-RFP / Post-`#371` / Post-LMP `develop` (`2ac3edc`) |
| :--- | :--- | :--- |
| **`#270` (Allocations)** | Narrowed Dec 4: `TT.Entry` done (`#368`), terminal check done (`#323`); remaining `HashMap`/FEN mystery open. | **Partially promoted (UCI/timed lifecycle only), micro-allocations deprioritized.** The `HashMap`/FEN churn is now pinpointed to `UciApplication.handlePosition` (`searchMode=false`) and `snapshotForSearch()`, plus per-`go` ~3.6 MB `new Searcher()` humongous churn (`W2-4`). Meanwhile, chasing remaining search-loop micro-allocations (`NullMoveState`, `Searcher.applyTtBound` `Integer` boxing left out of scope by `#368`) is minor hygiene, not a wall-time priority. |
| **`#271` (Timed-search polling & UCI overhead)** | Deferred during search-pruning phase; archived WSL2 data in `measure-307-313`. | **Promoted and split into two independent candidates (`B4` timed polling and `W2-4` UCI per-`go` reuse).** Invisible to `--bench`, yet directly affects every timed UCI game and every SPRT match. Post-RFP, each counted node corresponds to more `alphaBeta` entries (because RFP exits enter `alphaBeta`, poll `shouldStopHard`, and exit early), increasing clock polls per unit of real search work. |
| **`#272` (NNUE Vector API & lazy accumulators)** | Step 1 (`dotCrelu`) shipped (`#313`); remaining steps paused behind `#353` NNUE strength. | **Hold on NNUE-only kernels until `#353` closes the Elo gap**, EXCEPT pruning before `makeMove`/`onMake` (`B1`), which is shared infrastructure that wins in **both** Classical and NNUE immediately. |
| **`#277` (Classical `Evaluator` follow-ups)** | Quick wins shipped (`#349`, `+7.09%`); remaining items narrowed Dec 4. | **Promoted in relative importance (`W2-3`).** RFP increased static evaluations per counted node by ~4x, and `#371` + LMP removed ~45% of non-eval wall time. Classical `Evaluator` (`connectedPawnCount`, 3-array pawn hash, `Board.getPawnZobristHash`, `PawnStructure` allocations/Kogge-Stone, geometric `KingSafety` masks) now accounts for a larger share of remaining runtime. |
| **`#307` Patch 02 (`onMake` deferral)** | Tested pre-RFP (NNUE-focused, modest pre-RFP effect on Classical). | **Greatly increased value post-LMP (`B1`).** Pre-RFP, only futility and losing-capture ran after `makeMove`. Post-LMP (`#372`), every pruned late quiet move at depths 1 to 3 also runs `makeMove` + `onMake` + `isActiveColorInCheck` + `onUnmake` + `unmakeMove`. Moving all three gates before `makeMove` via pure bitboard `givesCheck` now saves large amounts of Classical `Board` work as well as NNUE accumulator work. |
| **Dec 4 Rank 1 (`hasLegalMove`)** | Implemented in PR `#371` (`-23.4%` native time). | **Mostly done; small tail remains.** Skipping `board.isColorKingInCheck` inside `hasLegalMove` (known false in RFP) and direct king/piece legality checks clean up the remaining fraction (`B2b`). |
| **Dec 4 Rank 2 (SEE & move-order staging)** | Deferred. | **Confirmed and split into independent candidates (`B3` local-bitboard SEE + lazy Q-search SEE, and `W2-1` staged TT-first after 4-axis equivalence proof).** Pre-`#371` JFR placed `MoveOrderer` (`13.7%`) + `SEE` (`12.0%`) at `25.7%` combined, and their share rose after `#371` removed `21.8%` from `hasLegalMove`. |
| **Dec 4 Rank 3 (Reuse static eval in singularity search)** | Ranked #3 on Dec 4. | **Disproven and dropped.** Primary source inspection (`Searcher.java:1911-1966`) shows `runSingularitySearch` iterates alternative moves and calls `alphaBeta` on child positions after `makeMove`, never re-entering `alphaBeta` on the parent position. Zero evaluations can be saved there. |
| **Dec 4 Rank 4 (Direct legality in `filterLegal`)** | Ranked #4 on Dec 4. | **Confirmed (`B2b`, paired with independent `B2a` `isSquareAttackedBy` ray guards).** `filterLegal` was `10.4%` pre-`#371` and is a larger share post-`#371`. |

---

## 4. External Engine Verification and Java 21 Transferability

All external citations below were verified directly against pinned upstream commits on GitHub:

- **Chess22k**: `sandermvdb/chess22k@189434c`
- **Carballo**: `albertoruibal/carballo@6d52472`
- **Bagatur**: `bagaturchess/Bagatur@7575175`
- **Stockfish**: `official-stockfish/Stockfish@96b1f64`
- **Ethereal**: `AndyGrant/Ethereal@0e47e9b`

### 4.1 Primary-Source Implementation Comparison

| Technique | Java Engine Precedents | Native Engine Precedents | Applicability to Vex (Java 21) |
| :--- | :--- | :--- | :--- |
| **Board layout & primitive undo state** | **Chess22k** (`ChessBoard.java`): flat `int[64] pieceIndexes` mailbox, `long[2][7] pieces`, `int castlingRights`, incremental `pawnZobristKey` + packed `psqtScore` + `phase`, primitive `int[]`/`long[]` undo stacks (zero `UnmakeInfo` objects). **Bagatur** (`Bitboard/.../impl2/ChessBoard`) adopted the same Chess22k-derived layout. | **Ethereal** (`src/board.c:149-154`): `castleMasks[64]` bitwise AND update; flat `uint64_t` arrays + mailbox. **Stockfish** (`src/position.cpp`): `Piece board[SQUARE_NB]` mailbox + `StateInfo` stack. | **High.** Directly idiomatic in Java 21: `byte[64]` mailbox, 4-bit `castlingRights` + `CASTLING_MASK[64]`, incremental `pawnZobristHash`, and flat `long[13]` bitboards require no architecture rewrite. |
| **Direct legality & `givesCheck` without `makeMove`** | **Chess22k** (`ChessBoard.java`): `isLegalKingMove` tests `!CheckUtil.isInCheckIncludingKing(to, ..., allPieces ^ (1L << from))`; `isLegalEPMove` removes both pawns before attack test. **Bagatur** (`impl2/MoveGeneration.java`): switches on `Long.bitCount(checking_pieces)` for 0, 1, or 2+ checkers. | **Stockfish** (`src/position.cpp:815-906`): `legal(Move)` handles king/EP/pin/evasion with zero `do_move`; `gives_check(Move)` tests `check_squares[pt] & to`, `blockers_for_king(~stm) & from`, plus promotion, EP discovered check through captured pawn (`L890-897`), and castling rook check (`L899-904`). | **High.** Stockfish's `gives_check` (`L862-906`) translates line-for-line into ~55 lines of Java bitboard code and directly unlocks `B1` and `B2b`. |
| **Staged move picking & pruning before `makeMove`** | **Chess22k** (`NegamaxUtil.java:18-23, 183-265`): 6-phase staged generator (`PHASE_TT` -> `ATTACKING` -> `KILLER_1` -> `KILLER_2` -> `COUNTER` -> `QUIET`); runs LMP, futility, and SEE pruning at `L229-263` **before** `cb.doMove(move)` at `L265`. **Carballo** (`MoveIterator.java`): 12-phase generator with lazy `getLastMoveSee()`. | **Stockfish** (`src/movepick.cpp`): staged `MovePicker` starting at `TT` before any movegen. **Ethereal** (`src/movepicker.c:47-103`, `src/search.c:639-646`): `STAGE_TABLE` guarded by `moveIsPseudoLegal`, then noisy/killers/quiets/bad noisy; prunes LMP/futility/SEE **before** `apply()`. | **High (staged in steps).** Pre-prune `givesCheck` (`B1`) is Kind 1. Staged TT-move-first (`W2-1`) requires proving equivalence across ordering, singularity, history, and pruning before earning Kind 1 status. Full multi-phase staging belongs in Category B (SPRT). |
| **Pure bitboard SEE** | **Chess22k** (`SEEUtil.java`) and **Bagatur** (`impl2/SEEUtil.java`): local `allPieces ^= POWER_LOOKUP[from]` + `slidingMask &= allPieces` swap-off loop with zero board mutation. | **Stockfish** (`src/position.cpp`): `see_ge(Move, threshold)` with early material-balance cutoffs and local `occupied` bitboard updates (pin-blind). | **High.** Note the Kind 1 vs Kind 2 distinction: Vex's current `StaticExchangeEvaluator` is pin-aware (calls `isColorKingInCheck` via `makeMove`). Local-bitboard SEE with a fast local king-exposure test preserves Kind 1 invariance; standard pin-blind swap-off (Chess22k/Stockfish) is even faster but changes the tree and needs SPRT. |
| **TT memory ordering & layout** | **Chess22k** (`TTUtil.java`): flat interleaved `long[]` with 4-slot buckets and XOR key verification (`xorKey ^ value == key`). **Bagatur** (`TTable_Impl3.java:36-64`): flat interleaved `long[]` with `mixedKey = hashKey ^ (lower + upper)`. | **Stockfish** (`src/tt.cpp:85-139`): 32-byte 3-entry `Cluster` using `RelaxedAtomic<...>` (zero hardware fences) + `prefetch`. **Ethereal** (`src/transposition.c:52, 73-74, 106-120`): 4-slot `TTBucket`, `__builtin_prefetch`, `aligned_alloc` + `MADV_HUGEPAGE`. | **Selective (independent JMM candidate).** `AtomicLongArray.getOpaque`/`setOpaque` is the closest Java analog to Stockfish's `RelaxedAtomic`, but requires explicit publication/ordering proof (`resize`, `clear`, `currentGeneration`, `SMPDIAG`, ARM64) before adoption. Avoid plain unsynchronized `long[]` under Lazy SMP (see 4.2). |
| **Pawn hash cache layout** | **Chess22k** (`PawnCacheUtil.java`): single flat interleaved `long[]` (key, passed/outpost masks, packed score). | Stockfish / Ethereal: single-struct cache line per pawn entry. | **High.** Vex's 3 separate arrays (`pawnTableKeys`, `pawnTableMg`, `pawnTableEg`) convert cleanly into a single interleaved `long[size * 2]` array. |
| **Timed-search polling & worker reuse** | **Chess22k** (`SearchThread.java:24-28`, `NegamaxUtil.java:44`, `TimeUtil.java:90-98`): persistent per-thread `ChessBoardInstances` and `ThreadData`; external timer flips `isRunning` (no `nanoTime` in negamax). **Carballo** (`SearchEngine.java:410`): polls `System.currentTimeMillis()` per node (cautionary negative example). | **Stockfish** (`src/search.cpp:2136-2142`): decrements `callsCnt` (reloads every `512` calls). **Ethereal** (`src/timeman.c:115-130`): checks `limitedByNodes` every node, throttles wall-clock checks with `(thread->nodes & 1023) == 1023`. | **High.** Ethereal's exact split (unthrottled `nodeBudget`, `(pollCounter & 1023) == 0` time check) plus Chess22k's persistent per-thread worker instances fit Vex directly. |
| **NNUE accumulator updates** | n/a | **Ethereal** (`src/nnue/accumulator.c:72-128`): lazy dirty-ply recursion + fused single-pass SIMD register loop (`inputs -> add -> sub -> outputs`). **Stockfish** (`src/nnue/nnue_accumulator.cpp`): lazy dirty-ply stack + Finny king-bucket refresh cache. | **Medium (deferred behind `#353`).** Fused `ShortVector` copy+sub+add fits Java 21 Vector API cleanly; lazy dirty-ply evaluation requires revisiting ADR-003/ADR-004 only if NNUE becomes the default evaluator. |

### 4.2 What Does NOT Transfer Directly from C/C++ (and Java Hazards to Avoid)

- **Compact flat struct arrays (`TTBucket` / `Cluster`):** Until Project Valhalla lands in an LTS JVM, Java cannot allocate a contiguous array of value structs. Putting `TTEntry` objects in an array adds 12 to 16 bytes of header plus pointer chasing per slot. Vex's interleaved primitive `AtomicLongArray` is already the right Java layout; whether `getOpaque`/`setOpaque` is safe and worthwhile is an independent JMM and benchmark question (Section 2.6).
- **Explicit cache prefetch (`__builtin_prefetch` / `_mm_prefetch`), per-array `MADV_HUGEPAGE`, and BMI2 `pext`:** Standard Java 21 has no portable intrinsics for these. Calling JNI or Foreign Function & Memory (FFM) downcalls on hot per-node paths would cost more than the lookup itself.
- **Unsynchronized plain `long[]` TT arrays under Lazy SMP (Chess22k/Bagatur idiom):** Under the Java Memory Model, plain `long` array reads/writes across threads are data races that permit C2 to hoist/cache reads or observe non-atomic 64-bit tearing. If hardware barriers are later relaxed, `AtomicLongArray.getOpaque` / `setOpaque` (after independent publication analysis) is the only JMM-compliant path.
- **Non-volatile `isRunning` stop flag (Chess22k `NegamaxUtil.java:39`):** C2 is legally allowed to hoist a non-volatile static boolean out of loops, causing threads to hang past stop requests. Use a throttled `AtomicBoolean.getOpaque()` / `get()` check every 1,024 calls instead.

---

## 5. Categorized Opportunity Matrix

### Category A: Behavior-Preserving Runtime Optimizations (Policy Kind 1)

Every item in Category A preserves **exact per-position semantic vectors** `(nodes, bestMove, score, PV)` across all 31 bench positions against the final frozen v0.7.0 release baseline (verified with unit/perft/mirror-symmetry suites and gated with the established `#369` paired native benchmark gate `tools/native-bench-pairs.ps1` + `tools/bench_gate.py`; no SPRT required). Broad subsystems are split into independently measurable single-purpose candidates:

1. **Pre-prune `givesCheck(board, move)` + LMP/futility/losing-capture before `makeMove`/`onMake` (`B1`)** (`Searcher.java:1422-1504`): compute per-node `enemyKingSq`, `checkSquares[6]`, and `discoveredCheckBlockers` once per counted node (only when `!isPvNode && !sideToMoveInCheck && effectiveDepth <= 3`); test `givesCheck` before `makeMove` so pruned moves skip `makeMove`, `onMake`, `isActiveColorInCheck`, `onUnmake`, and `unmakeMove`. Also deduplicate repeated `isCapture`/`isQuietMove` calls (`L1424-1425, 1655`).
2. **`Board.isSquareAttackedBy` ray guards + cheap-attackers-first (`B2a`)** (`Board.java:1126-1144`): check `PAWN_ATTACKERS[2][64]`, `KNIGHT_ATTACKS`, and `KING_ATTACKS` first, then guard `MagicBitboards.getRookAttacks`/`getBishopAttacks` with `ROOK_RAYS[sq]` / `BISHOP_RAYS[sq]`. Independently measurable; speeds up `Searcher`, `MovesGenerator`, `Board`, and `SEE`.
3. **Direct legality in `MovesGenerator.filterLegal` and `hasLegalMove` (`B2b`)** (`MovesGenerator.java:228-242, 605-641, 701-789, 832-1051`): eliminate `makeMove`/`unmakeMove` for king moves (`allOcc ^ (1L << kingSq)`), castling (already verified in `genKing`), pinned non-EP moves (`LINE_BB`), EP moves (local `afterCapture` bitboard), and check evasions (double-check king-only, single-check `BETWEEN_BB` + checker capture). Pass `inCheck = false` to `hasLegalMove` from RFP; add `BETWEEN_BB[64][64]`; replace offset loops in `genKnight`/`genKing` with `AttackTables`; share `pinnedBB` across Q-search Stage 1 and Stage 2.
4. **Zero-`Board`-mutation exact-pin local-bitboard SEE + cheap-attackers-first `bitboardLva` + lazy Q-search SEE (`B3`)** (`StaticExchangeEvaluator.java:40-203`, `Searcher.java:2261-2336`): replace `board.makeMove`/`unmakeMove` inside SEE with local piece bitboard copies and local occupancy updates while retaining an exact local king-safety check so every SEE score stays identical; check pawn/knight attackers before ray-guarded slider magic lookups; move Q-search SEE inside Stage 1 and Stage 2 loops (before delta pruning, preserving exact `deltaPruningSkips`, `leafNodes`, and `totalCount == 0` stalemate-guard semantics); replace `MovesGenerator.generate` at `L2328` with `MovesGenerator.hasLegalMove`.
5. **Staged TT-move-first probe in `alphaBeta` (`W2-1`, conditional Kind 1 pending 4-axis proof)** (`Searcher.java:1372-1412`): **not automatically Kind 1**. Must first resolve `Pre-1` (`MoveOrderer.java:164`) and demonstrate exact equivalence across (a) move ordering (strict `ttMove` index 0, stable fallback order, 16-bit flag-aware `isLegalMove`), (b) singularity search (full generation+ordering whenever `ttScoreUsable && canAttemptSingularity`), (c) history/killer updates (`quietsTriedAtPly[0]`, `quietsSeen`, `moveIndex`, `firstMoveCutoffs`, `quietHistory.penalize`), and (d) pruning decisions (including `canApplyFutilityPruning` on quiet `ttMove` and `evaluateTerminal`). Earns Kind 1 status only after passing all four checks and matching the exact 31-position semantic vector.
6. **`Board` `byte[64]` mailbox + 4-bit `castlingRights` / `CASTLING_MASK[64]` (`W2-2`)** (`Board.java:107, 676-683, 747-767, 798-890`): O(1) `getPiece(sq)` replacing 12-branch scans, plus primitive 4-bit `castlingRights` removing `boolean[4]` `UnmakeInfo` `System.arraycopy` and `castlingAvailabilityToInt()` scans (with safe handling for synthetic off-home-king test FENs).
7. **Incremental `pawnZobristHash` + Classical `Evaluator` cache and hot-loop cleanup (`W2-3`)** (`Board.java:1290-1305`, `Evaluator.java:121-274, 459-495`, `PawnStructure.java`, `KingSafety.java:69-134`): maintain `pawnZobristHash` incrementally in `Board`; pack `(mg, eg, VALID_BIT)` into one `long` alongside the **unmodified full 64-bit `pawnKey`** in a single interleaved `long[size * 2]` per-`Evaluator` pawn hash table; fold `connectedPawnCount` (using `this.config`) into that pawn hash; remove the three `int[2]` miss allocations and duplicate Kogge-Stone fills in `PawnStructure`; pass `wKingSq`/`bKingSq`/`wKingRingExact`/`bKingRingExact` into `KingSafety` and `hangingPenalty`; replace `KingSafety.pawnShield` loops with **geometry-only** `long[64]` masks multiplied by `EvalParams.SHIELD_RANK2` / `SHIELD_RANK3` at runtime. Preserves all `EvalParams`, `EvalConfig`, and `engine-tuner` contracts (zero hardcoded mutable parameters).
8. **Conditional `Board` flat `long[13]` bitboards + incremental occupancy + derived packed PSQT table (`W2-6`)** (`Board.java:520-524, 574-587, 685-745`, `PieceSquareTables.java:18-39`): pursue only if post-Batch-1 JFR still shows `makeMove`/`unmakeMove` bitboard switches and `incAdjust` consuming meaningful runtime. Any packed PSQT table must be derived inside `PieceSquareTables` static init from `MG_MATERIAL`/`EG_MATERIAL` and `mg()`/`eg()`, never duplicated literals.
9. **Static `LMR_REDUCTIONS` and non-UCI `searchMode = true`** (`Searcher.java:214`, `AnalysisService.java:66, 223`, `GameLoop.java:129`): make `LMR_REDUCTIONS` `private static final`; set `searchMode = true` in `AnalysisService` and `GameLoop`.

### Category B: Search-Tree Changes Requiring Playing-Strength Validation (Policy Kind 2/3/4) and Standalone Correctness Fixes

- **Standalone Correctness Defect (`Pre-1`, separated from staged move ordering):** Fix `MoveOrderer.java:164` (`if (moveCount <= 1) return;` stale `scoringBuffers[orderPly][0]` hazard, Section 2.5.1). Establish actual pruning impact via the deterministic depth-3 reproduction and scan all 31 bench positions first; if zero bench positions change, treat as a Kind 1 bug fix, otherwise treat as a correctness repair with SPRT sanity check.

Search-tree heuristic changes below alter node counts, move ordering, or pruning decisions and **must** go through Vex's established SPRT policy (`docs/engineering/strength-testing-policy.md`):

1. **Pin-blind local-bitboard SEE (`see_ge` with threshold cutoffs):** Dropping pin awareness inside SEE (matching Stockfish `Position::see_ge` and Chess22k `SEEUtil`) is simpler and faster than pin-preserving SEE, and lets `MoveOrderer`/`quiescence` short-circuit as soon as the material balance passes the `0` threshold. However, pinned pieces occasionally change a capture's SEE sign, altering capture ordering and losing-capture/Q-search pruning.
2. **Full multi-stage move ordering (`TT` -> `captures` -> `killers` -> `quiets` -> `losing captures`) with partial selection sort:** Skipping quiet move generation entirely whenever a winning capture or killer cuts off (as in Chess22k, Carballo, Stockfish, Ethereal) saves substantial movegen and sorting work, especially when combined with lazy selection sort (`pickBest`). Because Vex currently orders all moves in one pass, staged ordering changes tie-breaking and killer/history interactions and requires SPRT validation.
3. **Un-pruning quiet `ttMove` from futility pruning (`Searcher.java:1790-1810`):** Currently `canApplyFutilityPruning` does not check `!isTtMove`. Adding `!isTtMove` would be cleaner, but changes the tree and must not be smuggled into a Kind 1 PR.
4. **Q-search MVV-LVA capture ordering:** Currently Q-search runs `generateNonPawnCaptures` in arbitrary piece order without MVV-LVA sorting. Adding MVV-LVA capture ordering in Q-search could increase beta cutoffs on tactical nodes, but is a search-tree change requiring SPRT.
5. **Lazy evaluation cutoff in Classical `Evaluator`:** Returning early when `|incScore - alpha/beta|` exceeds a large safety margin saves mobility/king-safety work on lopsided nodes, at the risk of evaluation discontinuities; requires SPRT.

### Category C: Timed-Search-Specific Optimizations

Invisible to fixed-depth `--bench`; split into two independently measurable candidates and verified with native timed UCI workloads (`go movetime` and `go wtime/btime` with increment) plus empirical overshoot/zero-timeout gates:

1. **Search-entry-throttled `shouldStopHard` polling + precomputed `hardDeadlineNanos` (`B4`)** (`Searcher.java:1209, 2172`, `TimeManager.java:148-169`): keep `nodeBudget.tryConsume()` unthrottled (so `go nodes N` remains exact), throttle `shouldStopHard` polling across `alphaBeta` and `quiescence` entries (e.g., stride `1024`, dropping to a smaller stride on tight remaining hard limits and checking immediately after slow paths such as online Syzygy HTTP probes), and replace `(System.nanoTime() - startNanos) / 1_000_000L >= hardLimitMs` with `System.nanoTime() - hardDeadlineNanos >= 0L`.
2. **UCI per-`go` lifecycle, `handlePosition` `searchMode = true`, zero-FEN `SearchSnapshot.copyInto(Board)`, and persistent `Searcher` + warm pawn hash reuse (`W2-4`)** (`UciApplication.java:461-508, 1010-1017, 1108-1128, 1415-1423, 1496-1524`, `Board.java:150-174`, `Evaluator.java:121-134`): independently measurable from `B4`. Eliminates `getCurrentFEN()` anonymous `HashMap` churn during move replay, avoids FEN round-trip + 1,536 undo-object allocations after `receivedNanos` is stamped, reuses per-thread `Searcher` (strictly resetting per-search killers, `correctionHistory`, `pvTable`, `staticEvalStack`, and counters while keeping the warm pawn hash table across consecutive moves until `ucinewgame` or `PawnHashSize` change), skips no-op `setPawnHashSizeMb` reallocation, guards `parseSearchMoves` behind `contains(parts, "searchmoves")`, and makes `LMR_REDUCTIONS` static.

### Category D: SMP and Concurrent Memory-Model Optimizations

1. **`TranspositionTable` `AtomicLongArray` opaque access (`W2-5`, independent JMM & publication candidate)** (`TranspositionTable.java:67-69, 129-131, 152-153, 272-288, 303-326, 358-367`): **not automatically Kind 1**. Requires an independent JMM and concurrent publication analysis (Section 2.6: `table`/`entryCount`/`mask` publication across `resize()`, `clear()` visibility / release fence, `currentGeneration` ordering on ARM64 vs x86-64, `helperDiagnosticsEnabled` / `SMPDIAG` epoch checks, concurrent `hashfull()`), concurrency stress testing, and independent native paired 1T + 2T timing to verify whether eliminating two x86-64 barriers per `store()` actually moves wall time on Zen 4.
2. **Lazy SMP polish (`W2-7`)**:
   - Probe `OwnBook` before submitting SMP helpers (`UciApplication.java:981-1106`).
   - Reuse persistent per-helper `Searcher` and `Board` instances plus persistent main worker thread (`UciApplication.java:850, 1010-1025`).
   - Skip `transpositionTable.resetStats()` on SMP helpers (`Searcher.java:613`) and stagger Helper 2 `startDepth` (`UciApplication.java:988`).
   - Throttle helper `helperStop` polling alongside main thread polling (`UciApplication.java:1021-1023`).

### Category E: NNUE-Specific Optimizations

Gated behind `#353` (NNUE playing strength vs Classical), except Item 1 which rides for free on Category A `B1`:

1. **Skip `evaluator.onMake` on pruned moves** (included in Category A `B1`): in NNUE mode, every LMP/futility/losing-capture prune currently copies both `width`-short accumulator halves and runs multiple `ShortVector` passes only to discard the ply immediately.
2. **Fused single-pass `ShortVector` copy+sub+add in `NnueEvaluator.onMake`** (`NnueEvaluator.java:107-122, 202-213, 267-281`, `#272` remaining core): read parent accumulator once into vector registers, apply subtracted/added weight columns, and store to child accumulator once (matching Ethereal `src/nnue/accumulator.c:98-124`).
3. **O(1) `onMakeNull`/`onUnmakeNull` via ply-to-slot indirection (`NnueEvaluator.java:186-198`):** removes both `System.arraycopy` calls on every null move.
4. **Lazy dirty-ply accumulator materialization (revisiting ADR-003/ADR-004):** only worthwhile if NNUE becomes default and fresh NNUE JFR after Items 1 to 3 still shows `onMake` dominating search time.

### Category F: Unsupported or Low-Value Ideas (Do Not Pursue)

1. **Changing node accounting to inflate reported NPS:** violates project policy and hides true time-to-depth.
2. **Vector API for Classical bitboards, move generation, SEE, or search:** bit-scan loops (`tzcnt`/`blsr`) and irregular magic lookups do not map to contiguous SIMD lanes; would add complexity and likely regress throughput.
3. **Native code / JNI / Panama FFM / BMI2 `pext`:** high build/portability complexity across Windows and Linux; per-call boundary overhead defeats small bitboard operations; pure Java 21 still has large, clean wins available.
4. **Full `Board` representation rewrite (e.g., replacing bitboards or rewriting into unsafe off-heap memory):** unnecessary when small, independently measurable `Board` upgrades (`B2a`, `W2-2`, `W2-3`) deliver the practical gains at far lower risk.
5. **Reusing static eval in `runSingularitySearch` (Dec 4 Rank 3):** disproven by `Searcher.java:1911-1966`; saves zero evaluations.
6. **Chasing tiny TLAB micro-allocations (`applyTtBound` `Integer`, `NullMoveState`) as throughput priorities:** `#368` proved cutting `18.5 B/node` of `TT.Entry` allocation gave a `1.008` median native time ratio (no wall-time win). Only fix allocations that eliminate real CPU work, cache misses, or humongous G1GC pauses.
7. **Hardcoding mutable `EvalParams`, per-instance `EvalConfig`, or tuner-coupled evaluation arrays:** breaks `--param-overrides` CLOP/parameter tuning and `engine-tuner` parity (`CoreTunerParityTest`, `apply-tuned-params.ps1`) for negligible or zero C2 gain.
8. **Micro-optimizing `updateCastlingAvailabilityForMove` in isolation:** its `9.6%` pre-`#371` JFR share is largely a C2 inlining / safepoint attribution artifact inside `Board.makeMove`.
9. **Plain unsynchronized `long[]` for `TranspositionTable`:** introduces JMM data races for zero x86-64 advantage over properly analyzed `AtomicLongArray` opaque access.
10. **Lossy pawn-hash key tagging (such as `pawnKey | 1L`):** drops bit 0 and aliases distinct pawn keys `k` and `k ^ 1L`. Always preserve full 64-bit key identity.

---

## 6. Ranked Shortlist, Concrete Failure Scenarios, and Verification Cost

### 6.1 Independently Measurable Ranked Shortlist

Every candidate below isolates one mechanism so its runtime impact can be measured cleanly on its own primary workload. Expected impact is stated ordinally (no invented speedup percentages); Phase 0 baseline profiling on the final frozen v0.7.0 release artifact will confirm exact ordering.

| ID | Candidate | Category / Policy | Key Source Sites | Expected Runtime Impact Tier | Complexity | Correctness Risk | Primary Measurement & Gate |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **`Pre-1`** | Fix `MoveOrderer.java:164` (`moveCount <= 1`) stale-score hazard | Correctness prerequisite | `MoveOrderer.java:164`, `Searcher.java:1432-1433` | Correctness fix (not a speedup) | Trivial | Low (deterministic repro in 2.5.1) | Repro test + 31-pos bench scan (Kind 1 if 0 bench diffs; else correctness repair) |
| **`B1`** | Pre-prune `givesCheck` + move LMP/futility/losing-capture before `makeMove`/`onMake` | Cat A (Kind 1) + Cat E | `Searcher.java:1422-1504` | **Very High** (Classical + NNUE) | Medium | Medium-High (EP/castling/discovered check) | `givesCheck` fuzz oracle + 31-pos semantic vector + `#369` native gate |
| **`B2a`** | `Board.isSquareAttackedBy` cheap-attackers-first + `PAWN_ATTACKERS` + `ROOK`/`BISHOP_RAYS` guards | Cat A (Kind 1) | `Board.java:1126-1144` | **High** (cuts ~860 KB magic misses everywhere) | Low | Low | Perft + attack differential test + 31-pos semantic vector + `#369` native gate |
| **`B2b`** | `MovesGenerator` direct legality (`filterLegal`, `hasLegalMoveNotInCheck`, `BETWEEN_BB`, `AttackTables`, shared Q `pinnedBB`) | Cat A (Kind 1) | `MovesGenerator.java:228-242, 605-641, 701-789, 832-1051` | **High** | Medium | High (pins, EP, castling, double-check) | Perft depth 5/6 + 31-pos semantic vector + `#369` native gate |
| **`B3`** | Exact-pin local-bitboard SEE + cheap-attackers-first `bitboardLva` + lazy Q-search SEE | Cat A (Kind 1) | `StaticExchangeEvaluator.java:40-203`, `Searcher.java:2261-2336` | **High** | Medium | Medium-High (SEE pin parity, Q `totalCount==0`) | Differential SEE oracle + 31-pos semantic vector + `#369` native gate |
| **`B4`** | Timed-search `shouldStopHard` polling throttling + precomputed `hardDeadlineNanos` | Cat C (timed-specific) | `Searcher.java:1209, 2172`, `TimeManager.java:148-169` | **High in timed UCI / SPRT** (invisible to `--bench`) | Low | Medium (slow-path overshoot, `go nodes` exactness) | Native paired timed UCI + empirical `p95`/`max` overshoot + `go nodes` exactness |
| **`W2-1`** | Staged TT-move-first probe in `alphaBeta` | Conditional Cat A (must prove 4-axis equivalence) | `Searcher.java:1372-1412`, `MovesGenerator.java` | **High** | Medium | Medium-High (TT collision flags, quiet TT futility, singularity, history) | 4-axis equivalence proof + 31-pos semantic vector + `#369` native gate |
| **`W2-2`** | `Board` `byte[64]` mailbox + 4-bit `castlingRights` / `CASTLING_MASK[64]` | Cat A (Kind 1) | `Board.java:107, 676-683, 747-890` | **Medium-High** | Medium | Medium-High (synthetic FENs, undo drift) | Perft + Zobrist/mirror tests + 31-pos semantic vector + `#369` native gate |
| **`W2-3`** | Incremental `pawnZobristHash` + Classical `Evaluator` lossless `long[]` pawn hash, `connectedPawnCount` cache, zero-alloc `PawnStructure`, geometric `KingSafety` masks, king-sq reuse | Cat A (Kind 1) | `Board.java:1290-1305`, `Evaluator.java`, `PawnStructure.java`, `KingSafety.java` | **Medium-High** | Low-Medium | Low-Medium (override/tuner contracts, full 64-bit key identity) | `EvalParams`/`EvalConfig`/tuner parity + mirror symmetry + 31-pos vector + `#369` native gate |
| **`W2-4`** | UCI per-`go` lifecycle: `handlePosition` `searchMode=true`, zero-FEN `SearchSnapshot.copyInto`, persistent `Searcher`/warm pawn hash, static `LMR_REDUCTIONS`, guarded `parseSearchMoves` | Cat C (timed/UCI) | `UciApplication.java`, `Board.java:150-174`, `Searcher.java:214` | **Medium in fast timed UCI** (GC + warm pawn hash) | Medium | Medium (state bleed across `go`, repetition history) | Native timed UCI + `-Xlog:gc*` + `ucinewgame`/repetition isolation tests |
| **`W2-5`** | `TranspositionTable` `AtomicLongArray` opaque access (`getOpaque`/`setOpaque`) | Cat D (JMM / SMP) | `TranspositionTable.java:67-367` | **Uncertain (1T small? / SMP medium)** | Low code / **High analysis** | High if publication missed (ARM64, `resize`, `clear`, `SMPDIAG`) | Independent JMM proof + SMP stress/`SMPDIAG` + `#369` native 1T + 2T timed benchmark |
| **`W2-6`** | Conditional `Board` flat `long[13]` bitboards + incremental occupancy + derived packed PSQT | Cat A (Kind 1, conditional on post-Batch-1 JFR) | `Board.java`, `PieceSquareTables.java` | **Low-Medium** (diminished after `B1`/`B2b`) | Medium | Medium (`apply-tuned-params` parity, undo) | Only if post-Batch-1 JFR warrants it + perft + `CoreTunerParityTest` + `#369` gate |
| **`W2-7`** | Lazy SMP polish (`OwnBook` before helpers, persistent helpers, Helper 2 stagger, skip helper `resetStats`) | Cat D | `UciApplication.java:850, 981-1106`, `Searcher.java:613` | **Low-Medium** (2T/4T) | Low | Low-Medium (abort races) | 2T/4T `SMPDIAG` + timed 2T benchmark |
| **`Cat-B`** | Pin-blind `see_ge`; full multi-stage move ordering; Q-search MVV-LVA | Cat B (Kind 2/3) | `StaticExchangeEvaluator.java`, `MoveOrderer.java`, `Searcher.java` | **High** (speed + strength) | Medium-High | Medium | Mandatory SPRT (`strength-testing-policy.md`) + `#369` gate |
| **`Cat-E`** | NNUE fused `ShortVector` `onMake` + O(1) `onMakeNull` | Cat E (NNUE-only, gated on `#353`) | `NnueEvaluator.java`, `NnueAccumulatorVectorOps.java` | **High for NNUE only** (0% Classical) | Medium | Medium | NNUE semantic vector + paired NNUE bench; deferred behind `#353` |

### 6.2 Concrete Failure Scenarios and Invariants

Every candidate sits on subtle chess, concurrency, or engine invariants. Any implementation PR must cover these failure modes explicitly in unit tests:

- **Pins:**
  - *King moving backward along a checking slider's ray:* Testing `isSquareAttackedBy(to, opp, allOcc, enemyPawns)` **without** removing `kingSq` from `allOcc` lets the king block the slider ray behind itself and falsely declares a suicide retreat legal. **Invariant:** always pass `allOcc ^ (1L << kingSq)`.
  - *En passant horizontal rank double-pin:* On rank 4 (Black) or rank 5 (White), an EP capture removes **two** pawns from the king's rank simultaneously, exposing an enemy rook or queen even though neither pawn was individually pinned. Both `filterLegal` and `isLegalMove` must test `!isSquareAttackedBy(kingSq, opp, (allOcc ^ (1L << from) ^ (1L << capSq)) | (1L << to), enemyPawns & ~(1L << capSq))`.
  - *Pin-aware vs pin-blind SEE:* Vex's current `StaticExchangeEvaluator` uses `board.makeMove` and skips recaptures that expose the mover's king. Dropping that check silently turns a Kind 1 optimization into a Kind 2 search-tree change. Keep exact pin checking in `B3`; defer pin-blind `see_ge` to Category B (SPRT).
- **Castling:**
  - *Castling gives check via the rook (`givesCheck`):* In `O-O` or `O-O-O`, the king lands on `g1`/`c1`/`g8`/`c8`, while the **rook** lands on `f1`/`d1`/`f8`/`d8` and frequently gives check (including discovered check if the king previously blocked a back-rank rook or bishop). `givesCheck` must test the rook's landing square against `checkSquares[ROOK]` and enemy king alignment with the king's vacated square.
  - *Rook captured on its home square:* When an opponent captures an unmoved rook on `a1`/`h1`/`a8`/`h8`, `CASTLING_MASK[to]` must clear that corner's castling right just as `CASTLING_MASK[from]` clears it when the rook moves.
  - *Synthetic test FENs with off-home king:* `Board`'s current `updateCastlingAvailabilityForMove` checks `Piece.type(movingPiece) == Piece.King` regardless of square. With `CASTLING_MASK[64]`, a synthetic test FEN placing a king off `e1`/`e8` with castling rights still set would not clear rights via `CASTLING_MASK[from]`. Either clear both side rights explicitly when `Piece.type(movingPiece) == Piece.King` or verify no test FEN relies on off-home castling rights.
  - *Skipping `filterLegal` on castling:* Safe **only** because `genKing` (`MovesGenerator.java:980-1010`) already validates `!inCheck`, empty transit squares, and `!isSquareAttackedBy` on start, transit, and landing squares. In `isLegalMove(board, ttMoveInt)` (`W2-1`), a TT castling move from a hash collision has **not** passed through `genKing` and must run every castling legality check explicitly.
- **En Passant:**
  - *Discovered check through the captured pawn's square (`givesCheck`):* Moving pawn `from` may not lie on a ray to the enemy king, yet removing the captured pawn on `capSq` opens a rank/file/diagonal slider attack against the enemy king (Stockfish `position.cpp:890-897`). `givesCheck` must check slider attacks from `enemyKingSq` using occupancy `(allOcc ^ (1L << from) ^ (1L << capSq)) | (1L << to)`.
  - *Incremental `pawnZobristHash` on EP and promotion:* On EP, XOR out the captured pawn at `capSq` (`to +/- 8`), **not** `to`. On promotion, XOR out the pawn at `from` and do **not** XOR in at `to`. On capturing a pawn, XOR it out at `to`.
- **Repetition and 50-Move Rule:**
  - *`searchMode = true` in `UciApplication.handlePosition`:* Must preserve `zobristStack[zobristSP++]` (verified unconditional at `Board.java:904`), and `SearchSnapshot.copyInto(Board)` must copy the exact reversible window `[Math.max(repetitionFloor, zobristSP - 1 - Math.max(0, halfmoveClock)), zobristSP)` into the reused search `Board` and set `searchRootIndex = zobristSP - 1`.
  - *Reuse of `Searcher` across `go` commands (`W2-4`):* `Searcher` must clear per-search `killerMoves`, `correctionHistory`, `pvTable`, `staticEvalStack`, `aborted`, and counters on every `go` (matching fresh `new Searcher()`), preserving only the warm pawn hash table (cleared on `ucinewgame` or `PawnHashSize` change) and pre-allocated buffers. Leaving stale `correctionHistory` or `killerMoves` from move N into move N+1 turns a runtime cleanup into a search-tree change.
- **Evaluator State, Key Identity, and Tuner Contracts:**
  - *NNUE `onMake`/`onUnmake` stack synchronization (`B1`):* When deferring `board.makeMove` and `evaluator.onMake` past LMP, futility, and losing-capture pruning, remove `evaluator.onUnmake()` and `board.unmakeMove()` from the pruned `continue` branches so `sp` stays strictly aligned.
  - *Lossless pawn-hash validity (`Evaluator.java:129, 188`, `W2-3`):* `pawnTableKeys` is zero-initialized, so an empty slot (`0L`) matches a non-empty pawn structure whose Zobrist key hashes to `0L`. Do **not** use `pawnKey | 1L` (that drops bit 0 and aliases every pair of distinct keys `k` and `k ^ 1L`). Instead, store the **full unmodified 64-bit `pawnKey`** in `table[idx * 2]` and encode an explicit `VALID_BIT = 1L << 63` in the packed value word `table[idx * 2 + 1]` alongside signed 24-bit (or 31-bit) `mg` and `eg` centipawn scores (`(val & VALID_BIT) != 0L && table[idx * 2] == pawnKey`), or use a separate 1 KB occupancy bitset `long[size >>> 6]`. `Arrays.fill(table, 0L)` clears every valid bit cleanly with zero key-bit loss.
  - *Configurable evaluator and tuner contracts (`W2-3`, `W2-6`):* Preserve runtime-overrideable `EvalParams` (`--param-overrides`), per-instance `EvalConfig`, and `PieceSquareTables` / `engine-tuner` parity (`CoreTunerParityTest`, `apply-tuned-params.ps1`). Geometric `KingSafety` pawn-shield masks store square masks only and multiply by `EvalParams.SHIELD_RANK2`/`SHIELD_RANK3` at runtime. Per-`Evaluator` pawn hash entries bind to that instance's `EvalConfig` and expose `clearPawnHash()` if any test mutates `EvalParams` after construction.
- **Move Ordering, Staged TT-First, and Q-Search Exactness:**
  - *`MoveOrderer.java:164` (`moveCount <= 1`) stale score (`Pre-1`):* Must be resolved before `W2-1` so a forced single capture cannot inherit a negative score from an earlier sibling at the same `orderPly` (Section 2.5.1).
  - *Four-axis equivalence required before classifying `W2-1` (staged TT-first) as Kind 1:* (1) `TT_MOVE_BONUS = 2_000_000` strictly exceeds the maximum non-TT score (`1_024_300`), insertion sort on the remaining moves preserves fallback order, and `isLegalMove(board, ttMoveInt)` validates all 16 bits including move flags so collisions/flag mismatches neither execute illegally nor duplicate in the fallback pass; (2) full generation + ordering runs whenever `ttScoreUsable && canAttemptSingularity(...)` is true; (3) quiet `ttMove` updates `quietsTriedAtPly[0]`, `quietsSeen`, `moveIndex`, `firstMoveCutoffs`, and `quietHistory` identically on both cutoff and non-cutoff paths; (4) `canApplyFutilityPruning` (which currently does not exempt `isTtMove` at `Searcher.java:1790-1810`) runs identically on a quiet `ttMove`.
  - *Lazy Q-search SEE vs `totalCount == 0` stalemate guard (`B3`):* Inside Stage 1 and Stage 2 loops, SEE must run **before** delta pruning so a losing capture never increments `deltaPruningSkips` and never misleads the `<= 8`-piece `totalCount == 0` stalemate check (`Searcher.java:2322-2336`).
- **Concurrency and JMM (`W2-5`):**
  - *`TranspositionTable` opaque publication hazards:* Opaque array reads/writes establish zero happens-before edges. Any `getOpaque`/`setOpaque` proposal must audit `table`/`entryCount`/`mask` publication across `resize()`, ensure `clear()` remains visible across threads (keep `clear()` volatile or issue a trailing `VarHandle.releaseFence()`), confirm `currentGeneration` ordering on ARM64 as well as x86-64, and verify `SMPDIAG` epoch counters cannot reorder against slot accesses.
- **Time Controls (`B4`):**
  - *Do not infer stop-latency bounds from counted NPS:* `shouldStopHard` runs on every `alphaBeta` and `quiescence` entry (`Searcher.java:1209, 2172`), not at `nodesVisited++` (`L1370`). In normal post-RFP middlegames, actual search-entry rate is several times higher than counted NPS, whereas **worst-case stop latency is set by slow paths and tail intervals**: online Syzygy HTTP probes (`Searcher.java:1287`, which can block tens to hundreds of milliseconds inside one node and must trigger an immediate stop check upon return), pre-search setup after `receivedNanos` (`snapshotForSearch`, `new Searcher()`, G1GC humongous allocation pauses), root move generation, deep tactical/endgame quiescence check chains, G1GC STW pauses, and OS thread preemption. Bound overshoot using empirical native Windows `p95`/`max` distributions across fast time controls (`movetime 10/50/100`, `10+0.1`), endgames, and Syzygy paths, using an adaptive smaller stride when remaining hard budget is small.
  - *`go nodes N` exactness:* Never throttle `nodeBudget.tryConsume()` (`Searcher.java:1209, 2172`). Throttle **only** the wall-clock/stop check (`shouldStopHard`), matching Ethereal `src/timeman.c:122-129`.
  - *`hardDeadlineNanos` wraparound & ponderhit:* Use subtraction (`System.nanoTime() - hardDeadlineNanos >= 0L`) and recompute `hardDeadlineNanos` inside `configurePonderHit(receivedNanos)`.

---

## 7. Actionable Post-v0.7.0 Implementation Sequence

Wait until the active v0.7.0 release is frozen, run the Section 8 Phase 0 baseline profiling against the final v0.7.0 release artifact, and then execute in two waves (adjusting order if Phase 0 JFR shifts relative shares):

### Prerequisite (Before Any Move-Ordering Work)

- **`Pre-1`: Fix `MoveOrderer.java:164` (`moveCount <= 1`) stale-score hazard**
  - **Files:** `MoveOrderer.java` (`L164`), unit test implementing the deterministic depth-3 reproduction (Section 2.5.1).
  - **Gate:** Deterministic reproduction fails before fix and passes after fix; record per-position 31-bench semantic vector diff against final v0.7.0 baseline (Kind 1 if zero positions change; correctness repair with SPRT sanity check if any position changes).

### Highest-Value First Implementation Batch (Genuine Runtime Savings, Independently Measurable)

1. **`B1`: Pre-prune `givesCheck` + pruning before `makeMove`/`onMake`**
   - **Files:** `MovesGenerator.java` (or package-private `CheckDetector`), `Searcher.java` (`L1422-1504, 1655`).
   - **Unit oracle:** Brute-force fuzz test across perft suites + EP/castling/promotion/discovered-check FENs asserting `givesCheck(board, move) == (makeMove -> isActiveColorInCheck -> unmakeMove)` for every legal move.
   - **Gate:** Exact 31-position per-position semantic vector parity against final v0.7.0 baseline + `#369` paired native gate (`tools/native-bench-pairs.ps1` + `tools/bench_gate.py`).
2. **`B2a`: `Board.isSquareAttackedBy` cheap-attackers-first + ray-alignment guards**
   - **Files:** `Board.java` (`L1126-1144`), `AttackTables.java` (`PAWN_ATTACKERS[2][64]`, `ROOK_RAYS[64]`, `BISHOP_RAYS[64]`).
   - **Unit oracle:** Differential test comparing updated `isSquareAttackedBy` against reference across all 64 squares on perft/bench/edge FENs.
   - **Gate:** Exact 31-position semantic vector parity + `#369` paired native gate.
3. **`B2b`: `MovesGenerator` direct legality (`filterLegal`, `hasLegalMoveNotInCheck`, `BETWEEN_BB`, `AttackTables`, shared Q-search `pinnedBB`)**
   - **Files:** `MovesGenerator.java` (`L228-242, 605-641, 701-789, 832-1051`), `Board.java` (expose `isSquareAttackedBy(sq, byColor, occ, pawns)`).
   - **Unit oracle:** Full perft suite (Kiwipete, EP horizontal pin, castling, double check, promotion) + differential test vs `makeMove` legality filter.
   - **Gate:** Exact 31-position semantic vector parity + `#369` paired native gate.
4. **`B3`: Exact-pin local-bitboard SEE + cheap-attackers-first `bitboardLva` + lazy Q-search SEE**
   - **Files:** `StaticExchangeEvaluator.java` (`L40-203`), `Searcher.java` (`L2261-2336`).
   - **Unit oracle:** Differential test comparing local-bitboard SEE against legacy `makeMove` SEE across every legal capture in all 31 bench FENs + pin/EP/promotion/x-ray suite; Q-search `totalCount == 0` stalemate and `deltaPruningSkips` parity tests.
   - **Gate:** Exact 31-position semantic vector parity + `#369` paired native gate.
5. **`B4`: Timed-search `shouldStopHard` polling throttling + precomputed `hardDeadlineNanos`**
   - **Files:** `TimeManager.java` (`L148-169`), `Searcher.java` (`L1209, 2172`, plus immediate stop check after Syzygy probe).
   - **Gate:** Native paired timed-UCI suite (`movetime 10/50/100/500`, `10+0.1`, `60+0.6`, 1T and 2T) verifying higher median nodes/depth and empirical `p95`/`max` overshoot with zero timeouts, `go nodes N` exactness test, `ponderhit` deadline update test, and `#369` native fixed-depth gate (regression-free).

### Second Wave (Sequenced After First Batch + Fresh Post-Batch-1 JFR)

- **`W2-1` (Staged TT-move-first probe):** Only after `Pre-1` and proving 4-axis equivalence (ordering, singularity, history/killers, pruning) + 31-position semantic vector parity + `#369` native gate.
- **`W2-2` (`Board` `byte[64]` mailbox + 4-bit `castlingRights` / `CASTLING_MASK[64]`):** Standalone Kind 1 PR with perft, synthetic off-home-king FEN tests, Zobrist/mirror tests, 31-position semantic vector parity, and `#369` native gate.
- **`W2-3` (Incremental `pawnZobristHash` + Classical `Evaluator` cleanup):** Lossless interleaved `long[size * 2]` pawn hash (`VALID_BIT` + full 64-bit key), `connectedPawnCount` folded per-`Evaluator`, zero-alloc `PawnStructure`/shared Kogge-Stone, geometric-only `KingSafety` shield masks multiplying `EvalParams` at runtime, king-square reuse. Verified with `EvalParams` override tests, `EvalConfig`/`explainEval`/`CoreTunerParityTest`, mirror symmetry, 31-position vector parity, and `#369` native gate.
- **`W2-4` (UCI per-`go` lifecycle & persistent `Searcher`/warm pawn-hash reuse):** `handlePosition` `searchMode = true`, zero-FEN `SearchSnapshot.copyInto(Board)`, persistent per-thread `Searcher` with strict per-`go` reset of search state, static `LMR_REDUCTIONS`, guarded `parseSearchMoves`. Verified with native timed-UCI rounds, `-Xlog:gc*`, repetition + `ucinewgame` + `PawnHashSize` isolation tests, and 2T `SMPDIAG`.
- **`W2-5` (`TranspositionTable` `AtomicLongArray` opaque access):** Independent JMM & concurrent publication review, SMP stress tests + `SMPDIAG`, `#369` native 1T gate, and native 2T timed benchmark.
- **`W2-6` (Conditional `Board` `long[13]` bitboards + derived packed PSQT):** Only if post-Batch-1 JFR justifies it.
- **`W2-7` (Lazy SMP polish), `Cat-B` (SPRT-validated search-tree changes), and `Cat-E` (NNUE kernels gated on `#353`).**

---

## 8. Minimal Fresh Profiling and Validation Plan

### 8.1 Core Experimental-Design Rules

1. **Never mix attribution runs with timing runs.** JFR, `--bench` per-eval timing (`instrumentationEnabled = true`), and `-Xlog:gc*` perturb caches, inlining, and wall time. Attribution runs decide *where* time goes; paired native runs decide *whether* a change is faster or regresses.
2. **Environment policy (`CLAUDE.md` sections 4 and 6):** Native Windows on the Ryzen 7 7700X host is the primary authority for all timing claims (fixed-depth and timed UCI, especially because Windows QPC and WSL2 `clock_gettime` differ for `System.nanoTime()`). WSL2 is valid for JFR/allocation attribution and smoke checks only, with environment always labeled.
3. **Host headroom preflight:** Confirm zero concurrent chess matches, builds, or background profiling jobs, and enforce `tools/native-bench-pairs.ps1`'s preflight gate (mean CPU `<= 15%`; the script's default for free physical memory is `8192 MiB`, and the Phase 22 runs passed `-MinFreeMiB 4096`). If preflight fails, defer rather than retrying in a loop.
4. **Established `#369` fixed-depth regression gate (do not invent a different threshold):**
   - Run the official paired native harness (`docs/engineering/performance-regression-gates.md`, `tools/native-bench-pairs.ps1` + `tools/bench_gate.py`):
     ```text
     pwsh tools/native-bench-pairs.ps1 -Variants variants.json -OutDir out -Pairs 7 -MinFreeMiB 4096
     python tools/bench_gate.py out/runs.json --reference <final-v070-ref> --candidate <name>
     ```
   - `native-bench-pairs.ps1` runs production `--bench` (31 positions, depth 13) in rotating order across `7` paired rounds (`MIN_ROUNDS = 5`).
   - Enforced `#369` thresholds (`tools/bench_gate.py:36-38, 87`): median candidate/reference time ratio **warn above `1.03`**, **fail above `1.05`**, and **`INVALID`** if rounds `< 5` or node counts vary within a variant. `same_nodes` and `nps_ratio` are diagnostic only.
   - To verify genuine search-only speedup without `--bench`'s per-eval `System.nanoTime()` instrumentation (especially for `Evaluator` candidates like `W2-3`), optionally run paired `--bench-raw 13 --bench-timing` (which discards a depth-8 warmup and reports `Search-only` nanoseconds) alongside the official `#369` gate; judge improvement against the `#369` empirical identical-search spread (`1.5%` to `1.9%` per-round SD, worst identical-search round `2.7%`).
5. **Per-position semantic vector invariance (Kind 1):** Never rely solely on an aggregate total node sum (which can mask cancelling per-position diffs) and never hardcode `4,269,228`. Capture the full 31-position baseline vector `(position_index, nodes, bestMove, score, PV)` and its SHA-256 on the **actual final frozen v0.7.0 release artifact**, and require an exact 31-row match for every Kind 1 PR.
6. **Timed UCI protocol (for `B4`, `W2-4`, `W2-5` 2T, `W2-7`):** Run interleaved A/B rounds (minimum 5 rounds native, 10 rounds if effect is small) with warmup searches discarded per process (`--warmup 5` in `tools/measure-307/timed_uci.py`) across:
   - `movetime 10` (tight-budget overshoot stress), `movetime 100` (1T), `movetime 500` (1T), `movetime 200` (2T),
   - `wtime 10000 btime 10000 winc 100 binc 100` (1T blitz), `wtime 60000 btime 60000 winc 600 binc 600` (1T STC),
   - a 100-ply `position startpos moves ...` replay sequence (for `W2-4` `handlePosition` + warm pawn hash), and an online-Syzygy slow-path check (for `B4`).
   - Report paired median ratios of total nodes searched and completed depth across rounds, plus empirical hard-limit overshoot distribution (`median`, `p95`, `max`, strict `0` timeouts).

### 8.2 Phase 0: Baseline Fresh Profiling Suite (Run Once on the Final Frozen v0.7.0 Release Artifact)

Four lightweight runs establish the post-v0.7.0 baseline before implementing `Pre-1` / `B1`:

| Step | Run Type | Workload & Command | What It Establishes |
| :---: | :--- | :--- | :--- |
| **P0-1** | **Attribution (JFR CPU + Alloc)** | Single run on final v0.7.0 jar: `java --add-modules jdk.incubator.vector -XX:StartFlightRecording=filename=baseline-v070.jfr,settings=profile -jar <v070-jar> --bench-raw 13 --bench-timing` | Fresh post-v0.7.0 CPU hot-method breakdown (`ExecutionSample`) and allocation breakdown (`ObjectAllocationSample`) without per-eval `nanoTime()` distortion. |
| **P0-2** | **Semantic Baseline + Eval Split** | Single run on final v0.7.0 jar: `java --add-modules jdk.incubator.vector -jar <v070-jar> --bench 13` plus a 31-position UCI depth-13 dump capturing `(nodes, bestMove, score, PV)` and SHA-256 | Canonical final v0.7.0 31-position semantic vector + exact `Eval time %`, `PV evals`, `Cut evals`, and `qnodes` ratio. |
| **P0-3** | **Attribution (Timed UCI + GC)** | Native single timed UCI replay (55-position `tools/measure-307/timed_uci.py` at `movetime 100` + 100-ply `position startpos moves ...` replay) with `-XX:StartFlightRecording=filename=baseline-v070-timed.jfr,settings=profile` and `-Xlog:gc*:file=baseline-v070-timed-gc.log` | Direct Windows QPC JFR share of `TimeManager.shouldStopHard` / `System.nanoTime()`, actual `alphaBeta + quiescence` search-entry rate, and G1GC humongous pause frequency from per-`go` `new Searcher()` and `handlePosition` FEN churn. |
| **P0-4** | **Uninstrumented Timing Baseline** | Native `tools/native-bench-pairs.ps1` (7 pairs of final v0.7.0 jar, establishing `#369` noise floor) + native uninstrumented timed UCI (`timed_uci.py`, 5 rounds, `movetime 100` 1T and `movetime 200` 2T) | Clean native baseline timing distribution and overshoot baseline (`median`, `p95`, `max`) before any PR lands. |

### 8.3 Per-Candidate Validation Matrix (First Implementation Batch + `Pre-1`)

| Validation Check | `Pre-1` (`moveCount<=1`) | `B1` (`givesCheck`) | `B2a` (`isSqAtkBy`) | `B2b` (`MovesGen`) | `B3` (SEE + Q-SEE) | `B4` (Timed poll) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| Maven unit + perft + symmetry suite (`mvn test`) | Required | Required | Required | Required | Required | Required |
| Dedicated correctness / differential oracle test | Deterministic depth-3 repro | `givesCheck` fuzz oracle | Attack differential test | Perft 5/6 + legality diff | SEE diff + Q stalemate/delta | `go nodes` exactness + `ponderhit` + Syzygy stop |
| Final v0.7.0 31-position semantic vector parity | Audit (0 diffs = Kind 1) | Required | Required | Required | Required | Required (fixed-depth unaffected) |
| `#369` paired native gate (`warn > 1.03`, `fail > 1.05`, 7 pairs) | Required | Required | Required | Required | Required | Required |
| Native paired timed-UCI suite + `p95`/`max` overshoot (`0` timeouts) | Optional | Optional | Optional | Optional | Optional | **Required** |
| SPRT (`docs/engineering/strength-testing-policy.md`) | Only if bench changes | Not needed (Kind 1) | Not needed (Kind 1) | Not needed (Kind 1) | Not needed (Kind 1) | Not needed (unless time allocation changes) |

*(Second-wave `W2-1` requires the 4-axis equivalence proof before Kind 1; `W2-5` requires independent JMM publication review + SMP stress/`SMPDIAG` + 1T/2T native timing; Category B changes add mandatory SPRT per `docs/engineering/strength-testing-policy.md`.)*

---

## 9. Explicit Uncertainties and Open Questions

1. **Exact post-v0.7.0 CPU breakdown:** Without P0-1 JFR on the final frozen v0.7.0 release artifact, the relative ordering among `B1` (pre-prune `makeMove`), `B2a`/`B2b` (`isSquareAttackedBy` + `filterLegal`), `B3` (SEE), `W2-1` (staged TT-first), and `W2-3` (Classical `Evaluator`) is inferred from source structure and stale pre-`#371` shares, not measured post-LMP. P0-1 resolves this in one run.
2. **Windows QPC vs WSL2 `clock_gettime` cost for `System.nanoTime()` and actual search-entry rate:** Archived timed data (`+6.80%` nodes / `+7.68%` aggregate CSV NPS on `m100t1`; `+5.38%` / `+5.32%` on `m100t2`) came from WSL2 pre-RFP. Native Windows QPC cost, actual post-v0.7.0 `alphaBeta + quiescence` entry rates, and slow-path tail overshoots must be measured directly in P0-3 and P0-4.
3. **JMM publication safety and Zen 4 wall-time impact of `TranspositionTable` opaque access (`W2-5`):** Removing two `lock addl`/`mfence` barriers per TT store may help 2T/4T SMP more than 1T (where Zen 4 store buffers partially hide fence latency), and requires an independent JMM audit across `resize()`, `clear()`, `currentGeneration`, `SMPDIAG`, and ARM64 before adoption.
4. **Actual pruning impact of `MoveOrderer.java:164` (`Pre-1`) on the 31 bench positions:** The deterministic depth-3 reproduction establishes that the stale-score pruning hazard is real; running a diagnostic scan on the final v0.7.0 31-position bench will establish whether fixing it preserves every bench position's semantic vector or changes any position.
5. **TT-move-first cutoff rate in Vex's post-LMP tree (`W2-1`):** Measuring `ttMoveCutoffs / nodesVisited` in a one-off attribution pass will quantify `W2-1`'s ceiling before investing in the 4-axis equivalence proof and `isLegalMove`.
6. **C2 sensitivity to `Board` `long[13]` bitboards (`W2-6`):** Once `B1` removes most pruned `makeMove` calls and `B2b` removes `filterLegal` `makeMove` calls, total `Board.makeMove` frequency will drop sharply; verify via post-Batch-1 JFR whether `W2-6` still justifies its code churn beyond `B2a`, `W2-2`, and `W2-3`.
7. **NNUE roadmap dependency (`#353`):** Whether NNUE-only optimizations (`Cat-E`: fused `ShortVector` `onMake`, O(1) `onMakeNull`, lazy dirty-ply accumulators) become post-v0.7.0 priorities depends on whether `#353` closes the playing-strength gap against Classical.
