# VNUE v2 output head plan: SCReLU and eight material buckets at H=256

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to carry out this plan task by task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Status:** revision 2, 2026-12-21. The owner approved stage A (a smoke run, four training runs, the permitted repeat and an offline comparison, within 1.5 GPU hours) on that day. Stage A is complete (#569). The owner approved the engine work and the qualification of stage B on the same day, with `s512_base` as the opponent. The match was approved and played on 2026-12-22 and ended as rejected. Section 10 has the state of the work. Tracking: #563, under #405.

**Goal:** Find out whether a different output head makes a 256-wide network play stronger than the released Empyrean I, and pay for engine work only if the offline comparison supports it.

**Approach:** A two by two comparison of activation (CReLU, SCReLU) and output buckets (1, 8) with everything else held fixed. Three of the four cells are already trained. Stage A trains the missing cell and a second seed for each new head, about half an hour of GPU time. Stage B adds a second file format version and its inference for the one head that stage A selects, measures its native cost, and tests it against Empyrean I.

**Tools:** bullet `d8a6bee2` on CUDA (RTX 4060), Python with numpy, Java 21 with `jdk.incubator.vector`, `tools/sprt.ps1`, `tools/native-bench-pairs.ps1`.

**Sources:** `docs/engineering/investigations/2026-12-20-empyrean-direction-study.md` ("the study"), its verification of 2026-12-21, and `docs/architecture/research/nnue/2026-12-21-vnue-v2-inference-sources.md` ("the source notes"), which holds the citations for bullet's formulas, the overflow bounds and what other engines do.

## 1. Demonstrated and proposed

Demonstrated, offline only, one seed per new head, against `s0a` on the 1,000,000-position holdout that earlier work has already used for selection:

| Cell | Network | Status | Holdout error (raw scale) | Endgame classification | Mean score of drawn endings |
|---|---|---|---:|---:|---:|
| CReLU, 1 output | `s0a`, second seed `s0b` | trained, runs in the engine | 0 (reference), `s0b` +0.26 percent | 0.746, 0.745 | 220 cp, 227 cp |
| SCReLU, 1 output | `s_screlu` | trained, cannot run in the engine | -2.72 percent | 0.753 | 235 cp |
| CReLU, 8 outputs | `s_ob8` | trained, cannot run in the engine | -1.58 percent | 0.760 | 196 cp |
| SCReLU, 8 outputs | none | **never trained** | unknown | unknown | unknown |
| for scale: H=512, CReLU, 1 output | `s512_base` | trained, runs in the engine | -6.88 percent | 0.760 | 189 cp |

What is not known:
- Whether SCReLU and buckets add up, overlap or hurt each other. The combination is a hypothesis.
- Whether any of this is worth Elo in Vex. In the study the static metrics did not predict even the mate search. Published gains (the source notes list +20 and +31 Elo from one engine) come from other engines, other data and retrained networks, partly with a wider layer in the same change. They do not transfer.
- What the heads cost in time in Java.

If `s512_base`, whose offline gain is more than twice as large, is rejected in its match (`2026-12-21-empyrean-candidate-qualification.md`), then an offline gain of this size is weak evidence for Elo. Stage B therefore waits until the question of `s512_base` is closed: accepted, rejected, undecided, or out before its match. In the last case there is no evidence about width from a match, and the request for stage B says so.

## 2. Global constraints

- H=256, Chess768 inputs, two perspectives, QA 255, QB 64, one hidden layer. No king buckets, no second layer, no factorizer.
- Training data: `../vex-nnue-work/successor/slice2/base/train.bf` (`c4f3daf0ed21...`) for the first seed and the permuted `slice2/c1b/train.bf` (`fa247e795c67...`) for the second. No new data, no enrichment, no mate or capture mixes, no BCE, no fine-tuning. The study and revision 2 rejected those.
- Schedule: 40 superbatches of 6,104 batches of 16,384, AdamW, learning rate 0.001 with factor 0.1 every 18 superbatches, squared error on sigmoid(cp/400). Identical for every cell.
- Version 1 files keep loading and keep giving the same integers. The Empyrean I file (`490f82163824...`) is not rewritten. Classical endgame ownership (`NnueEvaluator.classicalOwns`) and the default evaluator do not change.
- `engine-core` stays free of Spring and HTTP, and `evaluate` allocates nothing.
- Host lock `../vex-host.lock`: `flock -x` for training, native timing and matches, `flock -s` for builds, tests and WSL searches. Never nested. Exclusive reservations are logged in UTC. Training does not start while a match runs. The full contract is `docs/engineering/host-reservation.md`. The candidate qualification (#562) runs at the same time, and section 2 of its plan has the table of what may run side by side. Each training run takes its own exclusive reservation, so that other work gets in between. Shared work runs in pieces of at most 15 minutes with at most 6 worker processes.
- No weight publication. No absolute local path in a committed file.

## 3. Design decisions

**Output head.** With `us` and `them` the accumulators from the mover's and the opponent's view, `b` the bucket and all values integers:

```
CReLU:  sum = sum over 2H of clamp(a, 0, QA)   * w[b]     score = (sum + bias[b])      * scale / (QA * QB)
SCReLU: sum = sum over 2H of clamp(a, 0, QA)^2 * w[b]     score = (sum + bias[b] * QA) * scale / (QA * QA * QB)
```

The sums are exact. The final expression is computed in `long` with one truncating division at the end, and it is limited to the score bound below before it is narrowed to `int`. A `long` alone does not prevent an overflow for every file the version 1 loader accepts, because that loader takes any `outputScale`. The version 2 loader therefore accepts only QA = 255, QB = 64, H from 1 to 4,096 and `outputScale` from 1 to 10,000. The largest possible numerator is then 8,192 * 255^2 * 32,768 * 10,000, about 2 percent of the `long` range, and the bias term adds less than 0.1 percent. bullet's example divides twice (by QA, then by QA * QB), which can differ by a centipawn. The single division is the definition for Vex, and the Python reference uses the same one.

**Integer ranges.** SCReLU terms are at most 255^2 * 127 = 8,258,175, so 512 of them could in theory reach 4.23e9, about twice the `int` range. The bound that matters is per network: 255^2 * sum(|w|) over one perspective of one bucket. Measured on the trained files:

| Network | Largest sum of \|w\| in a bucket | Share of the `int` range, both perspectives | Largest single perspective |
|---|---:|---:|---:|
| `s_screlu` | 14,874 | 0.45 | 0.23 |
| `s_ob8`, if its weights were used with SCReLU | 10,259 | 0.31 | 0.16 |

So the kernel sums in `int` lanes, one perspective at a time, and a check at construction decides whether that is allowed: `QA^2 * sum(|w|) <= 2,147,483,647` for each half of each bucket. If any half fails, the network runs on the scalar `long` loop. With QA = 255 the limit is sum(|w|) = 33,025. This is the scheme the CReLU path already uses (`dotFitsInt`), extended by a factor of QA. No weight clip has to change.

**Score bound.** The mate score is 100,000. With the positive and the negative weights summed separately and every activation free, the trained files cannot leave these ranges: Empyrean I -35,489 to 38,437 cp, `s_screlu` -49,507 to 54,379 cp, `s_ob8` -33,959 to 38,175 cp. None of them can reach a mate score. The format itself allows weights that could, so version 2 has a rule: the network score is clamped to the range -30,000 to 30,000 cp. Version 1 networks are not clamped, so their output does not change. A version 1 network rewritten as version 2 gives the same scores only where the version 1 score lies inside that range.

**Vector kernel.** The present kernel widens half-width `short` activations to `int` and multiplies by weights already stored as `int`. SCReLU adds one `int` multiplication per lane: `a.mul(a).mul(w)`. The Vector API of JDK 21 has no pairwise multiply-add, so the trick used by C++ engines is not available directly. The kernel stays one small method per perspective, because two other kernel shapes tested on 2026-12-19 took 1.50 and 2.15 times as long to the same depth. A separate method per activation keeps both call sites monomorphic.

**Buckets.** `bucket = (pieces - 2) / 4`, kings counted, the same formula as bullet's `MaterialCount<8>`:

| Pieces | 2-5 | 6-9 | 10-13 | 14-17 | 18-21 | 22-25 | 26-29 | 30-32 |
|---|---|---|---|---|---|---|---|---|
| Bucket | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 |

The bucket is read from the current board's occupancy inside `networkScore`. The accumulator does not depend on it, so captures, en passant, promotions, null moves and unmake need no extra state. It is a pure function of the position, so evaluations stored in the transposition table stay valid. What can change is the smoothness of the score: a capture that crosses a boundary switches to other weights. Stage B measures that step.

**File format version 2.** Big-endian like version 1:

```
"VNUE", i32 formatVersion = 2, i32 architectureId = 1, i32 featureSetId = 1, i32 hiddenWidth, i32 quantVersion = 1,
i32 qa, i32 qb, i32 outputScale, i32 activation (0 CReLU, 1 SCReLU), i32 outputBuckets (1 or 8),
utf networkUuid, utf trainerCommit, i64 createdAtEpochSeconds,
i16 ftWeights[768][H], i16 ftBiases[H], i16 outputWeights[buckets][2H] (mover's half first), i32 outputBias[buckets]
```

`utf` is the string encoding of Java's `DataOutputStream.writeUTF`, as in version 1: an unsigned 16-bit byte length and then modified UTF-8. The converter accepts only ASCII from U+0001 to U+007F there, for which the two encodings agree.

| Engine | Version 1 file | Version 2 file |
|---|---|---|
| v0.6.0 to v0.9.0, the releases with a `.nnue` loader | loads | refused: `unsupported .nnue format version 2 (expected 1)` |
| with this change | loads as CReLU with 1 bucket, same scores as before | loads |

bullet's `quantised.bin` already stores the bucketed output weights bucket by bucket (its save format transposes them). `raw.bin` stores them input by input. The converter reads only `quantised.bin`.

## 4. Stage A: the offline comparison

Budget: one smoke run of about a minute and 4 training runs of about 8 minutes, 1.0 GPU hour planned, stop at 1.5 with repeated runs included. Evaluation under 1 hour. Files: `docs/engineering/investigations/2026-12-21-vnue-v2-output-head.md` and `-data/`. External: `../vex-nnue-work/vnue-v2/`.

### Task 1: trainer support for the missing cell

- [ ] Copy the study's `r3_tools` crate into the data folder. `run_scratch_ob8` gets a parameter `use_screlu: bool` that replaces `.crelu()` by `.screlu()` on both perspectives, and `main` stops insisting on `crelu` for 8 buckets. Nothing else changes.
- [ ] Smoke run of 1 superbatch with 200 batches: the save contains `raw.bin` and `quantised.bin` of the same sizes as `s_ob8`.
- [ ] Copy `eval_r3.py` as well and correct its layout check. `detect_ob8_layout` always evaluates with `crelu`, and it returns a default layout when there is no console log or no probe line in it. In the copy it takes the activation as a parameter, and a missing probe is an error. On `s_ob8` the copy must still give the study's results.
- [ ] Layout check on the smoke save with the copy (`--act screlu --ob 8 --console-log <log>`): the float evaluation agrees with bullet's printed probe evaluations within 0.05 cp, and the output line `ob8 layout verified` is there.

### Task 2: four runs

| Run | Head | Seed and data | Note |
|---|---|---|---|
| `s_screlu_ob8` | SCReLU, 8 | 20261222, `base` | the missing cell |
| `s_screlu_ob8_b` | SCReLU, 8 | 20261223, `c1b` | second seed |
| `s_screlu_b` | SCReLU, 1 | 20261223, `c1b` | second seed |
| `s_ob8_b` | CReLU, 8 | 20261223, `c1b` | second seed |

`s0a`, `s0b`, `s_screlu` and `s_ob8` are reused after a hash check. The study's `results/runs/<name>/accepted-*.json` has the hashes of the raw and quantised checkpoints of all four. `exported-nnue-sha256sums.txt` covers only the `.nnue` files of `s0a` and `s0b`, because the other two were never exported. With them every cell has the same two seed and data pairs.

- [ ] Before the first run, write and commit `protocol.md` with the rule of Task 3.
- [ ] Each run through `run_r3.py` with its integrity checks. A run with a NaN loss or a failed save is repeated once with the same seed. A second failure stops stage A.

### Task 3: the comparison

Primary measure: squared error on the 1,000,000-position `holdout.bf` at the raw scale, as the mean of both seeds relative to the mean of `s0a` and `s0b`. The holdout has been used for selection before, so two new sets act as further gates. They take part in the selection, so they are not an independent confirmation of the head that is selected. They are 3,000 general positions from puzzle game buckets 10 to 13, labelled by Stockfish 18 at 50,000 nodes, and 9,100 endgame positions with seed 2026122104, both free of overlap with the study's exclusion lists and its V3 sets, and committed with hashes before the first evaluation. They need no check against the new sets of the candidate qualification: those measure moves of other networks, and neither track waits for the other. As there, the script selects the puzzle buckets itself from the pinned parquet files.

The seed of a head that would be played is named first: the one with the lower holdout error. A head **passes** when all of these hold:
1. Its mean error is at least 1.0 percent below the reference mean, and each of its seeds is below both reference seeds.
2. On the new general set neither its mean error nor the error of its named seed is above the reference mean.
3. On the new endgame set neither its mean endgame classification nor that of its named seed is more than 0.5 points below the reference mean.
4. No perspective of any bucket exceeds the `int` limit of section 3. A head that needs the scalar loop has no future in the engine.

All sizes below are in points: d(X) = 100 * (mean error of X / mean error of the reference - 1), so the reference is 0 and an improvement is negative.

Selection, in this order:
1. SCReLU with 8 buckets is taken if it passes and its d is at least 1.0 below the lower d of the two single changes, whether or not those pass. It needs both changes in the engine and costs the most.
2. Otherwise only single changes that pass are considered. If one passes, it is taken. If both pass, the one with the lower d is taken, except that within 0.3 points of each other (about the difference between the reference seeds) CReLU with 8 buckets is taken, because its inference cost is one offset.
3. Otherwise no head is selected, also when the combination passes without the margin of rule 1.

The interaction, d(both) - d(SCReLU) - d(buckets), is reported with the seed spread. With two seeds it is a description and not a test.

Outcomes of stage A:
- No head is selected: the direction is closed with a null result. No engine work.
- A head is selected: report it with the table of all eight networks and both seeds in every column, and ask for stage B. Report beside it how the question of `s512_base` ended.

The decision after each stage gets an entry in `dev-entries/phase-25.md`.

## 5. Stage B: engine support for the selected head

Stage B needs a separate approval. All four cells must load and evaluate correctly, because the two single changes and the format cost the same tests. Only the selected head is measured and played.

| File | Change |
|---|---|
| `engine-core/.../eval/nnue/NnueNetwork.java` | version 2 header, `Activation`, buckets, per-bucket bias, `outputBucket` |
| `engine-core/.../eval/nnue/NnueEvaluator.java` | bucket offset, SCReLU formula, `int` check, score bound, debug breakdown |
| `engine-core/.../eval/nnue/NnueAccumulatorVectorOps.java` | `dotScrelu`, offset parameter for `dotCrelu` |
| `engine-core/.../eval/nnue/NnueOracle.java` | the same head in floating point, written independently |
| tests in `engine-core/src/test/.../eval/nnue/` | below. `NnueNetwork` is constructed in 4 test files, one of them in `engine-uci`, and the existing constructor stays |
| data folder: `convert_vnue_v2.py`, `parity_v2.py` | converter and integer reference |

### Task 4: format version 2

**Produces:** `enum Activation { CRELU, SCRELU }`; `Activation activation()`; `int outputBuckets()`; `int outputBias(int bucket)`; `static int outputBucket(int pieces, int buckets)`. `int outputBias()` stays for one bucket.

- [ ] **Step 1: failing tests** in `NnueNetworkLoaderTest`:
  - `loadV1GivesCreluAndOneBucket`: every field as today, `activation() == CRELU`, `outputBuckets() == 1`.
  - `loadV2ReconstructsEveryField` for 1 and 8 buckets and both activations, with 16 * H distinct output weights and 8 distinct biases, so that a wrong order fails.
  - `loadV2RejectsUnknownActivation` for -1 and 2, and `loadV2RejectsBucketCountsOtherThanOneAndEight` for 0, 2, 7, 9 and -8. The message names the value.
  - `loadV2RejectsUnsupportedArithmetic`: QA 254 and 256, QB 63 and 128, `outputScale` 0, -1 and 10,001, H 0 and 4,097. The same values that version 1 accepts today stay accepted there.
  - `loadV2RejectsTruncatedAndOversizedFiles`: one byte less and one byte more.
  - `loadRejectsVersion3`.
  - `outputBucketFollowsTheTable`: 2 and 5 give 0; 6 and 9 give 1; 10 and 13 give 2; 14 and 17 give 3; 18 and 21 give 4; 22 and 25 give 5; 26 and 29 give 6; 30 and 32 give 7; one bucket always gives 0.
- [ ] **Step 2:** `mvn -pl engine-core test -Dtest=NnueNetworkLoaderTest` fails on the new tests only.
- [ ] **Step 3:** implement. The existing public constructor delegates with `CRELU` and one bucket.
- [ ] **Step 4:** the same command passes. Commit.

### Task 5: inference

**Consumes:** Task 4. **Produces:** `static long dotCrelu(short[] us, short[] them, int[] outWeights, int offset, int qa)` and `static long dotScrelu(...)` with the same parameters; `static long dotScreluScalar(short[] us, short[] them, short[] outWeights, int offset, int qa)`; `static boolean dotFitsInt(short[] outWeights, int width, int factor)`, true when `factor * sum(|w|)` fits an `int` for every half of every bucket (`factor` is QA for CReLU and QA^2 for SCReLU).

- [ ] **Step 1: failing tests**
  - `NnueAccumulatorVectorOpsEquivalenceTest`: `dotScrelu` equals `dotScreluScalar` for widths 8, 250, 256, 384 and 512 (250 has a scalar tail), activations below 0, at 0, at QA and above QA, weights from -127 to 127, offsets 0 and 7 * 2H.
  - `screluIsExactAtTheIntLimit`: one half with sum(|w|) = 33,025 (255 weights of 129 and one of 130) and every activation at QA gives exactly 2,147,450,625. These weights are legal `i16` values above the training clip of 127, with which 256 weights reach only 32,512. With 33,026 (the last weight 131) `dotFitsInt` is false, and the evaluator returns the scalar result 2,147,515,650 before scaling.
  - `bucketFollowsTheBoard` (new, in `NnueIncrementalVsRebuildFuzzTest`): through make and unmake of a capture from 30 to 29 pieces, an en passant capture from 6 to 5, a capturing promotion from 10 to 9 and a null move, `networkScore` equals a fresh evaluator after `reset(board)`.
  - The existing fuzz test runs with a synthetic version 2 network of 8 distinct buckets as well.
  - `v2WithEqualBucketsEqualsV1`: Empyrean I's weights written as version 2 with CReLU and 8 identical buckets give the same score as the version 1 file on every corpus position. The test also asserts that every version 1 score in the corpus lies inside the score bound.
  - `v2ScoreIsBounded`: a synthetic network whose head would give 200,000 cp returns 30,000, and -30,000 for the mirrored case. A version 1 network is not bounded.
  - `NnueOracleTest`: integer and floating-point score differ by at most 1 cp on synthetic networks of all four heads, computed on the same quantised weights.
  - The mirror-symmetry test for a version 2 network with 8 buckets.
- [ ] **Step 2:** they fail for the right reason (missing methods, then wrong values).
- [ ] **Step 3:** implement as in section 3. The bucket is `NnueNetwork.outputBucket(Long.bitCount(board.getAllOccupancy()), buckets)`.
- [ ] **Step 4:** `mvn -pl engine-core,engine-uci -am test` passes.
- [ ] **Step 5:** `--bench` at depth 13 with Empyrean I still searches 4,511,289 nodes and with Classical the count of develop. Commit.

### Task 6: converter and parity

- [ ] `convert_vnue_v2.py QUANTISED.bin OUT.nnue NAME HIDDEN ACTIVATION BUCKETS SCALE`, based on the study's `convert_vnue.py`: rank flip, accumulator bounds, the `int` limit per bucket and perspective, version 2 header.
- [ ] `parity_v2.py`: integer reference in numpy from `quantised.bin` against the engine's network score, on at least 25 positions per bucket (200 in total) for all four heads. All exact. Bucket 0 uses positions that Classical does not own, for example KRPKR and KPvKP.
- [ ] The network that will be played is fixed here, before any native timing or engine gate: the named seed of the selected head, with `SCALE` = the `scale_b10` that `fit_scale_b10` in `eval_r3.py` fits for it on the same data as for every earlier network (Empyrean I: 444). The converted file is hashed and the hash is committed. The scale is not changed afterwards.
- [ ] Step at a bucket boundary, for information: on 2,000 positions with 30, 26, 22, 18, 14, 10 and 6 pieces, the difference between the scores of the position's bucket and the one below. Median and 95th percentile in cp.

### Task 7: native cost

`tools/native-bench-pairs.ps1`, 7 pairs, depth 13, `-MinFreeMiB 4096`, exclusive lock, with a variants file and the command form of Task 4 of the candidate qualification plan. `tools/bench_gate.py <out>/runs.json --reference <name> --candidate <name>` checks the runs and the node counts. The limits below are applied to its `median_time_ratio`. Its verdict `WARN` (above 1.03) ends with status 0 and still exceeds the limit here.

| Comparison | Same tree | Limit |
|---|---|---|
| Empyrean I, version 1 file: this branch against develop | yes, 4,511,289 nodes | median ratio at most 1.03 |
| Empyrean I as version 2 with 8 identical buckets against its version 1 file | yes | median ratio at most 1.03 |
| Classical: this branch against develop | yes | median ratio at most 1.03 |
| SCReLU, only if selected | no such pair exists, because the activation changes every score | see below |

For SCReLU the cost is measured per evaluation, with the file fixed in Task 6 against Empyrean I, on the same build and natively. The existing `evalThroughput` in `NnueCorpusBenchmarkTest` is not used, because it times the position parsing and the accumulator rebuild as well. A new benchmark method prepares 64 positions once (8 per bucket, one evaluator each, `reset` done before the clock starts) and times only `networkScore`: 10 warmup rounds, then 20 measured rounds of 1,000,000 calls per network, alternating between the networks, median of the rounds. The results are summed into a value that is printed, so that the calls are not removed.

Projected share = (median time per call of the new file - that of Empyrean I) * E / T. E is the number of `evaluate` calls in Empyrean I's depth 13 bench that reach `networkScore`, counted once in an untimed run. T is the median time of that bench in this session. Limit: 10 percent.

Memory: peak working set and private memory after a depth 13 search, 3 runs. The version 2 file with 8 buckets is 7 KiB larger. More than 16 MiB of difference is unexplained and stops the task.

### Task 8: qualification and one match

The opponent is Empyrean I, for the gates and for the match. If `s512_base` was accepted before, the owner can name it as the opponent instead, in the approval of stage B and not later. The gates, the launch note and the outcome table then name `s512_base`, and the result is a statement about that opponent only.

- [ ] The correctness checks and the tactical and endgame gates of Task 3 of the candidate qualification plan, against the opponent, with new positions (mates from puzzle buckets 14 to 17, endgame seed 2026122105).
- [ ] One SPRT of the selected head against the opponent, both sides on the new engine jar: 0 against 10 Elo, alpha = beta = 0.05 (one candidate, so the LLR bounds are -2.944 and +2.944, not the 3.664 of the other plan), cap 10,000 games, 5+0.05, Hash 16, one thread, concurrency 6, opening seed 2026122103, two-sided resign rule. Simulated for this rule with independent games, which approximates the paired openings of the match (section 4 of the candidate qualification plan): a true 0 is accepted in 4.2 percent and undecided in 6.2 percent of runs, and a true +10 is accepted in 89.9 percent. The rule for wrong adjudications of that plan applies with `--alpha 0.05`: the corrected LLR has to reach the bound for twice that alpha, 2.197, or the verdict is "undecided". The launch note, the host gate and monitor, the time limit of 8 hours with its stop procedure, the validity checks and the outcome table are those of the candidate qualification plan, with these bounds and names. The rule about who starts a match is the same as well: the owner, after a separate word for this match.

The file that is played is the one fixed in Task 6. The result is evidence about that network, not about its head in general.

## 6. Wider networks

H=384 and H=512 with the new head are not part of this plan. They become a proposal of their own when one of these is measured:
- the selected head is accepted in its match, or
- `s512_base` is accepted in its match, which would show that width pays for its cost in Vex.

Width alone took 1.07 (H=384), 1.11 (H=512) and 1.36 (H=1,024) times as long as H=256 on an identical tree in WSL. H=1,024 is not worth proposing at that cost.

## 7. Stopping conditions

1. Stage A: no head is selected, or the GPU budget of 1.5 hours is used up.
2. Version 1 parity breaks: any changed score, node count or loader result for Empyrean I that a fix inside the task does not remove.
3. A cost limit of Task 7 is exceeded after one round of improvement to the kernel. Report the numbers and ask.
4. A gate of Task 8 fails for the selected head. No second head is tried without a new approval.
5. The match ends undecided or rejected. The result is recorded. No extension, no second seed, no other head in its place.
6. Budgets: 3 native timing sessions, 1 match, 10,000 games.

## 8. Failure cases the plan must catch

| Failure | Caught by |
|---|---|
| Output weights read input by input instead of bucket by bucket, which still looks like a playable network | distinct weights in the loader test, integer parity in every bucket, bullet's probe evaluations |
| The bucket is taken from a parent position after a capture or en passant | `bucketFollowsTheBoard` |
| An `int` sum wraps for a network with large weights | the check per half and bucket, the test at 33,025 and 33,026 |
| A score enters the mate range | the score bound and its test |
| The new path slows down Empyrean I, which users have | the first line of Task 7 |

## 9. Settled decisions, and the execution prompt

Settled by the owner's approval of 2026-12-21:

1. Stage A as described: the smoke run, four trainings, one repeat of a failed run, at most 1.5 GPU hours, and the selection rule of Task 3 without changes.
2. Stage B only after stage A has selected a head and the question of `s512_base` is closed (section 1), with its own approval, which also names the opponent.
3. One head and one match, H=256 only.

Execution prompt for stage A, to be sent by the owner:

> Execute stage A (Tasks 1 to 3) of `docs/superpowers/plans/2026-12-21-vnue-v2-output-head.md`, revision 2, as merged into develop with #565, in the repository `coeusyk/chess-engine`. Tracking: #563. Read the plan completely first, then `docs/architecture/research/nnue/2026-12-21-vnue-v2-inference-sources.md`, `docs/engineering/investigations/2026-12-21-empyrean-direction-study-verification.md`, `docs/engineering/host-reservation.md` and `CLAUDE.md`.
>
> Objective: train the missing SCReLU head with 8 buckets and a second seed for each new head at H=256, compare all four heads offline by the rule in Task 3, and report which head, if any, justifies engine work.
>
> Setup: a new worktree from `origin/develop` on a `research/` branch. Tools and inputs are in `../vex-nnue-work` (bullet at `d8a6bee2`, `successor/slice2/base/train.bf`, `successor/slice2/c1b/train.bf`, `direction-study/runs`). New artifacts go to `../vex-nnue-work/vnue-v2/` with a `SHA256SUMS` file. Check the hashes of all inputs before use, as Task 2 lists them.
>
> Work in this order. The trainer change, the corrected layout check, the two new position sets and `protocol.md` with the rule of Task 3 come first and need no exclusive reservation. Commit the protocol and the set hashes. Then the smoke run and its layout check, then `s_screlu_ob8`, `s_screlu_ob8_b`, `s_screlu_b` and `s_ob8_b` with the seeds and data of Task 2, then the offline comparison.
>
> Host: `../vex-host.lock`, `flock -x` for the smoke run and for each training run on its own, `flock -s` for builds, position sets and evaluations on the CPU, never nested. The candidate qualification (#562) runs at the same time. Its shared searches and this track's shared work run side by side, in pieces of at most 15 minutes and with at most 6 worker processes. Read #562 and #563 before the training block, never start a run while a match or a native timing session holds the host, announce the block on #563 before it starts and after it ends, and log every exclusive reservation in UTC.
>
> Budget: 1.5 GPU hours in total, counted as the wall time of the smoke run, the four runs and any repeat. Do not start a run that would exceed it.
>
> Authorized: the smoke run of Task 1, the four training runs of Task 2, one repeat with the same seed of a run that ended with a NaN loss or a failed save, the offline comparison, commits and pushes on the research branch, and one docs-only PR with the record, assigned to the owner, which may be merged. Not authorized: anything of stage B, Java changes, a new file format in the engine, any other training run, seed, dataset or hyperparameter, matches, native benchmarks, or weight publication.
>
> Acceptance: the protocol file is committed before the first run, and its rule is that of Task 3 without changes. All eight networks have recorded hashes, and the four with 8 buckets pass the corrected layout check. The table shows both seeds of every head on the holdout and on the two new sets, the interaction with the seed spread, and sum(|w|) per bucket and perspective.
>
> Stop and report when an input hash differs, when a run fails twice, when the GPU budget is reached, when something is needed that the plan does not cover, and always after the comparison. A null result is a valid result and is reported as such. An offline gain is never described as a gain in playing strength. Never read, commit or print positions from `recovered_114`. No absolute local paths in committed files.
>
> Report: the table, the selected head or the null result with the clause of the rule that decided it, the seed that would be played, the GPU time used, the reservations and every deviation. If a head is selected, say that stage B needs its own approval and that it also waits for the outcome of `s512_base` in #562. Do not begin it.

The prompt for stage B is written after stage A, because the selected head decides which measurements of Task 7 apply.

## 10. Execution record

- **Approved revision and approval reference:** revision 2, by the owner on 2026-12-21, first for stage A (merged via PR #565, `0785271d`) and then for stage B up to the prepared match, with `s512_base` as the opponent named in that approval. The owner approved the match on 2026-12-22. The merge of the engine change needs a separate approval.
- **Slice progress and verification evidence:** Stage A (Tasks 1 to 3) completed on branch `research/vnue-v2-output-head` (`protocol.md` and new validation sets frozen at `37c0513d` before training; report at `docs/engineering/investigations/2026-12-21-vnue-v2-output-head.md`; Phase 25 entry in `dev-entries/phase-25.md`). Total GPU run wall time `2,054.4 s` (`0.571` of `1.5` GPU hours), zero retries. Frozen Task 3 Rule 1 selected `screlu_ob8` (named seed `s_screlu_ob8`, `d = -4.092`, margin `-1.383` over `screlu_ob1` at `-2.709`; interaction `+0.406` points). All four 8-bucket networks passed corrected layout verification (`<= 0.0002 cp` float error) and all eight networks satisfied the `int32` perspective limit.
- **Plan review:** an independent read-only review on 2026-12-21 raised 14 points about this plan, three of them shared with the candidate qualification plan. All were accepted, and each correction was checked against the final text. There was no second independent review.
- **Stage B, Tasks 4 to 7 and the gates of Task 8:** done on 2026-12-21, all registered gates passed. Engine commit `1a8822d6` on `feat/vnue-v2-output-head`. Protocol, tools and results are in `docs/engineering/investigations/2026-12-21-vnue-v2-output-head-data/stage-b/`, the record is `docs/engineering/investigations/2026-12-21-vnue-v2-stage-b.md`. Native timing sessions used: 1 of 3. The round of kernel improvement was not needed. Matches played before the approval of 2026-12-22: 0 of 1. The final independent review had no blocking finding, and its material findings are resolved or recorded in section 9 of the record.
- **Stage B, the match of Task 8:** played on 2026-12-22, 1 of 1. Valid, `COMPLETE_BOUNDARY` after 742 games (197 wins, 248 losses, 297 draws), LLR -2.971 as recorded and -3.026 after the adjudication check. Verdict: rejected. The evaluator check needed the whole PGN, because the registered command over 400 games cannot give the 360 searches per side of the plan. Stopping condition 5 applies, so nothing else is matched under this plan. Result, validity checks and recommendation: sections 11 to 13 of the stage B record.
- **Acceptance:** the owner accepted the result on 2026-12-22. Stage B is completed with a rejected challenger. Another session on the host broke no invalidation rule, but the rule of section 2 of the candidate qualification plan about work beside a match was not fully kept (section 11 of the record, deviation 2).
- **Outstanding work and next action:** none under this plan. The engine change in #572 stays unmerged by the owner's decision, because no accepted network needs version 2 of the format. A comparison of the heads at H=512 is a proposal of its own (section 6).
- **Integrated verification and final review status:** Stage A offline verification complete (`test_selection_rule.py` 10/10, `s_ob8` regression check exact, external and committed `SHA256SUMS` verified). One independent read-only review found no blocking or material issues; its three minor documentation clarifications were applied.
