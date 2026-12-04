# Phase 22 backlog prep: four candidates prepared while a timed match held the host

Date: 2026-12-02. Workstream: search and runtime performance, validation infrastructure.

I wrote these while the history SPRT (`runs/history-sprt-2026-12-02`, native Windows, concurrency 6) was running, so the code and this note were written with file edits and read-only inspection only. No match beyond the already authorized history SPRT was started. That SPRT then finished (H1 accepted, see #352), and the build, test and measurement results in the "Results after the match" part of sections 1, 3 and 5 were taken afterwards on the idle host, one candidate at a time. Each candidate is on its own branch cut from `origin/develop` (`f74a264`), none is pushed, none is merged, and none touches production defaults.

## 1. Quiescence capture ordering (#267)

Branch `feat/qsearch-capture-ordering`, commit `a7df0e9`.

What develop does today: `quiescence` generates non-pawn captures (stage 1), tries them in generation order, and only then generates pawn captures (stage 2), again in generation order. So a pawn that takes a queen is tried after every piece capture, and nothing is sorted. #267 lists the unordered Q-search captures as a confirmed defect, with the Elo effect unmeasured.

What the candidate does:

- One `MovesGenerator.generateCaptures` pass for all captures and queen promotions, pawn captures included, into the existing per-ply `moveListPool` row.
- A new `MoveOrderer.quiescenceCaptureScore(board, move)` reuses the existing MVV-LVA key (victim value times 16 minus attacker value), and adds the pawn-to-queen gain for a promotion. A quiet queen promotion is scored on the gain alone. It does no SEE and allocates nothing.
- Best-first selection from a per-ply score row (`quiescenceScorePool`, same shape as `moveListPool`). Up to a few dozen moves per node, so a selection step costs less than a sort setup.
- SEE moves from a filter before the loop to a check when the move is picked. That keeps part of what the two-stage split bought: a cutoff on the first move evaluates no SEE for the others.
- Unchanged: the SEE rule (losing captures skipped, quiet promotions kept), per-move delta pruning, the abort and cutoff handling, fail-soft returns, and the stalemate guard. The guard still fires only when no move survived SEE, tracked with a `seeKept` flag because SEE is now lazy.
- `generateNonPawnCaptures` and `appendPawnCaptures` are left in place and are now unused by the search. I did not delete them.

Risks I can see without running it:

1. Pawn capture generation is no longer skipped after a stage 1 cutoff. Lazy SEE recovers the SEE part of that saving, not the generation part. The bench will show whether the better order pays for it.
2. Fail-soft scores with delta pruning depend on the order in which alpha rises, so some scores and some fixed-depth best moves can change. `NodeCountRegressionTest` goldens will change and need recapturing, and any changed expected move in `SearchRegressionTest` needs a depth probe before it is pinned.
3. The CI NPS gate counts nodes per second. Fewer or more quiescence nodes moves it in a direction I cannot predict.

Results after the match (branch tip `74e043e`, jar `4a7f1469`, WSL2, relative comparison in one session against the develop jar `df0007ce`, whose engine sources are identical to `f74a264`):

- `mvn -pl engine-core,engine-uci -am clean test` passes. Two tests needed attention, and I changed both pins, so they should be reviewed with the candidate. `NodeCountRegressionTest` now expects 14,685, 1,287, 32,158, 6,128 and 7,829 nodes (develop 14,312, 1,287, 32,082, 6,128 and 7,831), with the best-move scores unchanged at 25, 122, -55, 14 and 1567. `SearcherTest.aspirationWindowsReduceRootSearchWorkOnTypicalPosition` failed at depth 5: on its position aspiration now costs more at depths 4 to 6 (1,959, 3,553 and 9,993 nodes against 1,362, 2,964 and 8,863 without it) and saves at 7 and 8 (18,595 against 23,597, 28,116 against 34,019). I moved the test to depth 7. That is a change to what the test pins, not a bug fix.
- Depth 13 bench, 31 positions, two runs each, alternating: develop 22,431,869 nodes in 60.5 s and 62.5 s, candidate 22,137,930 nodes (1.3 percent fewer) in 58.2 s and 60.3 s (3.9 and 3.6 percent less time). The pawn capture generation that is no longer skipped after a stage 1 cutoff did not cost more than the better order saved on this suite. This is a fixed-depth sanity signal, not a strength result and not an NPS gate.
- Not done: the allocation check (GC log method of the #307 to #313 measurements), a native Windows time to depth, and the SPRT.

The SPRT, if the owner approves it, is the standard one after the allocation check: bounds [0, 5], alpha = beta = 0.05, `5+0.05`, Threads=1, Hash 16, `noob_3moves.epd`, baseline a pinned develop jar, same run-folder layout and preflight as `runs/history-sprt-2026-12-02`. It must not run in the same window as another match.

## 2. Late move pruning and history-aware LMR: direction only

No code. This is what I checked in `Searcher.alphaBeta` on the history-on-RFP branch (`3e2079f`) and on develop, and what each change would have to respect.

Current state: LMR applies at depth 3 and above, from the fifth move on, to quiet non-killer non-TT moves that are not in check and do not give check, with the log table plus one when the node is not improving. There is no history term in the reduction, no late move pruning, and the only quiet-move pruning is futility at depth 1 and 2 (margins 150 and 300) plus losing-capture pruning.

Interaction with reverse futility pruning (#351, branch `feat/rfp-reverse-futility`): RFP returns early at non-PV nodes of depth 6 and less when the static eval is far above beta. Late move pruning would act at the same kind of node (non-PV, shallow), but on the nodes RFP did not cut, which are the ones whose eval is not far above beta. The distribution of nodes where the move loop runs changes, so the move count thresholds cannot be taken from an engine without RFP, and the LMP SPRT baseline has to be develop plus RFP, not develop. That makes LMP dependent on #360 being resolved.

Interaction with the shared-row history (#352, branch `feat/persistent-side-history-on-rfp`): the candidate bounds every entry to plus or minus 16,384 (gravity update), so a history term in the LMR reduction has a known scale, for example `reduction -= history / 8192` clamped to plus or minus 2. Develop's table is unbounded (sums of depth squared), so the same formula would be uncalibrated there. History-aware LMR is therefore only well defined on top of the bounded table and should wait for the history SPRT. If the history candidate is rejected, a bounded table is a prerequisite anyway.

Design points for LMP itself:

- Count quiet moves seen, not `moveIndex`. `moveIndex` includes captures that were ordered first. The history candidate's `quietsTriedCount` only counts quiets that were searched, so a separate seen counter is needed.
- Guards: non-PV only, not in check, the move does not give check, not a killer or TT move, not a promotion, and the score is not in the mate window. Never leave `bestScore` at `-INF`: require that at least one move was searched (futility and losing-capture pruning already skip moves with `moveIndex++`, so "moveIndex greater than 0" is not enough). Mate and stalemate are decided before the loop from `moveCount`, so skipping moves later cannot fake a mate.
- Threshold shape: `quietSeen > 3 + depth * depth` at depth 4 and less, with an extra allowance when `improving`. Start there, one SPRT per change, never together with the LMR history term.
- Each of the two is its own SPRT at [0, 5], and neither is integrated with anything else before its own result.

## 3. Time-use instrumentation (#356)

Branch `feat/time-management-instrumentation`, commits `b58eff8` (instrument) and `acd9b48` (driver).

`SearchTimeStats` is a counter object owned by each `Searcher`, written at the root only: between iterations, between aspiration passes and at the two root abort returns. It never runs inside `alphaBeta`, so the hot path and the allocation rule are untouched. It records:

- completed iterations, with clock time and cumulative nodes at each completed depth;
- the aborted depth, the nodes that iteration had spent, root moves finished over root moves total, and whether the abort fell in an aspiration re-search pass;
- aspiration fail lows, fail highs, full window fallbacks, and the nodes of the passes that failed and were redone.

`UciApplication` prints one `TIMEDIAG` line per `go` on stderr when started with `-Dvex.time.diagnostics=true`, the same pattern as `vex.smp.diagnostics`. Stdout and default behaviour are unchanged. `tools/time_diag_measure.py` runs `go wtime 5000 btime 5000 winc 50 binc 50` over an evenly spaced sample of `data/wdl-selfplay.epd` (300 searches after a 20 search warmup, bad FENs skipped and counted) and writes a summary. No game is played.

Decision rule, taken from #356: if fewer than about 10 percent of searches lose their last iteration, close the issue. Otherwise the next steps are the three listed there, each with its own SPRT. The measurement is clock time, so it needs an idle host and must not share a window with a match.

To reproduce:

```
mvn -pl engine-core,engine-uci -am clean test
mvn -pl engine-core,engine-uci -am package -DskipTests
python tools/time_diag_measure.py engine-uci/target/engine-uci-<version>-SNAPSHOT.jar tools/results/time-diag/<run>.json
```

Results after the match (branch tip `dea1df0`, jar `f45043b4`, idle host, WSL2): `mvn clean test` passes for `engine-core` and `engine-uci`, with both `SearchTimeStatsTest` tests run. Two runs of the driver, 300 searches each after a 20 search warmup:

| | run 1 | run 2 |
|---|---|---|
| searches whose last iteration was cut by the hard limit | 37.0% | 39.3% |
| of those, cut inside an aspiration re-search | 20.7% | 20.3% |
| mean share of a cut search's time spent in the cut iteration | 50.5% | 50.4% |
| mean share of all searches' time spent in a cut iteration | 19.0% | 20.2% |
| cut iterations with at most one root move finished | 22.5% | 24.6% |
| searches with any aspiration fail | 75.3% | 75.0% |
| searches that fell back to a full window | 29.3% | 29.3% |
| mean nodes of failed aspiration passes | 15,446 | 15,497 |
| mean elapsed per search | 301 ms | 302 ms |
| mean completed depth | 10.27 | 10.26 |

By the rule in #356 (close the issue if fewer than about 10 percent lose their last iteration) this is well above the threshold, so the proposed steps stay open. The roadmap's estimate was roughly one in five, and the measured share is about double that. Limits: one JVM per run and 300 searches, so the shares have a sampling error of a few points (the two runs differ by 2.3). Each search starts a fresh game with 5,000 ms on the clock, which is the issue's specification but not what a game's shrinking clock looks like. Only 17,316 of the 100,000 rows in `data/wdl-selfplay.epd` have a valid FEN (all the others have a rank that does not sum to eight squares, for example `5K` where `5K2` would sum to eight squares, which looks like trailing empty squares dropped from the last rank; I did not look at the generator), and the sample comes from the valid rows only. I did not change that file. The raw runs are committed on the branch under `tools/results/time-diag/`. Nothing here supports a specific change to the limits yet: it says the cut is common and that half the time of a cut search goes into the cut iteration, not whether accepting the partial result or skipping the iteration would play better.

## 4. Cumulative strength comparison, v0.6.0 against develop

Not launched. This is the protocol to run once the host is free and the owner approves.

Pinned artifacts:

- Baseline: the published `engine-uci-0.6.0.jar`, SHA-256 `e16163b8fe6f8278161db0d9220883c5d49a4814df0d81f7a6cad901c07cf4e7` (from the release's `.sha256` asset, the tag `v0.6.0` is `bc3dc38`). Verify the download against that digest before use.
- Candidate: a jar built from a pinned develop commit (today `f74a264`), built with `mvn -pl engine-core,engine-uci -am package -DskipTests` on a clean checkout, jar hash recorded. Re-pin if develop moves before the run. There are 41 commits to engine sources between the two, so this measures the cumulative effect of everything merged since v0.6.0.

Match protocol, reusing `tools/fixed_count_match.py` (no SPRT stopping rule, so the game count does not depend on results):

- 2,000 games (1,000 opening pairs), `5+0.05`, concurrency 6, one thread each, Hash 16, `EvalType=Classical` on both sides (the options the SPRT runs use), `noob_3moves.epd` with a recorded opening seed, `--prepare-only` manifest then `--expected-provenance-path`.
- The same preflight gate and 30 second resource sampling as `runs/history-sprt-2026-12-02/bin/run_with_monitor.py`, with the fixed-count tool in place of `sprt.ps1`.
- Report the pair score with a pooled-pair interval and the Elo it implies. This is a characterization, not a decision rule. Report forfeits and time losses per side, and treat a run with unequal forfeits as void.
- Size: the standard error is about 6.5 Elo at 2,000 games, and this host completed about 1,500 games per hour in the history SPRT, so expect roughly 80 minutes.

Smallest useful external gauntlet. The only external engine already on the Windows host is Stockfish 18 (`C:\Tools\stockfish-18`, free software, GPL). Used with `UCI_LimitStrength` and `UCI_Elo` it can serve as a relative anchor, but its authors calibrate that Elo at longer time controls than `5+0.05` (I did not verify the details here), so only the score against the same settings counts, never the Elo label. The cheapest design is a 40 game pilot of the develop jar at three `UCI_Elo` settings to find the one nearest a 50 percent score, then 400 games each of v0.6.0 and develop against that one setting, both with Threads=1 and Hash 16. That is about 840 games, roughly 35 minutes. Its power is low: each 400 game score has a standard error near 17 Elo, so the difference between versions has one near 24 Elo, against 6.5 for the direct match. It cannot replace the head to head comparison, and its only job is to catch a gain that exists only against Vex's own older self. I did not download any other engine and did not check how limited-strength Stockfish behaves at `5+0.05`, so treat the pilot as a required step.

## 5. Sparse NNUE feature cache (#358)

Branch `perf/358-sparse-feature-cache`, commits `a88488b` (cache and `train()` option) and `85b57a6` (measurement script).

`FeatureCache` (`trainer/trainer/model/feature_cache.py`) calls the existing `active_feature_indices` once per position and keeps flat int16 indices with int64 offsets for both perspectives, plus the `has_wdl`, `wdl_values` and `is_mate` label arrays. `gather(rows)` returns the `EncodedBatch` that `encode_batch` builds for the same positions, so there is no new encoder to validate. Its identity is the encoder version, the feature spec, the row count and a SHA-256 over the FENs in order; `verify_records()` refuses another list or order, and a cache can be saved as `.npy` files and loaded memory-mapped. `train()` takes an optional `feature_cache`. With `None` the old path runs unchanged. With a cache only the per-step encoding and the per-step label tensors change, and the shuffle, batch composition, loss and optimizer do not.

Results (WSL2, CPU, idle host, same session): `uv run --extra train pytest tests` passes, 699 tests, 11 of them new (exact batch equality, label arrays, identical losses and weights across an epoch boundary with and without the mate weight and wdl blend, identity checks, the memory-mapped round trip). On the first 100,000 rows of `stage1-lichess-100k-mover-relative-v2` with the E-3 sized recipe (hidden 256, batch 256, 2,000 steps, K 2.773456, lr 0.01, seed 42), one process per mode, two runs each:

| | uncached | cached |
|---|---|---|
| samples per second | 35,200 and 38,174 | 114,463 and 115,264 |
| train time | 14.6 s and 13.4 s | 4.5 s and 4.4 s |
| cache build | none | 1.4 s |
| cache size | none | 11.27 MB (0.11 KB per row) |
| peak RSS | 814 MB | 826 MB |
| loss history and final weights | reference | bit-identical (SHA-256) in both pairs |

So the CPU loop is about 3.0 to 3.3 times faster with identical results. That is below the issue's estimate of 140k to 150k samples per second; I have not profiled what the remaining cost is (the step itself, the per-step label tensors or the gather). The peak RSS did not fall: the list of `PositionRecord` objects still dominates, and the cache adds its 11 MB. A memory saving would need the records dropped after the cache is built, which this change does not do.

Not done: CUDA. The device path (`ede0394`, `5e5d5fd`) is only on `research/nnue-corrected-label-ladder`, so the CUDA equivalence check and CUDA numbers need that branch merged into a scratch branch, and the cached path needs the same device moves. No 1M or 5M row measurement, no cached held-out evaluation (it still encodes from FENs), and the ladder script does not use the cache yet. A record whose target raises now fails when training starts, not at the first batch that samples it.

## What I am not claiming

Section 2 is analysis, not a result. Section 4 is a protocol with no match run. Nothing here is a strength measurement. The capture ordering candidate has a fixed-depth bench result and a changed test pin but no SPRT, the time-use numbers describe how often an iteration is cut and not what changing the limits would do, and the feature cache numbers are CPU only on 100,000 rows.
