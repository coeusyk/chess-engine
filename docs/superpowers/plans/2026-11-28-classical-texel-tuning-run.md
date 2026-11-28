# Classical Texel Tuning Experiment Plan (Post-#274)

> **For agentic workers:** REQUIRED SUB-SKILL: Use `superpowers:executing-plans` (or `superpowers:subagent-driven-development`) to execute this plan after `#337` completes and the owner explicitly authorizes execution. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Run a controlled, reproducible Classical Texel tuning pilot on integrated `develop` using the repaired `#274` pipeline, holding production evaluation formulas and `K` fixed, preventing exact and mirrored partition leakage, selecting candidates on `val` (never repeated `test` checks), and verifying improvement survives integer parameter export and production `Evaluator` evaluation before any SPRT.

**Architecture:**
- Use current production evaluation formulas; keep `#315`, `#316`, `#341`, `#277`, and pending NNUE work untouched. Do not reset production values merely because original CLOP evidence was invalid.
- General-purpose tuning bounds in `EvalParams.java` (`PARAM_MIN`/`PARAM_MAX` containing all production baselines and reconciled with `TunerPostRunValidator.MATERIAL_BOUNDS`, retaining intentional scale anchors `PAWN_MG=100`, `KING_MG=0`, `KING_EG=0`, `KING_SAFETY_SCALE=100`, `BISHOP_PAIR >= 15`, `TEMPO >= 5`, `PIECE_ATK_BY_PAWN_MG in [-60, 0]`).
- Exact opposite-flank king-safety scaling in `PositionFeatures` (`eval` and `accumulateGradient`).
- Exact-position + mirrored-twin grouping (`PositionLoader.splitGroups`) preserves duplicate frequencies while keeping exact/mirrored overlap strictly `0` across `train`, `val`, and `test`.
- Baseline empirical overlap on raw `tools/quiet-labeled.epd` (`725,000` lines): `724,127` unique exact keys (`873` duplicates across `859` keys, max `3x`); `125` val rows and `124` test rows leaked into `train` under ungrouped 80/10/10 splitting. `splitGroups` eliminates this leakage completely.

**Tech Stack:** Java 21 (`engine-core`, `engine-tuner` shaded JAR), Maven, `tools/sprt.ps1` (native Windows Cute Chess SPRT).

## Global Constraints

- Do not start local builds, tuning runs, or matches while `#337` (`task-439`) is running.
- Keep `engine-core` production parameters and evaluation formulas unchanged until a candidate passes all validation gates, production-evaluator verification, and a separately authorized SPRT.
- Never select candidates via repeated runs against `--eval-test`; reserve `--eval-test` for a single final check on the already-selected candidate.
- Run authoritative SPRTs on native Windows only (`AGENTS.md` §6), and never launch an SPRT without explicit owner approval.

---

## Slice 1: Preparation Code Changes

- [x] `#347` merged into `develop` (`302c8ab`): general-purpose bounds, opposite-flank `PositionFeatures` fix, `--out-dir`, `--freeze-param`, `--augment-corpus`, `run-provenance.txt`.
- [x] Fix exact-position leakage in `PositionLoader.split` via `splitGroups` (preserving duplicate frequencies + mirrored grouping + train-only augmentation), add `--eval-test` gate (default off so `test` stays unseen during selection), add exported-integer `TunerEvaluator.computeStaticMse` diagnostics, and add `--verify-production-eval` (`production-eval-verification.txt`) on `fix/tuner-exact-grouping-and-verify`.

## Slice 2: Post-`#337` Baseline Build & K Calibration

- [ ] **Verify tests and package reactor shaded JAR (only after `#337` completes and owner authorizes execution):**
  ```bash
  mvn -pl engine-core,engine-tuner -am test
  mvn -pl engine-core,engine-tuner -am package -DskipTests
  ```
  Artifact produced: `engine-tuner/target/engine-tuner-0.6.1-SNAPSHOT-shaded.jar`.
- [ ] **Calibrate baseline `K` on the frozen `tools/quiet-labeled.epd` validation split (80/10/10, seed 42):**
  ```bash
  java -Xmx4g -jar engine-tuner/target/engine-tuner-0.6.1-SNAPSHOT-shaded.jar tools/quiet-labeled.epd --corpus-format epd --freeze-params --balanced-corpus --train-frac 0.80 --val-frac 0.10 --split-seed 42 --out-dir tools/output/texel-prep/k-cal
  ```
  Record calibrated `<K_BASE>` from `tools/output/texel-prep/k-cal/tuned_params.txt` and hold it fixed (`--k <K_BASE> --freeze-k`) across all runs.

## Slice 3: Coverage Audit (Base vs Train-Only Augmented)

- [ ] **Audit original corpus (`tools/quiet-labeled.epd`):**
  ```bash
  java -Xmx4g -jar engine-tuner/target/engine-tuner-0.6.1-SNAPSHOT-shaded.jar tools/quiet-labeled.epd --corpus-format epd --coverage-audit --k <K_BASE> --balanced-corpus --train-frac 0.80 --val-frac 0.10 --split-seed 42 --out-dir tools/output/texel-prep/audit-base
  ```
- [ ] **Audit train-only augmented corpus (frozen `val`/`test` from `tools/quiet-labeled.epd`, verified seeds in `train` only):**
  ```bash
  java -Xmx4g -jar engine-tuner/target/engine-tuner-0.6.1-SNAPSHOT-shaded.jar tools/quiet-labeled.epd --corpus-format epd --augment-corpus tools/seeds/pawn_structure_combined.epd --coverage-audit --k <K_BASE> --balanced-corpus --train-frac 0.80 --val-frac 0.10 --split-seed 42 --out-dir tools/output/texel-prep/audit-aug
  ```
- [ ] **Build `--freeze-param <STARVED_LIST>`** from parameters still marked `STARVED` in `coverage-audit-report.csv` rather than optimizing signal-starved weights blindly.

## Slice 4: Bounded L-BFGS Pilot & Validation-Only Selection

- [ ] **Run base-corpus pilot (no `--eval-test`; select on `val` feature + exported-integer static MSE and gates):**
  ```bash
  java -Xmx4g -jar engine-tuner/target/engine-tuner-0.6.1-SNAPSHOT-shaded.jar tools/quiet-labeled.epd 725000 500 --corpus-format epd --optimizer lbfgs --k <K_BASE> --freeze-k --balanced-corpus --train-frac 0.80 --val-frac 0.10 --split-seed 42 --freeze-param <STARVED_LIST> --smoke-games 100 --smoke-depth 3 --out-dir tools/output/texel-prep/pilot-base
  ```
- [ ] **Run train-only augmented pilot (only if Slice 3 confirms improved Fisher coverage without label distortion):**
  ```bash
  java -Xmx4g -jar engine-tuner/target/engine-tuner-0.6.1-SNAPSHOT-shaded.jar tools/quiet-labeled.epd 725000 500 --corpus-format epd --optimizer lbfgs --k <K_BASE> --freeze-k --balanced-corpus --train-frac 0.80 --val-frac 0.10 --split-seed 42 --augment-corpus <VERIFIED_AUG_EPD> --freeze-param <STARVED_LIST> --smoke-games 100 --smoke-depth 3 --out-dir tools/output/texel-prep/pilot-aug
  ```
- [ ] **Select primary candidate using ONLY:**
  - `val_split_id` identical across runs and `overlap_exact`/`overlap_twin` all `0` in `run-provenance.txt`.
  - Mandatory `TunerPostRunValidator` gates (`Convergence`, `MaterialBounds`, `Sanity`, `Smoke LOS >= 0.30`).
  - Generalization & rounding check: `final val_feat < baseline val_feat`, `final val_int < baseline val_int`, and `val_feat - train <= 0.002`.

## Slice 5: Integer Export, Production Evaluator Verification, One-Shot Test & Native SPRT

- [ ] **Before modifying `engine-core`, record baseline production `Evaluator` on frozen `val` & `test` (`--verify-production-eval --eval-test`):**
  ```bash
  java -Xmx4g -jar engine-tuner/target/engine-tuner-0.6.1-SNAPSHOT-shaded.jar tools/quiet-labeled.epd --corpus-format epd --verify-production-eval --eval-test --k <K_BASE> --balanced-corpus --train-frac 0.80 --val-frac 0.10 --split-seed 42 --out-dir tools/output/texel-prep/prod-baseline
  ```
- [ ] **Apply the selected candidate's `tuned_params.txt` onto a temporary candidate branch, rebuild the shaded JAR, and verify actual production `Evaluator` improvement on the single-use `--eval-test` split (`--verify-production-eval --eval-test`):**
  ```bash
  mvn -pl engine-core,engine-tuner -am test
  mvn -pl engine-core,engine-tuner -am package -DskipTests
  java -Xmx4g -jar engine-tuner/target/engine-tuner-0.6.1-SNAPSHOT-shaded.jar tools/quiet-labeled.epd --corpus-format epd --verify-production-eval --eval-test --k <K_BASE> --balanced-corpus --train-frac 0.80 --val-frac 0.10 --split-seed 42 --out-dir tools/output/texel-prep/prod-candidate
  ```
  Confirm `production_eval_val_mse` and `production_eval_test_mse` in `prod-candidate/production-eval-verification.txt` both improve over `prod-baseline/production-eval-verification.txt`, proving held-out improvement survives integer rounding and actual production `Evaluator` semantics.
- [ ] **Only with separate explicit SPRT authorization:** Run isolated native Windows SPRT comparing baseline JAR vs candidate JAR (`.\tools\sprt.ps1 -New <candidate-uci.jar> -Old <baseline-uci.jar> -Tag texel-pilot1 -Elo0 0 -Elo1 10 -TC 5+0.05 -Concurrency 6 -MaxGames 20000 -StrictInputs`). Keep production `develop` unchanged until SPRT passes.

## Resource & Duration Estimates

- Reactor build & unit tests: ~30–60s; shaded JAR feature load (`725k` / `~1.4M` balanced): ~5–15s (`-Xmx4g`).
- `K` calibration / `--coverage-audit` / `--verify-production-eval`: ~15–90s each.
- 500-iter L-BFGS pilot + depth-3 smoke test: ~3–15 minutes.
- Native Windows SPRT (`5+0.05`, `Concurrency 6`, `MaxGames 20000`): can run several hours (5,000–20,000 games) when effect sizes are small; do not assume historical quick stops.

## Execution Tracking

- **Approved revision and approval reference:** Plan refined on integrated `develop` (`302c8ab`); Slice 1 code/plan updates authored on `fix/tuner-exact-grouping-and-verify`; Slices 2–5 await `#337` completion and explicit execution authorization.
- **Slice progress and verification evidence:** Pending hosted `Backend CI` and independent read-only review on `fix/tuner-exact-grouping-and-verify`.
- **Outstanding work and next action:** Merge/verify Slice 1 prep refinements, then execute Slices 2–5 once `#337` completes and owner authorizes tuning execution.
- **Integrated verification and final review status:** Pending.
