# Adversarial check of the call accounting (b1-effort)

Scope: `TreeTrace.java` and the `Searcher.java` diff of branch `lab/b1-effort` against 63c497ad, the trace and summary scripts, the preregistration, and `all.jsonl`, `oracle.jsonl`, `late.jsonl`. Numbers were recomputed from the raw records with a separate short script (30 bench31 and 40 middle40 positions per evaluator, start position left out). No Actions run was started. No check that would change a verdict was found to be missing.

Column order: bench Classical, bench Empyrean I, middlegame Classical, middlegame Empyrean I.

## What reproduces

* The exclusive partition adds up exactly on 140 of 140 searches. Unmarked share 33.3, 29.7, 31.6, 26.9.
* Union shares: ordering 38.4, 34.8, 39.2, 38.9. Aspiration 17.6, 35.6, 20.6, 32.8. Null 15.0, 15.5, 12.9, 13.6.
* Ordering split (table move, plain quiet, killer, position) as reported.
* Instrument: pass 1 lines equal develop 140 of 140, entry counts of the later runs equal the first run 140 of 140, the aspiration-off pass 1 is identical in the two oracle runs 140 of 140.
* Both `alphaBeta` and `quiescence` consume the node budget, so the depth-0 hand-over is counted twice by `go nodes`.
* Fail-low zero-window nodes search every legal move from depth 4.

## Objection 1: the preregistered ordering measure was left out of the report

The preregistration defines the ordering bound as the oracle pass over the first pass, and H1 and H2 both state a prediction about it (saves at least 15 percent, or less). That measure was run in the first round, is in `tables.md`, and is not in `REPORT.md` or in the result.

| Ratio, pass 3 / pass 1, develop (preregistered) | 0.78 [0.63, 0.99] | 0.99 [0.80, 1.27] | 0.78 [0.68, 0.87] | 0.73 [0.66, 0.81] |
|---|---|---|---|---|

The saving is 22, 1, 22 and 27 percent, not 21 to 40. With bench Empyrean I the preregistered prediction of H1 fails. The reported figure is a ratio to a second-round baseline (perfect window). With bench Empyrean I that baseline is itself 1.45 times develop, and against develop the same pass is 0.91 [0.72, 1.19]. With aspiration off the savings are 22, 14, 10 and 38 percent, and two intervals include no saving. The "fixed window treatment" therefore decides the size of the figure. The appendix of the preregistration gives the reason for round 2 as the missing bounds for the aspiration and null classes and does not say that the preregistered ordering ratio was replaced.

## Objection 2: the late-quiet figure is not a bound on avoidable work

`skipLate` removes, outside the principal variation, every quiet from index 4 that never raised alpha. At a fail-low node no move raises alpha, so all late quiets go. Those are exactly the moves that alpha-beta must search to prove the upper bound. No perfect mechanism could leave them out and still hold the proof. The oracle is unsound forward pruning with hindsight, and its figure is the size of the late-quiet part of the tree. The threshold of index 4 is arbitrary: a lower one would remove more. "Two sources of similar size" compares a reordering, which keeps the proof, with a deletion, which does not, at a threshold chosen by hand. It also compares against different baselines (ordering on the perfect window, late quiets with aspiration off).

On one baseline (aspiration off) the late-quiet pass over the ordering pass is 0.86 [0.70, 1.12], 0.75 [0.66, 0.85], 0.88 [0.69, 1.13], 0.91 [0.82, 1.04]. For depth 4 and above it is 0.94, 0.87, 0.89, 0.98, all intervals include 1.

Neither oracle is an upper bound position by position. The late-quiet oracle enlarges the tree on 7, 4, 13 and 6 positions, up to 6.8 times.

## Smaller points

* `REPORT.md` says the oracles use what an earlier search of the same position and depth found. The ordering and late-quiet oracles are keyed by the Zobrist key alone (`known`, `seenKnown`, `usefulKnown` in `TreeTrace.java`). They carry knowledge across depths and windows, including from later iterations of the earlier pass.
* The change of best move under late-quiet pruning is about as frequent as under the perfect window alone (same move on 23, 24, 29, 32 against 25, 21, 31, 31 positions), so it cannot be attributed to the pruning.
* The perfect-window oracle did not remove the failed passes (4.83 to 4.13, 9.80 to 9.40, 4.12 to 4.22, 7.15 to 6.25), so it is not a perfect mechanism for that class. Aspiration off has intervals of about 0.73 to 1.30 and cannot exclude a 20 percent effect.
* Reduced late quiets at depth 4 to 6 cost 1.2 to 1.5 entries each, but at depth 9 and above they cost 10 to 13 entries and hold 7 to 10 percent of all entries. "Reductions are not the lever" holds only for depth 4 to 6.
* Fail-low searched moves at depth 1 to 3 are 3.3 to 8.4, not 3.5 to 8.4.

## What may be relied on

The accounting of develop's tree (partition, union shares, ordering split, depth and quiescence counts). Ordering waste is large as a count of entries. What a better ordering would save is 1 to 27 percent on the preregistered measure, 10 to 38 percent under the other baselines, and depends on the evaluator, the positions and the baseline. The late-quiet figures may be used as the size of that part of the tree and not as avoidable work, and they give no support to the proposed late move pruning rule, for which nothing was measured.
