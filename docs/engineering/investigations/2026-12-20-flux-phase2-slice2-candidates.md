# Flux second phase: Slice 2 isolated candidate experiments (Session 1, depth 16, and independent review)

Date: 2026-12-20. Tracked in #545 under Flux (#400). Plan: `docs/superpowers/plans/2026-12-20-throughput-after-empyrean.md` (revision 2, merged in #549 at `1bce639f`). Baseline report and committed hypothesis ranking: `docs/engineering/investigations/2026-12-20-flux-phase2-baseline.md` (`77c9260f`). Transposition-table assessment: `docs/engineering/investigations/2026-12-20-flux-phase2-tt-probe-assessment.md`.

## 1. Frozen baseline and jars

| Variant | Branch / archive tag | Tip commit | Jar SHA-256 |
|---|---|---|---|
| `ref` | `origin/develop` | `af6c507f` | `400df79efaaf431d0966a2042389b841b55d70d3d1a00e904789bed313876725` |
| `cand1-fused` | `perf/nnue-fused-onmake` | `403a0ca8` (benchmarked jar); `88b0f1c7` (review follow-up tests/javadoc only) | `9052dc14ba0d9bb7c04060595d373f0e44214a870603559dc0461583b60c7776` |
| `cand2-dot` | `archive/nnue-dot-reduce` | `31c7f4c4` | `2b59d9f7286ef20d5462d31912aacf6d7c4bc54cee7f89854cd877929e571519` |
| `cand3-evcache` | `archive/classical-eval-cache` | `afda9d46` | `27e541f94b7fb2b555720557431a46e1386d3bac31e342bdb74f4b719054bb95` |
| `cand4-order` | `archive/order-moves-fastpath` | `d2282dc3` | `3bdb7420e5ea0e9b07b5421e59705e35991f7f9b9da784b98465a7c89241e482` |
| `cand5-evmicro` | `archive/classical-eval-micro` | `f09aff60` | `2c4550d67f6acb35a4cac94d21044720e83b0f2ce9beb2d7914822c959683780` |

Empyrean I network SHA-256: `490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748` (unchanged).

Each evaluator is measured against its own frozen baseline. Nodes per second is diagnostic only (comparable only at equal node counts) and never used as strength evidence.

## 2. Native Windows benchmark sessions

All sessions held the host lock named by `VEX_LOCK` exclusively (`docs/engineering/host-reservation.md`) (`flock -x -w 3600`). Confidence intervals use the preregistered 95% percentile bootstrap (10,000 resamples) over per-round log time ratios (`bootstrap_ci.py`).

### Classical Session 1 (`s1-classical/runs.json`, depth 13, 7 rotating pairs, `4,393,349` nodes)
- Exclusive reservation: `2026-12-20T12:15:43Z` to `2026-12-20T12:24:08Z`. Preflight: CPU `6.5%`, free `6,576.0 MiB`.
- Note on host noise: pair 1 recorded `ref=8,780 ms`, while pairs 2 to 7 ranged `9,291` to `10,652 ms`. Identical-bytecode non-target variants (`cand1-fused`, `cand2-dot`) read `1.0281` and `0.9901`.

| Candidate | Median ratio | Min | Max | 95% CI lo | 95% CI hi | `bench_gate.py` | Verdict |
|---|---:|---:|---:|---:|---:|---|---|
| `cand1-fused` (non-target) | 1.0281 | 0.9737 | 1.1005 | 1.0007 | 1.0539 | PASS | Identical Classical code |
| `cand2-dot` (non-target) | 0.9901 | 0.9722 | 1.0923 | 0.9839 | 1.0418 | PASS | Identical Classical code |
| `cand3-evcache` (target: Classical) | 1.0296 | 0.9487 | 1.0538 | 0.9909 | 1.0416 | PASS | Rejected, archived |
| `cand4-order` (target: Both) | 1.0710 | 1.0190 | 1.1706 | 1.0497 | 1.1226 | FAIL | Rejected, archived |
| `cand5-evmicro` (target: Classical) | 1.0152 | 0.9427 | 1.1459 | 0.9911 | 1.0736 | PASS | Rejected, archived |

### Empyrean I Session 1 (`s1-nnue/runs.json`, depth 13, 7 rotating pairs, `4,511,289` nodes)
- Initial attempt at `12:23:31Z` stopped cleanly at preflight (`cpu=14.8%`, `free=1,197.0 MiB < 4,096`).
- Completed run: `2026-12-20T13:00:10Z` to `2026-12-20T13:05:28Z`, exit 0. Preflight: CPU `8.3%`, free `5,909.0 MiB`.

| Candidate | Median ratio | Min | Max | 95% CI lo | 95% CI hi | `nps_ratio` (diag) | `bench_gate.py` | Verdict |
|---|---:|---:|---:|---:|---:|---:|---|---|
| `cand1-fused` | **0.9521** | 0.8955 | 1.0024 | 0.9233 | 0.9699 | 1.0449 | PASS | **Leading candidate (advances to S2)** |
| `cand2-dot` | 1.0064 | 0.9326 | 1.0846 | 0.9583 | 1.0303 | 0.9938 | PASS | Rejected, archived |

Per-pair ratios (`s1-nnue`): `cand1-fused` `0.9220, 0.9590, 1.0024, 0.8955, 0.9354, 0.9521, 0.9587` (6 of 7 strictly below `1.00`); `cand2-dot` `0.9417, 1.0846, 1.0126, 0.9326, 0.9595, 1.0114, 1.0064`.

### Empyrean I extended tier (`d16-nnue/runs.json`, depth 16, 5 rotating pairs, `40,574,232` nodes)
- Exclusive reservation: `2026-12-20T13:06:03Z` to `2026-12-20T13:23:08Z`, exit 0. Preflight: CPU `10.4%`, free `10,146.0 MiB`.

| Candidate | Median ratio | Min | Max | 95% CI lo | 95% CI hi | `nps_ratio` (diag) | `bench_gate.py` | Verdict |
|---|---:|---:|---:|---:|---:|---:|---|---|
| `cand1-fused` | **0.9274** | 0.8835 | 0.9341 | 0.9013 | 0.9314 | 1.0801 | PASS | **Strong confirmed win (5/5 pairs)** |

Per-pair times (`d16-nnue`):
- pair 1: `ref=97,288 ms`, `cand1-fused=90,874 ms` (`0.9341`)
- pair 2: `ref=98,109 ms`, `cand1-fused=90,837 ms` (`0.9259`)
- pair 3: `ref=97,279 ms`, `cand1-fused=90,219 ms` (`0.9274`)
- pair 4: `ref=101,752 ms`, `cand1-fused=89,900 ms` (`0.8835`)
- pair 5: `ref=103,884 ms`, `cand1-fused=96,620 ms` (`0.9301`)

### Empyrean I Session 2 (`s2-nnue/runs.json`, depth 13, 7 rotating pairs, `4,511,289` nodes)
- Independence (rule 2): Windows restarted at `2026-12-20T14:46:01Z` (System event 1074, a restart started from the Start menu under the owner's account, not by an agent; `LastBootUpTime` `14:47:10Z`). That is after Session 1 (`13:00Z` to `13:05Z`) and before Session 2. The UTC date was still 2026-12-20, so the restart is the basis, not the calendar day.
- Exclusive reservation: requested and granted at `2026-12-20T19:43:09Z`, released at `19:46:14Z`, exit 0. Command: `flock -x -w 3600 ../vex-host.lock pwsh -NoProfile -NonInteractive -File C:\tmp\vex-flux2-545\run-s2-nnue.ps1`. GPU at lock time: `8%`, `1,684 MiB`, no compute process. Preflight: CPU `5.6%`, free `14,618.0 MiB`.
- Same runner and jars as Session 1: `native-bench-pairs.ps1` SHA-256 `739ec416...` (identical to `af6c507f` and develop), `ref` `400df79e...`, `cand1-fused` `9052dc14...` (`s2-nnue/jar-sha256.json`).

| Candidate | Median ratio | Min | Max | 95% CI lo | 95% CI hi | `nps_ratio` (diag) | `bench_gate.py` |
|---|---:|---:|---:|---:|---:|---:|---|
| `cand1-fused` | **0.9534** | 0.9351 | 0.9615 | 0.9411 | 0.9549 | 1.0540 | PASS |

Per-pair ratios (`s2-nnue`): `0.962, 0.954, 0.943, 0.935, 0.953, 0.954, 0.936` (7 of 7 below `1.00`).

### Pooled Session 1 and Session 2 (14 rounds, preregistered method)

`python3 bootstrap_ci.py --reference ref --runs s1-nnue/runs.json s2-nnue/runs.json` (10,000 resamples, seed `20261220`):

| Candidate | n | Median ratio | Min | Max | 95% CI lo | 95% CI hi | Time change | Equal-node throughput | Same nodes |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `cand1-fused` | 14 | **0.9527** | 0.8955 | 1.0024 | **0.9349** | **0.9592** | -4.73% | +4.96% | True |

## 3. WSL diagnostic comparisons (5 rotating rounds, depth 13, diagnostic only)

Not used for retention decisions (plan section 4 requires native paired sessions).

| Evaluator | Candidate | Median ratio | Round range | Same nodes |
|---|---|---:|---:|---|
| Empyrean I (`--eval-type NNUE`) | `cand1-fused` | **0.9376** | `0.8572` to `0.9707` | True (5/5 faster) |
| Empyrean I (`--eval-type NNUE`) | `cand2-dot` | 0.9979 | `0.9165` to `1.0155` | True |
| Classical | `cand3-evcache` | 1.0079 | `0.8171` to `1.0443` | True |
| Classical | `cand5-evmicro` | 0.9967 | `0.9189` to `1.0115` | True |

## 4. Per-candidate summary and disproven assumptions

### Candidate 1: `perf/nnue-fused-onmake` (`403a0ca8` benchmarked; `88b0f1c7` review test/javadoc follow-up)
- Prediction (Slice 1): `0.89` to `0.93` on Empyrean I. Measured: **`0.9521`** at depth 13 (`4.79%` less time) and **`0.9274`** at depth 16 (`7.26%` less time).
- Change: 231 insertions, 4 deletions across `NnueAccumulatorVectorOps.java`, `NnueEvaluator.java`, and `NnueAccumulatorVectorOpsEquivalenceTest.java`. Replaced 2x `System.arraycopy` plus separate `remove`/`add` loops with single-pass fused kernels (`copySubAdd`, `copySubAddSub`, `copySubAddSubAdd`) reading parent accumulator once and writing child accumulator once, preserving exact 16-bit wraparound arithmetic. Follow-up `88b0f1c7` adds test coverage and javadoc sync with zero production logic change.
- Section 5 verification:
  - `mvn -B -pl engine-core,engine-tuner -am test` (on `403a0ca8`): `engine-core` 971 run, 0 failures, 0 errors, 6 skipped; `engine-tuner` 210 run, 0 failures, 0 errors, 1 skipped.
  - Review follow-up tests (on `88b0f1c7`): `NnueFusedOnMakeMoveTypeTest`, `NnueAccumulatorVectorOpsEquivalenceTest`, `NnueIncrementalVsRebuildFuzzTest`, `FeatureExtractorMoveTypeTest`: 21 run, 0 failures, 0 errors, 0 skipped.
  - 31-row Empyrean I reference vector: exact match (`4,511,289` nodes).
  - 364-position level-2 ordered node-trace hash (depth 7, Hash 16): Classical `f834fdd08b22a92e` exact match; Empyrean I `700861f6df60173b` exact match.
  - 364-position NNUE `eval` output parity vs `ref`: exact match (`2,192` lines).
  - 100-search `NnueDebug` accumulator rebuild check (`accumulators.sh`, `quiet.epd`): `100 of 100`, `5,407,507` nodes, `0` desync reports.
- Independent read-only code review (`af6c507f..403a0ca8`): **no confirmed defects found**. Non-blocking notes on rare move-type test coverage, `Short.MIN_VALUE` boundary test, stale `arraycopy` javadoc, and `FeatureExtractor.forEachChange` cross-reference were addressed in `88b0f1c7`.
- Retention verdict: **retained**. Rule 1, the section 5 checks above, all pass. Rule 2 passes: Session 1 median `0.9521`, independent Session 2 median `0.9534`, and the pooled 14-round 95% CI `[0.9349, 0.9592]` lies entirely below `1.00`. Rule 3 passes: Classical non-target median `1.0281` (at most `1.03`), gate PASS. Rule 4 passes: the gain is above the 3% guideline, and the change is local to the accumulator update, with no new shared state, concurrency or memory-ordering reasoning.
- Integration: #558 into develop.

### Candidate 2: `archive/nnue-dot-reduce` (`31c7f4c4`)
- Prediction (Slice 1): `0.958` to `0.974` on Empyrean I.
- Disproven assumption: replacing `Int512Vector.reduceLanes(VectorOperators.ADD)` with `sum.intoArray(scratch, 0)` plus a scalar loop did **not** yield a speedup on native Windows Zulu `21.0.10` (`1.0064`, CI `[0.9583, 1.0303]`) or WSL OpenJDK `21.0.13` (`0.9979`). The `5.3%` JFR attribution at `reduceLanesTemplate` did not translate to an end-to-end gain, consistent with the `3.2 ns/call` micro-bench delta.
- Status: **rejected and archived**.

### Candidate 3: `archive/classical-eval-cache` (`afda9d46`)
- Prediction (Slice 1): `0.951` to `0.970` on Classical (from `32.73%` repeat rate and `20.5%` inclusive share).
- Disproven assumption: a direct-mapped 1 MiB (`65,536`-entry) cache did **not** beat its lookup, cache-miss, and per-`Searcher` zero-fill cost (31 MiB allocated and zeroed per bench, competing with the 16 MiB TT).
- Evidence: native Classical Session 1 `1.0296` (CI `[0.9909, 1.0416]`); WSL diagnostic `1.0079`.
- Status: **rejected and archived**.

### Candidate 4: `archive/order-moves-fastpath` (`d2282dc3`)
- Prediction (Slice 1): `0.978` to `0.991` on both evaluators.
- Disproven assumption: exact stable 3-way partition (`>0`, `==0`, `<0`) with scratch arrays was **7.1% slower** than in-place insertion sort due to the extra writeback pass and 3-way branch misprediction.
- Evidence: native Classical Session 1 `1.0710` (CI `[1.0497, 1.1226]`, gate **FAIL** in every round).
- Status: **rejected and archived**.

### Candidate 5: `archive/classical-eval-micro` (`f09aff60`)
- Prediction (Slice 1): `0.982` to `0.989` on Classical.
- Evidence: native Classical Session 1 `1.0152` (CI `[0.9911, 1.0736]`); WSL diagnostic `0.9967`.
- Status: **rejected and archived** (within noise; no speedup demonstrated).

## 5. Slice 3 combination note

Because `cand1-fused` is the sole surviving optimization (ranks 2 to 5 rejected and archived; code-level TT work deferred per `2026-12-20-flux-phase2-tt-probe-assessment.md`), there are no other optimizations to stack. Independent Empyrean I Session 2 passed, so `cand1-fused` went directly to its integration PR (#558) under the owner's authorization. Classical is unchanged (gate PASS `1.0281` in Session 1). The combined result of the phase is therefore the result of `cand1-fused` alone: Empyrean I median `0.9527` at depth 13 (14 rounds) and `0.9274` at depth 16 (5 rounds), and Classical unchanged. That is short of the 20 percent research aim, which plan section 7 does not count as a failure.
