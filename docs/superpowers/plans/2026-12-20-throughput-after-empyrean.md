# Flux, second phase: measured throughput after Empyrean I

Status: revision 2, 2026-12-20, under the Flux epic (#400), tracked in #545. The owner accepted revision 1 in principle and asked for the amendments listed in section 12. Execution starts when the owner sends the execution prompt that names this file and revision 2; that prompt is the approval of this revision. Any change to the objective, the retention rule, the stopping conditions or the authorization boundaries below is a new revision and needs the owner's approval before it is used.

This plan is self-contained. It assumes no knowledge of the conversation that produced it. Every path is relative to the repository root. The evidence behind each statement is in `docs/superpowers/plans/2026-12-20-throughput-initiative-evidence.md` (cited below as "the inventory", with its section numbers), which in turn cites the primary records.

## 1. Objective and non-goals

Objective: find and keep computational changes that make Vex finish the same search in less time, measured independently on native Windows, for both evaluators (Classical, the default, and the optional Empyrean I network). The research target is about 20 percent less time to complete the same tree (a median paired time ratio near 0.83 against the frozen baseline). The target is an aim, not a requirement. Every verified improvement that meets the retention rule of slice 2 is kept even if the combined result stays far from 20 percent.

Each evaluator is measured against its own frozen baseline: Classical candidates against the reference jar running Classical, network candidates against the same reference jar running Empyrean I. A ratio is never formed across evaluators. Three quantities are kept apart throughout: nodes per second (a diagnostic, comparable only for equal node counts), time to complete the same tree at a fixed depth (the measure of this plan), and playing strength (not measured here; it needs games).

Non-goals:
- The closed tenfold study (`docs/engineering/investigations/2026-12-15-tenfold-efficiency-research.md`) stays closed. Nothing here revives the tenfold target or its challenges.
- No language rewrite, native port, JNI or FFM evaluator, and no architectural overhaul. These were ranked "do not pursue" (inventory section 4, H10). Escalate only if new measured evidence makes one compelling.
- No change to playing behavior presented as a speedup. Changes that alter the search tree (pruning inputs, move ordering, table replacement or layout, Hash defaults) belong to Horizon (#401) and the SPRT policy, not to this plan.
- No change to Empyrean I's weights, file format or scale, and no change to Classical's evaluation values.
- No claim of playing strength from nodes per second or time to depth.

## 2. What is already known (do not repeat)

Read inventory sections 1 to 6 before any work. The short form:

- About 36 percent of the time to depth was removed from the Classical path in the first Flux phase (paired native ratio 0.639 against v0.7.0), then another 3 percent (#471 with #473, 0.9681). The cheap same-tree items are done: #371, #420, #421, #425, #431, #434, #471 (inventory 3, hypothesis 2).
- Rejected on the gate, do not retry without new evidence: staged TT-first move generation (#474, 0.9943 against a keep rule of 0.97 at the time; a 0.6 percent gain is also inside this plan's measurement uncertainty, and the change was not simple), cheap-first `isSquareAttackedBy` (1.004), lazy move selection (#440, 1.060), bucketed transposition-table layouts (no width selected, and a tree change), TT-stored static evaluation (predicted 1 to 2 percent, "not recommended"). Allocation-only wins do not show in time (#368, 1.008).
- Every CPU profile on record is of Classical, the newest from 2026-12-07 (717 samples) and older than #471 and #473. No CPU profile of the network path exists. No hardware-counter data exists (inventory 5).
- On the same jar the network searches at 0.863 of Classical's nodes per second (369,808 against 428,410). Raising the network's rate to Classical's measured rate would be 1/0.863, about 1.16 times (inventory 5 and 6). That figure is only a comparison with Classical's current throughput. It is not an upper bound on network-path optimization: the network path shares the search, move generation and table with Classical, and its own evaluator cost can in principle fall below today's, so improvements on the network path are measured against its own baseline and may exceed 1.16 times.
- The tenfold study's favourable Java-only ledger totals 1.32 times and a second critic's central estimate 1.15 times. No single unbuilt item is measured above a few percent. Twenty percent therefore needs several independent wins that add up (inventory 1).
- The price of speed in Elo was measured once: 123.4 Elo per doubling on average (410 Elo between 6+0.06 and 60+0.6). Twenty percent less time is worth roughly 32 Elo at that average slope, a derived figure only (inventory 1, item 6).

## 3. Frozen baseline

| Item | Value |
|---|---|
| Baseline commit | The develop commit at the start of slice 0, recorded in the execution record below. At the time of writing develop is `a2955e28`. If the v0.9.0 release has been merged by then, use the develop commit after its back-merge. |
| Reference jar | `engine-uci-<version>.jar` built from the baseline commit with `mvn -B -pl engine-core,engine-uci -am clean package -DskipTests -Dvex.networkDir="$PWD/networks/empyrean-1"` (the folder must be an absolute path; before v0.9.0 is merged, point it at a folder that holds the verified `empyrean-1.nnue`). Record the jar's SHA-256. |
| Network | Empyrean I, SHA-256 `490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748`, stored name `vex-own-1`. It must not change during this plan. |
| Classical bench signature | 4,393,349 nodes (31 positions, depth 13, Hash 16, one thread). Recorded on every build up to the V8 merge, not re-run after #543 and #544 (inventory 2.4). Slice 0 confirms it. |
| Network bench signature | 4,511,289 nodes with `--eval-type NNUE` on the bundled jar (inventory 2.4). Slice 0 confirms it. |
| Per-position reference vector | The 31-row output of `tools/ReleaseComparisonHarness.java` for each evaluator on the reference jar (move, score, nodes, qnodes, tt_hits, pv). This, not a total, is the identity reference (inventory 7, last item). |

## 4. Measurement rules (fixed for the whole plan)

- Judge: paired native Windows time to fixed depth with `tools/native-bench-pairs.ps1` and `tools/bench_gate.py`, as in `docs/engineering/performance-regression-gates.md`. Commands:
  - `pwsh tools/native-bench-pairs.ps1 -Variants variants.json -OutDir <new folder> -Pairs 7 -MinFreeMiB 4096`
  - `python tools/bench_gate.py <out>/runs.json --reference <reference name> --candidate <candidate name>`
- For the network path, add a variant with `"appArgs": ["--eval-type", "NNUE"]` on the bundled jar for both the reference and the candidate (the recipe in `docs/engineering/investigations/2026-12-19-empyrean-1-v8-full-engine-data/m3/variants-r5-nnue.json`).
- Report the median ratio and the range of round ratios. A ratio from one session is never compared with a ratio from another session: drift between sessions has reached 5 to 12 percent (inventory 2.1).
- Nodes per second is a diagnostic. It may be quoted only when both builds searched the same node count.
- Qualified WSL2 may be used for profiling, counters and relative diagnostics in one session (CLAUDE.md section 6). The keep decision always comes from a native paired run.
- Depth 13 is the routine tier. Every candidate that is kept is also measured at depth 16 (5 rounds, extended tier) before the combined validation, because the 16 MB table is under more pressure there.
- Workload caveat for table work: the gate uses a fixed 16 MB table while play uses Hash 64 or more. A table-latency candidate also needs a measurement at Hash 64 on the same tree class (inventory 3, hypothesis 1). A Hash change alters the tree, so the Hash 64 comparison must use the same Hash for reference and candidate.

## 5. Correctness and equivalence rules

A candidate in this plan is a kind-1 change under `docs/engineering/strength-testing-policy.md`: it must search the same tree and return the same moves and scores. The evidence for that, for each candidate and for both evaluators:

1. Identical 31-row reference vector (move, score, nodes, qnodes, tt_hits, pv) against the reference jar, per evaluator.
2. A level-2 check: an ordered node-trace hash over a broader corpus (for example the 31 bench positions plus `bench/nnue-corpus/*.epd` at a fixed depth) is equal to the reference. Develop has no such test today; the archived `StagedTtMoveEquivalenceTest` on tag `archive/staged-tt-move-474` shows one way to build it. Slice 0 adds a reusable version.
3. Existing gates: `mvn -pl engine-core,engine-tuner -am test`, perft (`PerftHarnessTest`, mandatory before any Board or MoveGenerator commit), `EvalMirrorSymmetryPropertyTest` after any Classical evaluation change, `NodeCountRegressionTest`, `SearchRegressionTest`.
4. For any change on the network path: bit-exact network output. `NnueIncrementalVsRebuildFuzzTest`, `NnueAccumulatorVectorOpsEquivalenceTest`, `NnueGoldenEvalTest`, `NnueFixtureGoldenEvalTest`, the 2,000-position parity script and the 100-search accumulator check in `docs/engineering/investigations/2026-12-17-first-own-network-data/` (`parity.py`, `accumulators.sh`), and the network bench signature unchanged.
5. A read of the diff for paths the bench cannot reach: Lazy SMP and concurrent table access, the timed path and clock polling, mate scores near the horizon, `ucinewgame` and option changes.
6. If any of this cannot be produced, the candidate is not kind 1. Stop work on it and escalate (section 10).

Item-specific differential tests (as `GivesCheckDifferentialTest` and `SquareLookupDifferentialTest` did) are written first, at the seam the candidate changes, and must fail against a deliberately broken implementation before they are trusted.

## 6. Slices, in dependency order

### Slice 0: baseline and harness

- Record the baseline commit, build the reference jar, record its SHA-256.
- Confirm both bench signatures and save both 31-row reference vectors (native or WSL; node counts do not depend on the host).
- Add the ordered node-trace hash check (section 5, item 2) as a test or a tool, with a self-test that a one-move ordering change alters the hash. Verify it on the reference build.
- Acceptance: both signatures as recorded in section 3, or an explained difference that the owner accepts; the trace check is red on a planted change and green on the reference.

### Slice 1: fresh profiles and counts (no optimization yet)

Measure the engine as it is now, for both evaluators:
- JFR CPU profiles on native Windows with `-XX:+UnlockDiagnosticVMOptions -XX:+DebugNonSafepoints`, enough samples to bring the sampling error of a 5 percent share well under 1 point (several thousand samples; repeat the bench or use depth 16). Use `docs/engineering/investigations/2026-12-07-flux-baseline-and-candidates-data/jfr_report.py`. Mind inlining skid: a leaf frame's share is not that function's cost (inventory 2.2).
- Counts in one instrumented pass (`--bench-node-accounting` and additional counters if needed): makes per counted node, evaluation calls, evaluation repeats (how often the same position is evaluated again within one search), quiescence repeats, table probes and hit rate, and on the network path the plies whose accumulator is updated but never read. These price the memoization and lazy-accumulator hypotheses, which have never been measured (inventory 3, hypotheses 2 and 5).
- The network path's own breakdown with `NnueEvaluator.enableAccumulatorTiming()` (copy and delta, output layer, feature extraction) as a diagnostic beside JFR.
- Hardware counters if a tool is available (for example AMD uProf on native Windows, or `perf stat` on WSL2 as a diagnostic). If none works, record that and continue.
- Timed play: per-`go` costs (Searcher construction, `position` replay, snapshot round trip, first-iteration latency, JIT warm-up) with `tools/measure-307/timed_uci.py` or the flux `timed.ps1`, because `--bench` cannot see them (inventory 4, W2-4).

Output of slice 1: a cost table per evaluator (self and inclusive shares with sample counts) and a ranked hypothesis list. Each hypothesis states its measured cost share, the fraction it can plausibly remove, the predicted time ratio, the evaluator(s) it affects, its complexity, its correctness risk and the experiment that isolates it. The ranking is committed before any slice 2 implementation starts, and the retention rule below is not changed after the ranking is seen.

### Slice 2: one isolated experiment per hypothesis

Starting candidates from the records, to be re-ranked by slice 1 (inventory 6):

| Candidate | Affects | Record estimate | Notes |
|---|---|---|---|
| Accumulator mechanics on the network path: fused copy and delta in `onMake`, O(1) null move through an index stack, lazy materialization of plies never read (#272 steps 2 to 4) | Network only | Unmeasured; slice 1 prices it from the network path's own profile (the 1.16 times comparison with Classical is not its bound) | Revisits ADR-003 and ADR-004. Bit-exactness is mandatory. |
| Evaluation memoization or incremental attack information in Classical (tenfold H03, H06; W2-3 remainder) | Classical; attack tests for legality, check and SEE are shared | 1.10 to 1.15 each on paper, evaluation 21.1 percent inclusive in the old profile | Needs the repeat-rate count from slice 1 first. A cache must return the exact same score. |
| Table access: weaker memory ordering for `TranspositionTable` (W2-5), early load of the probe (H01), large pages as a JVM flag | Both | 1.05 to 1.09 bound for early load, ordering unmeasured | Ordering needs a written Java Memory Model and publication analysis (resize, clear, generation, Lazy SMP). Large pages is a launch flag and is reported as a deployment recommendation, not a code change. |
| Board state: 4-bit castling mask, no `NullMoveState` allocation, flat `long[13]` bitboards (W2-2, W2-6) | Both | 1.04 (H04) | Low priority unless slice 1 shows a larger share. |
| Timed-play lifecycle and warm-up (W2-4) | Both, timed play only | Unmeasured | Invisible to `--bench`. Judged by its own preregistered timed measurement (for example time to complete the first iteration, or depth reached in a fixed time), not by the depth gate. |

For each experiment:
- Branch `perf/<short-name>` from the frozen baseline commit, one hypothesis per branch, in a separate worktree.
- Write the item's differential test first (section 5), then the change.
- Retention rule (preregistered, unchanged during the plan). A change is retained when all of these hold:
  1. Every correctness rule of section 5 is met.
  2. The improvement is real: in two independent paired native sessions (7 rounds each, run on different days or after a reboot), the median time ratio on the targeted evaluator is below 1.00 both times, and a 95 percent interval of the pooled per-round log ratios (a bootstrap over rounds, or a Wilcoxon signed-rank interval; name the method before the first session) lies entirely below 1.00.
  3. The other evaluator is not slower (gate PASS, median at most 1.03, against its own baseline).
  4. The gain is worth its cost. A 3 percent gain (median 0.97 or better) is a prioritization guideline, not a threshold. A smaller confirmed gain may be retained when the change is simple to maintain (small, local, no new shared state, no concurrency or memory-ordering reasoning) and worthwhile in combination. A gain above 3 percent does not by itself justify a complex change: the record weighs the size of the change, new invariants, concurrency risk and test burden against the gain.
- A change that affects both evaluators is judged on both, each against its own baseline.
- Every candidate's record states its median ratios, round ranges, interval, the size of the diff and the retention reasoning. A candidate that is not retained is recorded with its numbers.
- A rejected candidate keeps its branch only as an annotated `archive/<name>` tag citing the issue and tip SHA, per CLAUDE.md section 2.
- Record each experiment in a case study under `docs/engineering/investigations/` with the hypothesis, the prediction made before the run, the commands, the jar hashes, `runs.json`, the verdict, and any disproven assumption.

### Slice 3: combination

- Stack the kept changes on one branch from the frozen baseline, in the order of their measured gains, re-running section 5 after each addition (interactions can break identity even when each change alone is clean).
- Final measurement against the reference jar: native, paired, both evaluators, depth 13 (7 pairs) and depth 16 (5 rounds). Report the combined median ratio and range per evaluator and per tier, and the per-item contributions as measured, without attributing the combined result to a single change.
- A combined result that is worse than the best single item, or not explained by the parts, is investigated before anything merges.

### Slice 4: integration

- One PR per kept change or one PR for the combined stack, into develop, each with its evidence and the section 5 checklist in the body. Merge needs the owner's approval.
- The performance gate in CLAUDE.md section 4 is run against the then-current develop before merge.
- No strength claim is made. If the owner wants one, a confirmatory match is a separate approval (section 9).

## 7. Stopping conditions

Stop and report when any of these holds:
1. Slice 1 finds no hypothesis whose predicted gain exceeds the measurement uncertainty (about 1 percent of time to depth) on either evaluator. Report the profile and the ranking.
2. Every ranked hypothesis with a predicted gain above that uncertainty has been tested, in ranked order (3 percent and above first).
3. Three consecutive candidates are not retained, each measuring less than 1 percent. Report and ask whether to continue.
4. A candidate needs a tree change to work. Drop it from this plan and note it for Horizon (#401).
5. The measurement budget is used: 12 native paired sessions (about 20 minutes each at depth 13) or 20 working days from the start of slice 0, whichever comes first. Ask the owner before exceeding it.
6. The combined validation is done.

Reaching 20 percent is not a stopping condition by itself and not reaching it is not a failure. The final report states the combined median ratio per evaluator, with each kept item's own ratio.

## 8. Coordination with the Empyrean successor plan

The successor research (`docs/superpowers/plans/2026-12-20-empyrean-successor.md`) runs as a separate workstream.

- Branches and directories: this plan uses `perf/*` branches and its own worktrees. The successor plan uses `research/empyrean-successor-*` branches, its own worktrees and a data folder outside the repository. Neither writes to the other's branches or folders.
- Frozen identities: this plan freezes Empyrean I (`490f8216...`) and the baseline commit of section 3. It must not change the network, the `.nnue` format, `NnueEvaluator`'s numerical results or the bundled-network build. The successor plan evaluates its candidates on its own frozen jar, so a change merged by this plan does not move its baseline unless the owner decides so and the decision is recorded in both plans.
- Shared infrastructure that both may use read-only: `tools/native-bench-pairs.ps1`, `tools/bench_gate.py`, `tools/ReleaseComparisonHarness.java`, the parity and accumulator scripts, the match tooling. A change to any of these is its own reviewed PR, and neither workstream changes them in the middle of the other's measurement.
- Host contention (one machine: Ryzen 7 7700X, RTX 4060, WSL2 on Windows): both workstreams follow the host reservation contract in `docs/engineering/host-reservation.md`. Every native benchmark or profiling session is launched from WSL while holding the exclusive host lock for its whole duration, so no GPU training, data preparation, Maven build, test suite, match or other measurement can start beside it. The preflight of `native-bench-pairs.ps1` (CPU at most 15 percent, at least 4,096 MiB free) still runs inside the reservation.
- Matches are never run beside a benchmark, a profile or training, and never two at once (CLAUDE.md section 6).
- What can run at the same time: reading, code edits and writing records need no reservation. Builds, unit tests and WSL diagnostics take the shared reservation, so they run beside each other and beside the other workstream's light work, but never during an exclusive reservation.
- Integration: each workstream merges to develop only through its own PR with the owner's approval. Before a merge that touches `engine-core` evaluation or search, the other workstream is told which commit it is, so it can decide whether to keep its frozen jar.

## 9. Authorization boundaries

Authorized by the execution prompt for this revision:
- Creating `perf/*` branches and worktrees, writing code, tests, tools and records in them.
- Building jars, running unit tests and WSL diagnostics.
- Native Windows benchmark and profiling sessions within the budget of section 7.
- Pushing `perf/*` branches and opening PRs for review (assigned to the owner).
- Creating `archive/<name>` tags for rejected candidates that have unique commits.

Not authorized without a new owner decision:
- Merging into develop or master, releasing, tagging a version.
- Any match or SPRT, including a confirmatory one.
- Any change that alters the search tree, Classical's evaluation values, the network, its file format or the default evaluator.
- Changing the retention rule, the stopping conditions or the budget.
- Native or architectural rewrites (section 1).
- Editing another workstream's branch, folder or frozen baseline.

## 10. Decisions

Helium may decide alone, and records each decision with its reason in the execution record:
- The order of experiments after the slice 1 ranking, the implementation approach of each, the profiling method and sample counts, the instrumentation design, test design at the item's seam, and which counters to add.
- To drop a hypothesis whose measured share makes a gain beyond the measurement uncertainty implausible.
- To retain a small, simple change that meets rules 1 to 3 of the retention rule, with the reasoning recorded.
- To split or merge PRs.

Escalate to the owner, with the evidence, and wait:
- One that wins on one evaluator and loses on the other, or a retention that depends on weighing a complex change (concurrency, memory ordering, or a new shared structure) against its gain.
- Anything in section 9's second list.
- A failure of an identity check whose cause is not understood.
- A bench signature in slice 0 that differs from section 3.
- Evidence that a native port or architecture change is compelling.
- Any conflict with the successor workstream over the host or the baseline.

## 11. Verification commands (summary)

```
mvn -B -pl engine-core,engine-tuner -am test
mvn -B -pl engine-core,engine-uci -am clean package -DskipTests -Dvex.networkDir="$PWD/networks/empyrean-1"
java --add-modules jdk.incubator.vector -jar engine-uci/target/engine-uci-<version>.jar --bench 13
java --add-modules jdk.incubator.vector -jar engine-uci/target/engine-uci-<version>.jar --bench 13 --eval-type NNUE
java --add-modules jdk.incubator.vector -cp <jar> tools/ReleaseComparisonHarness.java <corpus> 13 16
pwsh tools/native-bench-pairs.ps1 -Variants variants.json -OutDir <new folder> -Pairs 7 -MinFreeMiB 4096
python tools/bench_gate.py <out>/runs.json --reference <reference> --candidate <candidate>
```

On WSL use `/usr/bin/mvn` if a wrapper rewrites `mvn`. The network bench and parity checks need the bundled jar or `--eval-file` with the verified network.

## 12. Revision 2 amendments (2026-12-20)

- The 0.97 keep rule became a retention rule (slice 2): 3 percent is a prioritization guideline, smaller confirmed gains may be retained when simple and worthwhile in combination, and a gain above 3 percent does not by itself justify a complex change. A confirmed gain needs two independent paired sessions and an interval below 1.00.
- The 1.16 times figure is a comparison with Classical's measured throughput, not a bound on network-path optimization (section 2).
- Each evaluator is measured against its own frozen baseline; nodes per second, time to depth and playing strength are kept apart (section 1).
- Host contention follows the shared reservation contract `docs/engineering/host-reservation.md` (section 8).
- Stopping conditions 1 to 3 and the decision lists follow the retention rule (sections 7 and 10).
- Unchanged: the objective, fresh profiling of both evaluators, isolated experiments, same-tree and bit-exactness checks, full-engine measurement, the closed tenfold study.

## 13. Execution record

- Approved revision and approval reference: revision 2 (merged in #549, commit `1bce639f`), approved by the owner's execution prompt on 2026-12-20. Tracked in #545.
- Branch: `perf/flux2-baseline-and-profiles`, branched from `origin/develop` at `af6c507f`, preserved at its tip `106ba7f0` by the annotated tag `archive/flux2-baseline-and-profiles`. The tag carries the ordered node-trace hash instrumentation (`Searcher` `TRACE_HASH` and `OrderedNodeTraceHashTest`), which is not part of `develop`.
- Frozen baseline: commit `af6c507f` (after v0.9.0 back-merge `7b2815cd`, zero engine diff), jar SHA-256 `400df79efaaf431d0966a2042389b841b55d70d3d1a00e904789bed313876725`, Empyrean I SHA-256 `490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748`.
- Slice progress and verification evidence:
  - Slice 0 DONE: Classical bench 13 `4,393,349` nodes, Empyrean I bench 13 `4,511,289` nodes confirmed. 31-row reference vectors saved (`sig-ref-classical.tsv`, `sig-ref-nnue.tsv`). Level-2 ordered node-trace hash added (`-Dvex.traceHash=true`, folded out by default), `OrderedNodeTraceHashTest` 2/2 pass when enabled (detects move swap and planted TT reordering), 364-position depth-7 baseline hashes saved.
  - Slice 1 DONE: full report and committed hypothesis ranking in `docs/engineering/investigations/2026-12-20-flux-phase2-baseline.md`. Exclusive native reservation #1 (`2026-12-20T12:05:18Z` to `2026-12-20T12:08:11Z`, exit 0, preflight CPU 4.23%, free 9,497.6 MiB): Classical d16 JFR (`3,638` samples), Empyrean I d16 JFR (`4,817` samples). Node accounting (zero residuals), one-pass repeat/unread-ply/move-type counts, `enableAccumulatorTiming()` diagnostic, and timed-play WSL diagnostics collected.
  - Slice 2 SCREENING AND EXTENDED TIER COMPLETE (independent Session 2 pending a different day or reboot per rule 2): full report in `docs/engineering/investigations/2026-12-20-flux-phase2-slice2-candidates.md`, TT assessment in `docs/engineering/investigations/2026-12-20-flux-phase2-tt-probe-assessment.md`.
    - Exclusive native reservations: #2 (`12:15:43Z` to `12:24:08Z`, Classical S1 complete, `s1-nnue` stopped at preflight `free=1,197.0 MiB`); #3 (`13:00:10Z` to `13:05:28Z`, exit 0, Empyrean I S1 complete, preflight CPU `8.3%`, free `5,909.0 MiB`); #4 (`13:06:03Z` to `13:23:08Z`, exit 0, Empyrean I depth-16 extended tier complete, preflight CPU `10.4%`, free `10,146.0 MiB`).
    - `cand1-fused` (`perf/nnue-fused-onmake`, benchmarked jar at `403a0ca8`, review follow-up tests/javadoc at `88b0f1c7`):
      - Native Empyrean I Session 1 (d13, 7 pairs, `4,511,289` nodes): median **`0.9521`** (`0.8955` to `1.0024`), 95% CI **`[0.9233, 0.9699]`**, gate PASS, diag `nps_ratio=1.0449`.
      - Native Empyrean I extended tier (d16, 5 pairs, `40,574,232` nodes): median **`0.9274`** (`0.8835` to `0.9341`, 5/5 pairs faster), 95% CI **`[0.9013, 0.9314]`**, gate PASS, diag `nps_ratio=1.0801`.
      - Non-target native Classical S1 (d13, 7 pairs, identical bytecode): `1.0281`, gate PASS.
      - Section 5 verification: `engine-core` 971/0/0, `engine-tuner` 210/0/0, follow-up tests 21/0/0, 31-row vector exact, 364-pos depth-7 trace hashes exact on both evaluators, 364-pos NNUE eval parity exact, 100-search `NnueDebug` 0 desync.
      - Independent read-only code review (`af6c507f..403a0ca8`): **no confirmed defects found**; minor non-blocking test/javadoc notes addressed in `88b0f1c7`.
    - Rejected and archived (unique commits preserved via annotated tags):
      - `cand2-dot` (`archive/nnue-dot-reduce`, `31c7f4c4`): native Empyrean I S1 `1.0064` (CI `[0.9583, 1.0303]`), WSL `0.9979`.
      - `cand3-evcache` (`archive/classical-eval-cache`, `afda9d46`): native Classical S1 `1.0296` (CI `[0.9909, 1.0416]`), WSL `1.0079`.
      - `cand4-order` (`archive/order-moves-fastpath`, `d2282dc3`): native Classical S1 `1.0710` (CI `[1.0497, 1.1226]`, gate FAIL).
      - `cand5-evmicro` (`archive/classical-eval-micro`, `f09aff60`): native Classical S1 `1.0152` (CI `[0.9911, 1.0736]`), WSL `0.9967`.
    - TT probe hotspot assessment: no code-level, bounded, tree-preserving TT optimization is justified (no Java prefetch API; `store` is `0.7%` inclusive so `setOpaque` JMM/Lazy SMP complexity outweighs x86-64 upside; layout/eval-in-TT changes alter the tree). Hardware PMU counters are unavailable, so `probeData:153` remains sampled JFR attribution, not measured cache-miss data.
  - Budget used: 4 of 12 paired native benchmark sessions (Classical S1, Empyrean I S1, Empyrean I d16, Empyrean I S2) plus 1 profiling session, day 1 of 20.
  - Empyrean I Session 2 DONE (independence by the Windows restart at `2026-12-20T14:46Z`, between S1 and S2): exclusive native reservation #5 (`2026-12-20T19:43:09Z` to `19:46:14Z`, exit 0, preflight CPU `5.6%`, free `14,618.0 MiB`, GPU `8%`). Same runner, jars, depth, pair count and preflight as S1. `cand1-fused` S2 median **`0.9534`** (`0.9351` to `0.9615`, 7 of 7 below `1.00`), gate PASS. Pooled 14 rounds: median **`0.9527`**, 95% CI **`[0.9349, 0.9592]`**, `-4.73%` time, `+4.96%` equal-node throughput. All four retention rules met: **`cand1-fused` retained**, integrated through #558.
  - Statistical confirmation method (preregistered before first Slice 2 session): 95% percentile bootstrap CI (10,000 resamples) over pooled per-round log time ratios across two independent 7-round paired native sessions.
- Outstanding work and next action: none. The plan is complete under stopping condition 6 (the combined validation is the single retained change). The original next-action text follows for the record. No further optimization experiments under #545. On a different day (2026-12-21 or later) or after a naturally occurring reboot (do not reboot solely to accelerate qualification), run staged native Empyrean I Session 2 (`docs/engineering/investigations/2026-12-20-flux-phase2-slice2-data/s2-nnue/run-s2-nnue.ps1` holding exclusive `VEX_LOCK`, `ref-af6c507f-bundled.jar` SHA-256 `400df79e...` vs `cand1-fused.jar` SHA-256 `9052dc14...`, depth 13, 7 rotating pairs, `-MinFreeMiB 4096`). Compute the pooled 14-round CI with `bootstrap_ci.py --reference ref --runs s1-nnue/runs.json s2-nnue/runs.json`, reporting both time reduction and equal-node throughput change plus the Classical non-target result (`1.0281`, PASS). If all retention criteria pass, push `perf/nnue-fused-onmake` (`88b0f1c7`, confirmed zero production logic diff from `403a0ca8`), open its PR, merge after relevant CI passes, update #545, and close #545. If Session 2 fails retention criteria, preserve the evidence and close #545 without merging or weakening criteria.
- Integrated verification and final review status: `cand1-fused` passed full section 5 checks and one focused independent read-only code review (no confirmed defects found; follow-up commit `88b0f1c7` confirmed javadoc/test only with zero production logic change relative to benchmarked `403a0ca8`). Final qualification passed with independent native Empyrean I Session 2 (2026-12-20, see the slice progress above).
- Session 2 postponed at the owner's request (2026-12-20): a launcher was staged to start Session 2 at `2026-12-21T00:00:00Z` under the exclusive host lock, after a single bounded lock wait and a GPU idle check. It was cancelled at `2026-12-20T14:18Z` at the owner's request while still in its wait loop, before it requested the lock or started any benchmark process. This is a postponement, not a qualification failure: no Session 2 data exists. Session 2 will be run manually when work resumes, with the same runner, jars, depth, pair count, preflight and retention criteria, and it is not rescheduled automatically.
- Production bytecode identity (2026-12-20): a clean bundled build of `88b0f1c7` and the benchmarked `cand1-fused.jar` (SHA-256 `9052dc14...`) hold the same 838 entries. Four class files (`FeatureExtractor`, `NnueEvaluator` and two nested classes) differ in raw bytes only, and their `javap -c -p -constants` disassembly is identical: the difference is line-number debug data moved by the javadoc edits. All other entries, including the bundled `empyrean-1.nnue` (SHA-256 `490f8216...`), are byte-identical. After the change, `NnueEvaluator` still implements `FeatureExtractor.ChangeVisitor`, but its `add` and `remove` methods are unreachable in production (only `FeatureExtractorMoveTypeTest` calls `forEachChange`), and the class javadoc still describes the old visitor path. Both are kept so the merged bytecode stays identical to the benchmarked build.
