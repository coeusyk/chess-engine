# Verification of the stopped multicut candidate

Key `h2-multicut`. Candidate `8a6d852c` on develop `22735a51`, lab branch `lab/h2-multicut`. Read-only check: the diff, the lab counters, the stored rows of run 52182345184 and the consoles of both runs. No engine, build or test was run locally and no lab run was started, because no open point could change the verdict.

## Verdict

The stop stands. No unsound return, wrong table entry, stack imbalance or overwritten move list was found, and no defect in the build explains the result. One statement in the report is wrong: criterion (d), as the sentence is written, is also met by the Classical result.

## Recomputed from the raw rows (71 positions)

| | Classical | Empyrean I |
|---|---|---|
| Share of calls in would-cut move loops | 1.30% | 0.93% |
| Bootstrap 95% interval of that share over positions | 0.83 to 1.82% | 0.56 to 1.44% |
| `singularBeta >= beta`, share of singular searches | 18.4% | 17.3% |
| Would cut, share of singular searches | 13.1% | 12.6% |
| Calls on over off, geometric mean [95%] | 0.960 [0.871, 1.035] | 0.871 [0.759, 0.979] (other bootstrap seed) |
| Same, 3 largest and 3 smallest log ratios removed | 1.000 [0.960, 1.042] | 0.931 [0.873, 0.989] |
| Same, 7 and 7 removed | 1.003 [0.972, 1.036] | 0.945 [0.900, 0.991] |
| Sign test, Wilcoxon signed rank (two-sided p) | 0.64, 0.98 | 0.28, 0.12 |

The trimmed rows and the two tests were chosen after the data. They are descriptive.

## Corrections to the report

1. Criterion (d). The preregistration says the candidate is stopped if "the interval does not lie below 1 with at least one evaluator". The Classical interval, [0.871, 1.035], does not lie below 1, so the plain reading stops the candidate on (d) too. The report reads it as "stop only if no evaluator has an interval below 1". That may have been the intent, but the sentence does not say it. "Criterion (d) as written would not have stopped the candidate" should be withdrawn or marked as a reading of an ambiguous sentence.
2. "160 and 164 calls on average" behind each cut divides the calls of the outermost would-cut loops by all would-cut nodes, nested ones included. It is below the mean size of a skipped loop by an amount that was not counted. The pooled share is not affected.
3. "Reshuffled tree more than a saving" is supported for Classical. For Empyrean I the fall survives a symmetric trim, while the sign and rank tests do not separate it from no effect. It is undecided, not leaning either way on this data.

## Code

- The return is reached only after a finished singular search, with the move made and unmade and the evaluator stack balanced. An aborted search returns before it. The table move is never absent there (`canAttemptSingularity` requires one), so `NOT_SINGULAR` with two or more moves means an alternative reached `singularBeta`.
- The value is at or above beta and beta is outside the tablebase and mate range, so no mate or mated claim can come out. Nothing is stored at the node. Children use the move list of the next ply.
- Minor: `multiCuts` and `multiCutsForTesting()` have no user in the candidate. Only the lab print reads the counter.
- Minor: no test covers the `moveCount > 1` guard. By reading, removing it keeps the new tests green (not run).
- Lab counters: both `alphaBeta` and `quiescence` entries are counted, the eligibility expression matches `canMultiCut`, and the only early return inside the move loop after the owner flag is set is the abort return, so the flag cannot leak at a fixed depth.

## Not verifiable here

- That the preregistration text above the addendum is what stood before the first run. The file is outside git and was last written after the first run, when the addendum was appended.
- The statement about the return value of Stockfish 13 to 16.
