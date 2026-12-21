# Empyrean Direction Study Implementation Plan

> **Status note, added on import (2026-12-21).** Completed on 2026-12-20. The results are in [the report](../../engineering/investigations/2026-12-20-empyrean-direction-study.md) and were checked in [the verification](../../engineering/investigations/2026-12-21-empyrean-direction-study-verification.md). Absolute local paths were replaced by relative ones. The diagnostic Java switch of this plan is not on develop.

> **For agentic workers:** This plan is executed autonomously inside the bounded six-hour overnight research authorization starting `2026-12-20T19:40:39Z` (hard stop `2026-12-21T01:40:39Z`). Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Determine whether the trade-offs seen in Empyrean successor revision 2 are primarily caused by training distribution (dose and subclass purity), target formulation (mate magnitude and loss geometry), fine-tuning initialization versus training from scratch, insufficient hidden-layer capacity, architectural limits, or a mismatch between static validation metrics and actual search behavior.

**Architecture:** All work runs in a fresh isolated worktree (`research/empyrean-direction-study`, branched from `origin/master` at `a7766856`) with external artifacts under `../vex-nnue-work/direction-study/`. We reuse revision 2's frozen evaluation jar (`400df79e...`), cleaned `base/train.bf`, pinned CC0 datasets (`Lichess/chess-position-evaluations`, `Lichess/chess-puzzles`), and checksum-verified `syzygy-345` tables read-only without modifying Empyrean I or reopening revision 2.

**Status:** Frozen revision 1 (2026-12-20, post independent methodological review: 2 BLOCKER, 10 MATERIAL, and 8 MINOR/NOTE findings resolved before data preparation or GPU training).

**Tech Stack:** Rust (`bullet` at `d8a6bee2`, `vexnet`, `arrow`/`parquet`, `rand_chacha`), CUDA on RTX 4060 (8 GB), Python (`torch`, `numpy`, `python-chess`, `pyarrow` via `uv` if absent in venv), Java 21+ with `jdk.incubator.vector` (frozen jar + one unmerged diagnostic-only `networkScore` flag), Stockfish 19 (`external-engines/stockfish-19/stockfish`).

## Global Constraints

- Empyrean I (`490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748`) is released and immutable; never modify it, its checkpoints, or the default evaluator.
- Do not reopen revision 2 (`research/empyrean-successor-s1`, draft PR #557) or reinterpret its failed gates as passes.
- Hard wall-clock limit: 6 hours from `2026-12-20T19:40:39Z` (stop no later than `2026-12-21T01:40:39Z`, earlier once the objective is answered).
- Maximum additional GPU reservation: 3.0 hours (`10,800 s`). Keep every individual `flock -x` reservation short (2 to 15 minutes) so Opus's pending #545 native qualification immediately acquires the host when requested.
- Maximum additional disk usage: 100 GB under `../vex-nnue-work/direction-study/`.
- Coordinate every exclusive or shared workload through `VEX_LOCK=../vex-host.lock` (`docs/engineering/host-reservation.md`); log every exclusive reservation (purpose, UTC start/end, command, exit code).
- No competitive matches (`sprt.ps1`, `sprt_linux.py`, external matches), no weight publication, no production merges, no releases, no push/PR unless explicitly asked, no Windows/WSL reboots or global config edits, no detached jobs or scheduled follow-ups left behind.
- Never commit or print FENs from `recovered_114` (Chess.com-derived); canonically exclude `recovered_114` (via `slice2-exclusion-canon.u64`) from every new training file.
- Prose rule (CLAUDE.md section 10): never use double hyphens (`--`) as punctuation in prose or commit bodies.
- Validation hygiene: revision 2 sets (`holdout.bf`, `v-endgame.jsonl`, `v-mates.jsonl`, `v-defence.jsonl`) are exposed to candidate selection and must always be labeled "R2-exposed (comparison only)". Fresh R3 sets (`V3-general`, `V3-endgame`, `V3-mates`, `V3-defence`) are cut, hashed, and frozen before any R3 training runs.

---

## 1. Hypotheses Under Test

1. **`H_dist` (dose and subclass purity):**
   - `H_dist_dose`: Reducing `mate_only` from R2's `11.24%` to `1.00%` (adding `1.00%` quiet mates on top of `base/train.bf`'s existing `1.38%` `|cp| >= 3200` tail gives `~2.36%` extreme tail instead of `12.46%`) retains part of `V-mates` / bare-king gains while cutting `V-general` and `V-defence tb_draw` damage below noise/acceptable limits.
   - `H_dist_cap_purity` (`FT_cap22` vs R2 `TU`): Matching R2 `TU`'s exact `capture_seq` share (`22.45%`, `56,970,396` rows, zero `in_check_cp` and zero `promo_seq`) isolates subclass purity from total dose reduction (`TU` held `22.45%` `capture_seq`, `6.88%` `in_check_cp`, `0.19%` `promo_seq`).
   - `H_dist_cap_dose` (`FT_cap5` vs `FT_cap22`): Lowering clean `capture_seq` from `22.45%` to `5.00%` (`12,689,672` rows) isolates pure-capture dose and tests whether even clean pre-capture boards compress material values via post-recapture labels.
2. **`H_target` (target formulation and loss geometry):**
   - `H_target_soft`: Holding R2's `11.24%` `mate_only` distribution fixed and lowering only the `mate_only` target from `3200..4000 cp` (`sigmoid = 0.9997..0.99996`) to flat `±1600 cp` (`sigmoid = 0.9820`) prevents the `+10.9%` `l1w` blow-up observed in R2 `TM` and substantially rescues `V-defence tb_draw`. (Disclosed limitation: `±1600` sits below the `1.38%` non-mate `|cp| >= 3200` tail in `base/train.bf`, so this tests target magnitude specifically rather than strict mate > +20-pawn ordering.)
   - `H_target_bce`: Replacing MSE on `sigmoid(cp/400)` (gradient vanishes as `2(p-t)p(1-p)` at large `|cp|`) with binary cross-entropy (BCE) on the exact same `sigmoid(cp/400)` targets (logit gradient `p-t`, identical Bayes optimum `z* = cp/400`; magnitude `2.0x` larger at `z=0`, `28.3x` at `±1600 cp`, `1491.5x` at `±3200 cp`) on pure `base/train.bf` reduces H3 high-advantage compression (`1000..4000 cp`) and improves extreme-score ordering.
3. **`H_init` (bundled training regime: full scratch `StepLR` vs `N=8` low-LR continuation):**
   - Because `40 sb` scratch (`4.00B` presentations) sees `5.0x` more enrichment presentations than `N=8` continuation (`0.80B` presentations) and uses `100x` higher initial LR (`1e-3` vs `1e-5`), `S_* - FT_*` tests the **bundled training regime** rather than pure initialization. Primary causal interpretation uses within-regime contrasts (`S_tm1 - S0a`, `FT_tm1 - C1`, `S_cap5 - S0a`, `FT_cap5 - C1`) and difference-in-differences, disclosing the `5.0x` enrichment exposure gap.
4. **`H_cap` (hidden-layer capacity with fixed `Chess768` features):**
   - `H_cap_base`: Doubling hidden width from `H=256` to `H=512` (same `Chess768`, `crelu`, `VNUE v1`, `QA=255, QB=64`, drop-in compatible with the frozen jar) reduces `V-general` / `V3-general` loss and improves specialized accuracy at realistic CPU inference cost.
   - `H_cap_interact`: `H=512` trained on the best enriched dataset from scratch Phase A tests the interaction contrast `(S512_mix - S512_base) - (S256_mix - S0a)`.
   - Conditional `H=1024`: run only if `S512_base` reduces R2-exposed `holdout.bf` (`n=1M`) loss by `>= 1.5%` relative over `S0a` AND its paired WSL2 `--bench 13` (after 1 discarded warmup run per JVM) achieves both total time ratio `<= 1.35x` AND time-per-node ratio `<= 1.35x` (i.e., NPS `>= 0.74x`) of `S0a`.
5. **`H_arch` (fundamental architecture probes, offline only, zero Java edits):**
   - `H_arch_screlu`: Switching `crelu` to `screlu` (`clamp(x,0,1)^2`) at `H=256` on `base/train.bf` tests whether multiplicative feature interactions beat simply doubling width to `512`. (Note: worst-case `512 * 255^2 * 127 = 4.23e9 > INT32_MAX`, so offline evaluation uses `float64`.)
   - `H_arch_ob8`: Switching the single output head to `MaterialCount<8>` output buckets (`(occ - 2) / 4`, `768 -> 256x2 -> 8`, `crelu`, adding `3,591` params `~1.8%`) on `base/train.bf` tests whether phase-decoupling resolves middlegame-vs-endgame interference and H3 compression better than data reweighting or width. (Disclose: bucket 0 holds all `2..5`-man endgames, `~2.1%` of `train.bf`, receiving `~50x` fewer updates than middlegame buckets.)
6. **`H_metric` (static validation validity vs actual search behavior):**
   - Evaluating R2's existing networks (`E1`, `C1`, `TM`, `TU`, `TE`) plus R3 `VNUE v1` networks on fixed-node engine search (`frozen-eval.jar` plus an isolated diagnostic jar exposing raw `networkScore` without `classicalOwns` in both `NnueEvaluator.java` and `Searcher.java:1543`) tests whether static metrics predict search mate find rate, raw bare-king/KPK conversion, H5 cut-node behavior, and node-count/time-to-depth profiles. Spearman rho across networks is explicitly **descriptive** (networks share init/seed and are not i.i.d.).

---

## 2. Independent Validation Design (Cut and Frozen Before Any R3 Training)

All R3 validation sets scan the 3 raw `Lichess/chess-puzzles` parquets (`vex-nnue-work/successor/data/puzzles/*.parquet`) for buckets `2, 3, 4` via `vexnet::mix(FNV-1a(base_game_id)) % 20` (buckets `0` and `1` were R2's reserved sets). Every `V3-*` set enforces **zero canonical overlap** against: `train.bf`, `holdout.bf`, **`slice2/tm/train.bf`**, **`slice2/tu/train.bf`** (fixing review BLOCKER B1), `slice2/te/train.bf`, `yardstick_41045`, `recovered_114`, `tools_endgame_20`, all spent sets in `slice2-exclusion-canon.u64`, all R2 reserved sets (`v-endgame`, `v-mates`, `v-defence`), and cross-set uniqueness across `V3-*`.

- **`V3-endgame` (`n = 9,100`, 14 classes × 650, seed `202612210`):** Fresh random legal 3 to 5 man draws labelled by verified `syzygy-345` WDL (DTZ never used as DTM; preserve `is_checkmate() or is_stalemate()` and `if board.is_insufficient_material(): wdl = 0` so `KBBK_same_draw` is retained).
- **`V3-mates` (`n = 1,000` attacker + `n = 1,000` defender, never pooled):** Bucket 2, **exact ply-count** stratified (`250` each exact `M2, M3, M4, M5` where `(len(moves[1:]) + 1) // 2 == m`, zero `M6+` contamination), 1 puzzle per base `GameId`, 1-ply line neighbors (`b0..b3`) checked and excluded against R2 actual training files (`base`, `tm`, `tu`). Report attacker move-class splits (quiet vs capture vs check/promo) since `mate_only` trains quiet non-check mates only.
- **`V3-defence` (`n = 720` Syzygy lopsided draws + `n = 600` tactical refutations, never pooled):** Draws use fresh seed `202612210` (6 classes × 120, zero overlap with R2). Tactical refutations drawn from bucket 3, 1 puzzle per base `GameId`, 1-ply neighbors (`b0..b2`) excluded. Retain `KBPK` wrong/right color and `KQKP` 7th/2nd rank subgroup reporting.
- **`V3-general` (`n = 3,000` game-split non-mate positions from bucket 4):** Non-mate `Lichess/chess-puzzles` pre-blunder `FEN` positions (1 per base `GameId`, zero overlap with `train.bf`, `holdout.bf`, `tm`, `tu`, or spent/reserved sets), labelled deterministically via a **single persistent Stockfish 19 UCI process** (`external-engines/stockfish-19/stockfish`, 1 thread, Hash 64, no tablebases, `go nodes 50000`, side-to-move relative cp). Positions returning `score mate` are skipped and replaced so `V3-general` matches `holdout.bf` non-mate semantics. Report `V3-general-quiet`, `V3-general-tactical`, and `V3-general-all` separately, disclosing that pre-blunder puzzle positions skew sharper and `50k` nodes is shallower than `holdout.bf`'s mean depth `25.5`.
- **Symmetric sensitivity audit:** `r3-exclusion-canon.u64` is the union of `slice2-exclusion-canon.u64` plus all `V3-*` keys and `V3` 1-ply neighbors (`b0..b3` for `V3-mates`, `b0..b2` for `V3-defence` tactical, `b0` for `V3-general`). Post-build, audit D8 and 1-ply sensitivity masks across the union of **all actual training files** (`base`, `tm`, `tu`, `te`, `tm1`, `cap5`, `cap22`, `tm11_soft`) and report full, D8-clean, and 1-ply-clean subsets symmetrically in `eval_r3.py`.

---

## 3. Experimental Matrix (13 Planned Arms + Up to 2 Conditional)

### Pinned Common Training Hyperparameters
- Trainer: bullet `d8a6bee2654fa47c2ac826a5562d72287d703016`, `batch_size = 16,384`, `batches_per_superbatch = 6,104`, `eval_scale = 400.0`, `wdl = ConstantWDL(0.0)`, `AdamW` defaults (`decay = 0.01`, `beta1 = 0.9`, `beta2 = 0.999`, weight clip `[-1.98, 1.98]`), `QA = 255`, `QB = 64`.
- Continuation arms (`FT_*`): load `vex1-40` including `optimiser_state`, `start_superbatch = 1`, `end_superbatch = 8` (`0.80B` presentations), `ConstantLR(1e-5)`, `save_rate = 1`. Log identical binary/CUDA/driver state against R2 `C1`/`C1b`.
- Scratch arms (`S*`): `start_superbatch = 1`, `end_superbatch = 40` (`4.00B` presentations), `StepLR { start: 0.001, gamma: 0.1, step: 18 }`. Disclose that `S_tm1`/`S_cap5` reshuffle `base` rows with ChaCha8 seed `20261220` whereas `S0a` reads `slice2/base/train.bf`'s original order.

### Phase 0: Prep & Validation (sequential within 11 GiB RAM)
- Build `r3_tools` Rust crate under `docs/engineering/investigations/2026-12-20-empyrean-direction-study-data/r3_tools/` reusing `vexnet` read-only via path dependency (leaving `first-own-network-data/` and `research/empyrean-successor-s1` untouched).
- Extract `tm1`, `cap5`, `cap22`, `tm11_soft` pools from one 20-parquet pass, **deduplicating added pools against `base/train.bf` by `exact` key** (fixing M8; log pool-vs-`base` exact/canonical collisions!), and finalize 4 `.bf` files sequentially (`R = 253,793,432`, `excl_hits = 0` vs `r3-exclusion-canon.u64`, ChaCha8 seed `20261220`, `~7.56 GiB` each = `~30.2 GiB` steady-state, peak well under `100 GB`):
  - `tm1/train.bf`: `99.00%` `base` + `1.00%` (`2,537,934`) `mate_only` (`3200..4000 cp` target)
  - `cap5/train.bf`: `95.00%` `base` + `5.00%` (`12,689,672`) `capture_seq` ONLY (0 `in_check_cp`, 0 `promo_seq`, 0 `mate_only`)
  - `cap22/train.bf`: `77.55%` `base` + `22.45%` (`56,970,396`) `capture_seq` ONLY (matching R2 `TU`'s exact `capture_seq` count!)
  - `tm11_soft/train.bf`: `88.7604%` `base` + `11.2396%` (`28,525,445`) `mate_only` mapped to flat **`±1600 cp`** (`base` rows untouched)
- Log `<=7`-man share, `|cp| >= 3200` share, and mean `|material|` for every `.bf` file vs `base`, `TM`, `TU`.
- Reuse `slice2/base/train.bf` and `slice2/c1b/train.bf` read-only.

### Phase A: `H=256` Controlled Experiments (9 GPU runs, ~53 min GPU)

| Arm | Init | Data (`R = 253,793,432`) | Arch / Loss / Schedule | Purpose |
|---|---|---|---|---|
| `FT_tm1` | `vex1-40 + opt` | `tm1` (`1% mate_only`, `3200..4000`) | `H=256 crelu MSE`, `N=8`, `ConstantLR(1e-5)` | Dose (`FT_tm1` vs R2 `TM`) |
| `FT_tm11_soft` | `vex1-40 + opt` | `tm11_soft` (`11.24% mate_only`, `±1600`) | `H=256 crelu MSE`, `N=8`, `ConstantLR(1e-5)` | Mate target (`FT_tm11_soft` vs R2 `TM`) |
| `FT_cap22` | `vex1-40 + opt` | `cap22` (`22.45% capture_seq` only) | `H=256 crelu MSE`, `N=8`, `ConstantLR(1e-5)` | Subclass purity (`FT_cap22` vs R2 `TU`) |
| `FT_cap5` | `vex1-40 + opt` | `cap5` (`5% capture_seq` only) | `H=256 crelu MSE`, `N=8`, `ConstantLR(1e-5)` | Pure-capture dose (`FT_cap5` vs `FT_cap22`) |
| `S0a` | scratch (seed `20261222`) | `base` | `H=256 crelu MSE`, `40 sb`, `StepLR`, `save_rate=10` | Scratch control |
| `S0b` | scratch (seed `20261223`) | `c1b` (permuted `base`) | `H=256 crelu MSE`, `40 sb`, `StepLR`, `save_rate=40` | Scratch noise band (`n=2` descriptive) |
| `S_tm1` | scratch (seed `20261222`) | `tm1` | `H=256 crelu MSE`, `40 sb`, `StepLR`, `save_rate=40` | Scratch regime `tm1` (`S_tm1 - S0a`) |
| `S_cap5` | scratch (seed `20261222`) | `cap5` | `H=256 crelu MSE`, `40 sb`, `StepLR`, `save_rate=40` | Scratch regime `cap5` (`S_cap5 - S0a`) |
| `S_bce` | scratch (seed `20261222`) | `base` | `H=256 crelu BCE`, `40 sb`, `StepLR`, `save_rate=40` | Loss geometry (vanishing MSE gradient) |

Note on `S_bce` (fixing BLOCKER B2): `output.relu() - output * target + (1.0 + (-output.abs()).exp()).unary(Unary::Log)`. Verify exact numerical values and finite-difference gradient check in Python/unit test on `[-8, -1, 0, 1, 8]` (noting `Unary::Sgn(0) == 0` gives `-target` at exact float `0.0`), and run a 1-superbatch pilot checking finite decreasing loss and `AdamW` clipping rates before the full 40-sb run. `run_r3.py` tracks BCE separately from MSE loss scales.

### Phase B: Capacity & Architecture Probes (4 GPU runs, ~48 min GPU; up to 2 conditional)

| Arm | Init | Data | Arch / Loss / Schedule | Purpose |
|---|---|---|---|---|
| `S512_base` | scratch (seed `20261222`) | `base` | `H=512 crelu MSE`, `40 sb` (2 × `20 sb` lock chunks), `save_rate=10` | Pure capacity (`512` vs `S0a/b`, drop-in `VNUE v1`) |
| `S512_mix` | scratch (seed `20261222`) | Best scratch `H=256` dataset (rule below) | `H=512 crelu MSE`, `40 sb` (2 × `20 sb` lock chunks), `save_rate=10` | Capacity × enrichment interaction |
| `S_screlu` | scratch (seed `20261222`) | `base` | `H=256 screlu MSE`, `40 sb`, `save_rate=40` | Offline activation expressivity probe |
| `S_ob8` | scratch (seed `20261222`) | `base` | `H=256 crelu MaterialCount<8> MSE`, `40 sb`, `save_rate=40` | Offline phase-decoupling probe |
| `S_tm11_soft` *(cond.)* | scratch (seed `20261222`) | `tm11_soft` | `H=256 crelu MSE`, `40 sb`, `save_rate=40` | Only if `FT_tm11_soft` recovers `>= 50%` of R2 `TM`'s `V3-defence tb_draw <=100` drop while keeping `V3-mates att>0 >= +5 pp` vs `C1` |
| `S1024_base` *(cond.)* | scratch (seed `20261222`) | `base` | `H=1024 crelu MSE`, `40 sb` (3 × `14/13/13 sb` lock chunks), `save_rate=10` | Only if `S512_base` beats `S0a` `holdout.bf` loss by `>= 1.5%` rel AND `--bench 13` (post-warmup) time ratio `<= 1.35x` AND time-per-node ratio `<= 1.35x` |

Before running `S512_base`, verify checkpoint-resumed `StepLR` (`start_superbatch = 21`) in a 2-sb pilot so every `flock -x` chunk stays `<= 15 min` and yields cleanly to `#545`. Parameterize `H`, `screlu` (`QA^2` divisor), and `ob8` (`.transpose()` bucket-major `l1w` verified against `trainer.eval(fen)`) in `r3_tools` and `eval_r3.py`.

### Pre-Registered Selection Rule for `S512_mix` (Fixing M3)
Select **strictly among scratch `H=256` enriched arms** (`{S_tm1, S_cap5}`, plus `S_tm11_soft` if triggered; never `FT_tm11_soft`):
1. Eligibility filter vs `S0a`: `V3-general-all` MSE loss `<= S0a * 1.02`, `holdout.bf` (R2-exposed) `raw400` and `cal` MSE loss `<= S0a * 1.01`, `V3-defence tb_draw <=100` drop `<= 5.0 pp`, AND `V3-defence tb_draw` paired `mean|cp|` increase `<= +10.0 cp`.
2. Among eligible arms, require at least one metric (`V3-endgame acc_100cp`, `V3-endgame auc_w_gt_d`, `V3-mates att >0`, or `V3-defence tb_draw <=100`) to improve beyond its paired 95% CI, ranked by `ΔV3-endgame acc_100cp (pp) + 0.5 * ΔV3-mates att >0 (pp) + ΔV3-defence tb_draw <=100 (pp)` (penalizing material-discounting blowups on draws). Tie-breaker: lower `V3-general-all` MSE loss, then alphabetical (`cap5 < tm1 < tm11_soft`).
3. If no arm is eligible, fall back to the dataset with the smallest relative `V3-general-all` loss increase (tie-break: `holdout.bf raw400`), explicitly reporting whether `H=512` mitigates the regression via `(S512_mix - S512_base) - (S256_mix - S0a)`.

---

## 4. Acceptance / Diagnostic Criteria (No Auto-Promotion)

- **Calibration and reporting (fixing M5):** Document base-`e` (`train.rs`) vs base-10 (`calibrate.py`) logistic mismatch explicitly. Report **BOTH `raw400` and `cal`** across `V-general` (`holdout.bf`, R2-exposed), `V3-general` (`all/quiet/tactical`), `V3-endgame`, `V3-mates`, `V3-defence`, and `H3` (plus per-bucket diagnostics for `S_ob8`). Report **both MSE and BCE** on `V-general` and `V3-general` for every arm (fixing M7).
- **General non-inferiority:** Compare `FT_*` against `C1`/`C1b` and `S_*` against `S0a`/`S0b` (`n=2` noise band disclosed as descriptive only; rely on paired exact McNemar and bootstrap 95% CIs, noting they measure test-set sampling noise rather than full training-seed variance).
- **Weight/quantization audit (every arm):** `l0w`/`l1w` clipping counts at `±1.98`, dead-neuron fraction & `crelu`/`screlu` clip rates on 50k holdout rows, `qa*sum|l1w|` vs `INT32_MAX`, `float_int_cp_mae`, and for every `VNUE v1` arm: `NnueNetwork` load validation, `NnueOracle` float32-vs-int16 parity on 200 positions, and `NnueDebug` 100-search rebuild check (`0` desyncs).
- **Engine-level `H_metric` battery (bounded, fixing M6):**
  - **Frozen jar (`400df79e...`), production path (`classicalOwns` active):**
    - `E1`, `C1`, `TM`, `TU`, `TE` (R2) + all R3 `VNUE v1` arms:
    - **`V3-mates` attacker subset search (`n = 200`, 50 each exact `M2, M3, M4, M5` ply count, `go nodes 200000`, 1 thread, Hash 64)** — measure exact mate find rate.
    - **`bench 13` (31 positions, 1 thread):** exact node count, post-warmup depth-13 wall time (1 discarded warmup run + 3 interleaved paired rounds on WSL2 for `S0a` vs `S512_base` [vs `S1024_base`]), time-per-node / NPS ratio, startup RSS vs peak `VmHWM`. (Note WSL2 timing is diagnostic, not native-Windows gate!)
    - **`H5` cut nodes** (`mates-60`, `src-3`, `mates-438`).
  - **Isolated diagnostic jar (unmerged, `-Dvex.diag.rawNnue=true` disabling `classicalOwns` in BOTH `NnueEvaluator.java` and `Searcher.java:1543`):**
    - Bounded `simple mates` (`KQK`, `KRK`, `KBBK`, `KBNK`, 10 random legal positions each = 40 positions/net, seed `20261221`, max 100 plies, attacker `go nodes 100000`, Classical defender `go nodes 20000`; time first 10 games before running remaining nets!) and 15 `KpkSearchTest` positions under raw `networkScore` on `{E1, TM, FT_tm1, FT_tm11_soft, S0a, S_tm1, S512_base, S512_mix}`.
  - **Metric-validity summary:** Descriptive Spearman rho (never naive i.i.d. p-values) across all evaluated `VNUE v1` networks between static metrics and actual search mate find rate + raw simple mates.

---

## 5. File Structure & Exact Verification Commands

- New isolated files (all on `research/empyrean-direction-study`):
  - `docs/superpowers/plans/2026-12-20-empyrean-direction-study.md` (this plan)
  - `docs/engineering/investigations/2026-12-20-empyrean-direction-study-data/r3_tools/` (`Cargo.toml`, `src/bin/prep_r3.rs`, `src/bin/train_r3.rs`, `run_r3.py`, `convert_vnue.py`)
  - `docs/engineering/investigations/2026-12-20-empyrean-direction-study-data/cut_v3_sets.py`
  - `docs/engineering/investigations/2026-12-20-empyrean-direction-study-data/eval_r3.py`
  - `docs/engineering/investigations/2026-12-20-empyrean-direction-study-data/eval_engine_r3.py`
  - `docs/engineering/investigations/2026-12-20-empyrean-direction-study-data/v3-reserved-sets/` (`v3-endgame.jsonl`, `v3-mates.jsonl`, `v3-defence.jsonl`, `v3-general.jsonl`, `SHA256SUMS`, `manifest.json`)
  - `docs/engineering/investigations/2026-12-20-empyrean-direction-study-data/results/` (eval JSONs, paired stats, weight audits, engine search summaries, bench timings, RSS, host-reservations.jsonl, SHA-256 sums)
  - `docs/engineering/investigations/2026-12-20-empyrean-direction-study.md` (final reproducible research record)
  - `engine-core/src/main/java/coeusyk/game/chess/core/eval/nnue/NnueEvaluator.java` — **only** in a temporary/experimental commit or separate diagnostic build if `-Dvex.diag.rawNnue` is added, clearly isolated and NOT merged; even cleaner, keep production `engine-core` untouched on the branch or add a 3-line opt-in diagnostic property covered by a unit test and documented as experimental-only (never merged).
- External artifacts under `../vex-nnue-work/direction-study/` (never committed): `.bf` files, checkpoints, `.nnue` weights, `r3-exclusion-canon.u64`, logs.

### Exact Verification Commands
- `cargo test --release --offline` in `r3_tools/` (unit tests for `mate_soft`, `capture_seq` purity, exclusion checks, quota conservation).
- `python3 -m py_compile` on all Python scripts.
- `sha256sum -c SHA256SUMS` in `v3-reserved-sets/` and `results/`.
- `verify-bf` asserting `records = 253,793,432` and `excl_hits = 0` on `tm1`, `cap5`, `tm11_soft`.
- `mvn -B -pl engine-core test -Dtest='Nnue*'` if the diagnostic flag is added.
- `NnueOracle` / `parity.py` + `NnueDebug` 100-search check on `S512_base` (and `S1024_base` if run).
- Zero double-hyphen prose scan and zero `recovered_114` FEN leak scan before commit.

---

## 6. Execution Record

- **Approved revision and approval reference:** Autonomous overnight research plan authorized by user prompt on `2026-12-20T19:40:39Z` (6-hour wall-clock limit, 3.0 GPU-hr cap, 100 GB disk cap, no matches, no merges, isolated branch). Frozen prior to training after independent methodological review.
- **Slice progress and verification evidence:**
  - Slice 0 (records + design + methodological review): done (2026-12-20). Independent read-only review returned 2 BLOCKER, 10 MATERIAL, and 8 MINOR/NOTE findings; all resolved in frozen revision 1 prior to any data preparation or GPU training.
  - Phase 0 (tooling, frozen `V3-*` sets, 4 deduplicated training mixes, diagnostic jar, smoke pilots): done (2026-12-20). `v3-reserved-sets/SHA256SUMS` 4/4 verified (`seed 202612210`, `760,545,916` excluded key entries); `prep_r3` unit tests 3/3 passed and `verify-bf` confirmed `R=253,793,432`, `excl_hits=0` on `tm1`, `tm11_soft`, `cap5`, `cap22`; `diag-raw.jar` (`1505f661...`) passed `Nnue*,SearchSwitches*` (`172` run, `0` failures, `0` errors, `5` skipped) and matched `frozen-eval.jar` identically with flag off (`4,200,515` nodes, `5,227,827` qnodes). Deviation: native Linux Stockfish 18 (`65c1e4da...`, `50k` nodes, mean depth `14.81`) replaced Windows Stockfish 19 (`Errno 13`); `V3-mates` `mateIn5` drew from buckets `2` and `5`.
  - Phase A (`FT_tm1`, `FT_tm11_soft`, `FT_cap22`, `FT_cap5`, `S0a`, `S0b`, `S_tm1`, `S_cap5`, `S_bce`): done (2026-12-20). Conditional `S_tm11_soft` was **not triggered** (`recov_frac = 0.0457 < 0.50`, `att_gain = +15.20 pp`). Pre-registered `S512_mix` fallback selected `cap5` (`s_cap5`, `reason = fallback_min_v3_gen_increase`).
  - Phase B (`S512_base`, `S512_cap5`, `S_screlu`, `S_ob8`): done (2026-12-20). Conditional `S1024_base` was **not triggered** (`s512_base` `holdout.bf raw400` `-6.88%` and time-per-node `1.2294x` passed, but `--bench-raw 13 --bench-timing` search-only time ratio `1.4432x > 1.35x` failed due to bench position `#23`).
  - Engine `H_metric` battery, parity, and accumulator checks: done (2026-12-20). Expanded `mates` search to all `n=1,000` (`250/M`) and `simple-raw` to all `17` `VNUE v1` nets; `kpk-raw` evaluated `6` curated KPK cases (`3` win, `3` draw). `parity_r3.py` (`100` fens) returned `100/100 exact, max_abs_diff=0` on `s512_base`, `s512_cap5`, `s_bce`; `accumulators.sh` (`25` fens) returned `25 of 25, nodes 1,597,270, desync reports 0` on `s512_base`.
  - Reproducible research record: written at `docs/engineering/investigations/2026-12-20-empyrean-direction-study.md` with `results/SHA256SUMS` (`117` entries).
  - Resource usage: `7,598 s` (`126.63 min`) exclusive `flock -x` across `28` entries (`5,819 s` GPU-tagged window = `1.62 GPU-hr` / `3.00 GPU-hr` cap, including `13 s` `rc=1`; `rc=0` only `5,806 s`), `35G` disk / `100 GB` cap, completed `~2h 45m` into the `6h` window.
- **Outstanding work and next action:** Commit locally on `research/empyrean-direction-study` (no push, no PR, no merge).
- **Integrated verification and final review status:** Final independent read-only audit (`Final Research Auditor`) passed with 0 BLOCKER findings; 1 MATERIAL reproducibility gap (`ob8-buckets-and-material-probe.json`) and 7 MINOR precision items resolved before commit. `v3-reserved-sets/SHA256SUMS` 4/4 OK, `results/SHA256SUMS` 117/117 OK, `py_compile` 10/10 OK, zero binary artifacts, zero double-hyphen prose dashes, zero stray processes, and zero Chess.com-unique `recovered_114` leaks (only the textbook 3-piece `K+e2P+e1K vs e8K` probe line hardcoded at `train_r3.rs:30`).
