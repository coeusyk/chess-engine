# Classical Texel Tuning Experiment Plan (Post-#274)

> **For agentic workers:** REQUIRED SUB-SKILL: Use `superpowers:executing-plans` (or `superpowers:subagent-driven-development`) to execute this plan after `#337` completes and the owner approves execution. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Run a controlled, reproducible Classical Texel tuning pilot on integrated `develop` (`c6a6a58`) using the repaired `#274` pipeline (`L-BFGS`, `KFinder`, twin-aware stratified splitting, `TunerPostRunValidator`), keeping production evaluation formulas unchanged, calibrating and freezing `K`, preventing held-out leakage from augmentation, freezing signal-starved parameters, and gating promotion behind an isolated native Windows SPRT.

**Architecture:**
- Use current production evaluation formulas (`c6a6a58`); keep `#315` and `#316` isolated until their own SPRTs run. Do not reset production values merely because their original CLOP evidence was invalid.
- Restore justified general-purpose tuning bounds in `engine-tuner/.../EvalParams.java` (removing temporary Run `#171` pins while keeping scale anchors `PAWN_MG=100`, `KING_MG=0`, `KING_EG=0`, `KING_SAFETY_SCALE=100`, `BISHOP_PAIR >= 15`, `TEMPO >= 5`, `PIECE_ATK_BY_PAWN_MG in [-60, 0]`, and reconciling material bounds with `TunerPostRunValidator.MATERIAL_BOUNDS`).
- Fix `PositionFeatures` omitted opposite-flank king-safety scaling (`OPPOSITE_FLANK_SHIELD_SCALE`) so `PositionFeatures.eval` and `accumulateGradient` match `TunerEvaluator.evaluateStatic` and production `KingSafety`.
- Freeze `val` (10%) and `test` (10%) on `tools/quiet-labeled.epd` (`split-seed 42`); inject augmentation into `train` only via `--augment-corpus` (deduplicating against `val`, `test`, and mirrored twins).

**Tech Stack:** Java 21 (`engine-core`, `engine-tuner` shaded JAR), Maven, `tools/sprt.ps1` (native Windows Cute Chess SPRT).

## Global Constraints

- Do not start local builds, tuning runs, or matches while `#337` (`task-439`) is running.
- Do not modify `engine-core` production parameters or evaluation formulas during preparation.
- Preserve `EvalMirrorSymmetryPropertyTest` and `CoreTunerParityTest` invariants.
- Run authoritative SPRTs on native Windows only (`AGENTS.md` §6), and never launch an SPRT without explicit owner approval.

---

## Slice 1: Preparation Code Changes (Completed on `feat/tuner-experiment-prep`)

- [x] Reconcile `EvalParams` material bounds with `TunerPostRunValidator.MATERIAL_BOUNDS` and restore general-purpose bounds containing all production baselines (`EvalParams.java`).
- [x] Fix opposite-flank king-safety scaling in `PositionFeatures.java` and `TunerEvaluator.java`.
- [x] Add `--out-dir`, `--freeze-param`, `--augment-corpus` (train-only with `twinKey` held-out leakage prevention), baseline/candidate `test` MSE reporting, and `run-provenance.txt` in `PositionLoader.java` and `TunerMain.java`.
- [x] Add targeted unit tests in `EvalParamsTest.java`, `PositionFeaturesTest.java`, and `CorpusPartitionTest.java`; verify via hosted `Backend CI` and independent read-only review.

## Slice 2: Post-`#337` Baseline Build & K Calibration

- [ ] **Verify tests and package reactor shaded JAR (after `#337` finishes):**
  ```bash
  mvn -pl engine-core,engine-tuner -am test
  mvn -pl engine-core,engine-tuner -am package -DskipTests
  ```
  Artifact produced: `engine-tuner/target/engine-tuner-0.6.1-SNAPSHOT-shaded.jar`.
- [ ] **Calibrate baseline `K` on the frozen `tools/quiet-labeled.epd` validation split (80/10/10, seed 42):**
  ```bash
  java -Xmx4g -jar engine-tuner/target/engine-tuner-0.6.1-SNAPSHOT-shaded.jar tools/quiet-labeled.epd --freeze-params --balanced-corpus --train-frac 0.80 --val-frac 0.10 --split-seed 42 --out-dir tools/output/texel-prep/k-cal
  ```
  Record the calibrated `K` from `tools/output/texel-prep/k-cal/tuned_params.txt` (`<K_BASE>`) and hold it fixed with `--k <K_BASE> --freeze-k` for all Slice 3–4 comparisons.

## Slice 3: Coverage Audit (Base vs Train-Only Augmented)

- [ ] **Audit original corpus (`tools/quiet-labeled.epd`):**
  ```bash
  java -Xmx4g -jar engine-tuner/target/engine-tuner-0.6.1-SNAPSHOT-shaded.jar tools/quiet-labeled.epd --coverage-audit --k <K_BASE> --balanced-corpus --train-frac 0.80 --val-frac 0.10 --split-seed 42 --out-dir tools/output/texel-prep/audit-base
  ```
- [ ] **Audit train-only augmented corpus (frozen `val`/`test` from `tools/quiet-labeled.epd`, augmentation appended to `train` only):**
  Prepare a combined verified seed file (or audit `data/quiet-labeled-augmented.epd` vs `--augment-corpus`) without mutating `tools/quiet-labeled.epd`.
  ```bash
  java -Xmx4g -jar engine-tuner/target/engine-tuner-0.6.1-SNAPSHOT-shaded.jar tools/quiet-labeled.epd --augment-corpus tools/seeds/pawn_structure_combined.epd --coverage-audit --k <K_BASE> --balanced-corpus --train-frac 0.80 --val-frac 0.10 --split-seed 42 --out-dir tools/output/texel-prep/audit-aug
  ```
- [ ] **Select training corpus and freeze starved parameters:** Inspect `coverage-audit-report.csv` in both output directories. Use augmentation only if it materially improves Fisher coverage without label distortion, and build `--freeze-param <comma-separated-starved-names>` from any remaining `STARVED` parameters.

## Slice 4: Bounded L-BFGS Pilot & Held-Out Validation

- [ ] **Run baseline-corpus L-BFGS pilot (500 max iters, frozen `K`, separate output dir):**
  ```bash
  java -Xmx4g -jar engine-tuner/target/engine-tuner-0.6.1-SNAPSHOT-shaded.jar tools/quiet-labeled.epd 725000 500 --optimizer lbfgs --k <K_BASE> --freeze-k --balanced-corpus --train-frac 0.80 --val-frac 0.10 --split-seed 42 --freeze-param <STARVED_LIST> --smoke-games 100 --smoke-depth 3 --out-dir tools/output/texel-prep/pilot-base
  ```
- [ ] **Optional augmented-training L-BFGS pilot (identical frozen `val`/`test` and `<K_BASE>`):**
  ```bash
  java -Xmx4g -jar engine-tuner/target/engine-tuner-0.6.1-SNAPSHOT-shaded.jar tools/quiet-labeled.epd 725000 500 --optimizer lbfgs --k <K_BASE> --freeze-k --balanced-corpus --train-frac 0.80 --val-frac 0.10 --split-seed 42 --augment-corpus <VERIFIED_AUG_EPD> --freeze-param <STARVED_LIST> --smoke-games 100 --smoke-depth 3 --out-dir tools/output/texel-prep/pilot-aug
  ```
- [ ] **Check provenance & gates (`validator-report.txt`, `run-provenance.txt`, `tuned_params.txt`):**
  - Gate 1 (Convergence): finite `finalMse` / `minMse`, `finalMse <= minMse * 1.15`, clean L-BFGS stop.
  - MaterialBounds & Gate 2 (Param Sanity): `P <= N <= B < R < Q` in MG and EG; PST within bounds; `ATK_* >= -50`; mobility `>= -20`.
  - Gate 3 (Smoke Test): 100 games at depth 3, `LOS >= 0.30`.
  - Held-out generalization: `valMse - trainMse <= 0.002` and `final test MSE < baseline test MSE` on the identical frozen `test` partition.

## Slice 5: Candidate Application & Isolated Native Windows SPRT (Requires Explicit Approval)

- [ ] Apply `tuned_params.txt` to a candidate branch, run `mvn -pl engine-core,engine-uci -am test` (including `EvalMirrorSymmetryPropertyTest`), and build `engine-uci` fat JARs for `c6a6a58` (baseline) and candidate.
- [ ] Only after explicit owner approval, run isolated native Windows SPRT:
  ```powershell
  .\tools\sprt.ps1 -New <tuned-uci.jar> -Old <baseline-uci.jar> -Tag texel-pilot1 -Elo0 0 -Elo1 10 -TC 5+0.05 -Concurrency 6 -MaxGames 20000 -StrictInputs
  ```

## Resource & Duration Estimates (Grounded, Conservative)

- **Reactor build & unit tests (`engine-core` + `engine-tuner`):** ~30–60s.
- **Load + feature build (`725k` base / `~1.4M` balanced):** ~5–15s (`-Xmx4g` recommended for balanced + augmented).
- **`K` calibration / coverage audit:** ~15–60s each.
- **500-iter L-BFGS pilot + 100-game depth-3 smoke test:** ~3–15 minutes depending on L-BFGS line-search evaluations and CPU cores.
- **Native Windows SPRT (`5+0.05`, `Concurrency 6`, `MaxGames 20000`):** Do not assume historical 185-game stops will recur; a close or near-neutral candidate can run 5,000–20,000 games (several hours, comparable to `#337` passing 7,600+ games).

## Execution Tracking

- **Approved revision and approval reference:** Plan revised per owner directives on `c6a6a58`; Slice 1 implemented on `feat/tuner-experiment-prep`; Slices 2–5 deferred pending `#337` completion and owner execution approval.
- **Slice progress and verification evidence:** Slice 1 awaiting hosted `Backend CI` and independent read-only review.
- **Outstanding work and next action:** Push `feat/tuner-experiment-prep`, verify hosted CI + independent review, and await `#337` completion before executing Slices 2–5.
- **Integrated verification and final review status:** Pending hosted CI and review.
