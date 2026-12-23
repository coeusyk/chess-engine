# Protocol of the H=512 output-head experiment

Status: frozen before the first training run, the smoke run included. The commit that adds this file is the freeze.

Sections 2 to 10 of the plan `docs/superpowers/plans/2026-12-22-h512-output-heads.md`, revision 2, are part of this protocol. Tracking: #575. This file adds the identities, the order and the checks made before the freeze. Nothing in either file, in `evaluate_h512.py` or in the sets changes afterwards. A correction that turns out to be needed is written down as a deviation, with its reason and before any result that it could influence.

## 1. Pinned inputs

| Input | SHA-256 or commit |
|---|---|
| `successor/slice2/base/train.bf` (block A) | `c4f3daf0ed21edbe16885c007539d4192e33cca8de12990ed631125be3a5435b` |
| `successor/slice2/c1b/train.bf` (block B) | `fa247e795c67c5830358ad6436253f2498b6fdbbf98aec877d2d4aa3185cbf54` |
| `full/holdout.bf` | `10574bb8f10386ebd55767e0002a2b83620396adf864ffc5dd793481fc6b058a` |
| trainer `train_r3`, as built for stage A | `73c36960b8faf866ac7df61dae4bf02faae1609c71e33c4a15fc72659606bbf5` |
| its source `train_r3.rs`, and `Cargo.lock` | `69a0eb6f3b27c18860315c69ec0748cbb445bf338ffd23a9cb9617b55987a2a0`, `ebf13fd5b5786c49fa12af6e749a7e946e4c513b72362185a6ec26c905ceea97` |
| `run_r3.py` of stage A | `211e1e382b787e5ca4ad06c514743611ed2ca098a5c14914315c31d212e5fabc` |
| bullet | `d8a6bee2654fa47c2ac826a5562d72287d703016`, clean |
| `s512_base`, `raw.bin` and `quantised.bin` | `d8dde495ec7fe89e6c0c687f00490bd3738f81d1e738351833678e28e85d1fff`, `11cd77397a35acfef720899e468ca553ca4d1b8dc3cb278588cae89d0b7cf36c` |
| `s512_base.nnue` | `177ec9ae48d26f47f094231d115a75deb4d93420ea5b5376abf186acc0ca0f07` |
| `cand/hold.tsv`, `cand/hold-classical.all` (fit of the scale) | `3b01c91d2d562cd0cc23b1c02b64fe02c386676ddc51b83e4add4ba27be93eb3`, `e137831ceed1228dbe9262d31d6def448a96b5e23b298521c8a599103fae8b10` |
| Stockfish 18 (labels) | `65c1e4dade6102e4f8219be7d24181d25e7e1b6f039a20b3ae49488623ba61e5` |
| validation sets | `sets/SHA256SUMS`, with counts and sources in `sets/manifest.json` |

`run_r3.py` hashes the training file before and after each run. `evaluate_h512.py` compares every checkpoint with its record and refuses a run whose seed, data, width, activation, outputs, loss or superbatches differ from the plan.

## 2. Runs, in this order

Every run: H=512, squared error, 40 superbatches of 6,104 batches of 16,384, in two halves (1 to 20, and 21 to 40 from the checkpoint at 20), a checkpoint every 10 superbatches. The commands are those of Tasks 2 and 3 of the plan.

| | Run | Head | Seed | Data |
|---|---|---|---:|---|
| 0 | `smoke` | SCReLU, 8 outputs, 1 superbatch of 200 batches | 20261222 | base |
| 1 | `h512_s8_a` | SCReLU, 8 outputs | 20261222 | base |
| 2 | `h512_c8_a` | CReLU, 8 outputs | 20261222 | base |
| 3 | `h512_s1_a` | SCReLU, 1 output | 20261222 | base |
| | decision: `evaluate_h512.py block-a`, holdout only | | | |
| 4 | `h512_c1_b` | CReLU, 1 output | 20261223 | c1b |
| 5 | `h512_s8_b` | SCReLU, 8 outputs | 20261223 | c1b |
| 6 | `h512_c8_b` | CReLU, 8 outputs | 20261223 | c1b |
| 7 | `h512_s1_b` | SCReLU, 1 output | 20261223 | c1b |
| | `evaluate_h512.py final`, once | | | |

Repeats: one same-seed repeat in the whole experiment, only for a run that ended with a loss that is not finite, a divergence stop of `run_r3.py` or a failed save. A disappointing result is not a failure. A run is not started when the time it needs would pass the GPU budget or the six hours.

## 3. Checks before the freeze

| Check | Result |
|---|---|
| Known answers, `evaluate_h512.py known` | the eight networks of stage A come back without any difference in holdout error, general error, endgame classification, fitted scale and largest weight sum, and `s512_base` with 0.006738 and scale 448 (`results/known.json`) |
| `test_h512.py` | 13 tests pass. They cover every branch of the rule and both sides of each limit, the noise and interval formulas with a noisy control shared within a block, the interval by opening against a bootstrap, the integer scores against a calculation by hand, the canonical keys, and the counting rules for the host |
| `rule_sim.py`, 40,000 repetitions | `rule_sim.txt`, summarized in section 4 of the plan |
| `cut_h512_sets.py verify`, from the written files | no canonical duplicate in 79,200 positions. None of 200,000 random records of each training file and none of the 1,000,000 of the holdout is missing from the exclusion lists (`sets/verify.txt`) |
| Share of positions that were not usable | 250 of 30,250 for `h512-general` and 105 of 30,105 for `h512-games`, mates or scores beyond 10,000 cp |
| `quiet_host.py judge` on the monitor file of stage B | 5 disturbed samples of 57, 8.8 percent, as recorded by hand |
| `quiet_host.py check` with foreign work on the machine | refused the start and listed 12 processes |
| `stop_windows.py` on a waiting `ping` | a wrong name stops nothing, a stop that fails leaves no marker, and a stop that works leaves one |

Two things came out differently than planned. Bucket 18 has only 136 usable mates in 5, so `h512-mates` has 288 of each other length instead of 250 of every length. Its size and source are as planned, and only Task 4 would use it. The labels took 0.99 processor hours and not 0.7.

`h512-games` has 30,000 different games from 14,300 openings: 3,198 openings with one position, 8,492 with two and 2,610 with three to eight. The interval on this set is computed by opening.

`evaluate_h512.py` writes each result once and refuses to overwrite it. `final` also refuses when block A has stopped the experiment or when a set does not have the frozen hash.

## 4. Costs

`reserve.py` takes the reservation and writes wall and processor time of each workload to a ledger outside the repository. A copy is committed with the results. Before the freeze: 0 GPU hours and 1.11 processor hours.

