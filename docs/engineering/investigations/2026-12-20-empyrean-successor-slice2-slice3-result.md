# Empyrean successor: Slice 2 fine-tuning and Slice 3 offline evaluation (Section 7 stop)

Date: 2026-12-20. Initiative: Synapse (#405), tracked in #546. Plan: `docs/superpowers/plans/2026-12-20-empyrean-successor.md` (revision 2, merged in #549, commit `1bce639f`). Draft PR: #557 (`research/empyrean-successor-s1` against `master`). Companions:

- `docs/engineering/investigations/2026-12-20-empyrean-successor-slice1-audit.md` (Slice 0 freeze and Slice 1 audit)
- `docs/engineering/investigations/2026-12-20-empyrean-successor-slice2-methodology.md` (pre-GPU methodological decisions and independent review resolutions)
- `docs/engineering/investigations/2026-12-20-empyrean-successor-data/slice2-slice3-results/` (non-FEN reports, checksums, run metadata, calibration logs, eval JSONs, paired statistics, and host reservation log)

## Summary and decision

All three isolated Slice 2 enrichment arms (`TM`, `TU`, `TE`) were trained from Empyrean I's final checkpoint (`vex1-40`, including optimizer state) with identical record count (`R = 253,793,432`), identical global exclusion filter (`1,059,248` canonical keys), identical schedule (`N = 8` superbatches, `6,104` batches of `16,384`, `ConstantLR(1e-5)`), and matched continued-training controls (`C1`, `C1b`). All six arms (`E1`, `C1`, `C1b`, `TM`, `TU`, `TE`) were evaluated offline against the frozen Slice 1 validation sets (`networkScore` only, never `classicalOwns`).

**Decision (Plan Section 7 stopping condition triggered): STOP before Slice 4. Retain Empyrean I (`490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748`) unchanged. Do not advance any Slice 2 candidate, do not run `TC`, `S1`, `S0`, Slice 4 engine evaluations, or Slice 5 matches, and do not try further mixtures under revision 2.**

Under the preregistered Slice 3 rule ("not worse on V-general and improves at least one targeted measure (V-endgame or V-mates) beyond the noise band without making V-defence worse beyond it"):

- **`TM` (mating-pattern enrichment, `fM = 11.24%` `mate_only`): FAIL.** Raised `V-mates` attacker `>0` from `0.194` to `0.349` (`+15.5 pp`, McNemar `p = 4.760e-43`), turned bare-king edge Spearman rho positive (`KRK -0.0619 -> +0.2489`, `KBBK -0.2204 -> +0.1818`, `KBNK -0.0248 -> +0.3805`), and moved the `mates-60` cut node from `+278` to `+158` cp (below Classical's `+194`). However, `V-general` loss failed non-inferiority by **`+9.15%`** raw400 (`+7.07%` calibrated), `V-endgame` `acc_100cp` fell **`-3.82 pp`** (`-348/9,100`, `p = 1.979e-30`), and `V-defence` `tb_draw` collapsed (`<=100 cp`: `0.4167 -> 0.0806`, `mean|cp|`: `165.0 -> 405.9`, `>=400 cp`: `6.25% -> 43.89%`). Teaching flat high-magnitude mate targets at 11.24% prevalence caused the network to score drawn material imbalances as decisive wins/losses.
- **`TU` (tactically unstable enrichment, `fU = 29.51%` natural `HU`): FAIL.** Raised `V-mates` attacker `>0` (`0.194 -> 0.271`, `p = 5.078e-19`), raised `V-defence` `tactical_refutation >0` (`0.1883 -> 0.2917`, `p = 1.650e-15`), and moved the `src-3` cut node from `-50` to `-187` cp (toward Classical's `-347`). However, `V-general` loss failed non-inferiority by **`+8.38%`** raw400 (`+6.73%` calibrated), `V-endgame` `d>l` AUC dropped (`0.9370 -> 0.9184`, `KQK` `1.0000 -> 0.9492`), and high-advantage H3 scale ratios compressed further (`1000..2000`: `0.8717 -> 0.6911`, `2000..4000`: `0.8171 -> 0.6059`).
- **`TE` (pure CC0 `<=7`-man reweighting, realized `fE = 3.1250%`, Syzygy training deferred): FAIL.** Passed `V-general` non-inferiority (`+0.26%` raw400, `+0.19%` calibrated; `float_int_cp_mae` rose `6.14 -> 8.30 cp`). On `V-endgame`, ranking AUCs edged up slightly beyond the `C1` to `C1b` noise band (`w>d`: `+0.0026`, 95% CI `[+0.0019, +0.0034]`; `d>l`: `+0.0030`, `[+0.0020, +0.0039]`; `w>l`: `+0.0009`, `[+0.0007, +0.0012]`), and `KPK` accuracy rose (`+15`, `p = 7.286e-4`). However, overall `V-endgame` `acc_100cp` fell (`0.7632 -> 0.7604`, `-25/9,100` = `-0.27 pp`, `p = 0.1388`), driven by a large drop in non-deficit `KRKN` (`-36`, `p = 3.184e-6`), On `V-mates`, attacker `>0` fell (`0.194 -> 0.186`, `-8`, `p = 0.007812`) while defender `<0` rose (`0.241 -> 0.254`, `+13`, `p = 9.766e-4`). **`V-defence` regressed beyond the `C1` to `C1b` noise band** on both `tb_draw` (`<=100 cp`: `0.4167 -> 0.4000`, `-12`, `p = 0.08843`; paired `mean|cp|`: **`+4.16 cp`**, SE `0.79`, 95% CI `[+2.60, +5.71]`, vs `C1b - C1 = -0.87 cp`, SE `0.07`) and `tactical_refutation` (`>0`: `0.1883 -> 0.1800`, `-5`, `p = 0.1250`, vs `C1b - C1 = 0`).

Because the preregistered Slice 3 gate rejects `TM`, `TU`, and `TE`, Section 7 requires stopping and reporting the null result without trying further mixtures.

## 1. Slice 2 data preparation and experimental controls

All five Slice 2 training files were built by `slice2_tools/src/bin/prep_slice2.rs` (`cargo test --release --offline`: 3/3 passed) under exclusive `VEX_LOCK` (`2026-12-20T13:42:41Z` to `2026-12-20T13:51:44Z`, exit 0). Full log: `slice2-slice3-results/prep-log.txt`.

- Global exclusion file (stored locally outside Git because it includes hashes of `recovered_114`): `slice2-exclusion-canon.u64`, `1,059,248` unique canonical keys (`8,473,984` bytes), covering `holdout.bf`, `yardstick_41045`, `tools_endgame_20`, `recovered_114`, `v-endgame.jsonl`, `v-mates.jsonl`, `v-defence.jsonl`, `5,800` puzzle `b0..b3` 1-ply line neighbors, and all spent sets (`mates_registered_1070`, `mates_1001_1500`, `mates_1501_3000`, `mates_new_clean_1499`, `simple_mates_20261218`, `simple_mates_20261219`, `mate_2_3_50`, `wac_20`, `bench_endgame_63`, `draw_failures_3`). `parity_2000` is not excluded.
- Post-build `verify-bf` asserted `records = 253,793,432` and `excl_hits = 0` for all five files.

| File | SHA-256 (prefix..suffix) | Composition | `<=7`-man count (share) | `|cp| >= 3200` count (share) |
|---|---|---|---:|---:|
| `base/train.bf` | `c4f3daf0..5435b` | Cleaned Empyrean I `train.bf` (`127` dropped by exclusions) | `12,899,541` (`5.0827%`) | `3,500,315` (`1.3792%`) |
| `c1b/train.bf` | `fa247e79..cbf54` | ChaCha8 seed `20261221` permutation of exact `base/train.bf` | `12,899,541` (`5.0827%`) | `3,500,315` (`1.3792%`) |
| `tm/train.bf` | `08960a9d..22056` | `225,267,987` base + `28,525,445` `mate_only` (`11.2396%`, 0 cap/check/promo; pool avail `31,937,153`; cp `3200..4000`) | `23,276,384` (`9.1714%`) | `31,632,619` (`12.4639%`) |
| `tu/train.bf` | `5d84aede..fd42f` | `178,891,342` base + `74,902,090` `HU` (`29.5130%`: `56,970,396` cap, `17,458,349` check, `473,345` promo, 0 mate; pool avail `106,893,388`) | `12,022,347` (`4.7371%`) | `3,516,733` (`1.3857%`) |
| `te/train.bf` | `d18f3cf4..80714` | Zero-overshoot fixed-point CC0 `<=7`-man lift (`7,931,134` extra draws, `fE = 3.1250%`, `p_base = 0.968750`, no Syzygy rows) | `20,427,740` (`8.0490%`) | `4,570,288` (`1.8008%`) |

Realized `TE` class shares (`slice2-slice3-results/te-report.tsv`) hit every deficit class's `wdl-selfplay` target within `1e-6` (`minor_only_le7`: `0.027879` vs `0.027880`; `other_le5`: `0.005361` vs `0.005360`) except capped `KQK` (`9.995x`, `1,969` rows vs `0.0050%` target) and zero-supply `KBK`/`KNK`/`KK` (`0` rows). Key repeat ratios: `KRK 11.335x`, `KQK 9.995x`, `KPPK 9.310x`, `KPK 8.539x`, `minor_only_le7 2.249x`, `KRKB 2.041x`, `pawn_2plus_le7 1.651x`, `KPvKP 1.610x`, `other_6_7 1.386x`, `other_le5 1.059x`; non-deficit classes scaled uniformly to `0.968x` to `0.969x` (`KBNK`, `KBBK`, `KNNK`, `KRKN`, `KRPKR`, `KRKP`, `KQKR`, `bare_king_pawnless_other`).

## 2. Training runs, integrity checks, and resource costs

All five runs used `slice2_tools/src/bin/train_ft.rs` wrapped by `slice2_tools/run_ft.py`, loading `../vex-nnue-work/runs/candidate/vex1-40` (weights + `optimiser_state`), `ConstantLR(1e-5)`, `N = 8` superbatches (`48,832` batches, `800,063,488` presentations = `3.15` passes over `R`), `save_rate = 1`, each under its own exclusive `VEX_LOCK`. `run_ft.py` verified finite losses, complete batch logs, exact raw-to-quantised export matching, and unchanged input `train.bf` SHA-256.

| Arm | Reservation UTC | Train s | Loss sb1 -> sb8 | `raw.bin` SHA-256 | `quantised.bin` SHA-256 | Exported `.nnue` SHA-256 | Scale | Calib err (`200k`) |
|---|---|---:|---|---|---|---:|---:|---:|
| `E1` | (baseline) | 0 | n/a | `a9956036..` (recovery) | `vex1-40` | `f2dc06ba..` (bundle `490f8216..`) | `444` | `17,614` |
| `C1` | `13:51:58Z`–`13:55:28Z` | `200` | `0.007174 -> 0.007168` | `fe3872b7..` | `74bbe1b8..` | `34c7ea7e..` | `445` | `17,614` |
| `C1b` | `13:55:41Z`–`13:59:05Z` | `194` | `0.007175 -> 0.007169` | `71a6addc..` | `29de92f9..` | `03d9008e..` | `443` | `17,612` |
| `TM` | `13:59:05Z`–`14:01:59Z` | `164` | `0.011111 -> 0.010587` | `8412c726..` | `e90ef829..` | `d8070aaa..` | `398` | `19,351` |
| `TU` | `14:01:59Z`–`14:05:25Z` | `196` | `0.011371 -> 0.010808` | `d1f8f8ef..` | `19de1c55..` | `f9de2d1f..` | `463` | `18,952` |
| `TE` | `14:05:25Z`–`14:08:18Z` | `164` | `0.007682 -> 0.007662` | `3471e374..` | `a0d35669..` | `f41719f2..` | `444` | `17,673` |

Note on `e1.nnue`: `f2dc06ba..` is `convert.py` run on `vex1-40/quantised.bin` with label `e1` and `scale = 444`; the immutable bundled release file stays `490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748` untouched. Full SHA-256 digests are in `slice2-slice3-results/runs/*/accepted.json` and `slice2-slice3-results/candidate-nnue-sha256sums.txt`. Classical K remained fixed at `0.736` (error `31,684`) across all six calibrations on the same `200,000` holdout rows.

Resource budget accounting:
- Training runs used: **5 of 10** budget.
- GPU reservation wall time (pilot dry run `4 s` + `C1..TE` `210 + 204 + 174 + 206 + 173 = 967 s` + Slice 3 cal/convert/eval `99 s`): **`1,070 s` (`17.83 min`, `0.30 GPU-hr`) of `3.0 GPU-hr` budget**. Pure training runtime: `918 s` (`15.30 min`).
- New disk usage under `../vex-nnue-work/successor/`: **`46,924,627,582` bytes (`46.9 GB` decimal / `43.7 GiB` binary) of `150 GB` budget** (`slice0`: `6.0M`, `slice1`: `3.8G`, `slice2`: `38G`, `slice3`: `202M`, `data`: `1.8G`). External candidate files and training files stay outside Git.
- Every heavy data prep, GPU fine-tune, and GPU evaluation held exclusive `VEX_LOCK` (`slice2-slice3-results/host-reservations.jsonl`, 9 entries, all exit 0). No engine match or throughput interference occurred.

## 3. Slice 3 offline evaluation results (`networkScore` only)

Evaluation scripts: `eval_slice3.py`, `eval_h5_cut_nodes.py`, and `eval_slice3_paired.py` (exact two-sided McNemar tests and paired bootstrap 95% CIs, `B = 400`, seed `20261220`). Sensitivity masks (`slice2-slice3-results/sensitivity-summary.json`) were computed from the union of `26,096,849` unique canonical `<=7`-man keys across the actual built `base`, `tm`, `tu`, and `te` files (`v_endgame`: `d8_dirty = 1,169`, `1ply_dirty = 2,941`; `v_defence`: `d8_dirty = 15`, `1ply_dirty = 168`).

### 3.1 `V-general` (`holdout.bf`, `n = 1,000,000`)

Non-inferiority ceiling (`C1` loss plus `max(|C1 - C1b|, 1% * C1)`): **`0.007304`** (`raw400`) and **`0.007429`** (`cal`).

| Arm | Scale | `float_loss` | `raw400` loss (delta vs `C1`) | `cal` loss (delta vs `C1`) | `ece10_raw400` | `ece10_cal` | `corr_cal` | `float_int_cp_mae` | Gate |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `E1` | `444` | `0.007215` | `0.007232` (`+0.00%`) | `0.007354` (`-0.01%`) | `0.007064` | `0.012613` | `0.8164` | `5.78` | baseline |
| `C1` | `445` | `0.007213` | `0.007232` (ref) | `0.007355` (ref) | `0.006882` | `0.012620` | `0.8165` | `6.14` | control |
| `C1b` | `443` | `0.007213` | `0.007232` (`+0.00%`) | `0.007345` (`-0.14%`) | `0.006869` | `0.012257` | `0.8165` | `6.05` | noise |
| `TM` | `398` | `0.007893` | **`0.007894` (`+9.15%`)** | **`0.007875` (`+7.07%`)** | `0.011807` | `0.011098` | `0.8132` | `5.58` | **FAIL** |
| `TU` | `463` | `0.007838` | **`0.007838` (`+8.38%`)** | **`0.007850` (`+6.73%`)** | `0.012668` | `0.014222` | `0.8069` | `5.27` | **FAIL** |
| `TE` | `444` | `0.007218` | `0.007251` (`+0.26%`) | `0.007369` (`+0.19%`) | `0.007283` | `0.012368` | `0.8163` | `8.30` | PASS |

`C1` and `C1b` match `E1` closely and confirm `ConstantLR(1e-5)` for `N = 8` superbatches is stable. `TM` dropped the fitted output scale by `10.4%` (`444 -> 398`) and `TU` raised it by `4.3%` (`444 -> 463`); `TE` kept `444` but increased float-to-int quantization error (`float_int_cp_mae`: `6.14 -> 8.30` cp). Note that `ece10_cal` is roughly 2x `ece10_raw400` for `E1`/`C1`/`C1b`/`TE` because `calibrate.py` fits `scale` under the base-10 logistic while `eval_slice3.py` evaluates `ece10` under `train.rs`'s base-`e` `sigmoid(cp/400)` (documented in `slice2-methodology.md` section 2).

### 3.2 `V-endgame` (`v-endgame.jsonl`, `n = 9,100`, 14 classes x 650, calibrated scale)

| Arm | Overall `acc_100cp` | McNemar vs `C1` (`p`) | `auc_w_gt_d` | `auc_d_gt_l` | `auc_w_gt_l` | `d8_clean` `acc` (`n=7,931`) | `1ply_clean` `acc` (`n=6,159`) |
|---|---:|---|---:|---:|---:|---:|---:|
| `E1` | `0.7604` | n/a | `0.9114` | `0.9371` | `0.9899` | `0.7292` | `0.7047` |
| `C1` | `0.7632` | ref | `0.9115` | `0.9370` | `0.9899` | `0.7321` | `0.7073` |
| `C1b` | `0.7635` | `+3` (`0.7283`) | `0.9116` | `0.9370` | `0.9899` | `0.7326` | `0.7077` |
| `TM` | `0.7249` | **`-348` (`1.979e-30`)** | `0.9143` | `0.9342` | `0.9938` | `0.6897` | `0.6561` |
| `TU` | `0.7658` | `+24` (`0.3007`) | `0.9092` | `0.9184` | `0.9868` | `0.7386` | `0.7146` |
| `TE` | `0.7604` | `-25` (`0.1388`) | `0.9141` | `0.9399` | `0.9909` | `0.7290` | `0.7011` |

`TE` vs `E1` McNemar on `acc_100cp`: `e1_only = 141`, `te_only = 141`, `diff = 0`, `p = 1.000`.

Paired bootstrap 95% CIs on `V-endgame` AUC differences (`B = 400`, seed `20261220`):
- `TE - C1`: `w>d = +0.0026 [+0.0019, +0.0034]`, `d>l = +0.0030 [+0.0020, +0.0039]`, `w>l = +0.0009 [+0.0007, +0.0012]`.
- `C1b - C1` noise: `w>d = +0.0000 [-0.0000, +0.0001]`, `d>l = +0.0000 [-0.0000, +0.0001]`, `w>l = +0.0000 [-0.0000, +0.0000]`.

Per-class `V-endgame` `acc_100cp` (selected classes showing material change) and `TE vs C1` McNemar:

| Class | `E1` | `C1` | `C1b` | `TM` | `TU` | `TE` | `TE - C1` (McNemar `p`) |
|---|---:|---:|---:|---:|---:|---:|---|
| `KPK` | `0.8554` | `0.8569` | `0.8569` | `0.8400` | `0.8585` | **`0.8800`** | `+15` (`7.286e-4`) |
| `KPvKP` | `0.7062` | `0.7092` | `0.7062` | `0.7277` | `0.7015` | `0.7246` | `+10` (`0.09874`) |
| `KQK` | `1.0000` | `1.0000` | `1.0000` | `1.0000` | `0.9492` | `1.0000` | `0` (`1.0`) |
| `KBBK` | `0.4862` | `0.4846` | `0.4846` | `0.4631` | `0.5538` | `0.4769` | `-5` (`0.06250`) |
| `KRKB` | `0.6154` | `0.6246` | `0.6292` | `0.3523` | `0.6554` | `0.6077` | `-11` (`0.1608`) |
| `KRKN` | `0.4938` | `0.5169` | `0.5138` | `0.3138` | `0.5015` | **`0.4615`** | `-36` (`3.184e-6`) |
| `KRPKR` | `0.6369` | `0.6385` | `0.6400` | `0.6323` | `0.6369` | `0.6323` | `-4` (not listed) |
| `KRKP` | `0.8262` | `0.8323` | `0.8338` | `0.8308` | `0.8231` | `0.8385` | `+4` (not listed) |

Mean calibrated score separation (`win / draw / loss`) explains why `TE`'s AUC rose while `acc_100cp` fell: `C1` `481.0 / -36.8 / -521.8`, `TE` `502.7 / -42.6 / -555.3`, `TM` `761.9 / -83.8 / -865.6`, `TU` `437.6 / -20.1 / -403.8`. In `KRKN` (non-deficit, scaled `0.969x` in `TE`), `TE` widened score magnitude (`184.7 / -21.7 / -185.3` to `198.9 / -30.4 / -213.7`), pushing drawn positions past the `±100 cp` threshold. On `d8_clean_cal` and `clean_1ply_cal`, `TE` showed the same pattern (`acc` below `C1`/`C1b`, `w>d`/`d>l` AUC `+0.0028` to `+0.0034` and `w>l` AUC `+0.0011` to `+0.0013` above `C1`).

Bare-king defender-king center-distance Spearman rho (attacker to move, winning rows):

| Class (`n`) | `E1` | `C1` | `C1b` | `TM` | `TU` | `TE` |
|---|---:|---:|---:|---:|---:|---:|
| `KQK` (`325`) | `-0.2804` | `-0.2789` | `-0.2782` | `-0.1248` | `-0.2579` | `-0.2563` |
| `KRK` (`325`) | `-0.0536` | `-0.0619` | `-0.0603` | **`+0.2489`** | `-0.1217` | `-0.0859` |
| `KBBK` (`161`) | `-0.2178` | `-0.2204` | `-0.2194` | **`+0.1818`** | `-0.2453` | `-0.2427` |
| `KBNK` (`325`) | `-0.0112` | `-0.0248` | `-0.0249` | **`+0.3805`** | `-0.0080` | `+0.0124` |

Only `TM` created a meaningful edge-driving gradient on bare-king endings (because `mate_only` supplies hundreds of thousands of `KRK`/`KBBK`/`KBNK`/`KQK` forced mates with distance ordering). Pure CC0 `<=7`-man reweighting (`TE`) did not create that gradient. (Note: `eval_slice3.py`'s `spearman()` uses `np.argsort(np.argsort(x))` without average-rank tie handling over the 7 discrete distance values `1..7`; exact average-rank Spearman rho shifts values by `-0.0129` to `+0.0229`, leaving the conclusion unchanged: e.g., `KQK` `C1 -0.2683 / TM -0.1158`, `KRK` `C1 -0.0719 / TM +0.2453`, `KBBK` `C1 -0.2181 / TM +0.2047`, `KBNK` `C1 -0.0128 / TM +0.3952`.)

### 3.3 `V-mates` (`v-mates.jsonl`, attacker `n = 1,000` and defender `n = 1,000` never pooled)

Because `0/1,000` attackers are ahead in material (`860` down, `140` equal), both attacker signed `+cp` and defender signed `-cp` are negative in `E1`/`C1`/`C1b` (the network trusts material over tactics). Positive defender signed `-cp` means raw eval `< 0` (correctly seeing the mate threat).

| Arm | Att `mean` / `med` cp | Att `>0` (McNemar vs `C1`) | Att `>200` / `>400` | Att `M2` / `M3` / `M4` / `M5` / `M6+` `>0` | Def `mean` / `med` cp | Def `<0` (McNemar vs `C1`) |
|---|---|---|---|---|---|---|
| `E1` | `-276.9` / `-237.5` | `0.201` (n/a) | `0.036` / `0.004` | `0.252 / 0.160 / 0.228 / 0.1692 / 0.1429` | `-261.9` / `-234.5` | `0.243` (n/a) |
| `C1` | `-280.5` / `-238.0` | `0.194` (ref) | `0.036` / `0.003` | `0.248 / 0.152 / 0.216 / 0.1642 / 0.1429` | `-259.9` / `-231.0` | `0.241` (ref) |
| `C1b` | `-279.3` / `-238.0` | `0.193` (`-1`, `1.000`) | `0.035` / `0.003` | `0.248 / 0.152 / 0.212 / 0.1642 / 0.1429` | `-258.9` / `-229.5` | `0.243` (`+2`, `0.500`) |
| `TM` | `-140.9` / `-121.5` | **`0.349`** (`+155`, `4.760e-43`) | `0.132` / `0.044` | `0.368 / 0.284 / 0.348 / 0.3930 / 0.4082` | `-231.2` / `-206.0` | **`0.288`** (`+47`, `6.083e-8`) |
| `TU` | `-178.8` / `-161.5` | **`0.271`** (`+77`, `5.078e-19`) | `0.041` / `0.008` | `0.296 / 0.220 / 0.292 / 0.2687 / 0.3061` | `-234.4` / `-199.5` | `0.239` (`-2`, `0.9022`) |
| `TE` | `-285.8` / `-247.5` | `0.186` (`-8`, `7.812e-3`) | `0.033` / `0.003` | `0.240 / 0.140 / 0.208 / 0.1592 / 0.1429` | `-254.3` / `-229.5` | **`0.254`** (`+13`, `9.766e-4`) |

Exact `M5` (`n = 201`) and `M6+` (`n = 49`) are split out; `M6+` improved similarly to `M5` under `TM` (`0.3930` and `0.4082`) and `TU` (`0.2687` and `0.3061`). Full defender tag splits (`tag_mateIn2..5`) are in `slice2-slice3-results/eval/*.json`.

### 3.4 `V-defence` (`v-defence.jsonl`, `tb_draw` `n = 720` and `tactical_refutation` `n = 600` never pooled)

On `tb_draw`, lower `|cp|` and higher `<=100 cp` are better. On `tactical_refutation` (refuter to move, winning despite being down material in `492/600` rows), higher `>0` and higher signed cp are better.

| Arm | `tb_draw` `<=100` (vs `C1`, `p`) | `tb_draw` `mean|cp|` / `>=400` | `tb_d8_clean` `<=100` / `mean|cp|` (`n=705`) | `tac_ref >0` (vs `C1`, `p`) | `tac_ref` `med` (`check` / `cap_only` `>0`) |
|---|---|---|---:|---|---|
| `E1` | `0.4139` (n/a) | `165.4` / `0.0653` | `0.4071` / `167.5` | `0.1967` (n/a) | `-168.0` (`0.3443` / `0.1590`) |
| `C1` | `0.4167` (ref) | `165.0` / `0.0625` | `0.4099` / `166.9` | `0.1883` (ref) | `-167.0` (`0.3279` / `0.1527`) |
| `C1b` | `0.4139` (`-2`, `0.625`) | `164.1` / `0.0625` | `0.4071` / `166.1` | `0.1883` (`0`, `1.000`) | `-167.5` (`0.3197` / `0.1548`) |
| `TM` | **`0.0806`** (`-242`, `2.488e-65`) | **`405.9` / `0.4389`** | `0.0794` / `410.0` | `0.2617` (`+44`, `3.708e-11`) | `-134.0` (`0.4426` / `0.2155`) |
| `TU` | `0.4264` (`+7`, `0.576`) | `153.1` / `0.0431` | `0.4241` / `154.7` | `0.2917` (`+62`, `1.650e-15`) | `-95.5` (`0.3689` / `0.2720`) |
| `TE` | **`0.4000`** (`-12`, `0.08843`) | **`169.1` / `0.0681`** | `0.3943` / `171.2` | `0.1800` (`-5`, `0.125`) | `-176.5` (`0.3115` / `0.1464`) |

Paired continuous `tb_draw` `|cp|` difference (`eval_slice3_paired.py`): **`TE - C1 = +4.16 cp` (SE `0.79`, 95% CI `[+2.60, +5.71]`)**, vs `C1b - C1 = -0.87 cp` (SE `0.07`).

Subgroup breakdown for `tb_draw` (`<=100 cp` / `mean|cp|`):
- `KBPK_wrong_color` (`n = 106`): `C1` `0.2925 / 171.7`, `TM` `0.0000 / 429.6`, `TU` `0.3585 / 165.5`, `TE` `0.3396 / 168.8`.
- `KBPK_right_color` (`n = 14`): `C1` `0.0714 / 458.0`, `TM` `0.0000 / 795.9`, `TU` `0.1429 / 390.6`, `TE` `0.0714 / 455.7`.
- `KQKP_7th_rank` (`n = 116`): `C1` `0.4138 / 163.3`, `TM` `0.0000 / 595.1`, `TU` `0.4741 / 126.6`, `TE` `0.3707 / 171.3`.
- `KQKP_2nd_rank` (`n = 4`): `C1` `0.0000 / 942.2`, `TM` `0.0000 / 1523.8`, `TU` `0.0000 / 374.0`, `TE` `0.0000 / 994.2`.
- `KBBK_same_draw` (`n = 120`): `C1` `0.1000 / 287.7`, `TM` `0.0000 / 635.4`, `TU` `0.1833 / 249.1`, `TE` `0.0917 / 290.9`.
- `KRKN_draw` (`n = 120`): `C1` `0.4250 / 133.0`, `TM` `0.0917 / 260.8`, `TU` `0.3833 / 140.1`, `TE` `0.3250 / 147.4`.
- `KRKB_draw` (`n = 120`): `C1` `0.6083 / 96.5`, `TM` `0.2333 / 192.9`, `TU` `0.6250 / 103.3`, `TE` `0.5917 / 98.8`.
- `KNNK_draw` (`n = 120`): `C1` `0.7000 / 78.2`, `TM` `0.1583 / 247.8`, `TU` `0.5750 / 99.3`, `TE` `0.7250 / 76.6`.

### 3.5 H3 scale study (first `200,000` holdout rows vs Classical, median `|net| / |Classical|`)

| Advantage band (`n`) | `E1` | `C1` | `C1b` | `TM` | `TU` | `TE` |
|---|---:|---:|---:|---:|---:|---:|
| `100..300` (`61,942`) | `1.1076` | `1.1081` | `1.1043` | `1.0410` | `1.0829` | `1.1040` |
| `300..600` (`17,237`) | `1.1691` | `1.1678` | `1.1641` | `1.1164` | `1.0370` | `1.1674` |
| `600..1000` (`5,237`) | `1.0413` | `1.0416` | `1.0375` | `1.0045` | `0.8607` | `1.0438` |
| `1000..2000` (`1,174`) | `0.8684` | `0.8717` | `0.8682` | `0.7960` | **`0.6911`** | `0.8685` |
| `2000..4000` (`77`) | `0.8113` | `0.8171` | `0.8137` | `0.7048` | **`0.6059`** | `0.8162` |

Neither `TM` nor `TU` fixed high-advantage compression relative to Classical; both compressed `1000..4000` cp bands further. (The `4000+` band had 0 rows in the first `200,000` holdout positions.)

### 3.6 H5 diagnostic cut nodes (static `networkScore`, never used for acceptance)

| Cut node (Classical ref) | `E1` | `C1` | `C1b` | `TM` | `TU` | `TE` |
|---|---:|---:|---:|---:|---:|---:|
| `mates-60_after_c3c4` (`+194`) | `+255` | `+278` | `+276` | **`+158`** | `+318` | `+278` |
| `src-3_after_d8b7` (`-347`) | `-32` | `-50` | `-45` | `-28` | **`-187`** | `-60` |
| `mates-438_after_e5c7` (`-2827`) | `-1190` | `-1232` | `-1225` | `-1390` | `-701` | `-1212` |
| `mates-438_after_g7g8q` (`-3834`) | `-1108` | `-1139` | `-1135` | `-1312` | `-543` | `-1107` |
| `mates-438_after_g7g8r` (`-3237`) | `-1363` | `-1412` | `-1403` | `-1488` | `-870` | `-1439` |

`E1` reproduces every raw static evaluation from `2026-12-19-empyrean-1-rfp-trace.md` exactly (`+255`, `-32` at iteration 3, `-1190`, `-1108`, `-1363`; iterations 4 to 6 in `src-3` logged `-64` during search). No single arm moved both `mates-60` and `src-3` in the right direction: `TM` moved `mates-60` below Classical (`+158` vs `+194`) while worsening `src-3` (`-28`), whereas `TU` moved `src-3` sharply toward Classical (`-187` vs `-347`) while worsening `mates-60` (`+318`) and flattening `mates-438` (`-701 / -543 / -870`). That dissociation argues against a single missing-data cause across these failures, though it does not by itself rule out narrower data interventions (such as lower-weight mate targets balanced with draws).

### 3.7 Redacted diagnostic on local `recovered_114` Syzygy-49 subset (zero FENs printed)

All 49 Syzygy-verified positions were excluded from all Slice 2 training files; `72/114` of the full collection overlapped Empyrean I's original `train.bf`, so these scores are strictly diagnostic and not generalization evidence.

| Arm | `acc_100cp` | `auc_w_gt_d` | `auc_d_gt_l` | `auc_w_gt_l` | `mean_win / draw / loss` |
|---|---:|---:|---:|---:|---|
| `E1` | `0.8776` | `1.0000` | `0.8889` | `1.0000` | `429.1 / -158.2 / -410.0` |
| `C1` | `0.8776` | `1.0000` | `0.8889` | `1.0000` | `435.1 / -151.3 / -406.0` |
| `C1b` | `0.8776` | `1.0000` | `0.8889` | `1.0000` | `433.0 / -150.6 / -403.0` |
| `TM` | `0.8571` | `1.0000` | `0.7778` | `1.0000` | `685.0 / -325.1 / -525.0` |
| `TU` | `0.8571` | `0.9886` | `1.0000` | `1.0000` | `419.6 / -112.6 / -361.0` |
| `TE` | `0.8776` | `1.0000` | `0.8889` | `1.0000` | `427.6 / -151.7 / -385.0` |

## 4. What this rules out and what remains unresolved

Disproven under the tested allocations and setup:
- Restoring `mate_only` at exact source prevalence (`11.24%`) with a `3200..4000 cp` target is **not** free of general harm: it teaches the network to amplify material imbalances into mate-like scores, ruining `V-general` (`+9.15%`) and collapsing `V-defence` tablebase draws (`41.7% -> 8.1%`).
- Restoring natural `HU` at exact source prevalence (`29.51%`) is **not** free of general harm: it degrades `V-general` (`+8.38%`), breaks `KQK` draw-free accuracy (`1.000 -> 0.949`), and compresses large-advantage bands further (`0.817 -> 0.606`).
- Pure CC0 `<=7`-man reweighting to `wdl-selfplay` shares (`fE = 3.125%`, no Syzygy rows) marginally improves `V-endgame` ordering AUC (`+0.0026 / +0.0030`) and `KPK` (`+15`), **but** does not fix bare-king edge gradients, hurts non-deficit `KRKN` (`-36`), worsens `V-mates` attacker sign (`-8`), and pushes `V-defence` tablebase draws outward (`+4.16 cp`, 95% CI `[+2.60, +5.71]`).

Unresolved or deferred (requiring a new plan revision and owner approval if pursued):
- **Syzygy-labelled training rows**: deferred out of `TE` due to flat `+1600/0/-1600` lack of gradient and the third-party `jshriver/syzygy` HF mirror's `license: odbl` tag (despite Ronald de Man's `syzygy1/tb` public-domain/no-copyright statement and `290/290` matching embedded checksums).
- **`pick9.py` / `stage1.csv`**: absent on disk; archived FENs survive and did not affect Slice 1 validation independence.
- **Unexplored alternatives (out of scope under revision 2, listed solely as options for a future revision)**:
  1. Keep Empyrean I and pivot effort away from data-only fine-tuning toward architecture/output-bucket or search/tablebase integration (#524).
  2. Authorize a revision 3 experiment testing a much lower `fM` (for example `0.5%` to `2%`) or from-scratch training (`S1` vs `S0`) rather than fine-tuning, and/or splitting `HU` into `capture_seq` alone (which Slice 1 found *more* stable than `kept`: `30.1` vs `40.6` cp) versus noisy `in_check_cp` (`86.4` cp) and `promo_seq` (`200.6` cp).
  3. Investigate a `TE` variant that only adds unique/Syzygy-verified or `KPK`/`KPPK` examples with distance-to-mate/edge shaping rather than repeating `minor_only_le7` while scaling down `KRKN`.

## 5. Artifacts kept locally (not deleted)

External data remains intact at `/home/coeusyk/projects/vex-nnue-work/successor/` (`46.9 GB` decimal / `43.7 GiB` binary) pending owner instruction on cleanup or retention. No weights or checkpoints were committed, published, or uploaded.
