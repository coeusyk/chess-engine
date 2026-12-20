# Flux, second phase: measured throughput after Empyrean I

Status: proposed 2026-12-20 for execution under the Flux epic (#400). Revision 1. Execution starts when the owner sends the execution prompt that names this file; that prompt is the approval of this revision. Any change to the objective, the keep rule, the stopping conditions or the authorization boundaries below is a new revision and needs the owner's approval before it is used.

This plan is self-contained. It assumes no knowledge of the conversation that produced it. Every path is relative to the repository root. The evidence behind each statement is in `docs/superpowers/plans/2026-12-20-throughput-initiative-evidence.md` (cited below as "the inventory", with its section numbers), which in turn cites the primary records.

## 1. Objective and non-goals

Objective: find and keep computational changes that make Vex finish the same search in less time, measured independently on native Windows, for both evaluators (Classical, the default, and the optional Empyrean I network). The research target is about 20 percent less time to complete the same tree (a median paired time ratio near 0.83 against the frozen baseline). The target is an aim, not a requirement. Every verified improvement that passes the keep rule is kept even if the combined result stays far from 20 percent.

Non-goals:
- The closed tenfold study (`docs/engineering/investigations/2026-12-15-tenfold-efficiency-research.md`) stays closed. Nothing here revives the tenfold target or its challenges.
- No language rewrite, native port, JNI or FFM evaluator, and no architectural overhaul. These were ranked "do not pursue" (inventory section 4, H10). Escalate only if new measured evidence makes one compelling.
- No change to playing behavior presented as a speedup. Changes that alter the search tree (pruning inputs, move ordering, table replacement or layout, Hash defaults) belong to Horizon (#401) and the SPRT policy, not to this plan.
- No change to Empyrean I's weights, file format or scale, and no change to Classical's evaluation values.
- No claim of playing strength from nodes per second or time to depth.

## 2. What is already known (do not repeat)

Read inventory sections 1 to 6 before any work. The short form:

- About 36 percent of the time to depth was removed from the Classical path in the first Flux phase (paired native ratio 0.639 against v0.7.0), then another 3 percent (#471 with #473, 0.9681). The cheap same-tree items are done: #371, #420, #421, #425, #431, #434, #471 (inventory 3, hypothesis 2).
- Rejected on the gate, do not retry without new evidence: staged TT-first move generation (#474, 0.9943 against a keep rule of 0.97), cheap-first `isSquareAttackedBy` (1.004), lazy move selection (#440, 1.060), bucketed transposition-table layouts (no width selected, and a tree change), TT-stored static evaluation (predicted 1 to 2 percent, "not recommended"). Allocation-only wins do not show in time (#368, 1.008).
- Every CPU profile on record is of Classical, the newest from 2026-12-07 (717 samples) and older than #471 and #473. No CPU profile of the network path exists. No hardware-counter data exists (inventory 5).
- On the same jar the network searches at 0.863 of Classical's nodes per second (369,808 against 428,410). Raising the network to Classical's speed would be at most 1/0.863, about 1.16 times (inventory 5 and 6, a derived bound that assumes the whole gap is evaluator cost).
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

Output of slice 1: a cost table per evaluator (self and inclusive shares with sample counts) and a ranked hypothesis list. Each hypothesis states its measured cost share, the fraction it can plausibly remove, the predicted time ratio, the evaluator(s) it affects, its complexity, its correctness risk and the experiment that isolates it. The ranking is committed before any slice 2 implementation starts, and the keep rule below is not changed after the ranking is seen.

### Slice 2: one isolated experiment per hypothesis

Starting candidates from the records, to be re-ranked by slice 1 (inventory 6):

| Candidate | Affects | Record estimate | Notes |
|---|---|---|---|
| Accumulator mechanics on the network path: fused copy and delta in `onMake`, O(1) null move through an index stack, lazy materialization of plies never read (#272 steps 2 to 4) | Network only | Up to 1.16 times in total if the whole gap is evaluator cost; the share is unmeasured | Revisits ADR-003 and ADR-004. Bit-exactness is mandatory. |
| Evaluation memoization or incremental attack information in Classical (tenfold H03, H06; W2-3 remainder) | Classical; attack tests for legality, check and SEE are shared | 1.10 to 1.15 each on paper, evaluation 21.1 percent inclusive in the old profile | Needs the repeat-rate count from slice 1 first. A cache must return the exact same score. |
| Table access: weaker memory ordering for `TranspositionTable` (W2-5), early load of the probe (H01), large pages as a JVM flag | Both | 1.05 to 1.09 bound for early load, ordering unmeasured | Ordering needs a written Java Memory Model and publication analysis (resize, clear, generation, Lazy SMP). Large pages is a launch flag and is reported as a deployment recommendation, not a code change. |
| Board state: 4-bit castling mask, no `NullMoveState` allocation, flat `long[13]` bitboards (W2-2, W2-6) | Both | 1.04 (H04) | Low priority unless slice 1 shows a larger share. |
| Timed-play lifecycle and warm-up (W2-4) | Both, timed play only | Unmeasured | Invisible to `--bench`. Judged by its own preregistered timed measurement (for example time to complete the first iteration, or depth reached in a fixed time), not by the depth gate. |

For each experiment:
- Branch `perf/<short-name>` from the frozen baseline commit, one hypothesis per branch, in a separate worktree.
- Write the item's differential test first (section 5), then the change.
- Keep rule (preregistered, unchanged during the plan): the median paired native time ratio against the reference is 0.97 or lower on the evaluator the change targets, with every correctness rule of section 5 met, and the other evaluator not slower (gate PASS, median at most 1.03). A change that affects both evaluators is judged on both.
- A candidate between 0.97 and 0.99 is recorded with its numbers as not kept. It may be retained only if the owner decides so on the evidence (escalation).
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
1. Slice 1 finds no hypothesis whose predicted time ratio is 0.97 or better on either evaluator. Report the profile and the ranking. Do not build on weaker hypotheses.
2. Every ranked hypothesis predicted at 0.97 or better has been tested.
3. Three consecutive candidates miss the keep rule, each measuring less than 1 percent. Report and ask whether to continue.
4. A candidate needs a tree change to work. Drop it from this plan and note it for Horizon (#401).
5. The measurement budget is used: 12 native paired sessions (about 20 minutes each at depth 13) or 20 working days from the start of slice 0, whichever comes first. Ask the owner before exceeding it.
6. The combined validation is done.

Reaching 20 percent is not a stopping condition by itself and not reaching it is not a failure. The final report states the combined median ratio per evaluator, with each kept item's own ratio.

## 8. Coordination with the Empyrean successor plan

The successor research (`docs/superpowers/plans/2026-12-20-empyrean-successor.md`) runs as a separate workstream.

- Branches and directories: this plan uses `perf/*` branches and its own worktrees. The successor plan uses `research/empyrean-successor-*` branches, its own worktrees and a data folder outside the repository. Neither writes to the other's branches or folders.
- Frozen identities: this plan freezes Empyrean I (`490f8216...`) and the baseline commit of section 3. It must not change the network, the `.nnue` format, `NnueEvaluator`'s numerical results or the bundled-network build. The successor plan evaluates its candidates on its own frozen jar, so a change merged by this plan does not move its baseline unless the owner decides so and the decision is recorded in both plans.
- Shared infrastructure that both may use read-only: `tools/native-bench-pairs.ps1`, `tools/bench_gate.py`, `tools/ReleaseComparisonHarness.java`, the parity and accumulator scripts, the match tooling. A change to any of these is its own reviewed PR, and neither workstream changes them in the middle of the other's measurement.
- Host contention (one machine: Ryzen 7 7700X, RTX 4060, WSL2 on Windows): a native benchmark or profiling session runs with nothing else on the host. No GPU training, no data preparation, no Maven build, no test suite, no match and no download beside it. The preflight of `native-bench-pairs.ps1` (CPU at most 15 percent, at least 4,096 MiB free) is necessary but not sufficient; check that the other workstream is idle before starting and record it.
- Matches are never run beside a benchmark, a profile or training, and never two at once (CLAUDE.md section 6).
- What can run at the same time: code edits, reading, writing records and small unit tests while no timing or match session is running; GPU training of the other workstream while this one is only editing code. A WSL diagnostic run counts as a CPU load and follows the same exclusion during the other workstream's native sessions.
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
- Changing the keep rule, the stopping conditions or the budget.
- Native or architectural rewrites (section 1).
- Editing another workstream's branch, folder or frozen baseline.

## 10. Decisions

Helium may decide alone, and records each decision with its reason in the execution record:
- The order of experiments after the slice 1 ranking, the implementation approach of each, the profiling method and sample counts, the instrumentation design, test design at the item's seam, and which counters to add.
- To drop a hypothesis whose measured share makes it unable to reach 0.97.
- To split or merge PRs.

Escalate to the owner, with the evidence, and wait:
- A candidate between 0.97 and 0.99, or one that wins on one evaluator and loses on the other.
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

## 12. Execution record

- Approved revision and approval reference: none yet (revision 1 proposed 2026-12-20).
- Slice progress and verification evidence: none.
- Outstanding work and next action: slice 0.
- Integrated verification and final review status: not started. One independent read-only review of the combined change is required before the integration PR merges.
