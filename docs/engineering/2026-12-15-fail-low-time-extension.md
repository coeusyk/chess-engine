# Fail-low time extension: candidate and validation protocol

Status on 2026-12-21: deferred, and PR #521 is closed without a merge. The code described here is not in develop. Its original tip `8bcc728e` is kept as the tag `archive/fail-low-time-extension-521`. The reason is that stage 1 gave no usable evidence of a benefit and stages 2 and 3 were never authorized. No game was played, so the idea is neither confirmed nor refuted. The text below is unchanged from the PR.

Experimental candidate on `feat/fail-low-time-extension`, base develop `47a2a951`. No strength result exists. Stage 1 ran on 2026-12-15 and passed its registered rules, but one of its two candidate runs was disturbed by host load and the undisturbed one is inconclusive. Merging needs the further stages below and a separate approval for each.

## Problem

The diagnostic work on the [30 external loss decisions](investigations/2026-12-15-external-diagnostic-replay.md) found searches that hit the hard time limit just after the leading move had lost 25 cp or more. No better move had been found yet, so the engine played the failing move. At that moment the search knows that its answer is bad and has had no time to look for another.

## What the candidate does

`TimeManager.configureClock` fixes a second hard limit next to the existing one. `Searcher` reports after each root move whether the iteration is failing low. While it is, `shouldStopHard` compares the clock with the second limit. The soft limit and the stability scale are unchanged, so no two multipliers act on the same limit.

**Trigger.** The best root score of the current iteration is at or below the last completed score minus `ASPIRATION_INITIAL_DELTA_CP`, which is 25 cp. This is the drop that already fails the first aspiration pass, so the search treats it as a surprise today, and it needs no new parameter. The state applies to the first line only and starts at depth 5, where the stability scale also starts. It ends when a root move gets an exact score above the threshold or when the iteration ends. A fail high leaves the state as it is. The move that failed high is probably better, but it has no exact score until the next pass, and a search cut before that would still play the failing move.

**Magnitude.** The extended limit is 1.5 times the base hard limit. The base limit is the smaller of twice the soft limit and a third of the clock, less the move overhead. Half as much again turns a third of the clock into half of it, which is where the existing safety cap sits. A larger factor would mostly be cut back by that cap, and a smaller one was not tried. No sweep was run.

**Ceiling.** The existing cap of half the clock after overhead applies to both limits. It is computed once per request and nothing moves it later.

**Low clock.** The base hard limit has a floor of the soft limit plus 50 ms. When that floor sets it, there is no extension. With no increment after move 35 this covers clocks below 1,650 ms. A clock with a large increment and little time left is covered too, because its base limit is already at the safety cap.

**Repeated fail lows.** Being extended is a state and not a grant. Both limits are constants of the request, measured from its origin, so any number of fail lows ends at the same instant.

**Unchanged.** A fixed movetime sets both limits to the same value. Fixed-depth, node-limited and infinite searches without a clock never consult them. `go depth N` together with `wtime` is a clock search today, because the engine ignores the depth when a clock is given, so it can extend. An external stop is read before the clock on every poll. Pondering suspends both limits, and `ponderhit` restores them, clears the state and charges the time from its receipt. The next root move that finishes sets the state again if the iteration is still failing low.

## Limits of the design

- The trigger needs the first root move of the iteration to finish. If that move alone uses up the base limit, there is no evidence of a drop and the search stops as before.
- A drop from +900 to +870 triggers it like any other.
- It can spend time and still play the failing move. Row 8 below does.
- It relies on the adoption of exact partial root results. With `-Dvex.partialroot=off` the extra time only helps when the iteration completes.
- It says nothing about row 28 of the same selection, where the depth 12 search does not see the drop at all.

## Evidence so far

`FailLowExtensionTest` uses a manual clock and a clock driven by search work, so its results do not depend on the host. Removing the first-line gate, the depth gate, the reset after an iteration or the low-clock rule makes it fail. On four of the frozen decisions:

| Row | Behavior under the simulated clock |
|---|---|
| 8 | fails low repeatedly, is never resolved, ends exactly at the extended limit |
| 12 | finds an exact better move after the base limit and stops before the extended one |
| 13 | is cut by the hard limit without a drop and gets no extra time |
| 14 | plays another move than the same search without the extension |

A throwaway sweep of the 30 decisions with eight simulated clocks each (240 searches) extended 29 searches on 13 rows. The move changed in 9 of them, on 6 rows, and 18 ran to the extended limit. The extra time was 6.9 percent of all simulated time. These positions were selected from lost games, so the shares are expected to overstate what ordinary play shows. Whether the new moves are better was not examined, and the sweep was not kept as a script. Stage 1 replaces it.

`-Dvex.time.diagnostics=true` now also prints `fail_low_extended`, `fail_low_extended_changed_move`, `fail_low_deadline_move` and `fail_low_hard_ms`. The extra time of a search is `elapsed_ms` minus `hard_ms`.

## Validation protocol

Every stage is native Windows, one at a time, under the shared host lock with the standard preflight, and needs its own approval. The candidate is one frozen jar. Its reference is the develop commit the candidate sits on, `47a2a951`. If develop moves and the candidate is rebased, both jars are rebuilt and frozen again before the first run. SHA-256 sums of both go into the record. The thresholds below are engineering choices made before any clocked run.

### Stage 1: decisions and time, no games (cap 90 minutes)

1. **Speed gate.** `tools/native-bench-pairs.ps1` at depth 13, 7 pairs, judged by `tools/bench_gate.py`. The node count must be 4,360,731 on both sides and the median time ratio at most 1.05.
2. **Clocked positions.** `tools/time_diag_measure.py --pgn` on 1,500 positions, with the clocks rebuilt from the games of the v0.8.1 release SPRT, which are ordinary games and not selected losses. Two rounds per jar in the order reference, candidate, candidate, reference. Report:
   - the share of searches extended, and the share of those that changed the move
   - the mean time per move on both sides, and the distribution of `elapsed_ms - hard_ms` for extended searches
   - any search that ends more than 20 ms after its extended limit
3. **Decision recovery.** The compared moves are the ones the clocked searches held, as described below. Each distinct changed decision of the two candidate runs counts once. The list is ordered by the SHA-256 of position, deadline move and final move, and it is written and hashed before any scoring. Stockfish 19 scores both moves of the first 40, each with a search restricted to that move in a new process, depth 24, at most 30 seconds. Report better, worse and within 20 cp, and the mean difference. Unresolved cases stay in the denominator.

Continue only if the speed gate passes, no search overruns, the mean time per move grows by at most 8 percent, and at least as many changed moves are better as worse with at least 10 changed moves judged. This is a check against harm and gives no evidence of a gain. With fewer than 10, or with more unresolved than judged moves, the stage is inconclusive, and the owner decides whether the effect is large enough to test at all.

**What is compared.** The first version of this protocol rebuilt the abandoned move with a fresh fixed-depth search. The [external replay](investigations/2026-12-15-external-diagnostic-replay.md) showed that such a search is a different context from a clocked one, so that step was removed before anything ran. Three kinds of move are recorded instead and are kept apart:

- **Played moves.** The `bestmove` of every clocked search of both jars.
- **Deadline moves.** Until its base hard limit passes, an extended search runs the same code on the same state as a base search. At that clock read the base search would stop and answer. The candidate records the answer it holds at that moment: the exact partial root result if there is one, otherwise the move of the last completed iteration. It is printed as `fail_low_deadline_move`. No second search is involved. `FailLowExtensionTest` checks under a simulated clock that this move equals the one a base search plays.
- **Reconstructed moves.** None are used.

**Timed-search variability.** Two clocked searches of the same position can stop at different points and differ without any change in the code. The deadline move and the final move come from one search, so this does not enter their comparison. It does enter any comparison between jars. The share of positions with different moves is therefore reported for the two reference runs, the two candidate runs and the four cross pairs, and the moves all four runs played are listed for every changed decision.

**Context.** Every position starts from a cleared table, with its FEN and no move history, as the position tool has always done. The result covers ordinary positions and clocks, and it does not reproduce the retained state of a game. Stage 2 does.

The driver is [stage1.py](investigations/2026-12-15-fail-low-stage1-data/stage1.py).

### Stage 1 result (2026-12-15)

**Registered outcome: PASS. Reading: inconclusive.** The run took 18 minutes, 12:26 to 12:44 UTC, native Windows under the host lock. Jars: develop `47a2a951` (SHA-256 `1c6ec6e6...`) and candidate `65753347` (`7c5575f1...`). [Records](investigations/2026-12-15-fail-low-stage1-data/summary.json).

| Rule | Result |
|---|---|
| Speed gate, median time ratio at most 1.05 | 1.024 over 7 pairs, 4,360,731 nodes on both sides |
| No search more than 20 ms past its extended limit | none in 3,000 candidate searches |
| Mean time per move at most 8 percent higher | 2.0 percent |
| At least 10 changed moves judged, as many better as worse | 17 judged: 6 better, 4 worse, 7 level |

| Run | Extended | Changed the move | Better | Worse | Level |
|---|---:|---:|---:|---:|---:|
| Candidate 1, undisturbed | 45 of 1,500 | 9 | 2 | 3 | 4 |
| Candidate 2, host under load | 42 of 1,500 | 9 | 4 | 1 | 4 |

One decision is in both runs, so the rows add up to 18.

**Host load.** Between 12:37 and 12:39 UTC the host CPU stood at 61 to 79 percent, with a WSL load average of up to 8. The source was not identified. The second candidate run lasted from 12:36:14 to 12:39:30 and holds the whole burst. The preflight checks the host before the start only, and the protocol had no rule for load during a run, so the registered outcome stands as it is. The first candidate run alone has 9 judged moves, below the 10 needed, and more worse than better.

**Other limits**

- The mean change is +27 cp and the median is +1 cp. Four moves with gains of 127 to 228 cp carry the mean. Two of those four were in positions where the deadline move already scored below -550 cp.
- Only 1 of the 17 decisions occurred in both candidate runs, and 26 of 61 extended positions were extended in both. Whether the extension fires depends on where the clock falls.
- For 7 of the 17 decisions at least one reference run played the final move without any extension.
- The two reference runs differ in 2.0 percent of positions, the two candidate runs in 5.0 percent and the cross pairs in 2.9 to 4.3 percent. The load in the second candidate run is part of that spread.
- Two gate pairs read 1.10 and 1.17, well outside the usual spread. The search trees are identical, so this is timing noise, and the median rule absorbs it. Free host memory fell to 3,811 MiB during the gate, below the 4,096 MiB required at its start.
- The extension changed 9 of 1,500 moves in each run, 0.6 percent. An effect on strength can only be small, and a 2,000 game screen could not resolve it.
- A trial of the driver with 150 positions ran before the registered run and was discarded. The only later change was the interpolation of the reported deciles.

Nothing here supports a claim of a gain, and stage 2 has not been authorized.

### Stage 2: screen with clock accounting (2,000 games, about 80 minutes)

Policy kind 2 in the [testing policy](strength-testing-policy.md), which asks for 2,000 games for a change to time handling: 5+0.05, concurrency 6, one thread, Hash 16, 1,000 reversed opening pairs, a new seed recorded before launch. No SPRT bounds and no early stop on strength.

The candidate fails on any one of these:

- The Elo estimate is below -1.645 times its paired standard error, about -10 Elo.
- It loses a game on time.
- Its median remaining clock at move 40 is below 80 percent of the reference's, over games that reach move 40.

The remaining clock at moves 20, 30, 40 and 60 is reported for both sides as median and 5th percentile, rebuilt from the PGN move times. A drop in hard-limit stops alone counts for nothing.

A pass means that no large regression was detected. It supports no claim of a gain.

### Stage 3: strength, only if wanted

If the owner wants a strength claim, one SPRT with bounds [0, 5], alpha and beta 0.05 and a cap of 10,000 games (about 6.7 hours), on a new seed. Its games are never pooled with the screen. Reaching the cap is inconclusive. The expected gain is unknown, and the policy advises this test only for an expected gain of about 8 Elo, so stage 3 is not recommended before stages 1 and 2 have reported.

A failed stage ends the candidate. Another trigger or factor would be a new candidate with its own record.
