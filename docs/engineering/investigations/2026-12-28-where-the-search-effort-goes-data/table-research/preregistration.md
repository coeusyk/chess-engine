# Preregistration: repeated work and table guidance (b3-table-research)

Written before the first run. Later changes are appended with a reason.

## Question

How much work does Vex repeat inside one search, and how well does the transposition table guide it?

## Hypothesis and rivals

- H: a material share of calls (at least 10 percent at a budget of 1,000,000 entries) is work that knowledge already obtained in the same search would have cut, and at least one mechanism behind it (no probe in quiescence, early returns not stored, replaced entries) can be changed with a counterfactual saving of at least 5 percent of calls to a fixed depth.
- R1 (rival): repetition is small and the table already gives most of what it can. Predicts avoidable subtree share under 5 percent and counterfactual call ratios within 0.97 to 1.03.
- R2 (rival): repeats are common but cheap (leaves and near leaves). Predicts a high share of repeated entries but a small share of calls in repeated subtrees and counterfactual ratios near 1.

## Predictions

| Mechanism | H predicts | R1 and R2 predict |
|---|---|---|
| Read-only probe in quiescence | calls to fixed depth ratio 0.90 or lower | ratio 0.97 or higher |
| Storing null move, razoring, reverse futility returns as bounds | ratio 0.95 or lower for at least one | ratio 0.97 or higher |
| Table size 16 to 1024 MiB at 5,000,000 entries | ratio 0.90 or lower | ratio near 1 |

## Positions, budgets, measure

- Positions: the 31 bench positions and the 40 middlegame positions of lab (71). No value or form is chosen from them.
- Evaluators: Classical and Empyrean I. Hash 16 and 128 (1024 for the size counterfactual). One thread, ucinewgame before each position.
- Budgets: go nodes 1,000,000 and 5,000,000 (a call is one alphaBeta or quiescence entry).
- Passive measurement: instrumentation behind -Dlab.stats, read-only. Signature of the instrumented build (off and on) equals develop on bench31 with both evaluators, otherwise the run is void.
- Counterfactuals: per position, depth D is the last depth the reference completes at the budget. Every variant searches to depth D and its calls are compared with the reference. Geometric mean of the per position ratios, 95 percent bootstrap interval over positions, plus best move agreement.

## Falsification

H is falsified if, at Hash 16 and 1,000,000 entries, the avoidable subtree share is under 5 percent and no counterfactual has a geometric mean call ratio of 0.95 or lower with an interval excluding 1.

## Limits of the measure

Call counts at a fixed depth do not predict strength in this engine. Time per call is not measured (shared runner). A shadow memory counts what a perfect memory could cut in the tree as searched, which is an upper bound and not the saving of any real change.

## Budget

About 100 minutes of wall time, first decisive result after about 40.

## Appended after the runs started

1. The size counterfactual uses Hash 256 and not 1024: the table is capped at 2^24 entries, which is 256 MiB. Reason: read from the table's code while the study script was written.
2. Added after round 1 (run 52161406093) was read: switches for the move stored on a fail low (keep, none), for the table bound read by the pruning gates, and aspiration off; counters of the table move by the bound of its entry; move stability counted only where the result was exact or a fail high. Reason: a fail low stores the move with the highest upper bound, which round 1 could not separate from other table moves. These are exploratory and were not predicted above.
3. Added for round 3: an aspiration re-window from the returned score. Reason: failed passes held 14 to 29 percent of calls in round 1.
4. Added after round 3: the registered known-mate screen (1,070 positions, 1,000,000 nodes) for the read-only quiescence probe and the fail-low switch. Reason: both leave the call count about level, and the screen is the protocol's next check.
