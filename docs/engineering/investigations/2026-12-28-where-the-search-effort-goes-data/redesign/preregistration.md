# Preregistration: what a common estimate of a move's worth could be fitted from

Written before the first run. Develop `63c497ad`, lab branch `lab/d2-search-redesign`.

## Questions

1. How much of "this late quiet move raises alpha" lies outside what the reduction reads today (depth, move index, improving)?
2. Is the form additive (hand terms suffice) or does it need a fitted nonlinear model?
3. At what share of the nodes that generate moves could a staged generator stop before generating quiet moves?

## Hypotheses and rivals

| | Hypothesis | Rival | Falsification rule |
|---|---|---|---|
| H1 | The unused information (history, continuation history, static value against alpha, expected node type, table move, simple board features) lowers held-out log loss by at least 10 percent against M0 | Move index already carries it | H1 fails if the ratio M1/M0 is above 0.95. Between 0.90 and 0.95 is undecided |
| H2 | A nonlinear model is needed: boosted trees on M1 features are at least 5 percent below the logistic model on the same features | An additive formula suffices | H2 fails if the ratio trees/logistic is above 0.95 |
| H3 | The child's static value adds at least 5 percent beyond everything known before the move | It is redundant | H3 fails if M2/M1 is above 0.95 |
| H4 | Staging pays: at least 17 percent of the nodes that generate moves cut on the table move or on a capture that does not lose material | Most such nodes need the quiet moves | H4 fails below 17 percent. Reason: generation and ordering are about 30 percent of samples in the 2026-12-20 profile, so the saving is at most the share times 0.30, and below 5 percent it cannot be told from the time gate's noise |

## Measure

Label: the move's final score is above the alpha it was searched against, after the re-searches the engine does today. The reduction is a function of depth, index and improving only, so within those no other feature changes how deep the move was searched. A reduced search that fails low is counted as not raising and is not verified: the label is what the engine observes, not the truth at full depth. Every sampled record is one in 61 of the eligible moves (depth 3 or more, index 4 or more, quiet, not a killer or table move, not in check) that are then reduced.

Positions: lab/bench31.fens, lab/middle40.fens and the bench/nnue-corpus files except random-legal, without duplicates, 400,000 search calls each, one thread, 16 MB table, a new game before each. Classical and Empyrean I are fitted and reported apart. Folds: five, by the key of the root position. Intervals: bootstrap over positions. The shadow continuation table is kept by the probe and never read by the search.

## What this cannot show

No tree was changed by an estimate, so nothing here shows fewer nodes, better moves or strength. A lower log loss is room for a rule, not a rule. The mate gate is not tested.

## Budget

One Actions run of three shards, at most one repeat for a build or script fault. No local engine.

## Appended before any fitted result of the classical or network models beyond M0 was seen

Run 52161489015 was cancelled: it carried the default parity script. Run 52161536316 failed: the probe's property began with `vex.`, which the engine refuses. Run 52161976254 passed the tree identity check (31 of 31 bench positions identical with each evaluator, probe on) and failed in both fitting shards at the area-under-the-curve call of the library, after printing the M0 row only. The area is now computed by ranks, the packages are the current ones instead of the two pinned versions, and the records are written before the fit. Positions, node limit, sampling, folds, models and rules are unchanged. The M0 rows seen: records 426,762 (Classical) and 427,179 (Empyrean I).
