# Comparative source assessment of Vex 0.8.0 and chess22k 1.14, with corrections (2026-12-09)

Refs #397 (Parallax). An external read-only source comparison ("Neon") of the 0.8.0 release candidate and chess22k 1.14 was checked against the code and against the measurements below. Its text, with local paths removed, is kept next to this note as `2026-12-09-chess22k-comparative-assessment-data/assessment.txt`. This note records which of its claims hold. It does not repeat the assessment.

## What was observed

In the 15 s per move games of `c2ea26d` against chess22k 1.14 (one thread, Hash 256), Vex reported depth 18 to 22 and chess22k depth 22 to 31. These are each engine's own depth numbers. The two engines define depth, extensions and reductions differently, so the numbers are not comparable as a measure of search reach. (Note of 2026-12-26: the times were not equal either. This Vex build could answer a fixed time early once its best move was stable, the defect corrected with #590.)

## Claims checked

| Claim | Status | Evidence |
|---|---|---|
| Vex counts a node after the TT, RFP, razoring and null-move exits and leaves quiescence out; chess22k counts every `doMove`, quiescence included, so raw NPS is not comparable | Confirmed, with a longer exit list | PR #473. On the 31-position bench at depth 13, Vex reports 4,439,253 nodes; the moves it makes in alpha-beta, singularity search and quiescence plus root moves are 19,500,605 (4.39 times), 4.47 times with null moves and 4.56 times with legality makes. |
| About 2.9 RFP exits per counted node | Refuted as worded | 2.889 is the sum of all early exits per counted node. RFP alone is 1.579 (7,010,248). |
| Vex runs at about 500k NPS | Not reproduced | Native records of recent builds show 427k to 514k. No new native measurement was taken. |
| Full legal generation, SEE on every capture and a sort happen before the TT move is searched | Confirmed | PR #474. 21.4 percent of generating nodes hold a TT move, always legal; the TT move cuts first at 58.2 percent of the eligible ones, which then skip 23.4 generated moves and 2.15 SEE calls each. Whether this saves time is not measured (native gate pending). |
| Pawn key rescanned per evaluation, three parallel pawn-table arrays, three `int[2]` per miss, connected-pawn count outside the cache | Confirmed | PR #471: 72 bytes per miss on develop, identical search signature after the change. Speed not measured. |
| No countermove heuristic | Confirmed | PR #476 (candidate). |
| No endgame scaling, `ATK_WEIGHT_QUEEN = 0`, rank-only passed pawns | True of 0.8.0 | Candidates #469 (scaling), #472 (queen attack weight) and #475 (blocked passers) exist and are not in 0.8.0. |
| "correctionHistory #461" | Wrong reference | #461 is a test of the 32 cp cap. Correction history predates it. |
| chess22k's depth lead is "primarily driven" by its LMR, null-move and futility settings | Not established | No controlled comparison exists. Node accounting, per-node cost, pruning and depth semantics all differ, and the observed depth numbers cannot be split between them from source reading. |
| Retuning or widening LMR, NMP and futility toward chess22k's values would close the gap | Hypothesis | It would need an SPSA run and an SPRT. Nothing here measures it. |
| Vex runs null-move pruning on PV nodes | Not checked | Left for the search work. |
| The RFP stalemate check repeats a check test | Not checked | The ray-guard attack-detection optimization it points to was measured and rejected before (Flux B2a) and is not rerun. |

## Not adopted

Copying chess22k's quiescence return of alpha when in check (it can miss mates), weakening SEE pin handling, and changing the atomic TT storage were not taken up. A quiescence TT probe remains a later candidate needing its own justification and measurement. An associative TT (bucket widths 1, 2 and 4, one implementation) was taken up as an isolated experiment, recorded in the next section.

## Associative bucket experiment, widths 1, 2 and 4: design, status and deferred validation (2026-12-10)

Refs #397. The experiment lived on branch `perf/tt-four-way-bucket` in its own worktree, based on develop at `407a1b4` and rebased onto develop `51a56af` on 2026-12-11 (see the rebase note below). The branch name predates the decision to compare widths. After the qualification concluded without a selected width, the branch was archived and removed. Its final tip `45c7020` is the annotated tag `archive/tt-bucket-width-qualification-20261211`, and the original candidate before the rebase, `fb28162`, is the annotated tag `archive/tt-four-way-bucket-on-407a1b4`. The bucketed table, its tests and its tools (`TranspositionTable`, `TtBuckets`, `TtWays`, `TranspositionTableBucketTest`, `tools/TtWarmTableDriver.java`, `tools/tt-guarded-run.ps1` and `tools/tt_fen_sequences.py`) exist only in those tags and are not on develop; this document and its data folder are what develop carries. It is an experiment: nothing here is merged, and no strength or speed claim is made. One implementation serves widths of 1, 2 and 4 slots per bucket at the same total number of entries. The width is chosen once per JVM (see the width configuration below), so one jar can be compared with itself at equal memory. At most one layout goes on to a strength test, and the layout is chosen before any production integration.

### Status

Update of 2026-12-11: the paragraphs of this section describe the state on 2026-12-10 and are kept as the history of the design. The candidate has since been rebased, compiled and tested at all three widths, and qualified through stage S2 on native Windows. The outcome is no selected width and the direct-mapped table kept (see "Qualification results, S0 to S2" below).

The implementation and its tests are written for all three widths. Nothing has been compiled or run: the host is occupied by the production SPSA of #480, and a Maven build or a JVM test run would compete for CPU with time-controlled games. The editor performed syntax checks only. Every command below is therefore pending, and every statement about behavior is a reading of the code until those commands have run.

A second read-only static review of the width-generic version found no compile error, no width 1 equivalence defect apart from the zero key, no `hashfull` bound error and no wrong hand-traced expectation. It found three real problems, all corrected. The width property was read with `Integer.getInteger`, which returns the default for an unparseable value, so `-Dvex.tt.ways=w2` silently ran the default width under a variant labelled `w2`: the value is now compared as a string and anything but `1`, `2` or `4` fails at class initialization. The default width was 4, which changed the engine for any build without the flag and made step 3 below fail on pinned values by construction: the default is now 1, so a build without the flag is the direct-mapped table. The signature step named columns that `--bench` does not print (they come from `tools/ReleaseComparisonHarness.java`): step 5 now uses the harness. Smaller corrections: the test lists of steps 1 and 2 are replaced by whole module runs per width, and a store of the zero key no longer counts as a helper write.

A read-only static review of the first version (four slots only) found no compile or logic error in `store` and `probeData`, and two real problems. `hashfull()` stepped through the entries with a fixed stride, which at most table sizes visits only slot 0 (or slots 0 and 2) of each bucket; because a bucket fills from its lowest empty slot, a table that was not yet full read as much fuller than it was (about 632 per mille for a true 249 at Hash 16 with one entry per bucket). The sample now visits bucket `i * stride` at slot `i % ways`, and a test pins it. The review also noted that `SearchSwitchEffectTest` pins a node count and had been left out of the list of tests expected to shift. Both are corrected below.

### Rebase onto the #489 baseline (2026-12-11), before any measurement

The experiment was resumed on the new baseline, develop `51a56af` (#489 alone, #490 deferred by owner decision). The original candidate tip `fb28162` is kept as the local annotated tag `archive/tt-four-way-bucket-on-407a1b4`, which was never pushed. The branch was rebased onto `51a56af` without conflicts (three commits, tip `585e828` at the time of writing). The implementation, the three-width equal-memory design, the tests and the version 2 staged plan and selection rule below are unchanged by the rebase. No measurement was taken before it, so the frozen text of the selection rule and acceptance criteria stays as written, and nothing in it is a new version.

The only engine source difference between the old base `407a1b4` and `51a56af` is `Searcher.rootFirstMove` (the #489 root move ordering change), which reads the table only through `TranspositionTable.MISS` and `TranspositionTable.bestMoveOf`. Both are untouched by the candidate, so no compatibility change to the table is expected. That is a reading of the code until the compile and the tests have run on the rebased branch. Other differences are tooling (`tools/warm_tt_sequence.py`, a UCI game replay with the full move history for a warm table, which is the instrument the stage S3 text said did not exist yet) and recorded documents.

Wherever the plan below names the reference as develop at `407a1b4`, the reference is now the frozen #489 baseline derived from `51a56af`, and the figures quoted from earlier measurements (4,466,430 nodes at depth 13 and the unit costs derived from it) describe the old baseline, not the new one. The identity of the new reference (commit, jar SHA-256, depth 13 bench signature) is recorded here when the freeze record is published, and the bench signature of the rebased `w1` is compared with it in step 5, which is the one-way equivalence check against the new baseline.

Binary identity record. Every run in this investigation records, beside its output file, the identity of the binary and the exact bucket width flag it ran with:

- the commit the jar was built from, and the SHA-256 of the jar
- the exact JVM argument that selects the width: `-Dvex.tt.ways=1`, `-Dvex.tt.ways=2` or `-Dvex.tt.ways=4`, or "no flag" for the reference jar, which has no width and for a candidate jar started without the flag (which is width 1 by default)
- the complete command line, so the flag is stored as it was typed, together with the effective width printed in the CONFIG line of the driver

A row whose stored flag and printed width disagree is invalid (P2).

### First compile and whole-module test results on the rebased branch (2026-12-11)

This was the first time the candidate was compiled and run. Two defects of the candidate (not effects of the rebase, because neither file differs between `407a1b4` and `51a56af`) were found and corrected before any result below was taken:

- `TranspositionTableBucketTest` used `TTBound.LOWER`, which does not exist (the constants are `EXACT`, `LOWER_BOUND` and `UPPER_BOUND`). The test did not compile. The one token was changed to `LOWER_BOUND`. The assertions are unchanged, and the bound of a zero key store plays no part in what the line checks.
- `SearchSwitches` fails closed on any `vex.` system property that is not on its list, so `-Dvex.tt.ways` made every `Searcher` construction throw `IllegalArgumentException: unknown property -Dvex.tt.ways`. The first width 1 whole-module run read 944 tests with 1 failure and 307 errors, all of this one cause. `vex.tt.ways` was added to the list (one line). The width is still validated by the table, which fails at class initialization for any value but 1, 2 or 4. The list lives in the engine's UCI start path as well (`UciApplication` calls `SearchSwitches.current()`), so the jar path accepts the flag from the same change. Like the property itself, this line is scaffolding and is removed with it when a layout is integrated.

Whole-module `engine-core` test runs, `mvn -pl engine-core test -Dvex.tt.ways=<N>`, each with 944 tests (907 of the baseline and 37 of the bucket test class) and 6 skipped. The `properties` of the surefire report listed `vex.tt.ways` with the value given in each run (check P2):

| Width | Failures | Errors | Failing tests |
|---|---|---|---|
| 1 | 0 | 0 | none, every pinned value unchanged |
| 2 | 2 | 0 | `NodeCountRegressionTest.nodeCountsAreStableForPhase21Pvs` and `SearchSwitchEffectTest.productionSwitchesGiveTheSameTreeAsTheDefaultConstructor`, the same pin: 9,579 nodes expected, 9,577 observed (the third FEN, depth 8, 16 MB) |
| 4 | 2 | 0 | the same two tests, the same values (9,579 expected, 9,577 observed) |

Both failing tests are on the list of expected shifts above. They are collected and not edited. Their classification (search shape shift or defect) by the depth probe procedure is not made yet. The other classes on that list passed at all three widths in this run. The full regression with the engine-tuner module (step 3) and every measurement stage were not run at the time of writing, because the host headroom gate of the qualified WSL2 setup did not hold (host free memory below 8 GiB).

### Step 3 regression and the classification of the width 2 and 4 pin shift (2026-12-11)

Step 3, `mvn -pl engine-core,engine-tuner -am test` on the committed tip `d359f00`, with no width flag and again with `-Dvex.tt.ways=1` (the surefire report listed the property in the second run only): engine-core 944 tests, engine-tuner 206 tests, 0 failures and 0 errors in both runs. The skipped tests are 6 in engine-core and 1 in engine-tuner, all `@Disabled` manual tools or benchmark classes (for example `SearchRegressionTest.discoverBestMoves`); `PerftHarnessTest` (5 tests) and `EvalMirrorSymmetryPropertyTest` (1 test) ran and none was skipped. Every pinned value held at width 1, so the width 1 build is the old table at the level of the tests.

The two failing pins of widths 2 and 4 are one pin (FEN[2] of `NodeCountRegressionTest`, 9,579 nodes expected and 9,577 observed). The first assertion of that test stopped it, so the moves, scores and counts of the other positions were not seen in the failing runs. The probe therefore ran all five FENs without asserting: `tools/ReleaseComparisonHarness.java` for the move, score and counts, and `tools/TtWarmTableDriver.java` in cold mode (depth 8, Hash 16, one fresh table per position, `-Dvex.nodeAccounting=true` as in the surefire JVM) for the replacement counters, at widths 1, 2 and 4 with the candidate jar built from `d359f00`, and at Hash 256 as a larger table. Width 1 at Hash 16 reproduces all five pinned node counts (5,536, 1,274, 9,579, 2,729 and 2,056), so the probe has the conditions of the test.

Results (width 1 at Hash 16 against widths 2 and 4 at Hash 16; the two wider widths agree in every column, and so do Hash 16 and Hash 256 for them):

| FEN | best move and score, all widths | nodes w1 / w2 and w4 | qnodes w1 / w2 and w4 | depth qualified hits (tt_cutoffs) w1 / w2 and w4 | fresh evictions w1 / w2 and w4 (of a deeper entry) |
|---|---|---|---|---|---|
| 0 | e2e4, 25 | 5,536 / 5,536 | 7,390 / 7,390 | 1,571 / 1,572 | 8 (1) / 0 |
| 1 | e2e4, 122 | 1,274 / 1,274 | 1,936 / 1,936 | 931 / 931 | 0 / 0 |
| 2 | b4b2, -48 | 9,579 / 9,577 | 13,407 / 13,407 | 3,749 / 3,752 | 26 (8) / 0 |
| 3 | b4f4, 14 | 2,729 / 2,729 | 4,013 / 4,011 | 589 / 590 | 5 (2) / 0 |
| 4 | d7d2, 1567 | 2,056 / 2,056 | 3,595 / 3,595 | 649 / 649 | 0 / 0 |

Classification: a search shape shift caused by retention, not a defect, and not evaluation drift (no evaluation change is involved). Every best move and score is identical at all widths. The counts differ only in the positions where width 1 evicted entries (the two positions with no eviction at width 1 are identical in every column at all widths), and at widths 2 and 4 no store evicted anything in any position, so the entries that the direct-mapped table lost were kept and were used (one more or three more cutoffs, two fewer nodes or quiescence nodes). The pinned value of the only pinned quantity that moved is FEN[2] nodes. At Hash 256 width 1 still evicts in FEN[3] (4 fresh evictions, 2 of a deeper entry, with 2^24 entries), so some collisions come from how the key folds to an index and do not disappear with table size, and a larger direct-mapped table is not the same as a bucketed one. No assertion was changed: the pins hold at the default width 1, which is what the branch runs, and at widths 2 and 4 the one moved value is recorded here. When a width is chosen and integrated, the pin is re-captured at that width in the same change, with this classification as the reason.

### Qualification results, S0 to S2 (2026-12-11)

Outcome under the preregistered rule: no width is selected, and the direct-mapped table (width 1) is kept. Width 2 was screened out at S1. Width 4 passed S1 and went through S2, where the evidence of E1 and E2 disagrees, which the rule resolves as no selection. This is a null result of the experiment, not a finding that the buckets do nothing: the retention effect is large and deterministic (below), but it does not turn into a consistent gain in nodes or time to depth under this instrument. Per the rule it is not retried with other conditions. The raw data, one record per run, are in `docs/engineering/investigations/2026-12-11-tt-bucket-width-qualification-data/` (see its MANIFEST.md); every record stores the command line with the exact width flag (`-Dvex.tt.ways=1`, `2` or `4`) and the SHA-256 of the jar and of the inputs.

Conditions. All measurement runs were native Windows under the platform amendment above: one host, `java` resolving to the Zulu 21.0.10+7 of the session, `--add-modules jdk.incubator.vector`, one search thread, the same jars for every width (the reference jar `316641aba767...`, the candidate jar `3113a70bd145...`, built from `d359f00`), one run at a time, each run behind the preflight (mean host CPU at most 15 percent over 30 s, at least 4,096 MiB free) and the check for an excluded desktop application before and after. 56 guarded runs were recorded, all with exit code 0 and none discarded, plus the bench, signature and paired gate runs. The preflight refused to start a run several times (mean CPU of 18.6 to 44.3 percent from other sessions); those refusals are not runs, and the start was retried with the same thresholds.

Host restart and memory configuration. After the first 35 guarded runs, the owner restarted WSL with a new memory configuration (`memory=12GB`, `swap=4GB`, `processors=16` and `autoMemoryReclaim=dropCache` under the WSL settings, from the earlier default of about 15.6 GB, 4 GB of swap and 16 processors), after a report of a memory problem; the cause was not established here. The effective VM afterwards read 11,959 MiB of memory, 4 GiB of swap and 16 processors, and the repository state, the jars, the tools and the inputs were verified against their recorded SHA-256 and the 35 earlier run records were checked as valid before work resumed. The 21 later guarded runs (the `w4` depth 15 Hash 256 counter run and the 20 paired timing runs) ran on the restarted host. Host free memory during the earlier runs was 5,408 MiB at the lowest and 10,848 MiB at the lowest afterwards; the preflight CPU mean was at most 13.5 percent before and 6.3 percent after. No completed run was repeated because of the restart (the one run that was interrupted was run again). The counter runs are deterministic and do not depend on the host state. All timing rounds were taken after the restart, and each round runs the two widths back to back, so a host shift between the two periods does not enter a ratio.

Interrupted attempts, kept as incomplete evidence and not as results: the first S0 attempt (exit code 1, the driver rejected a forced mate that ends the search early, fixed in `c544a99`); the warm depth 15 Hash 16 `w1` run cut by the time limit of the launching tool (its java process was stopped by process id); the warm depth 15 Hash 256 `w4` run that was running when WSL was restarted (its java process was stopped by process id before the restart). All three were repeated, and only the repeated runs are used.

#### Equivalence of width 1 and the reference (step 5 and the bench)

- `--bench 13` (31 positions, Hash 16) on native Windows: the reference jar, the candidate with no flag and the candidate with `-Dvex.tt.ways=1` all give 4,363,463 nodes with all 31 per position counts equal to the baseline signature recorded by the baseline freeze (taken on WSL). The width 2 and width 4 runs give 4,179,418 nodes (-4.22 percent) and 4,155,482 nodes (-4.77 percent), with all 31 positions different, so the flag reached the JVM (P2).
- Signature of step 5, `ReleaseComparisonHarness` over the 31 position corpus at depth 13 and Hash 16: the reference and `w1` have no differing cell in any column other than `elapsed_ns`, over all 31 rows, principal variations included (criterion 2). Totals: nodes 4,363,463, quiescence nodes 6,835,761 and 892,193 depth qualified hits for both. Width 2: 4,179,418 nodes and 865,597 hits; width 4: 4,155,482 nodes and 896,885 hits. Against `w1`, width 2 differs in the best move of 7 positions and in the score of 29, and width 4 in 8 and 28; width 2 has fewer nodes in 13 of 31 positions and width 4 in 14.

#### Paired native time to depth gate (step 6)

`tools/native-bench-pairs.ps1 -Pairs 7 -Depth 13 -MinFreeMiB 4096` (preflight 10.6 percent CPU, 7,898 MiB free), four variants with the order rotated each round, judged by `tools/bench_gate.py`:

| Pair (reference, candidate) | Median time ratio | NPS ratio | Same nodes | Verdict |
|---|---|---|---|---|
| reference, `w1` | 0.9893 | 0.9998 | yes | PASS |
| reference, `w2` | 1.0020 | 0.9645 | no | PASS |
| reference, `w4` | 1.0024 | 0.9366 | no | PASS |
| `w1`, `w2` | 0.9925 | 0.9647 | no | PASS |
| `w1`, `w4` | 1.0136 | 0.9368 | no | PASS |

P1 holds (the scaffolding is not measurably costly: reference against `w1` is 0.9893 with equal nodes, below the warn line of 1.03). Criterion 5 holds (neither wider width fails the gate against the reference). The ratios of single rounds range from about 0.96 to 1.04, so the medians of the wider widths are within the spread. Median time ratio against `w1` is 0.9925 for width 2 (4.2 percent fewer nodes at a 3.5 percent lower NPS, a gain by sign of 0.75 percent) and 1.0136 for width 4 (4.8 percent fewer nodes at a 6.3 percent lower NPS, a net cost of about 1.4 percent).

#### S0 (smoke)

Passed for the three widths: each counter run has the CONFIG tokens `run=counter`, `tt_stats=on` and `node_accounting=on`; each timing run has `run=timing`, `tt_stats=off`, `node_accounting=off` and `instrumentation=off` (as tokens of the CONFIG line, which also carries `mode`, `depth` and other fields between them, so the phrase of criterion 6 is read as the set of tokens), with the table and replacement counters at -1; the store counters of every counter row sum to the store calls; the node counts of the counter and the timing run are equal at every width. `tt_cutoffs` is the search's own `ttHits` and is real in a timing run, as is `hashfull`. Nothing in S0 is a result.

#### S1 (screening, 144 positions in 6 sequences, depth 13, one pass)

Warm runs, `w2` and `w4` against `w1` (nodes summed over the six sequences; "lower in k of 6" counts sequences with fewer nodes than `w1`; hit rate is the share of probes that matched a key; second half is positions 13 to 24 of each sequence):

| Hash | Width | Nodes | Against `w1` | Lower in | Hit rate | Cutoffs per probe | Second half hit rate | Second half cutoffs per probe | Fresh evictions of a deeper entry per 1,000 stores |
|---|---|---|---|---|---|---|---|---|---|
| 16 | 1 | 23,914,042 | | | 0.1700 | 0.0876 | 0.1950 | 0.1060 | 84.2 |
| 16 | 2 | 23,432,105 | -2.0% | 3 of 6 | 0.1781 | 0.0896 | 0.2142 | 0.1127 | 27.4 |
| 16 | 4 | 35,043,851 | +46.5% | 2 of 6 | 0.1792 | 0.0975 | 0.2020 | 0.1164 | 11.1 |
| 64 | 1 | 42,198,616 | | | 0.1778 | 0.1030 | 0.1967 | 0.1218 | 38.1 |
| 64 | 2 | 27,471,381 | -34.9% | 3 of 6 | 0.1812 | 0.0963 | 0.2141 | 0.1212 | 3.4 |
| 64 | 4 | 17,540,068 | -58.4% | 5 of 6 | 0.1784 | 0.0859 | 0.2217 | 0.1095 | 0.054 |

Cold control at Hash 16 (a fresh table for every search): nodes 40,835,966 for `w1`, 27,941,350 for `w2` (-31.6%, lower in 5 of 6) and 34,048,755 for `w4` (-16.6%, lower in 4 of 6); fresh evictions of a deeper entry per 1,000 stores 37.4, 5.2 and 0.97.

Screen, as worded (not dropped by D1, D2 or D4; P1 and P2 hold; warm total of nodes lower than `w1` at Hash 16 or 64 and lower in at least 4 of the 6 sequences at that Hash; fresh evictions of a deeper entry per 1,000 stores lower than `w1` at Hash 16):

- Width 2: screened out. Its total is lower at both Hash values but in 3 of 6 sequences at each, below the 4 of 6 the rule requires. No S2 run was made for it.
- Width 4: passes. Total lower at Hash 64 (-58.4 percent) and in 5 of 6 sequences there, and the evictions of a deeper entry are lower at Hash 16 (11.1 against 84.2). It went to S2 with `w1` as the comparison.

#### S2 (expansion for width 4, `w1` as the comparison)

Counter runs (nodes summed over the six sequences; the second half columns are pooled over the sequences):

| Run | Nodes `w1` | Nodes `w4` | Against `w1` | `w4` lower in | Second half hit rate `w1` / `w4` | Second half cutoffs per probe `w1` / `w4` | Fresh evictions of a deeper entry per 1,000 stores `w1` / `w4` |
|---|---|---|---|---|---|---|---|
| warm, depth 15, Hash 16 | 311,688,287 | 134,464,752 | -56.9% | 4 of 6 | 0.1978 / 0.2210 | 0.1447 / 0.1352 | 93.0 / 65.9 |
| warm, depth 15, Hash 64 | 167,661,296 | 96,490,263 | -42.5% | 2 of 6 | 0.2123 / 0.2447 | 0.1416 / 0.1397 | 69.2 / 7.2 |
| warm, depth 15, Hash 256 | 169,707,343 | 89,850,570 | -47.1% | 3 of 6 | 0.2389 / 0.2733 | 0.1571 / 0.1444 | 45.7 / 0.18 |
| warm, depth 13, Hash 256 | 27,314,923 | 32,424,213 | +18.7% | 2 of 6 | 0.2114 / 0.1980 | 0.1205 / 0.1159 | 9.4 / 0.00 |
| cold, depth 13, Hash 64 | 32,204,562 | 31,676,971 | -1.6% | 3 of 6 | 0.1818 / 0.1839 | 0.1024 / 0.1060 | 11.2 / 0.00 |
| cold, depth 13, Hash 256 | 42,043,239 | 31,553,004 | -25.0% | 2 of 6 | 0.1964 / 0.1844 | 0.1156 / 0.1064 | 6.1 / 0.00 |

Warm timing runs (`-Dttdriver.timing=true`, depth 13, the 144 positions, five rounds with the order of the two widths alternated; every file has the CONFIG tokens of a timing run and the node totals are identical in all rounds and equal to the S1 counter runs, as determinism requires). Time to depth is the sum of `elapsed_ns`; NPS is nodes over that time:

| Hash | Nodes `w4` / `w1` | Time ratio `w4` / `w1`, rounds 1 to 5 | Median time ratio | Median NPS ratio |
|---|---|---|---|---|
| 16 | 1.465 | 1.574, 1.461, 1.581, 1.550, 1.524 | 1.5502 | 0.9453 |
| 64 | 0.416 | 0.389, 0.398, 0.372, 0.390, 0.394 | 0.3897 | 1.0665 |

Times of a run (seconds): Hash 16, `w1` 42.4 to 46.0 and `w4` 66.8 to 71.7; Hash 64, `w1` 82.2 to 88.6 and `w4` 32.0 to 34.8. The rounds agree closely, so the timing noise is small; the difference between the two Hash values is a difference of the search work (nodes), not of the timing.

#### Application of the selection rule

- P1 and P2 hold. D1 does not apply (the failures of widths 2 and 4 are one classified retention shift, perft and mirror symmetry pass). D2 does not apply (gate against the reference: 1.0020 and 1.0024). D4 does not apply (the hit rate of `w2` and `w4` is above `w1` at both Hash values in S1, and the rule needs it below at every Hash value tested). D3 is not evaluated: the driver carries no game history, and the history preserving replay and the contamination probe belong to stage S3, which was not run. A width could not be cleared on D3 by this evidence in any case.
- E1 (retention and pressure at Hash 16 and 64). Fresh evictions of a deeper entry per 1,000 stores are lower than at `w1` at both Hash values, by a large margin, and the second half hit rate is not lower. The second half cutoffs per probe are not lower at Hash 16 (0.1164 against 0.1060) but are lower at Hash 64 (0.1095 against 0.1218, and lower in 5 of 6 sequences). E1 therefore holds at Hash 16 and does not hold in full at Hash 64.
- E2 (cost to a fixed depth). By its definition (lower in total and in at least 4 of 6 sequences, with a median time ratio of 1.00 or below) width 4 shows a net gain at Hash 64, depth 13 (-58.4 percent nodes, 5 of 6, time ratio 0.3897). It does not at Hash 16, depth 13 (+46.5 percent nodes, 2 of 6, time ratio 1.5502, and 1.0136 in the paired gate of the 31 position bench). At depth 15 the totals are lower by 56.9, 42.5 and 47.1 percent at Hash 16, 64 and 256, but only the first is lower in 4 of 6 sequences, and depth 15 is not timed in the plan.
- E3 (probe overhead). NPS against `w1` is 0.9453 at Hash 16 and 1.0665 at Hash 64 in the warm timing runs, and 0.9368 in the paired gate. A fall in NPS is acceptable only when the nodes to depth fall by more; at Hash 16 the nodes rose.
- E4 (Hash 256). The rule names no run and no metric for it. Read on the warm depth 13 run, `w4` is worse than `w1` by more than the warn line (+18.7 percent nodes, lower in 2 of 6) and would be dropped; read on the warm depth 15 run (-47.1 percent) or the cold depth 13 run (-25.0 percent) it would not. The expected result at Hash 256 was a difference near zero, and none of the three is near zero. Whichever reading is taken, the outcome below does not change.
- Choice. E1 and E2 disagree for width 4: E2 shows a gain at Hash 64 and a cost at Hash 16 (the Hash of the gate and of the bench), and E1 holds at Hash 16 and not in full at Hash 64. The rule says that when the evidence of E1 and E2 disagrees, no width is selected and the direct-mapped table is kept. Width 2 never reached the choice (screened out). The outcome is no width.

#### What the data do and do not show

- The retention effect is real and deterministic. Fresh evictions of a deeper entry per 1,000 stores fall from 84.2 (`w1`) to 27.4 (`w2`) and 11.1 (`w4`) at Hash 16, and from 38.1 to 3.4 and 0.054 at Hash 64, and the second half hit rate rises at both Hash values (0.1950 to 0.2142 and 0.2020 at Hash 16; 0.1967 to 0.2141 and 0.2217 at Hash 64). Width 4 at depth 13 evicts nothing deeper at Hash 256 where `w1` still does (9.4 per 1,000), which is the fold collision effect found in the probe of the pin shift: a larger direct-mapped table does not remove all collisions.
- The effect on the node count of a search to a fixed depth is not stable enough to read a gain or a loss. The sums of 144 depth 13 and 15 searches are dominated by a few very large searches (one or two of the six sequences hold a large share of the nodes, for example sequence 1 holds 205 of the 312 million nodes of `w1` in the warm depth 15 Hash 16 run), and a small change of table contents moves one of them by a factor of two or more. The direct-mapped build itself shows this: the cold depth 13 nodes of sequence 0 are 16.6 million at Hash 16, 11.0 million at Hash 64 and 21.5 million at Hash 256 for `w1`, while for `w4` they are 8.9, 8.5 and 8.5 million. The Hash 256 differences of the table above (+18.7, -47.1 and -25.0 percent, where pressure should be near nil) show the same.

Two kinds of variation are kept apart here, because they have different causes and different consequences.

- Deterministic hash size dependent search variation. With one search thread, the same jar, the same flags and the same input, a counter run returns the same node count every time, and all 20 timing runs reproduced the node totals of the counter runs exactly. The variation across Hash sizes (and across widths) is therefore not measurement noise. Table contents change which entries are found and when cutoffs happen, the tree changes, and a few very large searches amplify the change. This variation is real behaviour of each configuration and cannot be reduced by repeating a run. What it limits is inference: each configuration contributes one realization per Hash size, and the node difference between widths at a given Hash is of the same size as the difference that Hash size alone makes for the direct-mapped table (16.6, 11.0 and 21.5 million nodes for `w1` sequence 0, a swing of nearly a factor of two with no change of width). A width effect on nodes to a fixed depth cannot be separated from this variation with the runs of the plan. The plan has no perturbation that could estimate its size (for example further Hash sizes or reordered sequences), and none was added, because the rule forbids retrying with other conditions.
- Measurement noise. It only affects wall time, so it only enters the timing runs and the paired gate. It is small compared with the effects seen: the five rounds of a timing configuration agree within about 8 percent for the time ratio at Hash 16 (1.461 to 1.581) and within about 7 percent at Hash 64 (0.372 to 0.398), the rounds of the paired gate scatter by about 0.96 to 1.04, and the preflight CPU and free memory stayed within the gate in every run. This noise does not explain the difference between the Hash 16 and Hash 64 timing results, because nodes (a deterministic quantity) differ between those two settings by the same direction and size as the time does (nodes ratio 1.465 against time ratio 1.550 at Hash 16, and 0.416 against 0.390 at Hash 64).

The consequence is that the Hash 64 gain and the Hash 16 cost of width 4 are each exact, reproducible measurements of that one configuration, and neither is an established property of the width. The disagreement of E1 and E2 that decides the outcome reflects this, and the retention counters (the first bullet above) are the part of the evidence least tied to the shape of one search tree, although they too come from the stores that tree happens to make.
- The 31 position paired gate, which is the established time to depth instrument, shows width 2 at 0.9925 and width 4 at 1.0136 against `w1` (reference against either, 1.0020 and 1.0024), all within the spread of the rounds and none failing. It supports neither a gain nor a cost of a size that matters.
- Not run, by plan or by scope: stage S3 and the D3 evaluation, a depth 15 timing run and the depth 16 tier of the gate, any strength test (no SPRT or match was started), and any other table design. A strength decision is for the owner, and under this outcome there is no selected width to put forward.

### Why the direct-mapped table is a candidate for change

In `TranspositionTable.store` a different key always overwrites the slot it maps to. Depth preference applies only when the same key is stored again, so a depth 1 store evicts a depth 12 entry of another position. Table pressure is documented elsewhere in the repository: the 64 MB table of the horizon ablation reached `hashfull` 995 to 999 on the largest trees (2026-12-07-horizon-ablation-arms.md), the bench gate and the stage 6 tooling use Hash 16, and the phase 20 preregistration expects 4T to saturate 16 MB. The 15 s per move games against chess22k used Hash 256, where pressure is probably much lower. How often a fresh deeper entry is lost in the conditions that matter has not been measured, and the expected gain at low pressure is near zero, so a null strength result is a plausible outcome.

Associativity is the only change that retains both entries of a collision. A different replacement rule on a direct-mapped table would only decide which of the two is lost.

### What the candidate changes

- The entries are grouped into buckets of `ways` consecutive slots (1, 2 or 4). A key maps to one bucket with the same fold as before, masked to `entryCount / ways` buckets, and may live in any slot of it.
- The probe validates each slot on its own with the existing XOR check word and returns the matching entry of greatest depth, the lowest slot on a tie. It reads every slot of the bucket on every probe, hit or miss.
- A store of a key that is present follows the existing rule on the deepest matching slot only: replace when the new depth is at least the stored depth or the stored entry is stale (age of `AGE_THRESHOLD` or more), otherwise refuse and write nothing.
- A store of an absent key picks the victim in this order: the lowest empty slot, else the oldest stale slot (shallowest on a tie, then lowest index), else the fresh slot of smallest depth (oldest on a tie, then lowest index). The new entry is always written.
- The zero key has a defined behavior at every width (see the next subsection).
- Replacement counters (stores, empty fills, same-key updates and refusals, stale and fresh evictions, and fresh evictions of a deeper entry) are kept behind the same `enableStats()` flag as the probe counters. No eviction diagnostics existed before. They are read through `TranspositionTable.getReplacementStats()`.
- The same replacement policy applies at widths 2 and 4. At width 1 the only candidate slot is the slot of the key, so the policy reduces to the direct-mapped rule: a different key always overwrites, and a key that is present is replaced when it is stale or the new depth is at least the stored depth.
- `hashfull()` samples bucket `i * stride` at slot `i % ways`, with `stride = bucketCount / sampleSize`. The change keeps the sample unbiased once a bucket has more than one slot. At width 1 the samples are those of the direct-mapped table.

### The zero key

A Zobrist key of zero is improbable (about 2^-64 per position, and the keys here come from `Random(42)`) but not impossible, and nothing in the table relies on it being impossible. The rule is the same at every width: a position whose key is zero is never cached. `store` returns before any write, any counter and any eviction. `probeData` and `probe` return a miss for it, even if a slot has been written whose derived key is zero, and a probe of it is still counted as a probe when statistics are on. The search is unaffected apart from that one position getting no table service, because a miss is always a legal answer.

The reason is the layout. A slot is valid when its check word XOR its data word equals the key, and a never written slot reads as a derived key of zero. A stored zero key would therefore be indistinguishable from an empty slot, could never be found again, and would evict a live entry for nothing. An all-zero data word (depth 0, score 0, no move, exact bound, generation 0) is a different case and is an ordinary entry: only the derived key decides whether a slot is empty.

This is the one place where width 1 differs from the previous table, which wrote such a key into its slot where it could not be found. The difference cannot change a search signature unless a position of the search hashes to zero, and the equivalence test avoids the zero key by construction. `theZeroKeyIsNeverCachedAtAnyWidth` (all widths) and `theZeroKeyIsIgnoredAndEvictsNothing` (four slots, full bucket) pin the behavior.

### What stays the same

The entry format (a check word `key ^ data` and one data word, 16 bytes per entry), the `AtomicLongArray` storage and the write order, the public API apart from the added `getReplacementStats()` and its record, `clear`, the helper diagnostics, and the Hash contract: the entry count is `sizeMb` over 16 bytes rounded up to a power of two, capped at 2^24 entries, so Hash 100 still allocates 128 MiB and anything above 256 still gives 256 MiB. Mate-score storage (`scoreToTT`), the refusal to cut on a mate-range stored score (#287), the fifty-move guard (#259), the absence of a quiescence TT probe, pruning, and the volatile stores are not touched.

### Width configuration

The width is `TranspositionTable.WAYS`, a `static final int` read once from the JVM property `-Dvex.tt.ways` (exactly `1`, `2` or `4`, default 1 so that a build without the flag is the direct-mapped table; any other value, including an empty or unparseable one, fails at class initialization so that a mistyped flag cannot run a different layout unnoticed). The warm table driver prints the effective width in its CONFIG line and in every row. `ReleaseComparisonHarness` is not changed, because `tools/release-comparison.ps1` matches its CONFIG line exactly, and the reference jar has no width to print: a signature run records the width through its command line, which is stored beside the output. It is not a UCI option and not a field of the table. The existing `-Dvex.off` and `-Dvex.lmp` switches are the precedent for per-JVM experimental flags, and both `tools/native-bench-pairs.ps1` (`jvmArgs` per variant) and `tools/sprt.ps1` (`-NewJvmArgs`) can pass it, so the three widths are three variants of one jar.

One implementation serves every width: the loops of `probeData` and `store` are bounded by the package-private method `ways()`, and nothing is duplicated per width. `ways()` returns the constant `WAYS`. It is overridden only by the test classes in `TtWays`, which is how the tests run every width in one JVM. In production no subclass is loaded, so the JIT can resolve the call by class hierarchy analysis, inline it and fold the constant, which gives loops of a fixed trip count. That claim is a property of the JIT, not something the tests show. The check is the width 1 variant against the reference jar in the time to depth gate (below): it carries all of the scaffolding (the `ways()` call and the rank computation of a one-slot bucket) at the cost per node of the old table, and its node count must equal the reference exactly. If it sits at or above the warn line of the gate, the scaffolding is not free, and the widths are to be compared again on builds with the width written as a literal.

When a layout is chosen, the property, `ways()`, the other widths, `TtWays` and the generic parts of the tests are removed in the same change that integrates the layout.

### Provenance

Chess22k and Vex are both GPLv3, so adapting code from chess22k is permitted with attribution. No chess22k code was read or adapted for this implementation: the bucket, the replacement order and the counters are written for Vex's own entry format, publication protocol and generation scheme. If code from chess22k is adapted later, it is attributed in the header of the file and in the commit body.

### Concurrent writers

Publication is still two independent atomic writes into one slot, so the XOR check detects a mixed pairing of two stores but does not make two writers exclusive. Torn reads and the ABA sequence are handled per slot exactly as before. The new case is two threads storing the same absent key at once: each can see no matching slot, choose a different victim, and leave the key in two slots of the bucket. This is accepted because both copies are complete and individually validated. The probe resolves duplicates to the deepest copy (lowest slot on a tie), so the result does not depend on which writer placed which copy. A store refreshes the deepest copy only, so duplicates cannot multiply, and the shallower copy becomes an ordinary victim once it is the weakest fresh or stale slot. A single thread never creates a duplicate, and at width 1 there is one slot, so no duplicate can exist.

### Known costs and risks

- In a `long[]` the data starts 16 bytes into the array object. A width 1 entry (16 bytes) never straddles a cache line. A width 2 bucket (32 bytes) straddles a line for half of the buckets, and a width 4 bucket (64 bytes) generally spans two lines. No alignment workaround is attempted in this experiment, so the native time to depth gate is the decisive test of whether the extra scan costs more than the retained entries save.
- Every probe reads `2 * ways` longs where the old table read two.
- Keeping more entries alive can raise exposure to the history dependence of #287 even though that code path is untouched. The repetition contamination probe is part of the validation for this reason.
- The bench and regression signatures change by construction, because a table that retains different entries searches a different tree.

### Tests

Test helpers: `TtWays` makes a table of a given width through test-only subclasses, so every width runs in one JVM whatever `vex.tt.ways` is. `TtBuckets` reads and writes the raw array by bucket and slot, which lets a test build states the public API would not reach.

`TranspositionTableTest` (written against the width of the JVM): `differentKeyCanReplaceOnIndexCollision` asserted the old eviction and is replaced by `aCollidingKeyEvictsTheOldEntryOnlyWhenTheBucketHasOneSlot`, which asserts the old eviction at width 1 and survival of both keys otherwise. The invalid bound, torn read and ABA tests address slots through `TtBuckets` and force the same-slot overwrite by filling the other slots of the bucket (none at width 1) with deeper fresh entries, so the original torn-read and ABA scenarios are preserved in intent at every width, and at width 1 they are the original scenarios. The concurrent mismatch stress test is unchanged.

`TranspositionTableBucketTest`. Parameterized over widths 1, 2 and 4:

- capacity: entry counts for Hash 1, 2 and 3 equal the direct-mapped counts, the array holds two longs per entry, and the bucket count is a power of two
- a bucket keeps as many keys as it has slots, and one more evicts the shallowest
- `hashfull` reads exactly `1000 / ways` for a table with one key in every bucket, which a sample that visits only the first slots of the buckets would fail
- model based: three seeds of 30,000 random stores and generation steps over three buckets with nine keys each, compared after every step against an independent model of the policy (slot layout, probe results and counter totals)
- concurrency: six threads store and probe twelve contended keys in two buckets; every hit must carry the payload derived from its own key, and after the threads finish the probe must equal the deepest valid copy found by scanning the raw array

Not parameterized:

- one-way equivalence: a width 1 table and a transcription of the old direct-mapped table (kept in the test) receive the same 60,000 colliding stores and generation steps, then 300,000 spread stores. After each of the first steps the words of the slots in use and every probe are equal, and at the end every word of the arrays and the `hashfull` reading are equal
- width agreement: with one key per bucket all three widths give identical probe words, and with two keys per bucket widths 2 and 4 do, over 20,000 random steps each
- the width of a default table is the JVM constant
- the remaining hand-written scenarios are for four slots:
- empty slots fill before any eviction, and a new entry is written even when every resident is deeper
- stale slots go before fresh ones, oldest first, then shallowest; fresh victims go shallowest, then oldest, then lowest slot
- same key: in-place update with no duplicate and no effect on the other residents; the depth preference (refuse, equal replaces, deeper replaces, stale replaces) and a refused store leaves the bucket bytes unchanged
- zero key, parameterized over widths 1, 2 and 4: no write on an empty table, a probe misses and is still counted, a full bucket of the zero key's fold loses no resident, and a slot whose derived key is zero reads as empty and is not a hit for key 0
- zero key and data word, four slots: no write, no eviction, no counter; an all-zero data word is a real entry and an unwritten slot is not
- generation: an age of 200 is stale (the #266 case), and ages are right across the byte wrap in both directions
- duplicates forced through the raw array: deepest copy wins, lowest slot on a tie, a store refreshes only the deepest copy and refuses against it, and the shallow copy is later evicted as an ordinary victim
- replacement counters classify every store and sum to the store count; they are zero when stats are off and after `clear`

### Existing tests expected to change

These depend on node counts, expected moves or table contents. At widths 2 and 4 they are expected to shift because the table retains different entries, and they are to be updated only by the documented depth probe procedure (confirm that the new value is stale evaluation drift and not a defect), never by skipping them. At width 1 none of them is expected to change: a changed pinned value under `-Dvex.tt.ways=1` is a defect of the one-way equivalence and is investigated as such.

- `NodeCountRegressionTest` (pins depth 8 node counts at 16 MB), `SearchSwitchEffectTest` (pins 9,579 nodes, the third count of the previous test), `NodeAccountingTest`, `NodeAccountingSwitchTest`
- `NnueModeSearchRegressionTest`, `MateTtRepetitionRegressionTest`, `SearcherTest`, `PvNodeTtCutoffTest`
- the expected-move suites reached by the full reactor run
- the committed bench signature files (31 positions, depth 13, Hash 16), which are regenerated for the candidate and compared as a diagnostic only

### Validation commands, deferred until the host is free

Preconditions: #480 has finished or been stopped by the owner, the shared coordination lock is held, and the headroom checks of the qualified WSL2 setup or the native preflight pass. Nothing below is to run beside a match, and no two matches run at once.

The builds compared are the reference (develop at `407a1b4`) and the candidate jar run with `-Dvex.tt.ways=1`, `=2` and `=4`, called `w1`, `w2` and `w4` below. All of them hold the same number of entries, so every comparison is at equal memory.

1. Compile and the table tests from the worktree root. The bucket tests cover all widths through `TtWays` whatever the JVM width is. The glob also reaches the search level table tests (`TranspositionTableAgeTest`, `TranspositionTableScoreValidityTest`), which build a `Searcher`, so a failure of those at width 2 or 4 is a search shape effect and is handled as in step 2:
   - `mvn -pl engine-core test -Dtest='TranspositionTable*Test'`
2. Whole module run per width, instead of a hand picked list, because many search level tests build a `Searcher` or a table (`SingularSearchBoundSemanticsTest`, `SearcherPlyBoundsTest`, `StabilityScaleTest` and others besides the classes named below). At width 1 every pinned value must hold unchanged. At 2 and 4 the failures are collected and not edited yet; each is classified by the depth probe procedure as evaluation or search shape drift with the new value, or as a defect:
   - `mvn -pl engine-core test -Dvex.tt.ways=1`, then `=2`, then `=4`
   - Surefire is expected to forward the user property to the forked JVM. The first run confirms it: the `properties` of a generated `TEST-*.xml` report must list `vex.tt.ways` with the value given. If it does not, the run is invalid and the property is passed through `-DargLine` instead.
3. Full regression with the perft counts and the mirror symmetry test, over the engine-core and engine-tuner modules, at the default width (which is 1, so every pinned value must hold with no flag) and with the width given explicitly. The two runs agree, and together they are the broadest check that the one-way configuration is the old table:
   - `mvn -pl engine-core,engine-tuner -am test`
   - `mvn -pl engine-core,engine-tuner -am test -Dvex.tt.ways=1`
4. Jars, one per build, with the SHA-256 of each recorded: the reference built from develop at `407a1b4` and the candidate from the branch:
   - `mvn -pl engine-core,engine-uci -am package -DskipTests`
5. Search signature (31 positions, depth 13, Hash 16). `--bench` prints only per position `nodes=` and `depth=` and the totals. The signature columns (index, depth, move, score, nodes, qnodes, tt_hits, elapsed_ns and pv) come from `tools/ReleaseComparisonHarness.java`, which is how the committed `sig-*.tsv` files were made (see the MANIFEST.md of the 2026-12-07 direct static exchange evaluation data). The corpus file is the 31 FENs of the bench, in the order `BenchRunner` uses; the existing MANIFEST records how that file was produced. Each run is `java --add-modules jdk.incubator.vector -cp <jar> [-Dvex.tt.ways=<N>] tools/ReleaseComparisonHarness.java <corpus.txt> 13 16 > sig-<name>.tsv`, with the command line stored beside the output:
   - reference jar with no flag, and candidate jar with `-Dvex.tt.ways=1`: all 31 rows must be equal in every column but `elapsed_ns`. This is the one-way reproduction at the level of the search.
   - candidate jar with `-Dvex.tt.ways=2` and with `=4`: the rows are recorded. The totals of nodes (cost of the search to a fixed depth) and of `tt_hits` per node (how often the table cuts) are compared with `w1`.
6. Time to depth gate on native Windows, paired and order-rotated (this gate is native only), with the benchmark memory floor lowered as for earlier benchmark runs:
   - `tools/native-bench-pairs.ps1 -Variants <variants.json> -OutDir <empty dir> -Pairs 7 -Depth 13 -MinFreeMiB 4096`, with four variants in the file: the reference jar, and the candidate jar three times with `"jvmArgs": ["-Dvex.tt.ways=1"]`, `["-Dvex.tt.ways=2"]` and `["-Dvex.tt.ways=4"]`
   - `python tools/bench_gate.py <OutDir>/runs.json --reference <name> --candidate <name>` for the pairs reference against `w1` (the cost of the scaffolding: the node counts are equal, so `same_nodes` is true and the nodes per second ratio is a cost per node), reference against `w2`, reference against `w4`, `w1` against `w2` and `w1` against `w4`.
7. Repetition contamination probe on the reference and on each width, with the same arguments, compared column by column against the control columns that record warm-up noise:
   - `mvn -pl engine-core test -Dvex.tt.ways=<N> -Dtest=TtRepetitionContaminationProbe -Dprobe.run=true -Dprobe.hash=16`, then once more with `-Dprobe.hash=64`
8. Warm table diagnostics, staged S0 to S3 as set out in the warm table driver section; steps 3 to 7 belong to S1, and step 7 is run for the reference and for the widths that reach S3.
9. Selection (see the rule after the diagnostics) and strength. No SPRT is authorized. If the owner later authorizes one, the exact `tools/sprt.ps1` command (`-New <candidate jar> -Old <reference jar> -Tag <tag>` with `-NewJvmArgs` carrying the selected width, the engine `Hash` option, the time control, the Elo bounds and the game cap, all frozen in a preregistration before the first game) is produced for native Windows and the run stops there. The game cap is not raised after the fact. Threads=1 runs may instead use `tools/sprt_linux.py` under the qualified WSL2 controls. Lazy SMP and thread scaling stay native only.

### Warm table driver (written, not run)

The comparison covers retention, eviction pressure, cutoff effectiveness, search cost and time to depth, at equal memory for the three widths. `tools/TtWarmTableDriver.java` produces the table level measurements. It reuses what exists: the source launcher convention and TSV output of `ReleaseComparisonHarness`, the `Searcher` with `setSharedTranspositionTable` and a table the driver created and called `enableStats()` on, the replacement counters of `getReplacementStats()`, the node accounting of `-Dvex.nodeAccounting=true`, the generation increment that `UciApplication` performs for every `go`, and the PGN replay of `tools/pgn_pipeline` through `tools/tt_fen_sequences.py`. It changes nothing in the engine and is not compiled or run yet.

Modes. `cold` gives every search a fresh table (the bench condition). `warm` keeps one table for a whole sequence of positions and advances the generation before each search; a new sequence starts with a cleared table. A sequence is one game's positions in order, taken from PGN games by `tt_fen_sequences.py`, which skips the opening plies; `--stride 2` keeps one side's turns, so two plies pass between searches as in a game. The searches are fixed depth, one thread, contempt 0, so the work is equal between builds except for what the table changes. The driver accepts a pass count, and the plan below uses one pass (see the limits).

Two kinds of run, never mixed. A counter run enables the table counters (`enableStats`) and may enable the node accounting; it reports the counters, and its elapsed time is not a timing result. A timing run (`-Dttdriver.timing=true`) enables neither: the table statistics stay off as in the production engine, the node accounting must be off (the driver stops with an error if `-Dvex.nodeAccounting` is set), the per node search instrumentation is switched off, and the counter columns read -1. The CONFIG line of every run states `run`, `tt_stats`, `node_accounting` and `instrumentation`, and a timing result is accepted only from a file whose CONFIG says `run=timing tt_stats=off node_accounting=off instrumentation=off`. The paired gate of step 6 uses the production `--bench` path of the jars, which never enables the table statistics (no code outside the table and the tests calls `enableStats`) and does not set `vex.nodeAccounting`, so that gate is already a timing run in this sense; its `variants.json` carries `-Dvex.tt.ways` and nothing else.

#### What the driver measures and does not measure: FEN searches against games

Every search of the driver starts from a FEN (`new Board(fen)`). That keeps the halfmove clock of the FEN and loses the game history. The consequences are limits of the instrument:

- No repetition history reaches the search. A real game search sees the earlier positions of the game as repetitions, and the driver's searches see only the repetitions inside their own tree. Node counts, scores and best moves can therefore differ from play at positions near a repetition, and no search of the driver is a game history preserving search.
- A table entry whose score came from a repetition inside one search is reused by the later searches of the sequence in a different history context. This is the mechanism of #287, and the driver cannot tell that reuse from sound reuse. The driver says something about table pressure, retention and the share of cutoffs. It says nothing about whether the reuse is valid. That question is answered only by the contamination probe, which builds the history explicitly (D3).
- The positions come from games that other players moved. The next root is often not on the previous principal variation, which differs from an engine that follows its own line. The direction of this bias on the hit rate is not known.
- One pass over a sequence is a play-like load. A second pass searches the same positions again, so its hits include exact reuse that a game does not produce. The plan therefore uses one pass. A pass count above one is allowed only as a labelled saturation stress, and its rows are excluded from E1 and from the selection rule.
- A search of every ply (stride 1) is an analysis-like load, about twice the stores per move of a game. The plan uses stride 2.

A history preserving measurement needs a UCI replay that sends `position startpos moves ...` (or a start FEN with the moves) to the engine jar with `-Dvex.tt.ways` in its java command line. No tool in the repository does that (`tools/measure-307/timed_uci.py` sends FENs). It is not written, and it is listed as stage S3 below, to be built only if a candidate survives the earlier stages and the owner asks for it.

Per search it records: nodes and quiescence nodes (total search work), `tt_cutoffs` (`SearchResult.ttHits`, the depth qualified hits: the entry's depth and bound allowed the node to return), probes and hits of the table (any key match), `hashfull` after the search (live occupancy, fresh entries), the replacement counters (stores, empty fills, same key updates and refusals, stale evictions, fresh evictions, fresh evictions of a deeper entry), the node accounting counter of table cutoffs, and elapsed nanoseconds. The searcher resets the table counters when a search starts, so the counters are per search.

Limits of the instrument, stated before use:

- Move ordering hits are not counted exactly. The search takes the table move from any probe hit, and counting those uses would need a counter in `Searcher`, which this experiment does not touch. `hits - tt_cutoffs` is reported as the number of matches that gave a move or a bound without a cutoff. It is an upper bound on useful move ordering hits, not a measurement of them, and it is not used in the selection rule.
- Retention in the sense of "the same deep entry is still there later" is measured indirectly: through the hit and cutoff counts of the later searches of a sequence, and through fresh evictions of deeper entries. No scan of the table contents is made.
- The counters need `-Dvex.nodeAccounting=true` for `acct_tt_cuts`. That flag adds counters to the search, so a counter run and a timing run are separate runs, and the elapsed time of a counter run is not a time to depth result. Without the flag the other columns are the same.
- The reference build has no replacement counters, and `w1` stands in for it only after step 5 has shown that `w1` and the reference give equal signatures. A diagnostic only patch on the reference that counts at the same points (a different key over a non-empty slot; fresh when the age is below `AGE_THRESHOLD`; deeper when the stored depth exceeds the new depth) is the cross check, is not to be merged, and is kept with the evidence.

The reference jar cannot run the driver (it has no replacement counters and no width); for the reference the signature harness of step 5 and the gate of step 6 are the comparison.

#### Staged screening design, with search counts and estimated runtime

An earlier version of this plan ran the whole matrix: 20 games, plies 8 to 120 (up to 2,260 positions), 2 passes (4,520 searches per run), 3 widths, Hash 16, 64 and 256, depth 13 and 15. That is 18 warm runs and about 81,000 searches, which is about 27 hours of search before any cold control or timing run (5.4 hours at depth 13 and 21.9 hours at depth 15, from the unit costs below). It is replaced by three stages that expand only for a candidate that earns it.

Unit costs, from existing measurements (`docs/engineering/performance-regression-gates.md`, develop, native Windows, Hash 16, the 31 position bench corpus): depth 13 is 4,466,430 nodes in about 15 s, which is 144,000 nodes and 0.48 s per position; depth 16 is 36,863,295 nodes in 112 to 118 s, so nodes grow about 2.0 times per ply (8.25 over three plies). Depth 15 is therefore estimated at about 4 times the depth 13 cost, 1.94 s per position. Qualified WSL2 runs about 18 percent lower in nodes per second than native, and the table counters add atomic increments that have not been measured; a factor of 1.5 over the native figures is applied to counter runs when a wall time is quoted. The unit costs come from the bench corpus, not from game positions, so every time below is an order of magnitude estimate (plus or minus 50 percent) that scales linearly with the number of positions actually obtained. The runs are single threaded and deterministic, so a counter run is repeated for no reason, and the wall times exclude the JVM start (a few seconds per run).

Sequence set, fixed before any run and recorded by the sha256 of the PGN files and of the output: `python tools/tt_fen_sequences.py --pgn-dir docs/engineering/investigations/2026-11-27-manual-games/games --engine-jar <candidate jar> --out <dir>/fens.txt --min-ply 20 --max-ply 66 --stride 2 --max-games 6`, which gives 6 sequences of up to 24 positions, up to 144 positions. The actual count is recorded, and the figures below scale with it.

Stage S0, smoke (seconds). One sequence at depth 6, once per width, a counter run and a timing run: the CONFIG lines say what they should, the counter columns are -1 in the timing run, the rows add up (stores equal the sum of the classes), and the `w1` row nodes equal across the two kinds of run. Nothing here is a result.

Stage S1, screening (all three widths, Hash 16 and 64, depth 13):

| runs | searches | estimated time |
|---|---|---|
| warm, counter runs: 3 widths, Hash 16 and 64, 1 pass | 864 | 7 min native, 10 min with the 1.5 factor |
| cold control, counter runs: 3 widths, Hash 16 | 432 | 3.5 min native, 5 min with the factor |
| bench signature and the paired native gate of steps 5 and 6: 4 variants, 7 rounds, 31 positions, depth 13 | 868 | about 7 min plus host preflight, native only |

S1 is about 20 minutes of search for 3 widths (17.5 minutes at the native figures). A width goes forward to S2 only if all of these hold: it is not dropped by D1, D2 or D4 on the S1 evidence; P1 and P2 hold; its warm total of nodes at depth 13 is lower than that of `w1` at Hash 16 or at Hash 64, and lower in at least 4 of the 6 sequences at that Hash (the runs are deterministic, so the spread between sequences, not between repeats, is the variation); and its fresh evictions of a deeper entry per 1,000 stores are lower than those of `w1` at Hash 16. A width that fails the screen is recorded as screened out, with its rows, and S2 is not run for it. If neither width passes, the experiment ends there with the direct-mapped table kept.

Stage S2, expansion (only for the widths that passed S1, `w1` as the comparison):

| runs, one candidate and `w1` | searches | estimated time |
|---|---|---|
| warm, counter runs, depth 15, Hash 16, 64 and 256 | 864 | 28 min native, 42 min with the factor |
| warm, counter runs, depth 13, Hash 256 | 288 | 2.3 min native, 3.5 min with the factor |
| cold control, counter runs, depth 13, Hash 64 and 256 | 576 | 4.6 min native, 7 min with the factor |
| warm timing runs, native only, depth 13, Hash 16 and 64, paired and order rotated, 5 rounds | 2,880 | 23 min |

S2 is about 58 minutes native for one candidate (counter runs 35 minutes plus timing 23), or about 87 minutes for two candidates (52 plus 35). Depth 15 timing and the depth 16 tier of the gate (112 to 118 s a run, about 20 minutes for a paired session of two builds) are not part of S2. They are available if the owner asks for them after S2.

Stage S3 (not scheduled, not built): a history preserving UCI replay, and the contamination probe of D3 at Hash 16 and 64 (its duration has not been recorded and is not estimated here). S3 is for the one width that comes out of S2.

Commands, each with `-Dvex.tt.ways=<N>` before the launcher source file and the command line stored beside the output:

- counter run: `java --add-modules jdk.incubator.vector -cp <jar> -Dvex.tt.ways=<N> -Dvex.nodeAccounting=true tools/TtWarmTableDriver.java <dir>/fens.txt warm <depth> <hash> 1 > <dir>/warm-w<N>-d<depth>-h<hash>.tsv` (and `cold` for the cold control, where the pass count is ignored)
- timing run: `java --add-modules jdk.incubator.vector -cp <jar> -Dvex.tt.ways=<N> -Dttdriver.timing=true tools/TtWarmTableDriver.java <dir>/fens.txt warm <depth> <hash> 1 > <dir>/time-w<N>-d<depth>-h<hash>.tsv`, one run per width per round with the order rotated between rounds, on native Windows, with the host checks of `tools/native-bench-pairs.ps1` held for the whole session (the driver has no host gate of its own, so the session is run under the same preflight). The width variants are compared by the median per round time ratio over 5 rounds, with the thresholds of `tools/bench_gate.py` applied by hand to the sums of `elapsed_ns` and the same node total required for the comparison to read as a cost per node.

### Platform amendment, version 2.1 of the plan (2026-12-11, before any measurement)

Reason. The headroom gate of the qualified WSL2 setup (host CPU mean at most 15 percent over 30 s, at least 8 GiB of host memory available, at least 10 GiB available in the VM, no swap) could not be met on 2026-12-11. Three samples between 15:03 and 15:13 local read host free memory of 6,718, 6,930 and 6,916 MiB, with nothing of this experiment running at the time (the first CPU sample, 15.9 percent, was partly load from another session, and the two later ones read 8.9 and 5.2 percent). The owner approved the use of native Windows for the deterministic counter runs, the signature runs and the existing paired timing gate. No gate was relaxed.

What changes, and only this:

- The counter runs (`TtWarmTableDriver` in counter mode), the signature runs of step 5 and the `--bench` reproductions run on native Windows, with the same host gate as the paired timing gate. Timing runs and the paired gate were native already.
- The gate of every run is that of `tools/native-bench-pairs.ps1`: mean host CPU of at most 15 percent over a 30 s sample, and the established native benchmark floor of 4,096 MiB of free physical memory. This is the floor the time to depth gate has used for benchmarks, and it is not a lowering of the 8,192 MiB floor of native matches, because no match is run. The driver and the harness have no gate of their own, so each run is wrapped by the same two checks, host free memory is sampled during the run, and the minimum is stored with the output (acceptance criterion 6).
- A known heavy desktop application is checked before and after each formal run. If it is running before a run, the run is held. If it is found running after a run, the run is discarded.
- The factor of 1.5 that the staged estimates applied to counter runs for WSL is removed. The native figures apply: about 20 minutes of search for S1 (17.5 minutes native), and about 58 minutes for one candidate in S2, before preflight and setup.
- Unchanged and still on WSL, because they are not measurements: the Maven test runs, the pin probe, the jar builds, and the generation of the sequence file `fens.txt` (a replay of PGN games by the engine jar, which does not depend on the host).

Same conditions for the reference and every width. One Windows host, one run folder, `java` resolving to `C:\Tools\Java\zulu-21` (Zulu 21.0.10+7), `--add-modules jdk.incubator.vector`, one search thread, the same Hash options and depth. The `java -version` of the session is stored in the run folder. The width variants differ only in the stored `-Dvex.tt.ways=<N>` argument (`1`, `2` or `4`). The reference jar is the frozen #489 baseline built from develop `51a56af` (`vex-baseline-51a56af.jar`, SHA-256 `316641aba76718fcfb9bac761aa9b295ec248691f0408f1ab2659a2b8be86c29`), taken as built by the baseline freeze and not rebuilt. The candidate jar was built from `d359f00` (the engine sources of every later commit of the branch are the same, the later ones change documents only) and has SHA-256 `3113a70bd1459109489a388b8111367bc3ff100c1c43f60cdace5d128991cd34`. Every output file stores its command line, the jar SHA-256, the `java -version`, the preflight reading, the host memory minimum and the SHA-256 of the sequence or corpus file.

Not changed: the selection rule below (version 2), D1 to D4, P1 and P2, E1 to E4, the S1 screen, the contents and compute budgets of S0, S1 and S2, and the acceptance criteria. The contamination probe (D3, stage S3) is not run, and D3 is reported as not evaluated. P1 is a hard stop: if the gate of the reference against `w1` exceeds 1.03, no width is selected on these builds.

### Selection rule (preregistered, frozen before any measurement)

Version 2 (still before any measurement, written after the owner's review of version 1): the timing runs are defined to switch off the table statistics as well as the node accounting; the exhaustive warm matrix is replaced by the staged screening of S0 to S3 with its search counts and estimated runtime; the FEN based driver is separated from game history preserving searches and its repetition and repeated-pass limits are stated; D3 separates confirmed invalid history dependent reuse from ordinary warm and cold divergence; and the cold control and acceptance criterion 6 now name the same runs. Neither the implementation nor the tests changed. Version 1 was never run.

Nothing below is revised after the first measurement is taken. If a revision is needed, it is recorded as a new version of this section with the reason, before the affected runs are repeated, and runs taken under the earlier text keep their label.

The measurements are those of steps 3 to 8 above and the warm table driver, at equal memory for `w1`, `w2` and `w4` and for the reference. At most one width goes forward to a strength test.

Disqualifying conditions, any one of which drops a width:

- D1. A failure of the full regression at the width that is not a classified, expected shift (step 3 and 2), or a perft or mirror symmetry failure.
- D2. The gate verdict of the width against the reference is a fail (median time ratio above 1.05).
- D3. Confirmed invalid history dependent reuse (#287), and nothing less. Ordinary divergence between a warm and a cold search is not a disqualifier: any warm table changes move order and cutoffs, a wider bucket retains more and so is expected to diverge more, and the probe carries two control columns (a warm-up in the same context the search then runs in) for exactly this reason. The probe is run with identical arguments on the reference and on every width, and per build the divergences of the two cross-context columns (history after a plain warm-up, plain after a history warm-up) are reduced by the divergences of their own controls. A width is disqualified only by a confirmed case: a position where a cross-context column diverges from the cold search and its control does not, and a trace of that position shows the stored entry written in one repetition context and consumed in another, with the consumed score equal to the repetition derived value. An excess of cross-context divergence over the controls that is not traced to such a case is reported as an unconfirmed excess, with the counts and the positions, and goes to the owner. It does not disqualify by itself, and it does not clear the width either. The limits of the #287 record carry over: a rate of a few percent cannot be excluded at 134 to 213 positions per run, and no deterministic positive control exists, so a null result is evidence of no large effect only. The driver of this experiment cannot evaluate D3, because its searches carry no game history (see the FEN limits above).
- D4. A hit rate or a cutoff share in the warm runs that is lower than that of `w1` at every Hash value tested, which would mean the retained entries are not used.

Preconditions of the comparison:

- P1. `w1` against the reference has equal signatures (step 5) and a gate at or below the warn line (1.03). If `w1` exceeds the warn line, the scaffolding costs time, and no width is chosen on these builds: the widths are measured again on builds with the width written as a literal before any choice.
- P2. The width property reached the JVM: the CONFIG line of the driver and the `properties` of the test reports show the intended value.

Evidence of benefit, considered together and not one at a time:

- E1. Retention and pressure, from the single pass warm runs at Hash 16 and Hash 64: fresh evictions of a deeper entry per 1,000 stores are lower than at `w1`, and the cutoffs per probe and the hit rate in the second half of each sequence (positions 13 to 24, when the table is warm) are not lower. Rows of a repeated pass are never used (see the FEN limits). A cold run at depth 13 and Hash 16 that does not reduce nodes against `w1` does not by itself count against a width, because a cold search of one position rarely fills the table.
- E2. Cost to a fixed depth: nodes to depth in the warm runs at depth 13 and 15, summed over the sequences, and the time to depth against `w1`, from the paired native bench gate at depth 13 and the warm timing runs of S2. The counter runs are deterministic, so there is no repeat variation to set a margin against; the comparison is paired by sequence instead, and a node total counts as lower only if it is lower in total and in at least 4 of the 6 sequences. A width whose warm node total is lower than at `w1` in that sense, with a time to depth ratio against `w1` at or below 1.00 at the median, shows a net gain. A width with fewer nodes and a time ratio between 1.00 and the warn line of 1.03 against `w1` shows retention that is bought with probe cost, and is a candidate only if E1 and E3 hold.
- E3. Probe overhead: nodes per second of the width against `w1` in the timing runs. A fall in nodes per second is acceptable only when the nodes to depth fall by more than that, which the time to depth ratio of E2 already states.
- E4. Hash 256 (S2 only, for a width that passed S1): a difference near zero is the expected result and is neither a gain nor a failure. A width that is worse than `w1` at Hash 256 by more than the warn line is dropped, because it would lose strength in the conditions of the chess22k games.

Choice. Among the widths that survive D1 to D4 and meet P1 and P2, the width with a net gain under E2 and the support of E1 is selected. If both widths show a net gain, the one with the larger time to depth gain over `w1` is selected, and if the two are within the variation of `w1` between passes, the narrower width (the smaller change to the table) is selected. If no width has a net gain, or the evidence of E1 and E2 disagrees, no width is selected and the direct-mapped table is kept. A null result is recorded as the outcome of the experiment, with every run, and is not retried with other conditions. No SPRT is part of this rule: a selected width is only eligible for a strength decision by the owner.

### Acceptance criteria (frozen with the selection rule, before any measurement)

1. Every test of steps 1 to 3 passes. At width 1 every pinned value is unchanged, with no flag and with `-Dvex.tt.ways=1`, and the full regression passes without a changed expectation. At widths 2 and 4 every shifted expectation is traced to a depth probe and listed with its reason. Perft counts and the mirror symmetry test are unchanged.
2. One-way equivalence: the 31 signature rows of `w1` equal those of the reference jar in every column but `elapsed_ns`.
3. The entry count of every width equals that of the reference at every Hash value tested, and the Hash option behaves as before.
4. Scaffolding cost (P1): the gate for reference against `w1` is at or below the warn line (median time ratio of 1.03) with `same_nodes` true.
5. The gate for reference against `w2` and against `w4` does not fail (median time ratio of 1.05 or less), otherwise D2 drops the width. A warn between 1.03 and 1.05 is reported as it is and is justified only by the evidence of E1 and E2.
6. The staged runs exist as the stages require, and no more are needed: S1 for every width (warm, depth 13, Hash 16 and 64; cold control, depth 13, Hash 16), S2 for a width that passed the S1 screen and for `w1` (warm depth 15 at Hash 16, 64 and 256; warm depth 13 at Hash 256; cold control depth 13 at Hash 64 and 256; warm timing runs), each file with its command line, jar sha256, host memory minimum and the sha256 of the sequence file, and each timing result with a CONFIG line of `run=timing tt_stats=off node_accounting=off instrumentation=off`. A width screened out at S1 has no S2 files, and that is complete. Counter runs and timing runs are separate files, and no timing result is taken from a counter run.
7. D3 is evaluated as stated there, for the reference and every width that reaches S3: the cross-context divergence in excess of the controls is reported per build, every position of an excess is traced, and the verdict is one of confirmed, unconfirmed excess (reported to the owner) or no excess. Only a confirmed case fails this criterion.
8. The selection rule yields at most one width, or none. Results are reported with the conditions that produced them for every build and width. A pass of these criteria means the selected width is eligible for a strength decision, and says nothing about Elo.

### Deferred research considerations (recorded 2026-12-11, not run, not part of S0 to S2)

Two questions came out of the design review. Neither is measured, neither changes the preregistered stages, and neither is started unless the owner asks for it after the staged qualification has reported.

1. Cache-line alignment after the width is selected. In a `long[]` the data starts 16 bytes into the array object, so a width 2 bucket (32 bytes) straddles a 64 byte line for half of the buckets and a width 4 bucket (64 bytes) generally spans two lines (see the known costs above). No alignment is attempted in this experiment. If a width greater than 1 is selected, the question is whether aligning the buckets to a line recovers probe cost, and it is decided after the selection, never before, because it only matters for the width that survives. It is not established that alignment can be controlled at all on the heap: the program does not choose the base address of an array, and a garbage collection can move it. An aligned layout may need storage outside the heap, which is a different storage design and a separate experiment. The evidence for it would be the native paired time to depth of the selected width with and without alignment, with equal node counts.
2. Hash 16 against Hash 32 sensitivity, before any consideration of quotient coding. Quotient coding would store fewer key bits per entry and so hold more entries in the same memory. Its upper bound is what more entries are worth. The staged plan measures Hash 16, 64 and 256, and the gate uses Hash 16, so the step from 16 to 32 MB (one extra bit of table size, twice the entries) at width 1 is not covered. The question is how much the warm node total, the fresh evictions of a deeper entry and the time to depth change when only the entry count doubles at width 1, compared with what the selected width gains at Hash 16. If doubling the entries gives little, a denser encoding has little to offer, and quotient coding is not considered. If it gives much more than associativity, the order of the two ideas is reopened. Until that measurement exists, no claim is made about quotient coding.
