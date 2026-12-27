# Correction history: saturation study, plan and decision rule

Written on 2026-12-25 before any log or result of this study existed. Branch `research/correction-history`, from develop `722c336a`. All paths are relative to the root of that worktree.

## Questions

1. Which entries saturate, how fast, and what kind of entry serves each read (empty, partial, at a limit, at a limit after having been at the opposite one).
2. Whether the correction predicts the search score better than no correction.
3. Which of indexing, update equation, clamp, weight or signal explains a difference.
4. Which static decisions the correction changes, and whether the changed decision is right more often than wrong.

## What the code does (read, then checked by the replay)

Table `[2][4096]`, index = side to move and a hash of the pawn union. Entry in 1/256 cp, clamp 8,192. Update `entry += (bestScore - raw) * min(256, depth * 16)`, no decay, at every node that finishes its move loop outside check and outside singular verification, for any bound type, any best move and any score. A new `Searcher` per `go` means an empty table per `go`. The corrected value feeds `improving` (LMR and LMP), reverse futility (including the score it returns), razoring, the null move gate and futility. Quiescence uses the raw value.

## Data

- `positions.tsv`: 128 positions from files in the repository, 32 each of opening (`openings-v1.epd`), middlegame and endgame (`data/wdl-selfplay.epd`), and tactical (20 WAC, 12 mates in 2 or 3). Per kind 12 are fit and 20 held out, so 48 fit and 80 held out. Built by `replay.py positions`, seed 20261225.
- Search: 200,000 nodes per position, fresh `Searcher`, 16 MB table, one thread, Classical and Empyrean I.
- Two logged trees per evaluator. Tree P is the present rule. Tree N is `-Dvex.off=corr_hist`.
- Patch `probe.patch` (not to be merged): logs every read and every score that could update the table. The first 8 positions of each run are searched with the probe off and on and must give the same score, depth, node counts and move. On tree P the replayed present table must reproduce every logged correction, otherwise the replay aborts.

## Limits of a logged tree

The reads, the windows, the node depths and the search scores of tree P were produced by the present rule. Other variants are therefore evaluated off their own tree, and a score of tree P can contain the present correction (reverse futility returns the corrected value minus a margin), which favours the present rule. Tree N has the opposite property: no correction is inside its scores. For this reason the primary target is not a score of either tree but an independent judge search, and a variant has to keep its sign on both trees. A replay cannot show what a variant would do to the tree it would itself produce. Nothing here measures playing strength.

## Measures

M1, primary. Per logged position up to 30 reads, sampled uniformly from reads outside check and outside singular verification. Each sampled FEN is searched afresh for 30,000 nodes with correction history off. Error of a variant at a read = |judge score - (raw value + variant's correction at that moment)|. Judge scores in the mate or tablebase range are dropped. Mean per position, then mean over held-out positions. Differences are paired per position, with a 95 percent bootstrap interval over positions (4,000 resamples, seed 1) and a two-sided sign test.

M2, secondary. The measure of the task text, over every update-eligible outcome: the later score of the same node against raw plus the correction read at node entry, counted by bound (exact: absolute error; lower bound: only a prediction below the score counts; upper bound: only a prediction above it). Mate range dropped. Exact-only error and signed error are reported beside it.

Also reported, without weight in the rule: signed M1 error, M1 over reads whose judge score is within 200 cp of the raw value, mean size of the applied correction, M1 by kind of position.

Table statistics (question 1), present rule on tree P, all 128 positions: reads by entry state, by depth and bound of the last writer, reads of an entry last written from another pawn union or from the same union with other colours, writes that reach a limit by depth, bound and mate score, updates before the first arrival at a limit, moves from one limit to the other, writes whose bound carries no direction.

Changed decisions (question 4), tree P: reads where reverse futility, razoring, futility, the null move gate or `improving` differ between raw and corrected value. Up to 4 per position, gate and direction are judged by the same search. A prune on the upper side (reverse futility, null gate) is right when the judge score is at least beta, a prune on the lower side (razoring, futility) when it is at most alpha. The correction is right when it added a right prune or removed a wrong one. `improving` is counted and not judged. Each gate is judged on its own static condition, whether or not an earlier gate would already have cut.

## Variants

- `none`: no correction.
- `present`: the code as it is.
- Single changes from `present`: `colour` (colour-true pawn key, same size), `bounds` (lower bound only if score above raw, upper only if below), `quiet` (no update when an exact or lower-bound best move is a capture or promotion), `nomate` (no update from scores at or beyond 99,000), `decayN` (`entry += error * w - entry * w / N`, w as now).
- Combined: `legit` (bounds, quiet, nomate), `repairN` (legit with decay N).
- Explanatory only, never a candidate: `clamp16`, `clamp64`, `weight4` (w divided by 4).
- `const`, a control: one constant per evaluator, the median of judge score minus raw value over the sampled reads of the fit positions on tree P, limited to 32 cp.

Grid, the only tuning: N in {256, 1024, 4096}. One N for `decayN` and one for `repairN`, each the lowest mean M1 on the fit positions of tree P over both evaluators.

## Decision rule

All on held-out positions.

"v beats w" for an evaluator: M1 difference v - w on tree P is at most -1.0 cp, the upper end of its interval is below 0, and the difference on tree N is below 0.

A variant qualifies when, with both evaluators, it beats `present` and beats `none`, and its M2 on tree P is not more than 1.0 cp worse than that of `present`. Candidates: `nomate`, `quiet`, `bounds`, `decayN`, `colour`, `legit`, `repairN`, in this order of simplicity.

1. Some variant qualifies: take the simplest whose mean M1 gain over `present` is within 0.5 cp of the best qualifier. If it also beats `const` with both evaluators, it is the repair candidate. If not, no repair: what the table adds is then no more than a constant, and that is reported.
2. None qualifies, and neither `present` nor any candidate beats `none` with either evaluator: removal is the candidate (`-Dvex.off=corr_hist` already gives its tree). Exception: if the judged changed decisions favour the correction (more positions better than worse, sign test p below 0.01) with either evaluator, there is no verdict.
3. None qualifies and `present` beats `none` with both evaluators: the saturation is benign on these measures. Document and stop.
4. Anything else: mixed, no candidate.

Saturation alone decides nothing. A verdict is not revised by looking at the explanatory variants, at M2 or at the by-kind table.

## Run

```
git apply ../vex-nnue-work/overnight-20261226/correction-history/probe.patch      (only in a clean copy)
flock -s ../vex-host.lock mvn -q -pl engine-core,engine-uci -am package -DskipTests
flock -s ../vex-host.lock sh ../vex-nnue-work/overnight-20261226/correction-history/run.sh log
flock -s ../vex-host.lock sh ../vex-nnue-work/overnight-20261226/correction-history/run.sh judge-samples
flock -s ../vex-host.lock sh ../vex-nnue-work/overnight-20261226/correction-history/run.sh judge-flips
flock -s ../vex-host.lock python3 -I ../vex-nnue-work/overnight-20261226/correction-history/replay.py analyse ../vex-nnue-work/overnight-20261226/correction-history/raw ../vex-nnue-work/overnight-20261226/correction-history/positions.tsv ../vex-nnue-work/overnight-20261226/correction-history/results.json
```

## Amendments

Any later change is added here with its reason and whether a result had been seen. Version before the first amendment: SHA-256 `e7053bf36c6b2ff16e2bb1593d05c9c6b5be834661630ddbe78b7237e601a3e6`.

1. 2026-12-25 20:31Z, no result seen. The first log run stopped with `InvalidFenException` at position 32, the first one taken from `data/wdl-selfplay.epd`. That file has the known rank 1 defect (`docs/engineering/investigations/2026-12-03-wdl-selfplay-epd-malformed-fen.md`). `replay.py positions` now applies the documented repair (append the missing empty count to rank 1) before it samples. The selection is the same, because it depends on piece counts and move numbers only. The file in the repository is unchanged. The logs of the stopped run are overwritten and were not analysed. No measure or rule changed.
