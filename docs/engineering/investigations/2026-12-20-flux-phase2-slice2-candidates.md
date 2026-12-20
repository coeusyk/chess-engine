# Flux second phase: Slice 2 isolated candidate experiments (Session 1 and WSL diagnostics)

Date: 2026-12-20. Tracked in #545 under Flux (#400). Plan: `docs/superpowers/plans/2026-12-20-throughput-after-empyrean.md` (revision 2, merged in #549 at `1bce639f`). Baseline report and committed hypothesis ranking: `docs/engineering/investigations/2026-12-20-flux-phase2-baseline.md` (`77c9260f`).

## 1. Frozen baseline and jars

| Variant | Branch | Tip commit | Jar SHA-256 |
|---|---|---|---|
| `ref` | `origin/develop` | `af6c507f` | `400df79efaaf431d0966a2042389b841b55d70d3d1a00e904789bed313876725` |
| `cand1-fused` | `perf/nnue-fused-onmake` | `403a0ca8` | `9052dc14ba0d9bb7c04060595d373f0e44214a870603559dc0461583b60c7776` |
| `cand2-dot` | `perf/nnue-dot-reduce` | `31c7f4c4` | `2b59d9f7286ef20d5462d31912aacf6d7c4bc54cee7f89854cd877929e571519` |
| `cand3-evcache` | `perf/classical-eval-cache` | `afda9d46` | `27e541f94b7fb2b555720557431a46e1386d3bac31e342bdb74f4b719054bb95` |
| `cand4-order` | `perf/order-moves-fastpath` (`archive/order-moves-fastpath`) | `d2282dc3` | `3bdb7420e5ea0e9b07b5421e59705e35991f7f9b9da784b98465a7c89241e482` |
| `cand5-evmicro` | `perf/classical-eval-micro` | `f09aff60` | `2c4550d67f6acb35a4cac94d21044720e83b0f2ce9beb2d7914822c959683780` |

Empyrean I network SHA-256: `490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748` (unchanged).

Each evaluator is measured against its own frozen baseline. Nodes per second is diagnostic only and never used as strength evidence.

## 2. Native Windows Session 1 (Classical completed; Empyrean I blocked at preflight)

Exclusive reservation: `2026-12-20T12:15:43Z` to `2026-12-20T12:24:08Z`, holding `VEX_LOCK=/home/coeusyk/projects/vex-host.lock`.
- **Classical Session 1** (`s1-classical/runs.json`, depth 13, 7 rotating pairs, preflight CPU `6.5%`, free `6,576.0 MiB`): completed cleanly. All 6 variants searched `4,393,349` nodes across all 7 pairs (`same_nodes=true`).
  - Note on host noise: pair 1 recorded `ref=8,780 ms`, whereas pairs 2 to 7 ranged `9,291` to `10,652 ms`. Identical-bytecode non-target variants (`cand1-fused` and `cand2-dot`) read `1.0281` and `0.9901` respectively.
- **Empyrean I Session 1** (`variants-nnue.json`): **stopped cleanly at preflight** (`cpu_mean_percent=14.8`, `free_mib=1,197.0 < 4,096`). Windows reported `vmmemWSL` holding `11,526.8 MiB` (while WSL `used` was `2,155 MiB` and `buff/cache` was `9,667 MiB`). A later read-only check at `12:45Z` showed `FreeMiB=2,718.4`, `CPU=7.2%`, still below the `4,096 MiB` floor. Per `docs/engineering/host-reservation.md` rule 3, no retry loop was run.

### Classical Session 1 results (depth 13, 7 rotating pairs, 10,000-resample bootstrap CI on log ratios)

| Candidate | Median ratio | Min | Max | 95% CI lo | 95% CI hi | `bench_gate.py` | Verdict |
|---|---:|---:|---:|---:|---:|---|---|
| `cand1-fused` (non-target) | 1.0281 | 0.9737 | 1.1005 | 1.0007 | 1.0539 | PASS | Identical Classical code; host noise check |
| `cand2-dot` (non-target) | 0.9901 | 0.9722 | 1.0923 | 0.9839 | 1.0418 | PASS | Identical Classical code; host noise check |
| `cand3-evcache` (target: Classical) | 1.0296 | 0.9487 | 1.0538 | 0.9909 | 1.0416 | PASS | Not retained |
| `cand4-order` (target: Both) | 1.0710 | 1.0190 | 1.1706 | 1.0497 | 1.1226 | FAIL | Rejected, archived |
| `cand5-evmicro` (target: Classical) | 1.0152 | 0.9427 | 1.1459 | 0.9911 | 1.0736 | PASS | Not retained |

## 3. WSL diagnostic comparisons (5 rotating rounds, depth 13, diagnostic only)

Not used for retention decisions (plan section 4 requires native paired sessions). Collected under `flock -s` after `s1-nnue` hit the host memory floor.

| Evaluator | Candidate | Median ratio | Round range | Same nodes |
|---|---|---:|---:|---|
| Empyrean I (`--eval-type NNUE`) | `cand1-fused` | **0.9376** | `0.8572` to `0.9707` | True (5/5 rounds faster) |
| Empyrean I (`--eval-type NNUE`) | `cand2-dot` | 0.9979 | `0.9165` to `1.0155` | True |
| Classical | `cand3-evcache` | 1.0079 | `0.8171` to `1.0443` | True |
| Classical | `cand5-evmicro` | 0.9967 | `0.9189` to `1.0115` | True |

Note on `cand2-dot`: OpenJDK `21.0.13` on WSL showed only a `3.2 ns/call` micro-bench gain (`25.80` to `22.56 ns/call`), whereas native Windows Zulu `21.0.10` depth-16 JFR attributed `5.3%` self time to `IntVector.reduceLanesTemplate` inside `Int512Vector.reduceLanes`. Native Windows measurement is required to resolve whether the bottleneck is Zulu-specific or JFR attribution skid.

## 4. Per-candidate summary and disproven assumptions

### Candidate 1: `perf/nnue-fused-onmake` (`403a0ca8`)
- Prediction (Slice 1): `0.89` to `0.93` on Empyrean I.
- Change: 231 insertions, 4 deletions across `NnueAccumulatorVectorOps.java`, `NnueEvaluator.java`, and `NnueAccumulatorVectorOpsEquivalenceTest.java`. Replaced 2x `System.arraycopy` plus separate `remove`/`add` loops with single-pass fused kernels (`copySubAdd`, `copySubAddSub`, `copySubAddSubAdd`) reading parent accumulator once and writing child accumulator once, preserving exact 16-bit wraparound arithmetic.
- Verification completed (section 5):
  - `mvn -B -pl engine-core,engine-tuner -am test`: `engine-core` 971 run, 0 failures, 0 errors, 6 skipped; `engine-tuner` 210 run, 0 failures, 0 errors, 1 skipped.
  - 31-row Empyrean I reference vector: exact match (`4,511,289` nodes).
  - 364-position level-2 ordered node-trace hash (depth 7, Hash 16): Classical `f834fdd08b22a92e` exact match; Empyrean I `700861f6df60173b` exact match.
  - 364-position NNUE `eval` output parity against `ref`: exact match (`2,192` lines).
  - 100-search `NnueDebug` accumulator rebuild check (`accumulators.sh`, `quiet.epd`): `100 of 100`, `5,407,507` nodes, `0` desync reports.
  - Diff review of unreachable paths: per-instance state only (Lazy SMP safe), no clock/horizon/UCI changes, scalar fallback retained for environments without `jdk.incubator.vector`.
- Status: **pending native Windows Session 1 (Empyrean I) and independent Session 2**.

### Candidate 2: `perf/nnue-dot-reduce` (`31c7f4c4`)
- Prediction (Slice 1): `0.958` to `0.974` on Empyrean I.
- Change: 25 insertions, 8 deletions across `NnueAccumulatorVectorOps.java` and `NnueEvaluator.java`. Fused `us` and `them` accumulation into one `IntVector` and reduced lanes via caller-owned `int[]` scratch instead of `reduceLanes(VectorOperators.ADD)`.
- Verification completed: 20/20 targeted NNUE tests, exact 31-row Empyrean I reference vector.
- Status: **pending native Windows Session 1 (Empyrean I)** to test against the Zulu 21.0.10 JFR finding (`5.3%` in `reduceLanesTemplate`). Full section 5 verification deferred until native result warrants retention.

### Candidate 3: `perf/classical-eval-cache` (`afda9d46`)
- Prediction (Slice 1): `0.951` to `0.970` on Classical (from measured `32.73%` repeat rate and `20.5%` inclusive share).
- Disproven assumption: a direct-mapped 1 MiB (`65,536`-entry) cache does **not** beat its lookup, cache-miss, and per-`Searcher` zero-fill cost (31 positions x 1 MiB = 31 MiB allocated and zeroed per bench, competing with the 16 MiB TT in L3).
- Evidence: native Classical Session 1 `1.0296` (CI `[0.9909, 1.0416]`); WSL diagnostic `1.0079` (`[0.8171, 1.0443]`).
- Status: **not retained**.

### Candidate 4: `perf/order-moves-fastpath` (`d2282dc3`, tagged `archive/order-moves-fastpath`)
- Prediction (Slice 1): `0.978` to `0.991` on both evaluators.
- Disproven assumption: replacing in-place insertion sort with an exact stable 3-way partition (`>0`, `==0`, `<0`) using scratch arrays was **7.1% slower**, not faster. Extra writeback pass and 3-way branch misprediction dominated the avoided zero-score shifts.
- Evidence: native Classical Session 1 `1.0710` (range `1.0190` to `1.1706`, CI `[1.0497, 1.1226]`, gate **FAIL** in every round).
- Status: **rejected and archived**.

### Candidate 5: `perf/classical-eval-micro` (`f09aff60`)
- Prediction (Slice 1): `0.982` to `0.989` on Classical.
- Evidence: native Classical Session 1 `1.0152` (CI `[0.9911, 1.0736]`); WSL diagnostic `0.9967` (`[0.9189, 1.0115]`).
- Status: **not retained** (within noise; no confirmed gain).
