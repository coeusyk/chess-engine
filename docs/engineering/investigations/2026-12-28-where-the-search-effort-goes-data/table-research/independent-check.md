# Adversarial check of the b3-table-research result, 2026-12-27

Method: read the preregistration, the instrumentation (`LabStats.java` and the `Searcher.java` diff), `lab/study.py`, `lab/analyze.py`, `lab/pooled.py` and `TranspositionTable.store`, then recomputed from `run-<id>/raw/**/study-*.jsonl` with separate short scripts. No engine was run and no Actions run was started, since no single missing run would change a verdict. The recomputation scripts took a few seconds each, above the one second guide of the common brief.

## Bottom line

The negative conclusion holds: avoidable work is far under the preregistered 10 percent at the match budget, and no switch that was built saves calls. The explanation of why (unstored reverse futility nodes) is wrong when measured in calls.

## Reproduced

- Tree check: cand and stats builds identical to base on 31 of 31 with both evaluators; `sameTree` true on 284 of 284 rows in each of the three study runs.
- Calls under would-cut nodes, 1M: 3.53, 3.46, 3.08, 2.98 percent (C16, C128, N16, N128). 5M: 6.17, 4.53, 5.30, 4.21.
- Counterfactual ratios pooled over both evaluators and both hash sizes: probe 1.092, store nmp 1.087, razor 1.048, rfp 1.078, all 1.075, fail none 1.020, tteval 1.057, aspiration off 1.020 (1M); probe 1.077, all 1.139 (5M).
- At the preregistered cell (Hash 16, 1M): probe 1.108, store all 1.045 [0.974, 1.117]. Nothing at or below 0.95.
- Quiescence, static value, missing move, stability and mate screen figures.

## Defects

1. Decomposition by calls. Calls under repeated nodes (the 34 to 45 percent) are almost all "hit of sufficient depth, bound does not fit": 30 to 40 percent of all calls (32.3 of about 35 at C16 1M). Repeats of reverse futility nodes hold 0.5 to 0.7 percent. The gap between 34 to 45 and 3 to 6 percent is therefore not explained by cheap reverse futility revisits; it is re-searches that no memory could have answered. Within would-cut calls the same category is the largest: 2.07 of 3.53 (C16 1M), 2.64 of 6.17 (C16 5M). Reverse futility is 0.58 and 0.74. It is the largest by node count only. No counterfactual addressed the bound category (the entry holds one bound, and `store` overwrites it at equal or greater depth). Its ceiling is about 2 to 2.6 percent of calls, and it may count as table replacement, which is closed.
2. PV rule and mate-range rule. The would-cut test uses only bounds outside the window and excludes mate scores, so a zero would-cut figure for these two rules is close to true by construction. The informative measure is calls under repeated nodes: PV rule 0.4 to 0.9 percent on the mean (one position 38), mate rule 0 to 0.7. Still small.
3. Table move by source. Depth-matched, the upper-bound move cuts first less often than "no move" at every depth (d1 72 against 90, d3 53 against 90, d7+ 45 against 87, C16 1M run 52162188825). The two groups are different node populations: at depth 1 with Classical a lower-bound move, which did cut before, also cuts first only 67 to 69 percent against 90 with no move. The comparison cannot say that the stored move is worse than none.
4. "Ceiling near 1 percent of calls" for a fail-low repair is not measured. 2.5 percent is a share of fail-high nodes by count, dominated by depth 1 to 3; at depth 4 and more it is 3 to 5 percent, and the call weight of a wrong first move there is unknown.
5. Aspiration off is level on the geometric mean only. Summed calls with aspiration off are 1.49 times the reference at 1M and 1.25 at 5M.
6. Hash 256 at 5M, Hash 16: 0.921 reproduced, upper bound 0.995 to 1.001 depending on the bootstrap seed, summed calls 0.963, Empyrean I alone includes 1, one of about thirty comparisons.
7. Falsification share omits quiescence. Adding the either-shadow quiescence calls (overlapping, so an upper bound) gives 5.2 [4.0, 6.8] for Classical at C16 1M, above the 5 percent in the rule. About 19 percent of calls are horizon entries counted once in alphaBeta and once in quiescence; removing them raises the alphaBeta figure to about 4.6. The hypothesis of 10 percent stays rejected either way.
8. Skew: two pawn endings reach 33 and 25 percent would-cut at 1M, 56 and 51 at 5M. The C16 mean without the top five positions is 2.3 (1M) and 4.1 (5M). This works against a large share, not for it.
9. Reproducibility: the committed `lab/pooled.py` groups by hash size, so it does not print the pooled-over-hash figures of report section 6 (they reproduce independently). `run-52161406093/` also holds `peek/` and `s4/` copies, so a recursive glob over the run folder double counts 60 rows; use `raw/`.
10. `REPORT.md` section 7 transposes lost and gained on the Empyrean I fail-low row (the run has 14 lost, 23 gained).
11. Razoring is off with Empyrean I, so the pooled razoring ratio averages a row of exact 1.000 with the Classical one (1.164 at Hash 16, 1.036 at Hash 128).
