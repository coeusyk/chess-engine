# VNUE v2 output head Stage A: offline comparison at H=256

Date: 2026-12-21.
Plan: `docs/superpowers/plans/2026-12-21-vnue-v2-output-head.md`, revision 2 (merged through PR #565, `0785271dee62af4ff3369b929c11da0f8342f84f`).
Protocol committed before training: `docs/engineering/investigations/2026-12-21-vnue-v2-output-head-data/protocol.md` (commit `37c0513d`).
Data and scripts: `docs/engineering/investigations/2026-12-21-vnue-v2-output-head-data/`.
Tracking: #563 (under #405).

## Summary

Stage A compared all four output heads at H=256 (`{CReLU, SCReLU} x {1 output, 8 material-count buckets}`) across two registered seed and dataset pairs (`20261222` on `slice2/base/train.bf`, `20261223` on `slice2/c1b/train.bf`) with all other architecture and training settings held fixed.

Under the frozen Task 3 selection rule committed at `37c0513d`:

- **Selected head:** `screlu_ob8` (SCReLU activation with 8 material-count output buckets).
- **Responsible clause:** **Rule 1**: `screlu_ob8` passes all four gates and `d(screlu_ob8) <= min(d(screlu_ob1), d(crelu_ob8)) - 1.0`. Specifically, `d(screlu_ob8) = -4.092` points, which is `1.383` points below `screlu_ob1` (`-2.709` points) and `2.303` points below `crelu_ob8` (`-1.790` points).
- **Named seed (for possible Stage B engine qualification):** `s_screlu_ob8` (`seed 20261222`, `slice2/base/train.bf`), which has the lower `holdout.bf` raw400 MSE within the `screlu_ob8` cell (`0.00694730` vs `0.00695113`).
- **Interaction between SCReLU and material bucketing:** `d(both) - d(SCReLU) - d(buckets) = -4.092 - (-2.709) - (-1.790) = +0.406` points (sub-additive overlap). That overlap exceeds the largest seed spread observed on `holdout.bf` (`0.284` points on `screlu_ob1`, `0.263` on `crelu_ob1`, `0.161` on `crelu_ob8`, `0.053` on `screlu_ob8`). With two seeds per cell, this is a description rather than a significance test.
- **GPU budget used:** `2,054.4 s` (`0.571` GPU hours) of the `1.5` GPU hour cap, including the smoke run and all four full training runs. Zero retries were needed.

**Offline accuracy is not playing strength.** Nothing in Stage A measures Elo, search behavior, node counts, or Java inference speed. Stage B (file format version 2, inference kernels, parity, native cost, tactical and endgame gates, and one match) has not been started, requires separate owner approval, and must wait for the outcome of `s512_base` in #562. As of this report, #562 is still open and has just started Task 4 (native timing and memory) for `e1`, `pad512`, `s512_base`, and `s0a`; `s512_base` has no match outcome yet.

## 1. Frozen Protocol and Validation Sets

`protocol.md`, the trainer change, the corrected `detect_ob8_layout` check, `compare_vnue_v2.py`, its 10 unit tests (`test_selection_rule.py`), and both new validation sets were committed at `37c0513d` before the smoke run and before the first training run.

All registered input pins passed SHA-256 verification before use:

| Input | Pin / SHA-256 |
|---|---|
| `bullet` | `d8a6bee2654fa47c2ac826a5562d72287d703016` (clean working tree) |
| `slice2/base/train.bf` | `c4f3daf0ed21edbe16885c007539d4192e33cca8de12990ed631125be3a5435b` |
| `slice2/c1b/train.bf` | `fa247e795c67c5830358ad6436253f2498b6fdbbf98aec877d2d4aa3185cbf54` |
| `full/holdout.bf` | `10574bb8f10386ebd55767e0002a2b83620396adf864ffc5dd793481fc6b058a` |
| Stockfish 18 | `65c1e4dade6102e4f8219be7d24181d25e7e1b6f039a20b3ae49488623ba61e5` |
| Puzzle parquet shard 0 | `5352e3bff4d6163851c07a0cc922b1ff72875cc6f75d994bdfc3272a37ca9e87` |
| Puzzle parquet shard 1 | `e14fbdbe36691a075d3ee37673111d03d208c17d536b9d52142a8a7e1d7c0715` |
| Puzzle parquet shard 2 | `9fa25137dae8918eeb132c4bb0aaff01b3c5525e6a45f6c06b01fd00a77f10f1` |
| Syzygy 3 to 5 men | All entries matched `syzygy-345/SHA256SUMS` |
| Empyrean I (read-only check) | `490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748` |

New validation sets generated with `cut_vnue_v2_sets.py` (seed `2026122104`, excluded against `slice2-exclusion-canon.u64`, `r3-exclusion-canon.u64`, `r3_extra_excl_canon.u64`, `r2_train_canon.u64`, `r2_tm_canon.u64`, `r2_tu_canon.u64`, and each other):

- `sets/vnue-v2-endgame.jsonl` (9,100 rows: 14 classes x 650, balanced side to move; WDL `2,466` loss, `2,753` draw, `3,881` win; `2,680` excluded candidates skipped): `38aecd897b83fe12eec71dd30f73766f58397503fe4f27c3573aa885fd1351e6`.
- `sets/vnue-v2-general.jsonl` (3,000 non-mate pre-blunder positions from Lichess puzzle game buckets 10 to 13 via `vexnet::mix(FNV-1a(base_game_id)) % 20`; bucket counts `10: 730`, `11: 751`, `12: 784`, `13: 735`; `2,239` quiet, `484` capture, `276` in_check, `1` promotion; mean Stockfish 18 depth `14.75` at 50,000 nodes; `94` excluded and `33` mate/limit skipped): `79a6fa0f04ce6bd9e9ced6bb43aca5ba34e67a78b4989029a6b7336da9d35f40`.

Both new sets took part in selection, so they are not independent confirmation of `screlu_ob8`. `holdout.bf` was previously used for selection in revision 2 and remains labeled R2-exposed.

No positions from `recovered_114` were read, printed, or committed. Only the prebuilt canonical binary exclusion `.u64` files were queried.

## 2. Trainer Change, Smoke Run, and Layout Verification

Changes in `docs/engineering/investigations/2026-12-21-vnue-v2-output-head-data/`:

1. `r3_tools/src/bin/train_r3.rs`: added `use_screlu: bool` to `run_scratch_ob8`, switching `.crelu()` to `.screlu()` on both perspectives when true, and removed the `act == "crelu"` assertion in `main` for `ob == 8`. No other training logic changed. Built into `../vex-nnue-work/vnue-v2/target/release/train_r3` (SHA-256 `73c36960b8faf866ac7df61dae4bf02faae1609c71e33c4a15fc72659606bbf5`), leaving the direction study's binary untouched.
2. `eval_r3.py`: `detect_ob8_layout` now takes `act`, raises `ValueError` when `--console-log` is missing, unreadable, or contains no `eval ` probe lines, and requires `--raw-bin` for `ob == 8`. Added `--layout-check-only` for smoke verification without altering full evaluation output. Verified:
   - Missing `--console-log` on `s_ob8` raised `ValueError`.
   - Empty `--console-log` on `s_ob8` raised `ValueError`.
   - Wrong activation (`--act screlu` on CReLU `s_ob8`) failed with `err_f = 566.7527 cp`.
   - Full `eval_r3.py` on `s_ob8` matched the direction study's `s_ob8.json` byte for byte across lines 1 to 869 preceding `h5_cut_nodes` (`--h5-json` was omitted), including `scale_b10 = 450`, `mse_raw400 = 0.007122`, and `overall_cal.acc_100cp = 0.7597`.
3. Smoke run (`smoke_screlu_ob8`, 1 superbatch, 200 batches, `save_rate = 1`, `screlu`, `ob = 8`, seed `20261222`, `base/train.bf`): completed in `4.0 s` GPU time, final loss `0.014158`, `raw.bin` `803,872` bytes and `quantised.bin` `401,984` bytes (matching `s_ob8`), `ob8_l1w_transposed_from_raw: true`, and layout check passed (`float=2h_ob`, `max_err=0.0001 cp`, `quant=ob_2h`, `max_err=22.49 cp`; the larger quant error is expected after 200 batches while weights are still small).

All four 8-bucket networks passed the corrected `detect_ob8_layout` check during `compare_vnue_v2.py`:

| Network | Activation | Float layout | Float max error (cp) | Quant layout | Quant max error (cp) |
|---|---|---|---:|---|---:|
| `s_ob8` | CReLU | `2h_ob` | 0.0001 | `ob_2h` | 5.15 |
| `s_ob8_b` | CReLU | `2h_ob` | 0.0001 | `ob_2h` | 6.30 |
| `s_screlu_ob8` | SCReLU | `2h_ob` | 0.0002 | `ob_2h` | 6.92 |
| `s_screlu_ob8_b` | SCReLU | `2h_ob` | 0.0002 | `ob_2h` | 5.98 |

## 3. Comparative Results Across All Eight Networks

`compare_vnue_v2.py` evaluated exact integer inference matching Section 3 of the plan with a single truncating division toward zero:

- CReLU: `score = trunc((sum + bias[b]) * scale / (QA * QB))`
- SCReLU: `score = trunc((sum + bias[b] * QA) * scale / (QA * QA * QB))`

On `vnue-v2-general.jsonl`, exact integer scores agreed with `eval_r3.py`'s float64 path with `0.0` cp maximum difference across all eight networks. On all four reused runs, rounded `holdout_mse_raw400` and `scale_b10` matched the direction study's JSON files identically.

| Cell | Run | Seed / Data | Train (s) | `scale_b10` | Holdout MSE (raw400, R2-exposed) | Holdout MSE (cal) | Holdout float MSE | Float/int MAE (cp) | New general MSE (raw400) | New general MSE (cal) | New endgame acc (cal) | New endgame acc (raw400) | Max persp `sum(\|w\|)` | Share of `int32` |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `crelu_ob1` (ref) | `s0a` | 20261222 / `base` | 494.5 | 443 | 0.00723622 | 0.00735072 | 0.00722306 | 5.7361 | 0.01100964 | 0.01202142 | 0.7607 | 0.7662 | 5,336 | 0.0006 |
| `crelu_ob1` (ref) | `s0b` | 20261223 / `c1b` | 508.1 | 441 | 0.00725527 | 0.00737194 | 0.00723919 | 6.1613 | 0.01129346 | 0.01228764 | 0.7527 | 0.7601 | 5,008 | 0.0006 |
| `screlu_ob1` | `s_screlu` | 20261222 / `base` | 462.1 | 447 | 0.00703917 | 0.00717584 | 0.00702970 | 4.6973 | 0.01114237 | 0.01229232 | 0.7653 | 0.7715 | 7,480 | 0.2265 |
| `screlu_ob1` | `s_screlu_b` | 20261223 / `c1b` | 476.8 | 446 | 0.00705972 | 0.00719171 | 0.00704985 | 4.9065 | 0.01090040 | 0.01204110 | 0.7600 | 0.7685 | 7,104 | 0.2151 |
| `crelu_ob8` | `s_ob8` | 20261222 / `base` | 488.1 | 450 | 0.00712192 | 0.00725948 | 0.00710734 | 5.7555 | 0.01122424 | 0.01249511 | 0.7690 | 0.7748 | 5,221 | 0.0006 |
| `crelu_ob8` | `s_ob8_b` | 20261223 / `c1b` | 504.7 | 449 | 0.00711022 | 0.00725414 | 0.00709337 | 6.0314 | 0.01120013 | 0.01243025 | 0.7759 | 0.7820 | 5,202 | 0.0006 |
| `screlu_ob8` | `s_screlu_ob8` | 20261222 / `base` | 529.4 | 450 | 0.00694730 | 0.00708659 | 0.00693401 | 5.3678 | 0.01111270 | 0.01236996 | 0.7585 | 0.7666 | 5,980 | 0.1811 |
| `screlu_ob8` | `s_screlu_ob8_b` | 20261223 / `c1b` | 539.5 | 449 | 0.00695113 | 0.00709857 | 0.00693964 | 5.0616 | 0.01111583 | 0.01236642 | 0.7877 | 0.7938 | 6,136 | 0.1858 |

Cell means and Task 3 gate checks (reference means: holdout raw400 `0.00724575`, new general raw400 `0.01115155`, new endgame cal `0.7567`):

| Cell | Named seed | `d` (holdout raw400) | Seed `d` values | Spread (points) | Gate 1 (holdout) | Gate 2 (new gen raw400) | Gate 3 (new eg cal) | Gate 4 (`int32`) | Passes |
|---|---|---:|---|---:|---|---|---|---|---|
| `crelu_ob1` (ref) | n/a | 0.000 | `-0.131`, `+0.131` | 0.263 | ref | ref | ref | pass | ref |
| `screlu_ob1` | `s_screlu` | -2.709 | `-2.851`, `-2.567` | 0.284 | pass | pass (mean `0.01102138`, named `0.01114237`) | pass (mean `0.7626`, named `0.7653`) | pass | **pass** |
| `crelu_ob8` | `s_ob8_b` | -1.790 | `-1.709`, `-1.870` | 0.161 | pass | **fail** (mean `0.01121218`, named `0.01120013`) | pass (mean `0.7725`, named `0.7759`) | pass | **fail** |
| `screlu_ob8` | `s_screlu_ob8` | -4.092 | `-4.119`, `-4.066` | 0.053 | pass | pass (mean `0.01111427`, named `0.01111270`) | pass (mean `0.7731`, named `0.7585`) | pass | **pass** |

Interaction and decision summary:

- `d(screlu_ob8) - d(screlu_ob1) - d(crelu_ob8) = -4.092485 - (-2.709168) - (-1.789708) = +0.406391` points (sub-additive overlap).
- Seed spreads on `holdout.bf` raw400: `0.263` (`crelu_ob1`), `0.284` (`screlu_ob1`), `0.161` (`crelu_ob8`), `0.053` (`screlu_ob8`). The overlap of `0.406` points is larger than every observed seed spread; with two seeds it is descriptive only.
- Margin of `screlu_ob8` over `min(d(screlu_ob1), d(crelu_ob8))`: `-4.092485 - (-2.709168) = -1.383317` points, clearing Rule 1's `-1.0`-point margin by `0.383` points.
- Named seed: `s_screlu_ob8` (`0.00694730` vs `s_screlu_ob8_b` `0.00695113`, a gap of `0.053` points). Note that on `vnue-v2-endgame.jsonl`, `s_screlu_ob8` (`0.7585`) scored `2.92` percentage points lower than `s_screlu_ob8_b` (`0.7877`), while still clearing Gate 3 (`>= 0.7517`). The frozen rule names the seed with the lower holdout error.

## 4. Holdout Raw400 MSE by Material-Count Bucket

| Network | Bucket 0 (2-5) | Bucket 1 (6-9) | Bucket 2 (10-13) | Bucket 3 (14-17) | Bucket 4 (18-21) | Bucket 5 (22-25) | Bucket 6 (26-29) | Bucket 7 (30-32) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `s0a` | 0.0182571 | 0.0208066 | 0.0127142 | 0.0090900 | 0.0077920 | 0.0057654 | 0.0033241 | 0.0013320 |
| `s0b` | 0.0186861 | 0.0208665 | 0.0127251 | 0.0090977 | 0.0078185 | 0.0057663 | 0.0033264 | 0.0013296 |
| `s_screlu` | 0.0181635 | 0.0204318 | 0.0124420 | 0.0088237 | 0.0075554 | 0.0055452 | 0.0031904 | 0.0012847 |
| `s_screlu_b` | 0.0182655 | 0.0206152 | 0.0125245 | 0.0088124 | 0.0075499 | 0.0055476 | 0.0031902 | 0.0012828 |
| `s_ob8` | 0.0170394 | 0.0202236 | 0.0124536 | 0.0089907 | 0.0077459 | 0.0057525 | 0.0033131 | 0.0013258 |
| `s_ob8_b` | 0.0168948 | 0.0201024 | 0.0123876 | 0.0089793 | 0.0077661 | 0.0057631 | 0.0033216 | 0.0013294 |
| `s_screlu_ob8` | 0.0170962 | 0.0199410 | 0.0122408 | 0.0087563 | 0.0074976 | 0.0055335 | 0.0032027 | 0.0012787 |
| `s_screlu_ob8_b` | 0.0168588 | 0.0198715 | 0.0122395 | 0.0087640 | 0.0075377 | 0.0055665 | 0.0032071 | 0.0012764 |

Both `screlu_ob8` seeds beat both reference seeds in all eight buckets. The largest relative reduction vs the reference mean is in bucket 0 (`-8.1%`, `0.0184716` to `0.0169775`), while buckets 1 through 7 drop by `3.6%` to `4.5%`.

## 5. Output Weight `sum(|w|)` per Bucket and Perspective

Limits per perspective (`int32` max `2,147,483,647`): `33,025` for SCReLU (`QA^2 = 65,025`), `8,421,504` for CReLU (`QA = 255`). Every perspective of every bucket across all eight networks satisfies the limit. Maximum `|w|` is `127` (consistent with bullet's default AdamW `1.98` clip).

| Network | Act / Buckets | Bucket | `sum(\|w\|)` stm | Share `int32` stm | `sum(\|w\|)` ntm | Share `int32` ntm | Total `sum(\|w\|)` | `max\|w\|` | `bias_q` |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `s0a` | CReLU / 1 | 0 | 5,258 | 0.0006 | 5,336 | 0.0006 | 10,594 | 127 | 1,475 |
| `s0b` | CReLU / 1 | 0 | 4,960 | 0.0006 | 5,008 | 0.0006 | 9,968 | 127 | 1,058 |
| `s_screlu` | SCReLU / 1 | 0 | 7,394 | 0.2239 | 7,480 | 0.2265 | 14,874 | 127 | 2,489 |
| `s_screlu_b` | SCReLU / 1 | 0 | 6,989 | 0.2116 | 7,104 | 0.2151 | 14,093 | 127 | 858 |
| `s_ob8` | CReLU / 8 | 0 | 4,286 | 0.0005 | 4,317 | 0.0005 | 8,603 | 127 | -61 |
| `s_ob8` | CReLU / 8 | 1 | 5,038 | 0.0006 | 5,221 | 0.0006 | 10,259 | 127 | 73 |
| `s_ob8` | CReLU / 8 | 2 | 4,719 | 0.0006 | 4,883 | 0.0006 | 9,602 | 127 | 435 |
| `s_ob8` | CReLU / 8 | 3 | 4,357 | 0.0005 | 4,407 | 0.0005 | 8,764 | 127 | 933 |
| `s_ob8` | CReLU / 8 | 4 | 4,121 | 0.0005 | 4,160 | 0.0005 | 8,281 | 127 | 1,430 |
| `s_ob8` | CReLU / 8 | 5 | 3,846 | 0.0005 | 4,015 | 0.0005 | 7,861 | 127 | 1,292 |
| `s_ob8` | CReLU / 8 | 6 | 3,223 | 0.0004 | 3,408 | 0.0004 | 6,631 | 80 | 1,046 |
| `s_ob8` | CReLU / 8 | 7 | 2,756 | 0.0003 | 2,824 | 0.0003 | 5,580 | 87 | 986 |
| `s_ob8_b` | CReLU / 8 | 0 | 4,218 | 0.0005 | 4,023 | 0.0005 | 8,241 | 127 | 103 |
| `s_ob8_b` | CReLU / 8 | 1 | 5,202 | 0.0006 | 5,086 | 0.0006 | 10,288 | 127 | -33 |
| `s_ob8_b` | CReLU / 8 | 2 | 4,836 | 0.0006 | 4,804 | 0.0006 | 9,640 | 127 | 84 |
| `s_ob8_b` | CReLU / 8 | 3 | 4,439 | 0.0005 | 4,426 | 0.0005 | 8,865 | 127 | 463 |
| `s_ob8_b` | CReLU / 8 | 4 | 4,294 | 0.0005 | 4,320 | 0.0005 | 8,614 | 125 | 918 |
| `s_ob8_b` | CReLU / 8 | 5 | 4,044 | 0.0005 | 4,059 | 0.0005 | 8,103 | 105 | 677 |
| `s_ob8_b` | CReLU / 8 | 6 | 3,246 | 0.0004 | 3,209 | 0.0004 | 6,455 | 81 | 349 |
| `s_ob8_b` | CReLU / 8 | 7 | 2,748 | 0.0003 | 2,775 | 0.0003 | 5,523 | 80 | 376 |
| `s_screlu_ob8` | SCReLU / 8 | 0 | 4,692 | 0.1421 | 4,692 | 0.1421 | 9,384 | 127 | 156 |
| `s_screlu_ob8` | SCReLU / 8 | 1 | 5,911 | 0.1790 | 5,980 | 0.1811 | 11,891 | 127 | 851 |
| `s_screlu_ob8` | SCReLU / 8 | 2 | 5,535 | 0.1676 | 5,705 | 0.1727 | 11,240 | 127 | 1,951 |
| `s_screlu_ob8` | SCReLU / 8 | 3 | 5,238 | 0.1586 | 5,445 | 0.1649 | 10,683 | 127 | 2,953 |
| `s_screlu_ob8` | SCReLU / 8 | 4 | 4,776 | 0.1446 | 5,014 | 0.1518 | 9,790 | 112 | 3,123 |
| `s_screlu_ob8` | SCReLU / 8 | 5 | 4,723 | 0.1430 | 4,860 | 0.1472 | 9,583 | 103 | 2,840 |
| `s_screlu_ob8` | SCReLU / 8 | 6 | 4,006 | 0.1213 | 4,073 | 0.1233 | 8,079 | 97 | 2,173 |
| `s_screlu_ob8` | SCReLU / 8 | 7 | 3,330 | 0.1008 | 3,432 | 0.1039 | 6,762 | 99 | 1,193 |
| `s_screlu_ob8_b` | SCReLU / 8 | 0 | 4,837 | 0.1465 | 4,774 | 0.1446 | 9,611 | 127 | 21 |
| `s_screlu_ob8_b` | SCReLU / 8 | 1 | 6,102 | 0.1848 | 6,136 | 0.1858 | 12,238 | 127 | 627 |
| `s_screlu_ob8_b` | SCReLU / 8 | 2 | 5,879 | 0.1780 | 5,897 | 0.1786 | 11,776 | 113 | 1,549 |
| `s_screlu_ob8_b` | SCReLU / 8 | 3 | 5,563 | 0.1684 | 5,383 | 0.1630 | 10,946 | 120 | 2,896 |
| `s_screlu_ob8_b` | SCReLU / 8 | 4 | 5,286 | 0.1601 | 5,038 | 0.1525 | 10,324 | 110 | 3,037 |
| `s_screlu_ob8_b` | SCReLU / 8 | 5 | 4,804 | 0.1455 | 4,756 | 0.1440 | 9,560 | 100 | 2,386 |
| `s_screlu_ob8_b` | SCReLU / 8 | 6 | 4,130 | 0.1251 | 3,916 | 0.1186 | 8,046 | 93 | 1,796 |
| `s_screlu_ob8_b` | SCReLU / 8 | 7 | 3,449 | 0.1044 | 3,298 | 0.0999 | 6,747 | 93 | 1,132 |

## 6. Sensitivity Note (Informational Only)

These alternate scale checks do not alter the frozen `protocol.md` decision rule and are reported for transparency:

- `holdout_mse_cal` (base-e MSE after `scale_b10`): `crelu_ob1` mean `0.00736133`, `screlu_ob1` `-2.412%`, `crelu_ob8` `-1.420%`, `screlu_ob8` `-3.651%`.
- `new_general_mse_cal` (base-e MSE after `scale_b10`): `crelu_ob1` mean `0.01215453`, `screlu_ob1` `+0.100%`, `crelu_ob8` `+2.535%`, `screlu_ob8` `+1.758%`. Because `fit_scale_b10` fits `scale_b10` under the base-10 logistic against Classical on 200k holdout rows (producing `446` to `450` for the candidate heads vs `441` to `443` for the reference), evaluating calibrated outputs against base-e `sigmoid(cp / 400)` targets penalizes the higher-scale heads on this sharper puzzle set.
- `new_endgame_acc_100cp_raw400`: `crelu_ob1` mean `0.7631`, `screlu_ob1` `0.7700` (`+0.69` pp, `+0.900%` relative), `crelu_ob8` `0.7784` (`+1.53` pp, `+2.002%` relative), `screlu_ob8` `0.7802` (`+1.71` pp, `+2.239%` relative).

## 7. Reproducibility Hashes and Host Reservations

External artifacts live under `../vex-nnue-work/vnue-v2/` with verified `SHA256SUMS` (31 entries; copy committed as `results/SHA256SUMS.external`). All committed copies in `results/` match `results/SHA256SUMS.external` except `results/host-reservations.jsonl`, which is path-redacted (plus `lock_acquired_utc`) and verified by `results/SHA256SUMS`. Reused checkpoints live under `../vex-nnue-work/direction-study/runs/`.

| Network | Origin | `raw.bin` SHA-256 | `quantised.bin` SHA-256 |
|---|---|---|---|
| `s0a` | Reused | `96f931ce143ecdde4305283e09b67f4d720d8b6052ab04451f1ead1ae7927456` | `0d9f34b400f08c888ef2a54ab4c55676893c8f11a129670a69c2ef23d9518378` |
| `s0b` | Reused | `d40522dab9a16cebc1b83abe8414d728830de52ea0f1046644da91111674ad0a` | `d60b52ae58e1c207809c4960801f3e0878a225a1666521c006d91bb51a5e28fe` |
| `s_screlu` | Reused | `13c67157fd579131dff4fc4b01b11384d1c98c98e52016d293653b76704ef15d` | `0ca155847b2c9c9b54e44869ed26899c869c0a11e9106504b6ad1491346b6e57` |
| `s_ob8` | Reused | `339786989d25d453d8fa8d8a2094dcec385d62fb4b3f59bfa8fb16c2a762d459` | `e3ff130e6ce246d073cd2a0d8f7dc1bc7bba53389d1677fb0d1ccdee1f15409e` |
| `smoke_screlu_ob8` | Stage A | `1cf724eb0ed4bcd734968ca84cb89754beb1466b9c099700064a5755330f2e7a` | `777efb11c1c558dd40ba65aebba12e8485ea053b4af4b2a7f2dd631a7a9a0a24` |
| `s_screlu_ob8` | Stage A | `8e166ec8335829c605826a1e07902193a9023c50f2f8deeeb96810d14643ff70` | `f79b1d440c6eb6ef69c2f98b7cfbad9a0cfe8c987c50c1aa90df3d7b8ed74bea` |
| `s_screlu_ob8_b` | Stage A | `6617d52291102795bd59e1987825ecf20a694d4876ba09a7d5ad7f2159a9d03b` | `79f4dbecf5dab1faa64b30f0f241850f0c33b934ed7eff13fd300d3332761590` |
| `s_screlu_b` | Stage A | `a1158d6c4e0b9943fbe4f9015ac2d4ec9026f502d92a8b4143171c93add44b7d` | `614489c191e801ff2b835469f16ec78f47683bb5dd07a621e7dc5f41ddab139d` |
| `s_ob8_b` | Stage A | `2492e0ee69625943a9d090f2cbd4f11d1a3d91368a3b921a089de368f49e91d3` | `2a3ff519167805b005e155947d6a7b83f7b95ff4cde5c5b9608bbbd6f1879113` |

Exclusive `flock -x` reservations on `../vex-host.lock` (all exit code `0`, announced on #563 before start and after end; path-redacted copy in `results/host-reservations.jsonl`):

| Run | Wait started (UTC) | Lock acquired (UTC) | Lock released (UTC) | GPU run wall time (s) |
|---|---|---|---|---:|
| `smoke_screlu_ob8` | `2026-12-21T16:17:53Z` | `~2026-12-21T16:57:31Z` | `2026-12-21T16:57:35Z` | 4.0 |
| `s_screlu_ob8` | `2026-12-21T16:57:58Z` | `2026-12-21T16:58:20Z` | `2026-12-21T17:07:18Z` | 529.4 |
| `s_screlu_ob8_b` | `2026-12-21T17:07:34Z` | `2026-12-21T17:11:58Z` | `2026-12-21T17:21:07Z` | 539.5 |
| `s_screlu_b` | `2026-12-21T17:21:23Z` | `2026-12-21T17:21:23Z` | `2026-12-21T17:29:27Z` | 476.8 |
| `s_ob8_b` | `2026-12-21T17:29:43Z` | `2026-12-21T17:29:43Z` | `2026-12-21T17:38:16Z` | 504.7 |

Total GPU run wall time: `2,054.4 s` (`34.24 min`, `0.571` GPU hours out of `1.5` GPU hours). `smoke_screlu_ob8` waited ~39m38s behind #562's shared `tools/tests` run, and `s_screlu_ob8_b` waited `4m24s` behind interleaved shared work from #562. All Stage A builds, dataset generation, and offline comparison ran on CPU under `flock -s` (`<= 6` workers, each piece `< 15 min`; `compare_vnue_v2.py` took `7m58s`).

## 8. Deviations and Disclosures

1. **Scale specification in `protocol.md`:** Task 3 specified `raw scale` on `holdout.bf` but did not explicitly repeat the scale on the two new sets. Before training (`37c0513d`), `protocol.md` fixed `mse_raw400` on `vnue-v2-general.jsonl` (matching the primary measure) and `overall_cal.acc_100cp` on `vnue-v2-endgame.jsonl` (matching Section 1 of the plan). Section 6 reports the alternate scales transparently.
2. **End-of-block comment typo:** The initial end-of-block comment on #563 dropped characters in `s_screlu_ob8`'s `raw.bin` SHA-256; it was immediately corrected in a follow-up comment (`#563#issuecomment-7921026336`). All committed manifests and JSON files carry the verified digest.
3. **`log_lock.py` timestamp:** `log_lock.py` records `start_utc` before calling `flock -x`, so it includes queue wait time. For the four full runs, `LOCK_ACQUIRED` and `LOCK_RELEASED` UTC times were printed inside the lock and added to `results/host-reservations.jsonl` as `lock_acquired_utc`.
4. **Endgame seed spread on selected cell:** `s_screlu_ob8` (`0.7585`) scored `2.92` percentage points lower than `s_screlu_ob8_b` (`0.7877`) on `vnue-v2-endgame.jsonl`, even though `s_screlu_ob8` beat `s_screlu_ob8_b` on `holdout.bf` by `0.053` points (`0.00694730` vs `0.00695113`). The frozen rule names `s_screlu_ob8`.
5. **Scope of offline evaluation:** The four new runs were evaluated on `holdout.bf`, `vnue-v2-general.jsonl`, and `vnue-v2-endgame.jsonl` through `compare_vnue_v2.py` (exact `int64` single-division arithmetic), not re-run through the legacy V3 sets (`v3-mates`, `v3-defence`). Full `eval_r3.py` compatibility was verified on `s_ob8`.
6. **Journal location:** During execution, #566 established `dev-entries/phase-25.md` as the journal for Empyrean work. `origin/develop` (`2425f42d`) was merged cleanly into `research/vnue-v2-output-head` before appending the Phase 25 entry.

## 9. Next Step (Not Started)

Stage A stops here. Selecting `screlu_ob8` (`s_screlu_ob8`) shows that the combined head clears the frozen offline selection rule at H=256. It does **not** authorize engine implementation and is **not** evidence of playing strength.

Stage B requires:

1. Closure of `s512_base` in #562 (accepted, rejected, undecided, or disqualified before its match).
2. Separate owner approval for Stage B (format version 2, inference kernels, parity, native cost, tactical and endgame gates, and one match), naming the opponent (`Empyrean I`, or `s512_base` if accepted first).
