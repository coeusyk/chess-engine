# Empyrean Direction Study: Data, Target, Regime, Capacity, Architecture, and Metric Validity

> **Status note, added on import (2026-12-21).** This is the study's report as written on 2026-12-20, with absolute local paths replaced by relative ones and nothing else changed. Several of its readings were checked and corrected in [the verification](2026-12-21-empyrean-direction-study-verification.md): the arm `e1` is the released Empyrean I, the lead of `s0a` on mates does not show better play, position 23 is an ordinary search-tree difference, the KPK rule judged scores and not moves, and the engine costs predate #558. The two experimental Java edits it describes are not on develop. Paths starting with `../` are relative to the repository root. Four tables contain an unescaped `|cp|` in their header and do not render as tables. Their text is complete in the source view, and the numbers are in the `results/` files.

**Date:** 2026-12-20 (bounded overnight study, started `2026-12-20T19:40:39Z`, hard stop `2026-12-21T01:40:39Z`)
**Branch:** `research/empyrean-direction-study` (isolated worktree from `origin/master` `a7766856`)
**Plan:** [2026-12-20-empyrean-direction-study.md](../../superpowers/plans/2026-12-20-empyrean-direction-study.md)
**Committed data and tooling:** [`docs/engineering/investigations/2026-12-20-empyrean-direction-study-data/`](2026-12-20-empyrean-direction-study-data/)
**External artifacts (not committed):** `../vex-nnue-work/direction-study/` (`35G` disk used, `100 GB` cap)
**Immutable reference:** Empyrean I (`490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748`). Revision 2 (`research/empyrean-successor-s1`, draft PR #557) was not reopened and its failed gates stand as recorded.

## 1. Executive Summary and Recommendation

This study tested why Empyrean successor revision 2 hit sharp trade-offs across mate, tactical, and endgame enrichment. Thirteen new networks were trained on the existing Bullet (`d8a6bee2`) CUDA pipeline and RTX 4060 alongside six carried-over revision 2 arms (`e1`, `c1`, `c1b`, `tm`, `tu`, `te`), giving 19 evaluated arms total. All 19 were evaluated on fresh, untouched `V3-*` validation sets plus revision 2's exposed `holdout.bf` (always labeled R2-exposed below). All 17 `VNUE v1` networks were also evaluated in engine search (`--bench-raw 13 --bench-timing`, `mates-1000` at 200k nodes, and raw-NNUE `simple-raw` and `kpk-raw` using an unmerged diagnostic flag). No competitive matches were played, no weights were published, and no default evaluator or production code was changed.

**Core answer:** The revision 2 trade-offs are **not** primarily caused by mate target magnitude (`±1600` recovered only `4.6%` of `TM`'s tablebase draw damage) or by vanishing MSE gradient (`S_bce` hurt `H3`, endgames, and tactical refutations). They come from a combination of:

1. **Training distribution and pre-capture label optimism (`H_dist_*`).** Clean `capture_seq` alone (`ft_cap22`, zero `in_check_cp`, zero `promo_seq`) drives both the `holdout.bf` quiet-position penalty and a `-23.1%` `V3-general-tactical` and `-4.0%` `V3-general-quiet` MSE reduction relative to `c1`, while shifting a simple down-queen evaluation from `-783 cp` (`ft_tm1`) and `-812 cp` (`s0a`) to `-542 cp` (`ft_cap22`). Even `1.0%` `mate_only` in `N=8` continuation (`ft_tm1`) drops `V3-defence tb_draw <=100` by `-11.11 pp` (`+58.84 cp` mean `|cp|`).
2. **Bundled training regime (`H_init`).** Scratch `StepLR` (`40 sb`, `4.00B` presentations, `5.0x` more enrichment presentations than `N=8`) absorbs the same `tm1` and `cap5` mixes far better on static endgame and draw metrics than `N=8` continuation (`s_tm1` vs `ft_tm1`: `tb_draw <=100` `+11.53 pp`, `V3-endgame acc_100cp` `+2.09 pp`), though it does not prevent `mates-1000` search regressions (`s_tm1` vs `s0a`: `-15`, `p = 0.0081`).
3. **Capacity and architecture (`H_cap`, `H_arch`).** Doubling hidden width (`s512_base`, drop-in `VNUE v1`) produces the largest static general improvement of the entire study (`holdout.bf` R2-exposed `raw400` `-6.88%`, `cal` `-6.34%`, `V3-endgame acc_100cp` `+1.41 pp`, `auc_w_gt_d` `+0.0102`, `tb_draw |cp|` `-31.64 cp`), but carries a `14.9%` to `18.7%` WSL2 NPS cost (`-18.7%` on `s512_base`, `-14.9%` on `s512_cap5`) and triggered a single-position node blow-up on bench position `#23` (`7.66x` nodes on `s512_base`, absent on `s512_cap5`). Remarkably, architecture probes at `H=256` captured substantial gains at far lower parameter cost: `s_screlu` (`0%` extra params) lowered `holdout.bf` `raw400` by `-2.72%` (`cal` `-2.38%`), and `s_ob8` (`+1.82%` extra params, `MaterialCount<8>`) **matched `s512_base` on `V3-endgame`** (`0.7597` vs `0.7598`) and nearly matched it on `tb_draw` (`0.4292` vs `0.4333`) by cutting `holdout.bf` bucket 0 (`2..5` men) MSE by `-6.67%` and bucket 1 (`6..9` men) by `-2.80%`.
4. **Static metrics do not predict search outcomes (`H_metric`).** Across all 17 `VNUE v1` networks, static `V3-mates` attacker `>0` correlates **negatively** with `mates-1000` search find rate (`Spearman rho = -0.5880`, mean `rho = -0.6136`). Every single network scores `1/10` on raw `KBNK` conversion and `3/6` on raw `kpk-raw` (all three draws scored `-129` to `-493 cp`).

**Evidence-based recommendation for next investment:**

1. **Primary engineering investment: `VNUE v2` with `screlu` plus `MaterialCount<8>` (and test `H=256` vs `H=384/512` once `v2` exists).** The error profile on `holdout.bf` is dominated by low-material positions (`s_ob8` bucket 1, `6..9` men, has `15.3x` the MSE of bucket 7, `30..32` men; `s0a` is `15.6x`). Phase-decoupling (`s_ob8`) and multiplicative activation (`s_screlu`) address representational bottlenecks directly without blowing up inference cost or requiring fragile synthetic enrichment.
2. **Optional low-cost competitive test before `VNUE v2`:** The already-trained drop-in `s512_base` (`VNUE v1`, `100/100` exact parity, `25/25` searches `0` accumulator desyncs) could be put through a native-Windows timing check (specifically watching bench position `#23`) and an owner-approved qualified SPRT against Empyrean I if the owner wants empirical Elo data on pure `H=512` scaling. Do not treat it as qualified without that match.
3. **Keep `classicalOwns` (or revisit #524 local Syzygy).** Raw NNUE cannot solve `KBNK` (`1/10` across all 17 arms) or draw `KPK` positions (`3/6` across all 17 arms).
4. **Stop investing in:** uncurated `mate_only` mixes, `±1600` mate target tuning, `BCE` loss on `Chess768` `crelu`, `N=8` low-LR fine-tuning for distribution shifts, and `H=1024` (untriggered at `H=512` bench ratio `1.4432x`).
5. **Revisit `capture_seq` only with neutral/non-optimistic labeling or tactical gating.** Clean `capture_seq` genuinely reduces `V3-general-tactical` error (`-23.1%`) and `V3-general-quiet` error (`-4.0%`), but its pre-capture label optimism remains unresolved without a relabeled control.

## 2. Scope, Constraints, and Deviations from Frozen Plan

The frozen plan ([2026-12-20-empyrean-direction-study.md](../../superpowers/plans/2026-12-20-empyrean-direction-study.md)) passed one independent read-only methodological review before any data preparation or GPU training (2 BLOCKER, 10 MATERIAL, and 8 MINOR/NOTE findings resolved in revision 1). During execution, six concrete deviations or adjustments occurred and are disclosed explicitly:

1. **Labeler engine (`V3-general`).** `external-engines/stockfish-19/stockfish` failed with `PermissionError` (`Errno 13`) under WSL2. Labeling switched to native Linux **Stockfish 18** (`stockfish`, SHA-256 `65c1e4dade6102e4f8219be7d24181d25e7e1b6f039a20b3ae49488623ba61e5`, 1 thread, Hash 64, no tablebases, `50,000` nodes, mean depth `14.81`). JSONL fields were renamed from `sf19_*` to `sf_*`.
2. **`V3-mates` `mateIn5` bucket expansion.** Bucket `2` yielded fewer than `250` exact-ply `M5` puzzles after exclusions, so `mateIn5` extraction also drew from bucket `5` (still disjoint from R2's buckets `0, 1` and R3's `3, 4`).
3. **Engine evaluation scope.** The `mates` search battery expanded from the planned `n=200` (`50/M`) to all **`n=1,000` (`250/M`)** attacker positions at `200,000` nodes across all 17 `VNUE v1` networks. `simple-raw` also ran on all 17 `VNUE v1` networks (not only the planned 8-network subset). `kpk-raw` evaluated `6` curated KPK cases (`3` winning, `3` drawing; defined in `KPK_CASES` in `eval_engine_r3.py`) rather than `15` `KpkSearchTest` positions.
4. **Parity and accumulator check sample sizes.** `parity_r3.py` checked `100` positions from `par.fens` on `s512_base`, `s512_cap5`, and `s_bce` (plan specified `200`), and `accumulators.sh` checked `25` positions on `s512_base` (plan specified `100`).
5. **Untriggered conditional arms.**
   - **`S_tm11_soft`:** `TRIGGER = False`. In `paired-ft.json`, `tm` dropped `tb_draw <=100` by `0.3042` (`30.42 pp`), `ft_tm11_soft` recovered `0.0139` (`1.39 pp`, `recov_frac = 0.0457 < 0.50` threshold), even though attacker gain was `+15.20 pp` (`>= +5 pp`).
   - **`S1024_base`:** `TRIGGER = False`. `s512_base` passed `holdout.bf raw400` (`-6.88% <= -1.5%`) and time-per-node ratio (`1.2294x <= 1.35x`), but failed the total `--bench-raw 13 --bench-timing` search-only time ratio (`10,433.1 / 7,229.0 = 1.4432x > 1.35x`) because of bench position `#23`.
6. **Pre-registered `S512_mix` selection.** Neither `s_tm1` nor `s_cap5` cleared both eligibility filters (`s_tm1` failed `ok_def` with `tb_draw |cp|` `+44.32 cp > +10.0 cp`; `s_cap5` failed `ok_gen` with `holdout.bf raw400` `+1.15% > +1.0%`). By the pre-registered fallback rule (minimum relative `V3-general-all` increase, strictly among scratch arms), `chosen_arm = s_cap5`, `chosen_dataset = cap5`, `reason = fallback_min_v3_gen_increase` (`-7.27%` `cal`).

## 3. Experimental Design, Controls, and Methodological Disclosures

### 3.1 Frozen Validation Sets (`V3-*`) and Exclusions

All `V3-*` sets are stored and hashed under [`2026-12-20-empyrean-direction-study-data/v3-reserved-sets/`](2026-12-20-empyrean-direction-study-data/v3-reserved-sets/) (`seed = 202612210`, `SHA256SUMS` 4/4 verified). Exclusion scanned `760,545,916` canonical key entries across R2 `train.bf`, `tm/train.bf`, `tu/train.bf`, `te/train.bf`, `holdout.bf`, `yardstick_41045`, `recovered_114` (canonically excluded, zero unique Chess.com positions read or printed; a post-hoc string scan found zero hits in this report, the plan, `v3-reserved-sets/`, `results/eval/`, and `results/engine/`, and only one coincidental match to the textbook 3-piece `K+e2P+e1K vs e8K` sanity probe hardcoded at `r3_tools/src/bin/train_r3.rs:30`, which already exists in four pre-existing repository test files), `tools_endgame_20`, spent sets, and R2 reserved sets.

| Set | Size | Composition / Provenance | Skipped |
|---|---:|---|---|
| `v3-endgame.jsonl` | `9,100` | 14 classes × 650, `syzygy-345` WDL (`3,890W / 2,783D / 2,427L`) | `2,629` excl |
| `v3-mates.jsonl` | `2,000` | `1,000` attacker + `1,000` defender, exact `250` each `M2..M5` (buckets 2, 5); attacker moves: `619` quiet, `375` capture, `6` in_check | `195` excl/1-ply, `109` wrong-ply |
| `v3-defence.jsonl` | `1,320` | `720` Syzygy lopsided draws + `600` tactical refutations (bucket 3) | `106` TB, `47` tac |
| `v3-general.jsonl` | `3,000` | Non-mate pre-blunder bucket-4 positions, Stockfish 18 `50k` nodes (mean depth `14.81`): `2,291` quiet, `460` capture, `249` in_check | `110` excl, `22` mate/limit |

Symmetric sensitivity masks (`results/sensitivity-masks.json`) were built from the union of all `<=7`-man canonical keys across all 8 actual training files (`base`, `tm`, `tu`, `te`, `tm1`, `tm11_soft`, `cap5`, `cap22`), totaling `26,121,279` unique keys: `eg_d8_dirty = 783`, `eg_1ply_dirty = 2,802`, `vd_d8_dirty = 8`.

### 3.2 Training Mixes (`R = 253,793,432`, `excl_hits = 0` vs `r3-exclusion-canon.u64`)

Added pools were extracted in one 20-parquet pass and deduplicated against `base/train.bf` by exact key (`mate_only`: `31,864,196` clean, `72,804` exact dropped, `131,624` canonical twins kept; `capture_only`: `81,220,638` clean, `81,907` exact dropped, `13,730` canonical twins kept). `prep_r3` `verify-bf` confirmed zero exclusion hits and exact record count on all four new mixes (see `results/prep-r3.log` and `results/training-bf-sha256sums.txt`):

| Mix | Added share | Added rows | `<=7`-man share | `|cp| >= 3200` | `|cp| == 1600` | Mean `|mat|` | SHA-256 prefix |
|---|---:|---:|---:|---:|---:|---:|---|
| `base` (R2 reused) | `0%` | `0` | `5.08%` (`12,899,541`) | n/a here | n/a | n/a | `c4f3daf0ed21` |
| `tm` (R2 reused) | `11.24%` `mate_only` hard | `28,525,445` | `9.17%` (`23,276,384`) | n/a here | n/a | n/a | R2 artifact |
| `tu` (R2 reused) | `22.45%` cap + `6.88%` chk + `0.19%` promo | R2 mixed | `4.74%` (`12,022,347`) | n/a here | n/a | n/a | R2 artifact |
| `te` (R2 reused) | endgame (R2) | R2 mixed | `8.05%` (`20,427,740`) | n/a here | n/a | n/a | R2 artifact |
| `tm1` | `1.0000%` `mate_only` hard | `2,537,934` | `5.4451%` (`13,819,315`) | `2.3654%` | `0.0009%` | `1.0192` | `4b6adfa4e88b` |
| `tm11_soft` | `11.2396%` `mate_only` `±1600` | `28,525,445` | `9.1594%` (`23,245,862`) | `1.2243%` | `11.2404%` | `1.6695` | `3d64085f349c` |
| `cap5` | `5.0000%` `capture_seq` only | `12,689,672` | `4.9191%` (`12,484,322`) | `1.3541%` | `0.0009%` | `0.9907` | `98af70cc67b1` |
| `cap22` | `22.4475%` `capture_seq` only | `56,970,396` | `4.3486%` (`11,036,475`) | `1.2673%` | `0.0009%` | `1.1126` | `6cf24e756e33` |

### 3.3 Key Methodological Disclosures

- **R2-exposed vs untouched:** `holdout.bf` (`n = 1,000,000`, mean Stockfish depth `25.5`) was exposed during revision 2 candidate selection and is marked **R2-exposed (comparison only)** throughout. `V3-*` sets are untouched.
- **Label-depth skew in `V3-general`:** Bucket-4 pre-blunder Lichess puzzle positions labeled at `50k` nodes (Stockfish 18, mean depth `14.81`) are sharper and shallower than `holdout.bf`. `V3-general` is reported across `all`, `quiet` (`n = 2,291`), and `tactical` (`n = 709`).
- **Base-`e` vs base-`10` logistic mismatch:** `train_r3.rs` optimizes natural-log `sigmoid(cp / 400)` (`eval_scale = 400.0`), while `calibrate.py` / `eval_r3.py` fit integer `scale_b10` under base-10 `1 / (1 + 10^(-k * cp / 400))` (`k = 0.736`). Both `raw400` and `cal` scales, and both MSE and BCE, are reported side by side.
- **`5.0x` enrichment exposure gap (`H_init`):** Scratch arms (`40 sb`, `4.00B` presentations, `StepLR(1e-3, 0.1, 18)`) see `5.0x` as many enrichment presentations as `N=8` continuations (`0.80B` presentations, `ConstantLR(1e-5)`). `S_* - FT_*` therefore tests the bundled training regime rather than initialization alone.
- **Row-order difference in scratch:** `s0a` reads `slice2/base/train.bf`'s original order; `s0b` reads `slice2/c1b/train.bf`; `s_tm1`, `s_cap5`, and `s512_cap5` were shuffled with ChaCha8 seed `20261220`.
- **Descriptive seed noise (`n = 2`):** `s0a` (`seed 20261222`) and `s0b` (`seed 20261223`, permuted `base`) provide only a descriptive noise band. Paired McNemar p-values and bootstrap 95% CIs (`paired-ft.json`, `paired-phase-a.json`, `paired-phase-b.json`; `B=1000` for MSE/`|cp|`, `B=400` for AUC, `seed 20261221`) quantify **test-set sampling noise**, not training-seed variance.
- **Target ordering in `tm11_soft`:** Flat `±1600` sits below the `1.22%` non-mate `|cp| >= 3200` tail retained from `base`, so `ft_tm11_soft` tests target magnitude rather than strict mate-over-20-pawn ordering.
- **`ob8` bucket-0 sparsity:** In `holdout.bf` (`n = 1,000,000`), bucket 0 (`2..5` men) contains `20,620` rows (`2.06%`), far fewer than bucket 6 (`212,784`, `21.28%`).
- **WSL2 diagnostic timing:** All `--bench-raw 13 --bench-timing` runs (`eval_engine_r3.py`, recording `Search-only` nanoseconds as `bench_ms`) ran on WSL2 and are diagnostic only, never substitutes for the repository's native-Windows performance gate (`tools/native-bench-pairs.ps1`).
- **Descriptive `H_metric` correlations:** The 17 `VNUE v1` networks share training data, architectures, and seeds, so Spearman rho values have no i.i.d. p-values.
- **Diagnostic-only Java switch:** `NnueEvaluator.java` and `SearchSwitches.java` carry an unmerged research-only property `-Dvex.diag.rawNnue=true` that makes `classicalOwns(Board)` return `false` in both `evaluate()` and `Searcher.java:1543`. Default flag-off matched `frozen-eval.jar` (`400df79e...`) on `s0a` (`4,200,515` nodes, `5,227,827` qnodes; `results/engine/diag-default-check.json`). `mvn -B -pl engine-core test -Dtest='Nnue*,SearchSwitches*'` passed (`172` run, `0` failures, `0` errors, `5` skipped; `results/engine/diag-tests.log`).

## 4. Complete Results (All 19 Arms)

### 4.1 General Accuracy, Calibration, and Weight Audit

(`H2` = R2-exposed `holdout.bf`, `n = 1,000,000`; `V3g` = untouched `V3-general`, `n = 3,000`; `f/i` = `float_int_cp_mae` on `H2`; `act0`/`actQ` = `crelu`/`screlu` fraction `<= 0` and `>= QA` on `50k` rows.)

| Arm | H | Act | OB | Loss | Scale | `H2` MSE raw400 | `H2` MSE cal | `H2` BCE raw400 | `H2` BCE cal | `H2` ECE10 raw400 | `H2` ECE10 cal | `V3g` MSE raw400 | `V3g` MSE cal | `V3g` BCE raw400 | `V3g` BCE cal | `f/i` cp | `l0/l1` clip | `act0` | `actQ` | `qa*sum|l1|` |
|---|---:|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `e1` | 256 | crelu | 1 | mse | 444 | 0.007230 | 0.007354 | 0.654438 | 0.654788 | 0.006899 | 0.012613 | 0.010856 | 0.012032 | 0.682896 | 0.686058 | 5.78 | 6/4 | 0.8007 | 0.0097 | 2,717,280 |
| `c1` | 256 | crelu | 1 | mse | 445 | 0.007230 | 0.007355 | 0.654436 | 0.654788 | 0.006627 | 0.012620 | 0.010933 | 0.012124 | 0.683057 | 0.686260 | 6.14 | 6/4 | 0.8007 | 0.0097 | 2,737,425 |
| `c1b` | 256 | crelu | 1 | mse | 443 | 0.007229 | 0.007345 | 0.654434 | 0.654758 | 0.006616 | 0.012257 | 0.010938 | 0.012074 | 0.683070 | 0.686122 | 6.05 | 6/4 | 0.8007 | 0.0097 | 2,737,425 |
| `tm` | 256 | crelu | 1 | mse | 398 | 0.007888 | 0.007875 | 0.656049 | 0.656011 | 0.011517 | 0.011098 | 0.013211 | 0.013138 | 0.689014 | 0.688810 | 5.58 | 4/4 | 0.8066 | 0.0102 | 3,014,610 |
| `tu` | 256 | crelu | 1 | mse | 463 | 0.007838 | 0.007850 | 0.655894 | 0.655857 | 0.012651 | 0.014222 | 0.009601 | 0.010972 | 0.679722 | 0.683239 | 5.27 | 4/1 | 0.8051 | 0.0108 | 2,678,010 |
| `te` | 256 | crelu | 1 | mse | 444 | 0.007249 | 0.007369 | 0.654478 | 0.654823 | 0.007074 | 0.012368 | 0.011092 | 0.012247 | 0.683385 | 0.686491 | 8.30 | 6/4 | 0.8009 | 0.0097 | 2,740,485 |
| `ft_tm1` | 256 | crelu | 1 | mse | 438 | 0.007266 | 0.007389 | 0.654506 | 0.654857 | 0.006967 | 0.012355 | 0.011284 | 0.012329 | 0.683916 | 0.686743 | 9.22 | 6/3 | 0.8018 | 0.0098 | 2,768,280 |
| `ft_tm11_soft` | 256 | crelu | 1 | mse | 403 | 0.007819 | 0.007836 | 0.655846 | 0.655899 | 0.010628 | 0.011245 | 0.012895 | 0.013000 | 0.688151 | 0.688444 | 5.44 | 4/4 | 0.8061 | 0.0101 | 2,984,775 |
| `ft_cap22` | 256 | crelu | 1 | mse | 455 | 0.007762 | 0.007802 | 0.655688 | 0.655751 | 0.013976 | 0.015244 | 0.009226 | 0.010561 | 0.679132 | 0.682640 | 5.79 | 5/1 | 0.8041 | 0.0109 | 2,699,430 |
| `ft_cap5` | 256 | crelu | 1 | mse | 457 | 0.007285 | 0.007397 | 0.654566 | 0.654864 | 0.007376 | 0.012640 | 0.010449 | 0.011884 | 0.681847 | 0.685678 | 8.43 | 5/2 | 0.8024 | 0.0103 | 2,728,755 |
| `s0a` | 256 | crelu | 1 | mse | 443 | 0.007236 | 0.007351 | 0.654452 | 0.654780 | 0.006932 | 0.012383 | 0.010791 | 0.011880 | 0.682757 | 0.685689 | 5.74 | 9/1 | 0.7766 | 0.0126 | 2,701,470 |
| `s0b` | 256 | crelu | 1 | mse | 441 | 0.007255 | 0.007372 | 0.654499 | 0.654830 | 0.006884 | 0.012308 | 0.010932 | 0.012017 | 0.683103 | 0.686026 | 6.16 | 10/2 | 0.7739 | 0.0129 | 2,541,840 |
| `s_tm1` | 256 | crelu | 1 | mse | 436 | 0.007259 | 0.007379 | 0.654505 | 0.654863 | 0.007295 | 0.012552 | 0.010943 | 0.011921 | 0.683202 | 0.685839 | 6.30 | 13/3 | 0.7849 | 0.0104 | 2,871,045 |
| `s_cap5` | 256 | crelu | 1 | mse | 451 | 0.007319 | 0.007423 | 0.654669 | 0.654950 | 0.008150 | 0.012606 | 0.009765 | 0.011016 | 0.680249 | 0.683530 | 5.71 | 2/2 | 0.8033 | 0.0074 | 2,768,790 |
| `s_bce` | 256 | crelu | 1 | bce | 440 | 0.007231 | 0.007346 | 0.654345 | 0.654633 | 0.006887 | 0.012120 | 0.010983 | 0.012019 | 0.683025 | 0.685764 | 7.12 | 6/4 | 0.7829 | 0.0126 | 2,926,380 |
| `s512_base` | 512 | crelu | 1 | mse | 448 | 0.006738 | 0.006885 | 0.653305 | 0.653719 | 0.007144 | 0.013286 | 0.010616 | 0.011875 | 0.682261 | 0.685628 | 7.19 | 7/5 | 0.8397 | 0.0070 | 4,223,565 |
| `s512_cap5` | 512 | crelu | 1 | mse | 453 | 0.006800 | 0.006936 | 0.653471 | 0.653850 | 0.007345 | 0.013266 | 0.009682 | 0.011010 | 0.680160 | 0.683707 | 9.43 | 5/2 | 0.8632 | 0.0050 | 4,523,955 |
| `s_screlu` | 256 | screlu | 1 | mse | 447 | 0.007039 | 0.007176 | 0.654028 | 0.654444 | 0.006707 | 0.012978 | 0.010725 | 0.011947 | 0.682685 | 0.686013 | 4.70 | 1/6 | 0.6812 | 0.0029 | 3,792,870 |
| `s_ob8` | 256 | crelu | 8 | mse | 450 | 0.007122 | 0.007259 | 0.654162 | 0.654559 | 0.006418 | 0.012842 | 0.010687 | 0.011987 | 0.682541 | 0.686073 | 5.76 | 4/10 | 0.8205 | 0.0041 | 2,616,045 |

Notes on weight audit: `dead_l1_neurons = 0` and `l0_q_max = 505` across all 19 arms. `qa * sum|l1|` fits comfortably inside `INT32_MAX` (`2,147,483,647`) for all 18 `crelu` arms; for `s_screlu`, multiplying by `QA = 255` (squared activation maximum `255^2`) gives worst-case dot product `967,181,850 < INT32_MAX` (though theoretical `512 * 255^2 * 127 = 4.23e9 > INT32_MAX` if `l1w` saturated). Note `s_ob8` output biases: `ob_q = [-61, 73, 435, 933, 1430, 1292, 1046, 986]` (vs `s0a = [1475]`, `c1 = [2174]`, `ft_cap22 = [2443]`, `tu = [2471]`).

### 4.2 Untouched Specialized Static Metrics (`cal` and `raw400`)

(`MA>0` = attacker score `> 0`; `MD<0` = defender score `< 0`, stored sign-flipped as `defender.all.gt_0` so higher means the network recognizes the defender is getting mated; `EG_d8C` = D8-clean subset `n = 8,317`; `EG_1pC` = 1-ply-clean subset `n = 6,298`; `TBd8C` = D8-clean draws `n = 712`; `H5` = calibrated cp vs Classical reference `mates-60 = +194`, `src-3 = -347`, `mates-438 after e5c7 = -2827`.)

| Arm | EG `acc` raw400 | EG `acc` cal | EG `d8` cal | EG `1p` cal | EG `w>d` | EG `d>l` | `MA>0` | `MD<0` | `MA` q/c/k `>0` | `TB100` raw400 | `TB100` cal | `TBd8` cal | `TB|cp|` raw400 | `TB|cp|` cal | `TAC>0` cal | `H3` 1k-2k cal | `H3` 2k-4k cal | `m60` / `s3` / `m438e` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `e1` | 0.7508 | 0.7445 | 0.7271 | 0.6990 | 0.8970 | 0.9211 | 0.186 | 0.227 | .184/.189/.167 | 0.4000 | 0.3597 | 0.3553 | 185.8 | 206.3 | 0.1917 | 0.8684 | 0.8113 | +255 / -32 / -1190 |
| `c1` | 0.7555 | 0.7459 | 0.7286 | 0.6999 | 0.8969 | 0.9211 | 0.184 | 0.221 | .183/.187/.167 | 0.4014 | 0.3639 | 0.3581 | 184.5 | 205.3 | 0.1850 | 0.8717 | 0.8171 | +278 / -50 / -1232 |
| `c1b` | 0.7548 | 0.7463 | 0.7290 | 0.7005 | 0.8969 | 0.9211 | 0.184 | 0.221 | .184/.184/.167 | 0.4014 | 0.3611 | 0.3553 | 184.6 | 204.5 | 0.1850 | 0.8682 | 0.8137 | +276 / -45 / -1225 |
| `tm` | 0.7081 | 0.7080 | 0.6886 | 0.6494 | 0.8983 | 0.9196 | 0.334 | 0.272 | .354/.301/.333 | 0.0597 | 0.0597 | 0.0576 | 454.3 | 452.0 | 0.2367 | 0.7960 | 0.7048 | +158 / -28 / -1390 |
| `tu` | 0.7569 | 0.7459 | 0.7304 | 0.7055 | 0.8944 | 0.9008 | 0.256 | 0.223 | .276/.224/.167 | 0.4139 | 0.3694 | 0.3638 | 155.2 | 179.7 | 0.2633 | 0.6911 | 0.6059 | +318 / -187 / -701 |
| `te` | 0.7513 | 0.7444 | 0.7269 | 0.6945 | 0.8992 | 0.9248 | 0.175 | 0.227 | .173/.179/.167 | 0.3819 | 0.3431 | 0.3357 | 191.9 | 213.0 | 0.1833 | 0.8685 | 0.8162 | +278 / -60 / -1212 |
| `ft_tm1` | 0.7385 | 0.7320 | 0.7140 | 0.6807 | 0.8993 | 0.9247 | 0.192 | 0.232 | .192/.192/.167 | 0.2806 | 0.2528 | 0.2486 | 241.1 | 264.1 | 0.1750 | 0.8639 | 0.8068 | +255 / -38 / -1342 |
| `ft_tm11_soft` | 0.7118 | 0.7114 | 0.6923 | 0.6529 | 0.8988 | 0.9199 | 0.336 | 0.271 | .360/.296/.333 | 0.0736 | 0.0736 | 0.0716 | 427.7 | 430.9 | 0.2367 | 0.7928 | 0.6894 | +174 / -30 / -1329 |
| `ft_cap22` | 0.7549 | 0.7443 | 0.7274 | 0.6996 | 0.8962 | 0.9129 | 0.265 | 0.186 | .278/.245/.167 | 0.3819 | 0.3375 | 0.3315 | 172.2 | 195.9 | 0.2800 | 0.7339 | 0.6332 | +291 / -125 / -812 |
| `ft_cap5` | 0.7466 | 0.7340 | 0.7158 | 0.6869 | 0.8977 | 0.9189 | 0.187 | 0.223 | .187/.187/.167 | 0.3806 | 0.3375 | 0.3329 | 182.7 | 208.8 | 0.2000 | 0.8322 | 0.7564 | +278 / -87 / -1101 |
| `s0a` | 0.7514 | 0.7457 | 0.7285 | 0.7017 | 0.8915 | 0.9182 | 0.187 | 0.226 | .192/.181/.000 | 0.4500 | 0.4083 | 0.4059 | 199.0 | 220.5 | 0.1900 | 0.8748 | 0.7957 | +200 / +213 / -1540 |
| `s0b` | 0.7508 | 0.7452 | 0.7278 | 0.7018 | 0.8887 | 0.9138 | 0.172 | 0.230 | .178/.163/.167 | 0.4208 | 0.3847 | 0.3806 | 205.7 | 226.8 | 0.1650 | 0.8777 | 0.7676 | +255 / -40 / -2237 |
| `s_tm1` | 0.7588 | 0.7529 | 0.7366 | 0.7120 | 0.8966 | 0.9229 | 0.201 | 0.245 | .208/.192/.000 | 0.3903 | 0.3681 | 0.3624 | 242.9 | 264.8 | 0.1833 | 0.8949 | 0.7913 | +278 / -319 / -2575 |
| `s_cap5` | 0.7591 | 0.7500 | 0.7330 | 0.7040 | 0.8943 | 0.9214 | 0.194 | 0.210 | .196/.195/.000 | 0.4236 | 0.3861 | 0.3820 | 169.0 | 190.6 | 0.2167 | 0.8211 | 0.7197 | +405 / -581 / -930 |
| `s_bce` | 0.7422 | 0.7358 | 0.7178 | 0.6883 | 0.8874 | 0.9099 | 0.173 | 0.226 | .174/.173/.000 | 0.4278 | 0.3931 | 0.3876 | 216.9 | 238.7 | 0.1617 | 0.8102 | 0.6774 | +443 / -140 / -1521 |
| `s512_base` | 0.7699 | 0.7598 | 0.7433 | 0.7196 | 0.9017 | 0.9301 | 0.171 | 0.246 | .178/.160/.167 | 0.4792 | 0.4333 | 0.4312 | 168.5 | 188.8 | 0.2000 | 0.8741 | 0.7402 | +410 / -138 / -2799 |
| `s512_cap5` | 0.7682 | 0.7582 | 0.7421 | 0.7185 | 0.8941 | 0.9211 | 0.194 | 0.207 | .207/.173/.167 | 0.4528 | 0.4042 | 0.4003 | 180.5 | 204.5 | 0.2400 | 0.8403 | 0.8081 | +430 / -486 / -1745 |
| `s_screlu` | 0.7596 | 0.7527 | 0.7357 | 0.7117 | 0.8881 | 0.9135 | 0.184 | 0.236 | .192/.173/.000 | 0.4389 | 0.3944 | 0.3890 | 210.4 | 235.2 | 0.1833 | 0.8797 | 0.8400 | +373 / -242 / -3320 |
| `s_ob8` | 0.7657 | 0.7597 | 0.7431 | 0.7172 | 0.8955 | 0.9237 | 0.171 | 0.240 | .171/.173/.000 | 0.4792 | 0.4292 | 0.4242 | 174.1 | 195.9 | 0.1850 | 0.8967 | 0.7435 | +113 / -342 / -1625 |

Notice that `d8`-clean and `1-ply`-clean sensitivity subsets preserve every ordering identically (`s512_base` and `s_ob8` tied at `0.7433`/`0.7431` on `EG_d8C`, `tm`/`ft_tm11_soft` collapsed to `0.6886`/`0.6923` on `EG_d8C` and `0.0576`/`0.0716` on `TBd8C`).

### 4.3 `V3-general` Quiet vs Tactical Split

| Arm | Quiet MSE raw400 | Quiet MSE cal | Quiet BCE cal | Tactical MSE raw400 | Tactical MSE cal | Tactical BCE cal |
|---|---:|---:|---:|---:|---:|---:|
| `e1` | 0.007572 | 0.008458 | 0.679992 | 0.021467 | 0.023580 | 0.705657 |
| `c1` | 0.007617 | 0.008506 | 0.680073 | 0.021647 | 0.023814 | 0.706252 |
| `tu` | 0.007469 | 0.008663 | 0.680388 | 0.016490 | 0.018433 | 0.692450 |
| `ft_cap22` | 0.007023 | 0.008163 | 0.679511 | 0.016344 | 0.018311 | 0.692752 |
| `ft_cap5` | 0.007520 | 0.008639 | 0.680449 | 0.019913 | 0.022369 | 0.702571 |
| `s0a` | 0.007674 | 0.008495 | 0.680022 | 0.020864 | 0.022819 | 0.703999 |
| `s_cap5` | 0.007292 | 0.008307 | 0.679741 | 0.017759 | 0.019770 | 0.695775 |
| `s_bce` | 0.007795 | 0.008569 | 0.680151 | 0.021282 | 0.023166 | 0.703898 |
| `s512_base` | 0.007421 | 0.008350 | 0.679697 | 0.020940 | 0.023264 | 0.704795 |
| `s512_cap5` | 0.007074 | 0.008121 | 0.679410 | 0.018108 | 0.020344 | 0.697590 |
| `s_screlu` | 0.007468 | 0.008401 | 0.679869 | 0.021250 | 0.023406 | 0.705867 |
| `s_ob8` | 0.007535 | 0.008513 | 0.680140 | 0.020873 | 0.023212 | 0.705245 |

Clean `capture_seq` (`ft_cap22`) cuts `V3-general` tactical `cal` MSE by **`-23.1%`** (`raw400` **`-24.5%`**) and quiet `cal` MSE by **`-4.0%`** (`raw400` **`-7.8%`**) vs `c1`, whereas R2 `tu` improved tactical (`-22.6%`) while hurting quiet `cal` (`+1.8%`).

### 4.4 Key Paired Contrasts (`cal`, `paired-{ft,phase-a,phase-b}.json`)

| Contrast (`cand` vs `ref`) | `H2` raw400 | `V3g` cal | `EG acc` pp (`p`) | `EG w>d` [95% CI] | `MA>0` pp (`p`) | `TB100` pp (`p`) | `TB|cp|` cp [95% CI] | `TAC>0` pp (`p`) |
|---|---:|---:|---:|---|---:|---:|---|---:|
| `c1b` vs `c1` | -0.01% | -0.41% | +0.03 (0.66) | -0.0000 [-.0001, .0000] | 0.0 (1.0) | -0.28 (0.50) | -0.81 [-0.96, -0.65] | 0.0 (1.0) |
| `ft_tm1` vs `c1` | +0.50% | +1.69% | -1.40 (<1e-4) | +0.0024 [+.0014, +.0034] | +0.8 (0.0078) | -11.11 (<1e-4) | +58.84 [+54.41, +63.63] | -1.0 (0.070) |
| `ft_tm11_soft` vs `tm` | -0.87% | -1.05% | +0.34 (0.00045) | +0.0005 [+.0003, +.0007] | +0.2 (0.75) | +1.39 (0.0020) | -21.15 [-22.56, -19.84] | 0.0 (1.0) |
| `ft_cap22` vs `tu` | -0.97% | -3.74% | -0.16 (0.41) | +0.0018 [+.0009, +.0028] | +0.9 (0.15) | -3.19 (0.0052) | +16.18 [+12.87, +20.23] | +1.67 (0.076) |
| `ft_cap5` vs `ft_cap22` | -6.15% | +12.52% | -1.03 (<1e-4) | +0.0015 [+.0007, +.0023] | -7.8 (<1e-4) | 0.00 (1.0) | +12.88 [+9.28, +16.40] | -8.0 (<1e-4) |
| `s0b` vs `s0a` | +0.26% | +1.15% | -0.05 (0.90) | -0.0028 [-.0060, +.0010] | -1.5 (0.086) | -2.36 (0.24) | +6.31 [-2.16, +15.84] | -2.5 (0.020) |
| `s_tm1` vs `s0a` | +0.32% | +0.34% | +0.71 (0.041) | +0.0051 [+.0019, +.0082] | +1.4 (0.098) | -4.03 (0.039) | +44.32 [+33.76, +55.85] | -0.67 (0.65) |
| `s_tm1` vs `ft_tm1` | -0.10% | -3.31% | +2.09 (<1e-4) | -0.0027 [-.0060, +.0003] | +0.9 (0.31) | +11.53 (<1e-4) | +0.69 [-9.78, +11.34] | +0.83 (0.56) |
| `s_cap5` vs `s0a` | +1.15% | -7.27% | +0.43 (0.25) | +0.0029 [-.0009, +.0060] | +0.7 (0.47) | -2.22 (0.30) | -29.88 [-39.82, -20.39] | +2.67 (0.052) |
| `s_cap5` vs `ft_cap5` | +0.47% | -7.30% | +1.60 (6e-6) | -0.0034 [-.0067, +.0001] | +0.7 (0.48) | +4.86 (0.014) | -18.20 [-26.62, -10.28] | +1.67 (0.24) |
| `s_bce` vs `s0a` | -0.07% | +1.17% | -0.99 (0.0055) | -0.0040 [-.0074, -.0008] | -1.4 (0.12) | -1.53 (0.48) | +18.18 [+9.46, +29.00] | -2.83 (0.0046) |
| `s512_base` vs `s0a` | -6.88% | -0.05% | +1.41 (0.00015) | +0.0102 [+.0065, +.0137] | -1.6 (0.085) | +2.50 (0.25) | -31.64 [-41.45, -20.98] | +1.0 (0.49) |
| `s512_cap5` vs `s512_base` | +0.92% | -7.28% | -0.15 (0.71) | -0.0076 [-.0111, -.0036] | +2.3 (0.0086) | -2.92 (0.16) | +15.68 [+6.20, +25.35] | +4.0 (0.0056) |
| `s_screlu` vs `s0a` | -2.72% | +0.57% | +0.70 (0.051) | -0.0033 [-.0075, +.0003] | -0.3 (0.81) | -1.39 (0.50) | +14.72 [+3.76, +26.77] | -0.67 (0.66) |
| `s_ob8` vs `s0a` | -1.58% | +0.90% | +1.40 (0.00025) | +0.0040 [+.0002, +.0082] | -1.6 (0.072) | +2.08 (0.33) | -24.54 [-34.34, -15.03] | -0.50 (0.78) |

### 4.5 Bare-King Geometry, Material Probe, `s_ob8` Buckets, and Learning Curves

- **Bare-king edge-distance exact Spearman rho (`cal`, winning side to move):** `s_tm1` achieved `KRK +0.3462`, `KBBK +0.1991`, `KBNK +0.2918` (`tm`: `+0.1915 / +0.1756 / +0.3858`; `c1`: `-0.0905 / -0.1802 / -0.0391`). Surprisingly, `s_screlu` (with zero added mate data) achieved `KRK +0.1618`, `KBBK +0.0990`, `KBNK +0.2880`.
- **Simple queen-removed material probe (`stm = White`, calibrated cp, `results/eval/ob8-buckets-and-material-probe.json`):**
  - `s0a` (`sc=443`): `start +37`, `down_Q -812`, `up_Q +984`
  - `ft_tm1` (`sc=438`): `start +24`, `down_Q -783`, `up_Q +924`
  - `ft_cap5` (`sc=457`): `start +25`, `down_Q -689`, `up_Q +951`
  - `ft_cap22` (`sc=455`): `start +48`, `down_Q -542`, `up_Q +984` (`+270 cp` optimism when down a queen vs `s0a`, `+241 cp` vs `ft_tm1`)
  - `s_cap5` (`sc=451`): `start +40`, `down_Q -768`, `up_Q +1046`
- **`s_ob8` vs `s0a` per-bucket `holdout.bf` MSE (`raw400`, `n = 1,000,000`, `results/eval/ob8-buckets-and-material-probe.json`):**

| Bucket (piece count) | `n` | `s0a` MSE | `s_ob8` MSE | Relative delta |
|---|---:|---:|---:|---:|
| `b0` (`2..5` men) | `20,620` | `0.018257` | `0.017039` | `-6.67%` |
| `b1` (`6..9` men) | `68,133` | `0.020807` | `0.020224` | `-2.80%` |
| `b2` (`10..13` men) | `96,845` | `0.012714` | `0.012454` | `-2.04%` |
| `b3` (`14..17` men) | `119,108` | `0.009090` | `0.008991` | `-1.09%` |
| `b4` (`18..21` men) | `145,344` | `0.007792` | `0.007746` | `-0.59%` |
| `b5` (`22..25` men) | `189,290` | `0.005765` | `0.005752` | `-0.23%` |
| `b6` (`26..29` men) | `212,784` | `0.003324` | `0.003313` | `-0.33%` |
| `b7` (`30..32` men) | `147,876` | `0.001332` | `0.001326` | `-0.45%` |

`s_ob8` bucket 1 (`6..9` men) has `15.3x` higher MSE than bucket 7 (`30..32` men; `s0a` is `15.6x`). Almost all of `s_ob8`'s gain comes from buckets `0..2`.

- **Training convergence (`mean_loss_by_superbatch`, `sb 37 -> 40` from `accepted-*.json`):** `s0a` `[0.007195, 0.007182, 0.007185, 0.007184]`, `s0b` `[0.007221, 0.007206, 0.007211, 0.007210]`, `s_tm1` `[0.007575, 0.007560, 0.007560, 0.007563]`, `s_cap5` `[0.007776, 0.007764, 0.007765, 0.007765]`, `s_bce` `[0.654189, 0.654163, 0.654162, 0.654171]`, `s512_base` `[0.006658, 0.006638, 0.006640, 0.006643]`, `s512_cap5` `[0.007209, 0.007190, 0.007190, 0.007196]`, `s_screlu` `[0.006998, 0.006988, 0.006989, 0.006989]`, `s_ob8` `[0.007074, 0.007062, 0.007063, 0.007063]`. Every 40-sb scratch run had cleanly plateaued.

### 4.6 Engine-Level Search Evaluation (17 `VNUE v1` Networks)

(`--bench-raw 13 --bench-timing` = `31` positions, `Hash 16 MB`, `1T`, WSL2 diagnostic `Search-only` time; `s0a` and `s512_base` ran 1 warmup + 3 rounds, others 1 warmup + 1 round. Peak RSS shows the max across rounds: `s0a` `[407.4, 403.6, 420.6] MiB`, `s512_base` `[669.4, 411.6, 400.1] MiB` (median `411.6 MiB`). `mates-1000` = `frozen-eval.jar`, `200k` nodes, `Hash 64 MB`, `1T`; all 17 arms found `250/250` on `M2` and `M3`, and `found_exact_or_shorter == found_any_mate` on every arm. `simple-raw` and `kpk-raw` used `diag-raw.jar` `1505f661...` with `-Dvex.diag.rawNnue=true`.)

| Arm | Bench ms (med) | Nodes | Qnodes | NPS (med) | Peak RSS (MiB, max) | `mates-1000` (`M4`/`M5`) | `simple-raw` (K/R/B/N) | `kpk-raw` (3 draw cp) |
|---|---:|---:|---:|---:|---:|---|---|---|
| `e1` | 8065.8 | 4,511,289 | 6,839,549 | 559,311 | 426.4 | 900/1000 (233/167) | 20/40 (8/8/3/1) | 3/6 (-238,-247,-225) |
| `c1` | 7551.3 | 4,300,422 | 5,729,009 | 569,491 | 415.5 | 902/1000 (234/168) | 19/40 (7/8/3/1) | 3/6 (-271,-246,-258) |
| `c1b` | n/a | n/a | n/a | n/a | n/a | 900/1000 (236/164) | 17/40 (8/8/0/1) | 3/6 (-274,-227,-274) |
| `tm` | 8044.2 | 4,476,172 | 6,101,874 | 556,444 | 410.1 | 893/1000 (235/158) | 25/40 (10/10/4/1) | 3/6 (-489,-433,-493) |
| `tu` | 8273.0 | 4,652,502 | 5,702,660 | 562,371 | 683.2 | 902/1000 (237/165) | 14/40 (4/8/1/1) | 3/6 (-309,-243,-241) |
| `te` | 8156.9 | 4,627,479 | 6,698,530 | 567,308 | 424.2 | 900/1000 (235/165) | 22/40 (9/9/3/1) | 3/6 (-206,-149,-208) |
| `ft_tm1` | 7986.9 | 4,611,124 | 5,933,011 | 577,334 | 542.9 | 897/1000 (235/162) | 26/40 (10/9/6/1) | 3/6 (-307,-259,-310) |
| `ft_tm11_soft` | 7803.3 | 4,372,096 | 7,155,711 | 560,287 | 408.1 | 899/1000 (236/163) | 25/40 (10/9/5/1) | 3/6 (-506,-423,-450) |
| `ft_cap22` | 7278.5 | 3,993,008 | 4,922,240 | 548,603 | 441.8 | 898/1000 (234/164) | 17/40 (7/8/1/1) | 3/6 (-257,-266,-243) |
| `ft_cap5` | 7695.0 | 4,303,196 | 6,378,269 | 559,217 | 440.7 | 899/1000 (236/163) | 16/40 (6/9/0/1) | 3/6 (-277,-236,-268) |
| `s0a` | 7229.0 | 4,200,515 | 5,227,827 | 581,063 | 420.6 | 910/1000 (238/172) | 17/40 (7/7/2/1) | 3/6 (-236,-171,-190) |
| `s0b` | 8451.5 | 4,639,315 | 7,262,272 | 548,934 | 437.4 | 904/1000 (238/166) | 22/40 (10/10/1/1) | 3/6 (-207,-150,-216) |
| `s_tm1` | 7048.2 | 4,076,558 | 4,941,536 | 578,383 | 407.2 | 895/1000 (238/157) | 21/40 (9/9/2/1) | 3/6 (-221,-259,-252) |
| `s_cap5` | 7378.0 | 4,142,433 | 5,023,821 | 561,456 | 417.9 | 899/1000 (237/162) | 21/40 (6/7/7/1) | 3/6 (-208,-191,-204) |
| `s_bce` | 7776.6 | 4,442,907 | 5,978,697 | 571,318 | 457.0 | 900/1000 (238/162) | 18/40 (8/7/2/1) | 3/6 (-192,-129,-180) |
| `s512_base` | 10433.1 | 4,931,216 | 11,223,045 | 472,649 | 669.4 | 900/1000 (237/163) | 20/40 (9/9/1/1) | 3/6 (-238,-135,-136) |
| `s512_cap5` | 8043.1 | 3,977,762 | 5,257,042 | 494,556 | 447.6 | 890/1000 (236/154) | 14/40 (6/6/1/1) | 3/6 (-194,-198,-204) |

**Bench position `#23` outlier (`results/engine/bench-detail-{s0a,s512_base,s512_cap5}.txt`):**
- `s0a` rounds: `7356.18`, `7158.8`, `7229.01 ms` (median `7229.0 ms`).
- `s512_base` rounds: `10409.27`, `10433.13`, `10523.65 ms` (median `10433.1 ms`, total ratio `1.4432x`, time-per-node ratio `1.2294x`, NPS ratio `0.8134x` or `-18.7%`). Position `#23` jumped from `108,726` to `833,372` nodes (`7.66x`, `+724,646` of the `+730,701` total node increase), driving `qnodes` from `5,227,827` to `11,223,045`. The other 30 positions totaled `4,097,844` vs `4,091,789` (`+0.15%`).
- `s512_cap5` had no `#23` outlier (`115,838` nodes), totaling `3,977,762` nodes (`-5.3%` vs `s0a`, other 30 positions `-5.62%`), `8043.1 ms` (`1.1126x`), time-per-node ratio `1.1749x`, NPS ratio `0.8511x` (`-14.9%`).

**Exact two-sided McNemar on `mates-1000` (`n = 1,000`):**
- `tm` vs `c1`: `-9` (`14/23`, `p = 0.1877`)
- `tu` vs `c1`: `0` (`13/13`, `p = 1.0`)
- `ft_tm1` vs `c1`: `-5` (`9/14`, `p = 0.4049`)
- `ft_tm11_soft` vs `c1`: `-3` (`17/20`, `p = 0.7428`)
- `ft_cap22` vs `c1`: `-4` (`12/16`, `p = 0.5716`)
- `ft_cap5` vs `c1`: `-3` (`9/12`, `p = 0.6636`)
- `s0b` vs `s0a`: `-6` (`11/17`, `p = 0.3449`)
- `s_tm1` vs `s0a`: **`-15`** (`7/22`, `p = 0.00813`)
- `s_cap5` vs `s0a`: **`-11`** (`7/18`, `p = 0.04329`)
- `s_bce` vs `s0a`: `-10` (`8/18`, `p = 0.07552`)
- `s512_base` vs `s0a`: `-10` (`10/20`, `p = 0.09874`)
- `s512_cap5` vs `s0a`: **`-20`** (`7/27`, `p = 0.00082`)
- `s512_cap5` vs `s512_base`: `-10` (`7/17`, `p = 0.06391`)
- `s_tm1` vs `ft_tm1`: `-2` (`8/10`, `p = 0.8145`)
- `s_cap5` vs `ft_cap5`: `0` (`9/9`, `p = 1.0`)

Note that `s0a` is the highest single score in the table (`910/1000`), while `s0b` is `904/1000` (`-6`, `p = 0.3449`). Part of the uniform `-10` to `-20` delta vs `s0a` may reflect `s0a` sitting at the high end of scratch seed variance, which reinforces why single-seed `s0a` comparisons should not replace multi-seed runs or SPRT.

### 4.7 Descriptive `H_metric` Rank Correlations (`results/engine/h-metric-corr.json`, `n = 17`)

| Static metric (`cal`) | Spearman rho vs `mates-1000` (`any == exact`) | Spearman rho vs `simple-raw` mated |
|---|---:|---:|
| `hold_r2_mse_cal` (R2-exposed) | -0.2801 | +0.3044 |
| `v3_gen_mse_cal` | -0.0660 | +0.7086 |
| `v3_mates_att_gt0` | **-0.5880** | +0.0420 |
| `v3_mates_att_mean` | **-0.6136** | -0.0357 |
| `v3_mates_def_gt0` | -0.0711 | **+0.7282** |
| `v3_eg_acc` | +0.1632 | -0.4125 |
| `v3_eg_auc_wd` | -0.2759 | +0.4686 |
| `v3_def_tb_le100` | +0.4160 | -0.4414 |
| `v3_def_tac_gt0` | -0.3288 | -0.3712 |
| `h3_1000_2000_cal` | +0.3336 | +0.1799 |

Static attacker mate scores (`v3_mates_att_gt0`, `v3_mates_att_mean`) fail completely as proxies for search mate finding (`rho = -0.5880` and `-0.6136`). Higher `v3_mates_def_gt0` (`+0.7282`) and worse `v3_gen_mse_cal` (`+0.7086`) track raw `simple-raw` conversion because mate-enriched networks push winning bare-king evaluations harder, not because they are stronger overall chess evaluators. Similarly, `H5` cut nodes swing wildly between two identical-distribution scratch controls (`s0a` `src-3 = +213` vs `s0b = -40`).

### 4.8 Quantization Parity and Accumulator Verification

From `results/engine/parity-accum-check.txt` (against `frozen-eval.jar` `400df79e...` and `rehearse/par.fens`):

- `parity_r3 H=512 scale=448 (s512_base): positions=100 exact=100 max_abs_diff=0`
- `parity_r3 H=512 scale=453 (s512_cap5): positions=100 exact=100 max_abs_diff=0`
- `parity_r3 H=256 scale=440 (s_bce): positions=100 exact=100 max_abs_diff=0`
- `accumulators.sh (s512_base, 25 fens): searches 25 of 25  nodes 1597270  desync reports 0`

`s_ob8` layout was asserted by `eval_r3.py` (`detect_ob8_layout` `< 0.05 cp` against Bullet `trainer.eval` console probes): `2h_ob` in `raw.bin` and `ob_2h` in `quantised.bin`. `s_screlu` and `s_ob8` remain offline-only until a `VNUE v2` loader is designed.

## 5. Hypothesis Verdicts

| Hypothesis | Verdict | Evidence |
|---|---|---|
| `H_target_soft` (`±1600` mate target fixes `TM` draw loss) | **Rejected** as primary cause | `ft_tm11_soft` vs `tm` recovered only `+1.39 pp` of `30.42 pp` `tb_draw <=100` drop (`recov_frac = 0.0457 < 0.50`); `|cp|` dropped `-21.15 cp` (`452.0 -> 430.9`), leaving `H2` at `+8.15% raw400` vs `c1`. |
| `H_target_bce` (BCE fixes H3 compression / tail ordering) | **Rejected** for H3/specialized | `s_bce` barely moved `H2` MSE (`-0.07%`), lowered `H2` BCE by only `0.000107`, and **worsened** `H3` (`1k-2k`: `0.8748 -> 0.8102`, `2k-4k`: `0.7957 -> 0.6774`), `EG` (`-0.99 pp`), `TB|cp|` (`+18.18 cp`), and `TAC` (`-2.83 pp`) vs `s0a`. |
| `H_dist_dose` (`1% mate_only` retains gains without draw damage) | **Partial / Mixed** | `ft_tm1` still lost `-11.11 pp` on `tb_draw <=100` (`+58.84 cp`), though it hit `26/40` `simple-raw`. `s_tm1` vs `s0a` stayed near `H2` (`+0.32%`), improved `EG` (`+0.71 pp`, `w>d +0.0051`) and bare-king rho (`KRK +0.3462`), yet lost `-4.03 pp` (`+44.32 cp`) on `tb_draw` and `-15` (`p = 0.0081`) on `mates-1000`. |
| `H_dist_cap_purity` & `H_dist_cap_dose` (clean `capture_seq`) | **Supported** | Dropping `in_check_cp` and `promo_seq` (`ft_cap22` vs `tu`) cut `V3g` `cal` MSE by `-3.74%` (`quiet -4.0%`, `tactical -23.1%` vs `c1`) and `H2` by `-0.97% raw400`, while keeping `down_Q = -542 cp` (`+270 cp` optimistic vs `s0a`) and `ob_q = 2443`. Dose reduction (`ft_cap5`) removed most of the `H2` penalty (`+0.76%` vs `c1`) and most of the tactical gain (`+12.52%` `V3g` `cal` MSE regression vs `ft_cap22`). |
| `H_init` (bundled `40 sb` scratch vs `N=8` FT) | **Supported** (static), **Unresolved** (search) | With `5.0x` enrichment exposure gap disclosed: `s_tm1` vs `ft_tm1` gained `+11.53 pp` `tb_draw`, `+2.09 pp` `EG`, `-3.31%` `V3g`; `s_cap5` vs `ft_cap5` gained `+4.86 pp` `tb_draw`, `+1.60 pp` `EG`, `-7.30%` `V3g`. `mates-1000` showed no regime difference (`-2`, `p = 0.81`; `0`, `p = 1.0`). |
| `H_cap` (`H=512` capacity) & `H_cap_interact` | **Strongly supported** (static), **Mixed** (search); **modest interaction** | `s512_base` vs `s0a`: `H2` `-6.88% raw400` (`-6.34% cal`), `EG` `+1.41 pp`, `w>d +0.0102`, `TB|cp|` `-31.64 cp`. Cost: `-18.7%` NPS (`-14.9%` on `s512_cap5`) and `#23` node outlier (`7.66x`). `s512_cap5` vs `s512_base` still lost `-2.92 pp` `tb_draw` and `-3.9 pp` `MD<0` while gaining `+4.0 pp` `TAC>0` and `-7.28%` `V3g`, indicating `H=512` does not remove the `cap5` trade-off. |
| `H_arch` (`screlu` and `MaterialCount<8>`) | **Strongly supported** (offline) | `s_screlu` (`0%` extra params): `H2` `-2.72% raw400`, lowest `float_int_cp_mae` (`4.70 cp`), `act0 = 0.6812`, `KBNK` rho `+0.2880`. `s_ob8` (`+1.82%` extra params): `H2` `-1.58% raw400` (`b0 -6.67%`, `b1 -2.80%`), matched `s512_base` on `EG` (`0.7597` vs `0.7598`) and nearly on `tb_draw` (`0.4292` vs `0.4333`). |
| `H_metric` (static metrics predict search) | **Rejected** for `V3-mates` & `H5` | `V3-mates` `att >0` (`rho = -0.5880`) and mean (`-0.6136`) invert search `mates-1000`. `H5` cut nodes fluctuate across scratch seeds (`s0a` `+213` vs `s0b` `-40`). Any Elo claim requires competitive SPRT. |

## 6. Resource Accounting and Reproducibility

- **Wall-clock:** Started `2026-12-20T19:40:39Z`; all experimental runs ended `2026-12-20T22:19:29Z`; final parity/accumulator log capture ended `2026-12-20T22:25:22Z` (`~2h 45m` elapsed, well under the `6h` hard stop `2026-12-21T01:40:39Z`).
- **Host reservations (`results/host-reservations.jsonl`, `28` entries):**
  - Total exclusive `flock -x`: `7,598 s` (`126.63 min`), including `3` failed `rc=1` entries (`36 s` total, all rerun cleanly `rc=0`) and the final `32 s` parity/accumulator log capture.
  - GPU-reserved window (entries `1..20`: smoke pilots + 4 FT + 5 Phase-A scratch + 6 Phase-B chunks + CUDA eval passes): `5,819 s` (`96.98 min = 1.62 GPU-hr`, budget `3.00 GPU-hr`), which includes one `13 s` `rc=1` failed eval run (`rc=0` only: `5,806 s` = `96.77 min`).
- **Disk usage:** `../vex-nnue-work/direction-study/` = `35G` (`100 GB` cap).
- **Checksums:**
  - `v3-reserved-sets/SHA256SUMS`: 4/4 `V3-*` files.
  - `results/SHA256SUMS`: `117` entries covering all committed eval JSONs (including `ob8-buckets-and-material-probe.json`), paired statistics, engine summaries, bench detail logs, `parity-accum-check.txt`, `diag-tests.log`, `host-reservations.jsonl`, `prep-r3.log`, `sensitivity-masks.json`, training `.bf` sums, exported `.nnue` sums, and `accepted-*.json` records.
  - Key external artifacts: `diag-raw.jar` (`1505f661d3ae7af0172c1222f19e5aeedfc6dc9fb268432e153646ff8d76f0bf`), `frozen-eval.jar` (`400df79efaaf431d0966a2042389b841b55d70d3d1a00e904789bed313876725`), Stockfish 18 (`65c1e4dade6102e4f8219be7d24181d25e7e1b6f039a20b3ae49488623ba61e5`).
  - Exported `VNUE v1` networks preserved under `../vex-nnue-work/direction-study/networks/` (full SHA-256 list in `results/exported-nnue-sha256sums.txt`), including `s512_base.nnue` (`177ec9ae48d2...`), `s512_cap5.nnue` (`32ba0d7eb870...`), `s0a.nnue` (`ec83606e04d6...`), `s0b.nnue` (`29c77286ffb8...`), `s_tm1.nnue` (`d472cbae70d5...`), `s_cap5.nnue` (`0e37fdea2f17...`), and `s_bce.nnue` (`2bfecc1a2957...`).
  - Offline-only checkpoints preserved under `../vex-nnue-work/direction-study/runs/`: `s_screlu/s_screlu-40/quantised.bin` (`0ca155847b2c9c9b...`), `s_ob8/s_ob8-40/quantised.bin` (`e3ff130e6ce246d0...`).
- **Negative results preserved:** `ft_tm11_soft`, `ft_tm1`, `s_tm1`, `s_bce`, `s512_cap5`, untriggered `S_tm11_soft` and `S1024_base`, and the `s512_base` `#23` outlier are all retained with full checksums and raw JSON evidence.
