# #277 Classical Evaluation Quick Wins Implementation Plan

> **For agentic workers:** Apply and verify each slice independently so native `--bench-raw 13` deltas remain attributable. Do not bundle mailbox, `Board`, `MovesGenerator`, or SEE rewrites into this worktree.

**Goal:** Eliminate redundant classical evaluation work in `Evaluator`, `Attacks`, and `TunerEvaluator` while preserving bit-exact evaluations, fixed-depth node counts, principal variations, and mirror symmetry.

**Architecture:** Three isolated, search-invariant optimizations extracted from issue #277: (1) guard backward-pawn counting when both configured weights are zero, (2) replace runtime bit-shift computation in `Attacks.knightAttacks(int)` with `AttackTables.KNIGHT_ATTACKS[sq]`, and (3) accumulate non-king/non-pawn piece attack bitboards inside `Evaluator.computeMobilityAndAttack(...)` and combine them with already-computed pawn and king attacks to eliminate `Board.recomputeAttackedSquares()` from evaluation.

**Tech Stack:** Java 21, `engine-core`, `engine-tuner`, JUnit 5.

## Global Constraints

- Follow `AGENTS.md`: no object allocation in `Searcher` or `Evaluator` hot paths, preserve mirror symmetry (`EvalMirrorSymmetryPropertyTest`), preserve exact `PerftHarnessTest` and `NodeCountRegressionTest` counts, and enforce native Windows NPS checks only on native Windows.
- Preserve tuner feature extraction compatibility: never skip `TunerEvaluator.addBackwardPawnFeatures(...)` because the optimizer fits gradients even when starting weights are zero.
- Isolate each quick win as a clean standalone patch under `tools/measure-277/patches/` so native A/B measurements remain separable before merging or combining.

## Durable Execution Record

- **Approved revision and approval reference:** Initial plan revision 1 prepared under Track B of the Phase 22 batch instruction (`perf/277-classical-quick-wins` branched from integrated develop `a09303d`).
- **Slice progress and verification evidence:** Slices 1 to 3 and parity test authored cleanly in working tree `/home/coeusyk/projects/chess-engine-277`; standalone patch diffs exported under `tools/measure-277/patches/`. Heavy Maven/benchmark verification deferred while `#337` SPRT (`task-439`) owns the host.
- **Outstanding work and next action:** After `#337` SPRT terminates, run `mvn -pl engine-core,engine-tuner -am test`, confirm parity, mirror-symmetry, and `NodeCountRegressionTest`, then measure each isolated patch on native Windows `--bench-raw 13` before PR submission.
- **Integrated verification and final review status:** Pending (`#337` host exclusive lock active).

---

### Slice 1: Skip `backwardPawnCount()` when configured weights are zero (`01-backward-pawn-guard.patch`)

**Files:**
- Modify: `engine-core/src/main/java/coeusyk/game/chess/core/eval/Evaluator.java` (`evaluate` around lines 250-255 and `explainEval` around lines 339-342)
- Modify: `engine-tuner/src/main/java/coeusyk/game/chess/tuner/TunerEvaluator.java` (`backwardPawn` around lines 746-753)
- Test: `engine-core/src/test/java/coeusyk/game/chess/core/eval/EvaluatorQuickWinParityTest.java`

**Behavior & Rationale:**
- `Evaluator.DEFAULT_CONFIG` sets `backwardPawnMg = 0` and `backwardPawnEg = 0`, yet `evaluate()` and `explainEval()` unconditionally scan every white and black pawn in `backwardPawnCount()`.
- Guarding both call sites with `if (config.backwardPawnMg() != 0 || config.backwardPawnEg() != 0)` skips both scans when default weights are active while keeping non-zero configs exact.
- In `TunerEvaluator.backwardPawn(pos, params)` (called only by `evaluateStatic`), return `new int[]{ 0, 0 }` early when both `(int) params[EvalParams.IDX_BACKWARD_PAWN_MG] == 0` and `(int) params[EvalParams.IDX_BACKWARD_PAWN_EG] == 0`. Leave `addBackwardPawnFeatures` untouched so Texel feature extraction continues computing features regardless of starting weight.

**Acceptance Criteria:**
- With `DEFAULT_CONFIG`, `evaluate(board)` and `explainEval(board)` produce bit-exact results identical to pre-change `a09303d`.
- With a custom `EvalConfig` where either `backwardPawnMg != 0` or `backwardPawnEg != 0`, `backwardPawnCount()` still executes and contributes the exact configured penalty.

---

### Slice 2: Lookup table for `Attacks.knightAttacks(int)` (`02-knight-attack-table.patch`)

**Files:**
- Modify: `engine-core/src/main/java/coeusyk/game/chess/core/eval/Attacks.java`

**Behavior & Rationale:**
- Replace the 8-shift runtime calculation in `Attacks.knightAttacks(int sq)` with `return AttackTables.KNIGHT_ATTACKS[sq];`, removing unused `NOT_AB_FILE` / `NOT_GH_FILE` masks.
- Speeds up both `Evaluator` (`computeMobilityAndAttack`, `countPiecesAtkByPawnWithFewRetreats`), `KingSafety`, and `TunerEvaluator` callers uniformly.

**Acceptance Criteria:**
- `Attacks.knightAttacks(sq)` equals `AttackTables.KNIGHT_ATTACKS[sq]` for all `sq` in `0..63`, matching the legacy shift expression on every square.

---

### Slice 3: Reuse piece attack masks from `computeMobilityAndAttack` (`03-eval-attack-mask-reuse.patch`)

**Files:**
- Modify: `engine-core/src/main/java/coeusyk/game/chess/core/eval/Evaluator.java`
- Test: `engine-core/src/test/java/coeusyk/game/chess/core/eval/EvaluatorQuickWinParityTest.java`

**Behavior & Rationale:**
- Every evaluation call computes Knight, Bishop, Rook, and Queen attack bitboards for both colors inside `computeMobilityAndAttack`, and already holds `whitePawnAtk`, `blackPawnAtk`, `wKingRingExact`, and `bKingRingExact`.
- Accumulate `pieceAttacks |= attacks` across the four piece loops in `computeMobilityAndAttack` into preallocated `long tempWhiteAttacks` and `tempBlackAttacks` fields on `Evaluator`.
- Construct `long attackedByWhite = tempWhiteAttacks | whitePawnAtk | wKingRingExact;` (and black counterpart) once in `evaluate()` and `explainEval()`, and pass them directly to `pieceAttackedByPawnRelative(...)` and `hangingPenalty(...)`.
- Because no other production code calls `board.getAttackedByWhite()` or `board.getAttackedByBlack()`, `Board.recomputeAttackedSquares()` is no longer triggered on the evaluation hot path.

**Exact Equivalence Notes & Edge Cases:**
- `wKingRingExact` / `bKingRingExact` already guard missing kings (`wKingSq >= 0 ? AttackTables.KING_ATTACKS[wKingSq] : 0L`), matching `Board.recomputeAttackedSquares()`.
- For all valid pawn placements (pawns not on rank 1 for white, bits `56..63`), `Attacks.whitePawnAttacks` (`>>>`) equals `Board.recomputeAttackedSquares()` (`>>`).
- Maintain zero heap allocation in `Evaluator`: store masks in primitive `long` instance fields alongside `tempWhiteAttackWeight` / `tempBlackAttackWeight` (safe because each `Searcher` owns its own `Evaluator`).

---

## Exact Verification Commands (Post-`#337` SPRT)

```bash
# Unit, parity, mirror symmetry, tuner parity, and fixed-depth node regression
mvn -B -pl engine-core,engine-tuner -am test

# Build UCI fat JAR and verify deterministic depth-13 bench node count (23,222,204)
mvn -B -pl engine-core,engine-uci -am package -DskipTests
java -jar engine-uci/target/engine-uci-0.6.0-SNAPSHOT.jar --bench 13

# Native Windows isolated A/B per patch (must run on native Windows, never WSL2)
# Compare baseline a09303d vs Slice 1, Slice 1+2, Slice 1+2+3 via --bench-raw 13
```
