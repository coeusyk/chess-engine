# Empyrean successor: Slice 2 methodological decisions before GPU training

Date: 2026-12-20. Initiative: Synapse (#405), tracked in #546. Plan: `docs/superpowers/plans/2026-12-20-empyrean-successor.md` (revision 2, `1bce639f`). Draft PR: #557. Companion audit: `docs/engineering/investigations/2026-12-20-empyrean-successor-slice1-audit.md`.

This document resolves the eight methodological checks required after Slice 1 before any Slice 2 training file is built or any GPU training run starts.

## 1. Derivation of `fM`, `fU`, and `fE` (corpus prevalence versus training allocation)

Corpus prevalence describes how often a class appears in a reference population. Training allocation is the fraction assigned to an experimental arm's training file. The two are distinct because Empyrean I already completed 15.76 passes over `kept` (`train.bf`) and 0 passes over the dropped classes, so restoring exact source prevalence in a fine-tune is a clean, non-arbitrary baseline rule rather than a claim of optimality.

- **`fM = 11.24%` (`TM`, mating-pattern knowledge)**:
  - Corpus prevalence: in the pinned source, `mate_only` (positions failing only the mate filter, with no check, capture, promotion, or yardstick hit) is `32,530,327` positions, and `kept` is `256,894,897` positions. The share of `mate_only` in `kept + mate_only` is `32,530,327 / 289,425,224 = 0.112396` (`11.24%`).
  - Why `mate_only` rather than `mate_any` (`51,466,824`, `16.69%` of `kept + mate_any`): 36.8% of `mate_any` also fails the check, capture, or promotion filter (`8.49M` mate+check, `7.34M` mate+capture, `1.76M` mate+check+capture, `1.34M` mate+promotion). Using `mate_only` isolates the mating-pattern hypothesis (HM) from the tactical-instability hypothesis (HU).
  - Allocation rationale: retains `88.76%` `kept` general positions while introducing `mate_only` at its exact source prevalence. Retained as proposed; no sweep.
- **`fU = 29.51%` (`TU`, tactically unstable positions)**:
  - Corpus prevalence: `HU` is the union of the three non-mate tactical filter classes removed by `prep.rs`: `capture_seq` (`81,778,973`, `76.03%` of `HU`), `in_check_cp` (`25,097,699`, `23.33%`), and `promo_seq` (`685,631`, `0.64%`), totalling `107,562,303`. Their share of `kept + HU` is `107,562,303 / 364,457,200 = 0.295130` (`29.51%`).
  - Allocation rationale: restores exact source prevalence in natural subclass proportions while retaining `70.49%` `kept` general positions. This is the largest shift from `train.bf` among the three arms, so `V-general` non-inferiority directly checks whether restoring natural prevalence distorts general accuracy. Retained as proposed; no sweep.
- **`fE` (`TE`, endgame knowledge; corrected from the rounded `5.0%` proposal and fixed after independent review finding B1)**:
  - Slice 1 originally rounded `5.0%` up from the `2 to 7`-man gap without an exact formula. That rounding is replaced here with an exact, zero-overshoot fixed-point allocation on the 19 disjoint `<= 7`-man classes (splitting `pawn_2plus` and `minor_only_le8` into `men <= 7` versus `men >= 8`).
  - Corpus prevalence comparison: `train.bf` has `12,899,605 / 253,793,559 = 5.0827%` positions with 2 to 7 men; `data/wdl-selfplay.epd` has `7,614 / 100,000 = 7.6140%` (gap `+2.5313` percentage points; pure-lift ceiling `(0.076140 - 0.050827) / (1 - 0.050827) = 2.6668%`).
  - Independent review finding B1 caught two errors in the earlier draft of Option 2: (a) adding proportional `<= 7`-man fill on top of deficit draws double-counted those 8 classes and overshot every one (e.g., `other_le5` +24.8%, `other_6_7` +18.9%), and inflated non-deficit classes like `KBNK` by 1.26x; (b) `pawn_2plus` and `minor_only_le8` had not been split by `men <= 7`, hiding `1.799%` (71.1%) of the gap (`wdl-selfplay` holds `636` disjoint `pawn_2plus_le7` and `2,788` disjoint `minor_only_le7` positions, summing with the other 17 classes to exactly `7,614`).
  - Exact fixed-point rule implemented in `prep_slice2 build-te` (no overshoot, no double-counting): let `R` be the record count of the cleaned `base/train.bf`. Solve `p_base = 1 - sum(e_c) / R` and `e_c = max(0, round(R * sp_share_c - p_base * tr_c))` over all 19 disjoint `<= 7`-man classes `c`, capping `KQK` total draws at `10 * tr_KQK` (1,970 rows) without routing its remainder elsewhere. Non-deficit `<= 7`-man classes (`KBNK`, `KQKR`, `KRPKR`, `KRKP`, `KNNK`) receive `e_c = 0` and simply scale by `p_base`. The exact realized `fE = sum(e_c) / R`, realized `total_draws / unique_rows` repeat factor, and realized class histogram are logged and asserted against `wdl-selfplay` after `te/train.bf` is built.
  - Scope limitation (M1/M4): because Syzygy-labelled training rows are deferred (section 5) and `KQK` is capped at 10x (1,970 rows, ~0.00078%), `KBK`, `KNK`, and `KK` stay 0. Therefore `TE` validly tests CC0 `<= 7`-man reweighting, **not** zero/near-zero bare-king coverage.
- Note on `TM` scope (M1): `mate_only` (`0x03`, `32,530,327`) excludes checks, captures, and promotions to stay orthogonal to `HU`. On `v-mates.jsonl`, 345/1,000 (34.5%) attacker first moves are captures, 1/1,000 is a promotion, and 950/1,000 (95.0%) defender positions are in check. `TM` therefore isolates *quiet, non-check* forced mates only.

## 2. Verification of mate-to-centipawn mapping

Proposed mapping (mover-relative mate distance `m` in moves from the Lichess parquet `mate` column):

`cp(m) = sign(m) * max(3200, 4000 - 40 * min(|m| - 1, 20))`

Examples: M1 maps to `+4000`, M5 to `+3840`, M10 to `+3640`, M21+ to `+3200`, and negative mates symmetrically to `-4000..-3200`.

Checks against the training objective, quantization range, calibration, and search:

- **Training objective (`train.rs`)**: `output.sigmoid().squared_error(sigmoid(cp / 400.0))` with `ChessBoard.score: i16`. Exact target values:

  | `cp` | `sigmoid(cp / 400)` | Distance from 1.0 |
  |---:|---:|---:|
  | 0 | 0.500000 | 0.500000 |
  | 800 | 0.880797 | 0.119203 |
  | 1600 | 0.982014 | 0.017986 |
  | 3200 | 0.999665 | 0.000335 |
  | 3840 (M5) | 0.999932 | 0.000068 |
  | 4000 (M1) | 0.999955 | 0.000045 |

  Honest limitation (M2): M1 (`0.999955`) and M21+ (`0.999665`) differ by only `0.00029` in target space. Under squared error on sigmoid outputs, the gradient `2*(p-t)*p*(1-p)` on an M1 target is `-0.106` at `+400 cp`, `-0.00063` at `+1600 cp` (168x smaller), and `-1.94e-7` at `+3200 cp` (~545,000x smaller). Thus the ramp is functionally indistinguishable from flat `±3200`, teaching "certain win" versus "certain loss" above the `3200 cp` non-mate range (`train.bf` already holds `1.379%` positions at `|cp| >= 3200`), rather than mate-distance ordering. Lowering the floor below `3200` would invert ordering relative to existing non-mate `cp >= 3200` positions; raising it further adds negligible target difference while inviting weight growth.
- **Quantization range**: Empyrean I's `vex1-40/quantised.bin` (394,816 bytes, `197,377` `i16` values plus 31 padding `i16`s) has `l0w` in `[-505, 505]`, `l0b` in `[-179, 210]`, `l1w` in `[-127, 127]`, `l1b = 2159`, giving theoretical `networkScore` bounds of `[-35,489, +38,437]` cp at `scale = 444`. `ChessBoard.score` (`i16`) holds `-32768..32767`, so `±4000` has >8x headroom.
- **Search evaluation semantics (`Searcher.java`)**: `MATE_SCORE = 100_000`, `MAX_PLY = 128`, `TB_WIN_SCORE = 99_744`, `INF = 1_000_000`. Scores around `±4000` are 25x below `MATE_SCORE` and never collide with mate-score ply adjustment or mate-window pruning guards.
- **Calibration (`calibrate.py`)**: `holdout.bf` contains 0 mate labels, and `calibrate.py` clips holdout labels to `[-3200, 3200]` with Classical K fixed on the exact same 200,000 rows for every arm. Note (M2): `calibrate.py` uses the base-10 logistic `1 / (1 + 10 ** (-cp/400))` (`exp(-cp/173.72)`, 2.3026x steeper than `train.rs`'s base-`e` sigmoid); it is kept unchanged so all arms stay directly comparable with Empyrean I (`output_scale = 444`). Because a changed `output_scale` alone moves pruning margins (H3), every arm reports its fitted `output_scale` alongside both raw (`400`) and calibrated-scale evaluations.

## 3. Combining capture, in-check, and promotion positions in `HU` (`TU`)

- Revision 2 (`plan.md` section 3) registers `HU` as one combined hypothesis covering positions whose best move is a capture or promotion or whose side to move is in check. Keeping them together in `TU` at natural source proportions (`76.03%` capture, `23.33%` in-check cp, `0.64%` promotion) follows the approved plan without adding unapproved sub-arms.
- Disclosed heterogeneity (M3): Slice 1 measured materially different multi-depth label stability across the three subclasses (`capture_seq`: 30.1 cp mean abs diff, lower than `kept` at 40.6 cp, and lower mean depth 24.54 vs 25.50; `in_check_cp`: 86.4 cp, 2.1x noisier, itself a composite of `18.63M` check-only, `6.46M` check+capture, and `5,311` check+promotion; `promo_seq`: 200.6 cp, 4.9x noisier, yet only 0.19% of `TU`). Consequently, `TU` is dominated by `capture_seq` and cannot attribute either a gain or a null/regression to any single subclass; splitting them would require a new approved plan revision.
- General-position coverage: `kept` remains `70.49%` of `TU` (`256.9M / 364.5M`), matching the natural non-mate ratio in the source. `V-general` non-inferiority gates against general regression.

## 4. Syzygy WDL-to-centipawn mapping and its limitations

The plan's candidate mapping for Syzygy WDL is `+2 -> +1600 cp` (`sigmoid = 0.982014`), `+1 / 0 / -1 -> 0 cp` (`0.500000`, treating cursed wins and blessed losses as draws under the 50-move rule), and `-2 -> -1600 cp` (`0.017986`).

Key limitations:
- **Zero progress or conversion gradient**: every winning position (whether mate in 1 or a 49-move win) receives the exact same `+1600 cp` target. Flat targets cannot teach driving a bare king to the edge or corner, directly relevant to the bare-king weakness recorded in internal evidence 2.2.
- **Zero-clock assumption**: `python-chess` `probe_wdl` assumes the halfmove clock is 0; near the 50-move limit it can disagree with the real game outcome.
- **Cursed/blessed collapse**: `+1` and `-1` (rare at 3 to 5 men) collapse to `0`.
- **DTZ is never DTM**: distance to zeroing counts plies to the next capture or pawn move and is never used as a mate distance or training target.

## 5. Syzygy training-data licensing and decision to defer Syzygy-labelled training

Primary upstream investigation (2026-12-20):

- `https://raw.githubusercontent.com/syzygy1/tb/HEAD/README.md` (Ronald de Man, generator code GPL-2.0-only except BSD 2-Clause `lz4`, Google `cityhash`, and public-domain `c11threads`):
  > "All tablebase files generated using this generator may be freely redistributed. In fact, those files are free of copyright at least under US law (following Feist Publications, Inc., v. Rural Telephone Service Co., 499 U.S. 340 (1991)) and under EU law (following Football Dataco and Others v. Yahoo! UK Ltd and Others (C-604/10))."
- All 290 downloaded 3 to 5 man files in `../vex-nnue-work/successor/data/syzygy-345/` matched Ronald de Man's official embedded 16-byte checksums in `syzygy1/tb/checksums/wdl345.txt` and `dtz345.txt` (**290/290 matched, 0 missing, 0 mismatched**; log committed in `docs/engineering/investigations/2026-12-20-empyrean-successor-data/syzygy-official-checksum-check.txt`), proving the files are exact unmodified outputs of `syzygy1/tb`.
- Complication found: the third-party Hugging Face mirror `jshriver/syzygy` carries `license: odbl` in its dataset card front matter, even though the uploader is not Ronald de Man and the underlying files are unmodified factual tables.
- Independently generated alternative: compiling `syzygy1/tb` (GPL-2.0-only; Vex is GPL-3.0, and the tablebase outputs are factual data) locally for 3 to 5 men requires far less than 16 GB RAM, or a clean-room retrograde WDL solver for 3 to 4 man endings can be written directly under GPL-3.0.
- **Decision**: **defer Syzygy-labelled training rows out of `TE`.** `TE` will train strictly on pure CC0 `train.bf` `<= 7`-man positions (real Stockfish cp scores carrying genuine progress/conversion gradients and zero third-party ODbL mirror ambiguity in trained weights). For the committed validation sets (`v-endgame.jsonl` and TB-draw `v-defence.jsonl`), the JSONL files contain randomly generated legal FENs plus mathematical WDL integers verified against unmodified `syzygy1/tb` checksums; they remain non-training validation data under the primary author's statement.

## 6. Experimental isolation across `C1`, `C1b`, `TM`, `TU`, and `TE`

| Arm | Start checkpoint | Data file (exact same record count `R` per arm, global exclusions applied to all 5) | Data permutation seed | LR schedule | Purpose |
|---|---|---|---|---|---|
| `E1` | Empyrean I (frozen) | none | n/a | n/a | Immutable baseline |
| `C1` | `vex1-40` + `optimiser_state` | `base/train.bf` (cleaned original `kept`) | original | `ConstantLR(1e-5)` | Matched continued-training control |
| `C1b` | `vex1-40` + `optimiser_state` | Permuted copy of exact `base/train.bf` records | `20261221` | `ConstantLR(1e-5)` | Noise band (batch order + GPU non-determinism) |
| `TM` | `vex1-40` + `optimiser_state` | `(1 - fM)` `base/train.bf` + `fM = 11.24%` `mate_only` | `20261220` | `ConstantLR(1e-5)` | Mating-pattern knowledge (HM, quiet non-check mates) |
| `TU` | `vex1-40` + `optimiser_state` | `(1 - fU)` `base/train.bf` + `fU = 29.51%` natural `HU` | `20261220` | `ConstantLR(1e-5)` | Tactically unstable positions (HU) |
| `TE` | `vex1-40` + `optimiser_state` | Pure CC0 `base/train.bf` with exact fixed-point `<=7`-man lift | `20261220` | `ConstantLR(1e-5)` | Endgame knowledge (HE, no Syzygy rows) |

Implementation details guaranteeing isolation (addressing B2):
- New trainer binary `train_ft` in `docs/engineering/investigations/2026-12-20-empyrean-successor-data/slice2_tools/` (leaving `first-own-network-data/vexnet/src/bin/train.rs` untouched). Calls `ValueTrainer::load_from_checkpoint` on `vex1-40` (verified to load `weights.bin`, `momentum.bin`, and `velocity.bin`; `bullet`'s `AdamW` has no step counter `t`). Note `ValueTrainerBuilder::seed` is a no-op after `load_from_checkpoint`, so the seed column above names the data permutation seed.
- Uses `lr::ConstantLR { value: 0.00001 }` explicitly, never `StepLR`, matching `vex1-40`'s final LR (`0.001 * 0.1^2 = 1e-5`) with zero step shock.
- Pre-registered `N = 8` superbatches (`start_superbatch = 1`, `end_superbatch = 8`, `batches_per_superbatch = 6104`, `batch_size = 16384`, `save_rate = 1`, total `800,063,488` presentations = 3.15 passes over `R`). Why fixed `N = 8` instead of picking where `C1` stops improving: `holdout-by-checkpoint.txt` shows `vex1-37..40` is already flat at `1e-5` (`0.007216 -> 0.007215 -> 0.007215 -> 0.007215`), so stopping on `C1`'s curve would degenerately choose `N = 1` or `2` and underpower every enrichment arm. Running `C1` first for all 8 superbatches confirms control stability before `C1b`, `TM`, `TU`, and `TE` run the exact same `N = 8` (~1.6 min/arm, ~8 GPU minutes total). Setting `start_superbatch = 1` starts cleanly at record 0 of each arm's shuffled `train.bf` in `ReadMapLoader`.
- Symmetric base pool across all 5 arms: `base/train.bf` removes the exact global exclusion list (`slice2-exclusion-canon.u64`, 1,059,248 keys; `parity_2000` is **not** excluded) from Empyrean I's `train.bf` once, and `C1`, `C1b`, `TM`, `TU`, and `TE` all draw from that exact same cleaned `base/train.bf` with identical record count `R`. Zero `recovered_114`, `tools_endgame_20`, reserved-set, or puzzle 1-ply neighbor rows enter any Slice 2 arm.

## 7. Reserved-set independence, symmetry, and statistical correlation

- Every new Slice 2 training file (`base/train.bf`, `c1b/train.bf`, `tm/train.bf`, `tu/train.bf`, `te/train.bf`) is filtered against `slice2-exclusion-canon.u64` (1,059,248 unique canonical keys): `holdout.bf`, `yardstick_41045`, `tools_endgame_20`, `recovered_114` (local `exclusion-keys.tsv`), `v-endgame.jsonl`, `v-mates.jsonl` (both attacker and defender), `v-defence.jsonl` (both TB draw and tactical), all 5,800 1-ply line neighbors (`b0..b3` for `v-mates`, `b0..b2` for `v-defence` tactical), `mates_registered_1070`, `mates_1001_1500`, `mates_1501_3000`, `mates_new_clean_1499`, `simple_mates_20261218`, `simple_mates_20261219`, `mate_2_3_50`, `wac_20`, `bench_endgame_63`, `draw_failures_3`. Post-build verification asserts `0` canonical hits in every built file. (`parity_2000` is not excluded.)
- **Known frozen-set subgroup disclosures (M5; committed PR #557 hashes kept immutable, analyzed separately in Slice 3)**:
  - `v-mates.jsonl`: Lichess tags `>= M5` as `mateIn5`. Of 250 `mateIn5` entries, 201 are exact M5 and **49 are M6+ (`36` M6, `12` M7, `1` M8)**; Slice 3 reports exact M2/M3/M4/M5 and M6+ separately. Also, `0/1,000` attackers are ahead in material (`860` down, `140` equal), so `v-mates` measures tactical/equal-material mates, not lopsided winning-material mates.
  - `v-defence.jsonl`: `KBPK_wrong_draw` holds `106` wrong-colour-bishop draws and `14` right-colour rook-pawn draws; `KQKP_draw` holds `116` 7th-rank pawn draws and `4` 2nd-rank pawn draws; `tactical_refutation` holds `b1` (refuter to move, `492/600` down material, `108/600` equal, `122/600` in check, `320/600` capture refutations), testing the *inverse* of "more material means mate". Slice 3 disaggregates all subgroups explicitly.
  - `reserved-game-ids.txt` stores only the 1,600 *selected* base `GameId`s; any future puzzle training must filter by `bucket >= 2` (matching `auditor/src/main.rs:770-774`, which uses `vexnet::mix(FNV-1a(base_game_id)) % 20`, not the stale docstring in `cut_reserved_sets.py:17`).
- **8-fold dihedral symmetry and 1-ply sensitivity against the *actual built* `TM`/`TU`/`TE` files**: `vexnet::keys` collapses colour flip plus horizontal file mirror (4-fold including STM flip), not vertical rank flip or diagonal transpose. On `train.bf`, `162/4,550` pawnless `v-endgame.jsonl` rows and `15/480` pawnless `v-defence.jsonl` rows hit under D8 (`1` each in `holdout.bf`). Because `TM`/`TU`/`TE` alter position composition (especially `TM`'s `mate_only` low-man positions), Slice 3 will recompute both D8-clean and 1-ply-child-clean sensitivity subsets against the actual built `tm/train.bf`, `tu/train.bf`, and `te/train.bf`.
- **Correlated examples and statistical analysis**:
  - `v-mates.jsonl` stores 1,000 attacker positions (`-A`) and 1,000 defender mirrors (`-D`) derived from the same 1,000 puzzles (1 puzzle per base `GameId`). Attacker and defender are **never pooled** as 2,000 independent observations; every metric, interval, and test analyzes attacker (`n = 1,000`) and defender (`n = 1,000`) separately.
  - `v-endgame.jsonl` uses independent random legal draws stratified by class (`n = 650` per class, 14 classes).
  - `v-defence.jsonl` keeps `tb_draw` (`n = 720`, 6 classes x 120) and `tactical_refutation` (`n = 600`, 1 puzzle per base `GameId`) reported separately as well as summarized without pooling incompatible targets.

## 8. Disclosure of missing `pick9.py` / `stage1.csv` provenance

- Neither `pick9.py` nor `stage1.csv` was found in the repository, `../vex-nnue-work`, `~/.claude/jobs/313eab26`, `../chess-engine-research-archive`, or `/mnt/c/Tools`. Neither is reconstructed from assumptions.
- Reproducibility impact: the historical `mates.tsv` (rows 0 to 2,999) and `mates-new-clean.tsv` (entries 3,001 to 4,500) cannot be regenerated from their original scripts, though their FENs survive in committed investigation archives (`step1-results.zip`, `mates-1001-1500.fens`, `records.zip`, `mates-new-clean.tsv`). Unused entries from 4,501 onward are inaccessible.
- Validation independence impact: **none** for `v-endgame.jsonl`, `v-mates.jsonl`, or `v-defence.jsonl`. All three were constructed independently from pinned CC0 `Lichess/chess-puzzles` (game-ID split) and Syzygy 3 to 5 man, with all archived FENs from `mates.tsv` and `mates-new-clean.tsv` canonically excluded.
