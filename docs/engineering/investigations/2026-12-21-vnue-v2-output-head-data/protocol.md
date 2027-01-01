# VNUE v2 Stage A Evaluation Protocol

Status: frozen before the smoke run and before the first training run.
Plan: `docs/superpowers/plans/2026-12-21-vnue-v2-output-head.md`, revision 2, merged through PR #565 (`0785271dee62af4ff3369b929c11da0f8342f84f`). Tracking: #563.

This protocol fixes the runs, validation sets, evaluation formulas, and the exact Task 3 selection rule before any Stage A network is trained. Acceptance criteria may not be changed after observing results.

## 1. Architecture, Schedule, and Runs

All eight evaluated networks use H=256, Chess768 inputs, two perspectives, one hidden layer, QA=255, QB=64, 40 superbatches of 6,104 batches of 16,384, AdamW (default clip [-1.98, 1.98]), StepLR starting at 0.001 with factor 0.1 every 18 superbatches, and squared error on sigmoid(cp/400) with `eval_scale = 400.0`.

| Cell | Run | Activation | Output buckets | Seed | Training file | Origin |
|---|---|---|---|---:|---|---|
| Reference (`crelu_ob1`) | `s0a` | CReLU | 1 | 20261222 | `slice2/base/train.bf` | Reused |
| Reference (`crelu_ob1`) | `s0b` | CReLU | 1 | 20261223 | `slice2/c1b/train.bf` | Reused |
| `screlu_ob1` | `s_screlu` | SCReLU | 1 | 20261222 | `slice2/base/train.bf` | Reused |
| `screlu_ob1` | `s_screlu_b` | SCReLU | 1 | 20261223 | `slice2/c1b/train.bf` | Stage A |
| `crelu_ob8` | `s_ob8` | CReLU | 8 | 20261222 | `slice2/base/train.bf` | Reused |
| `crelu_ob8` | `s_ob8_b` | CReLU | 8 | 20261223 | `slice2/c1b/train.bf` | Stage A |
| `screlu_ob8` | `s_screlu_ob8` | SCReLU | 8 | 20261222 | `slice2/base/train.bf` | Stage A |
| `screlu_ob8` | `s_screlu_ob8_b` | SCReLU | 8 | 20261223 | `slice2/c1b/train.bf` | Stage A |

Input and tool pins verified before training:

- `bullet`: `d8a6bee2654fa47c2ac826a5562d72287d703016` (clean working tree)
- `slice2/base/train.bf`: `c4f3daf0ed21edbe16885c007539d4192e33cca8de12990ed631125be3a5435b`
- `slice2/c1b/train.bf`: `fa247e795c67c5830358ad6436253f2498b6fdbbf98aec877d2d4aa3185cbf54`
- `full/holdout.bf`: `10574bb8f10386ebd55767e0002a2b83620396adf864ffc5dd793481fc6b058a`
- Stockfish 18: `65c1e4dade6102e4f8219be7d24181d25e7e1b6f039a20b3ae49488623ba61e5`
- `s0a` raw / quantised: `96f931ce143ecdde4305283e09b67f4d720d8b6052ab04451f1ead1ae7927456` / `0d9f34b400f08c888ef2a54ab4c55676893c8f11a129670a69c2ef23d9518378`
- `s0b` raw / quantised: `d40522dab9a16cebc1b83abe8414d728830de52ea0f1046644da91111674ad0a` / `d60b52ae58e1c207809c4960801f3e0878a225a1666521c006d91bb51a5e28fe`
- `s_screlu` raw / quantised: `13c67157fd579131dff4fc4b01b11384d1c98c98e52016d293653b76704ef15d` / `0ca155847b2c9c9b54e44869ed26899c869c0a11e9106504b6ad1491346b6e57`
- `s_ob8` raw / quantised: `339786989d25d453d8fa8d8a2094dcec385d62fb4b3f59bfa8fb16c2a762d459` / `e3ff130e6ce246d073cd2a0d8f7dc1bc7bba53389d1677fb0d1ccdee1f15409e`

## 2. Validation Sets

| Set | Rows | Provenance | SHA-256 | Role |
|---|---:|---|---|---|
| `holdout.bf` | 1,000,000 | Existing holdout (R2-exposed; previously used for selection) | `10574bb8f10386ebd55767e0002a2b83620396adf864ffc5dd793481fc6b058a` | Primary measure |
| `sets/vnue-v2-general.jsonl` | 3,000 | Lichess puzzle game buckets 10 to 13 (`vexnet::mix(FNV-1a(base_game_id)) % 20`), Stockfish 18 at 50,000 nodes, non-mate, seed `2026122104` | `79a6fa0f04ce6bd9e9ced6bb43aca5ba34e67a78b4989029a6b7336da9d35f40` | Selection gate |
| `sets/vnue-v2-endgame.jsonl` | 9,100 | 14 Syzygy 3 to 5 men classes x 650, balanced side to move, seed `2026122104` | `38aecd897b83fe12eec71dd30f73766f58397503fe4f27c3573aa885fd1351e6` | Selection gate |

Both new sets were checked against `slice2-exclusion-canon.u64`, `r3-exclusion-canon.u64`, `r3_extra_excl_canon.u64` (the V3 sets and 1-ply neighbors), `r2_train_canon.u64`, `r2_tm_canon.u64`, `r2_tu_canon.u64`, and each other for canonical uniqueness. They participate in selection, so they are not an independent confirmation of any selected head.

## 3. Evaluation Formulas and Scales

Section 3 of the plan defines exact integer arithmetic with a single truncating division toward zero:

- CReLU: `sum = sum over 2H of clamp(a, 0, QA) * w[b]`, `score = trunc((sum + bias[b]) * scale / (QA * QB))`
- SCReLU: `sum = sum over 2H of clamp(a, 0, QA)^2 * w[b]`, `score = trunc((sum + bias[b] * QA) * scale / (QA * QA * QB))`
- Bucket for 8 buckets: `bucket = (pieces - 2) / 4`, kings included (`0` for 2 to 5 pieces, ..., `7` for 30 to 32 pieces).

Metric scales used by the selection rule (all evaluated in unrounded float64 after integer score calculation; both raw400 and calibrated `scale_b10` values are reported in the final table):

- Primary measure (`holdout.bf`): squared error on `sigmoid(score / 400)` vs `sigmoid(target / 400)` at raw scale (`scale = 400`, matching Task 3 and `eval_r3.py`'s `mse_raw400`).
- New general set (`vnue-v2-general.jsonl`): squared error on `sigmoid(score / 400)` vs `sigmoid(sf_cp_stm / 400)` at raw scale (`scale = 400`, matching the primary measure; calibrated `mse_cal` also reported).
- New endgame set (`vnue-v2-endgame.jsonl`): 3-class classification accuracy with threshold 100 cp (`score > 100` win, `score < -100` loss, else draw) at calibrated `scale_b10` (`overall_cal.acc_100cp`, matching Section 1 of the plan; raw400 accuracy also reported). One point equals 0.01 (1 percentage point), so "not more than 0.5 points below the reference mean" means `>= ref_mean - 0.005`.
- Integer range check: `QA^2 * sum(|w|) <= 2,147,483,647` (`sum(|w|) <= 33,025`) for each perspective (mover half and opponent half) of each bucket for SCReLU; `QA * sum(|w|) <= 2,147,483,647` for CReLU.
- All four 8-bucket networks must pass the corrected `detect_ob8_layout` check using the network's own activation and a console log with probe evaluations (float max error `< 0.05` cp).

## 4. Frozen Task 3 Selection Rule (Verbatim Logic)

Primary measure: squared error on the 1,000,000-position `holdout.bf` at the raw scale, as the mean of both seeds relative to the mean of `s0a` and `s0b`.

The seed of a head that would be played is named first: the one with the lower holdout error. A head **passes** when all of these hold:

1. Its mean error is at least 1.0 percent below the reference mean, and each of its seeds is below both reference seeds.
2. On the new general set neither its mean error nor the error of its named seed is above the reference mean.
3. On the new endgame set neither its mean endgame classification nor that of its named seed is more than 0.5 points below the reference mean.
4. No perspective of any bucket exceeds the `int` limit of section 3. A head that needs the scalar loop has no future in the engine.

All sizes below are in points: `d(X) = 100 * (mean error of X / mean error of the reference - 1)`, so the reference is 0 and an improvement is negative.

Selection, in this order:

1. SCReLU with 8 buckets is taken if it passes and its `d` is at least 1.0 below the lower `d` of the two single changes, whether or not those pass. It needs both changes in the engine and costs the most.
2. Otherwise only single changes that pass are considered. If one passes, it is taken. If both pass, the one with the lower `d` is taken, except that within 0.3 points of each other (about the difference between the reference seeds) CReLU with 8 buckets is taken, because its inference cost is one offset.
3. Otherwise no head is selected, also when the combination passes without the margin of rule 1.

The interaction, `d(both) - d(SCReLU) - d(buckets)`, is reported with the seed spread. With two seeds it is a description and not a test.

Outcomes of Stage A:

- No head is selected: the direction is closed with a null result. No engine work.
- A head is selected: report it with the table of all eight networks and both seeds in every column, and ask for Stage B. Report beside it how the question of `s512_base` ended.

## 5. Budget, Retry, and Stopping Conditions

- Hard GPU budget: 1.5 GPU hours total wall time across the smoke run, the four training runs, and any permitted retry. Do not start a run that would exceed the remaining budget.
- Permitted retry: one same-seed retry of a run that ends with a NaN loss or a failed save.
- Stop and report on: any input hash mismatch, a repeated failure of any run, exhausted GPU budget, any consequential requirement outside the plan, or completion of the offline comparison.
- Host coordination: `../vex-host.lock` with `flock -x` for the smoke run and each training run individually, `flock -s` for builds, position sets, and CPU evaluations, never nested, shared work in pieces of at most 15 minutes with at most 6 worker processes, read #562 and #563 before training reservations, announce the training block on #563 before start and after end, and log every exclusive reservation in UTC.
- No weight publication, no Stage B or Java changes, no competitive matches or native benchmarks, no reading/printing/committing positions from `recovered_114`, and no absolute local paths in committed files.
