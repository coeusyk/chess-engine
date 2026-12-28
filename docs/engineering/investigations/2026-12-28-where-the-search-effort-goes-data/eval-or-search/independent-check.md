# Verification of b4-eval-or-search

Adversarial check from the raw files, the lab diff and the analysis scripts. No engine was run and no Actions run was started. Recomputation used short local scripts over the downloaded outputs.

## Verdict in short

The raw numbers reproduce. Two statements do not hold, and the main attribution answers a narrower question than the one asked.

## Refuted

### "Empyrean I adds about 6 percent mates"

The Empyrean I arm does not hold the search fixed. `Searcher.java` line 639 sets `razoringForEvaluator = !(evaluator instanceof NnueEvaluator)`, so razoring is off on the network path (positions that Classical owns excepted). The ablation arm `nnue-off-razoring` giving exactly 1.000 shows the same. Set A, 240,000 calls:

| Arm | Solved of 1,000 |
|---|---|
| Classical | 569 |
| Classical, razoring off | 620 |
| Empyrean I (razoring off by routing) | 604 |

Against Classical with razoring off, Empyrean I gains 20 and loses 36 (two sided sign p 0.044). At 30,000 calls it is 432 against 431. The whole apparent knowledge gain on mates is the razoring difference. With the four static rules off on both sides it is 639 (Classical) against 632 (Empyrean I). Set B has no Empyrean I arm.

Tree size at equal depth is not affected by this, because razoring has a calls ratio of 1.00 at depth 10.

### "Pruning decisions on the static value are wrong no more often than decisions made by real searches"

The two populations are not comparable. Static value margin of 400 cp or more: 883 of 1,230 reverse futility samples (Classical), 827 of 1,224 (Empyrean I), 379 of 423 razoring samples (Classical), against 74 of 1,704 `ctl_high` samples. The pooled 1.7 percent against 10 percent mostly measures that mix. Within a margin bin (Classical, `p0`):

| Margin, cp | Reverse futility wrong (n) | Search fail high wrong (n) |
|---|---|---|
| 50 to 99 | 4.7% (31) | 10.5% (330) |
| 100 to 199 | 3.5% (107) | 0.6% (183) |
| 200 to 399 | 0.4% (209) | 0.0% (69) |
| 400 and more | 0.0% (883) | 0.0% (74) |

The comparison goes both ways by bin. The data do not show that the static rules are safer than search. The audit also reports razoring wrong in 0.8 percent of samples while removing razoring solves 51 and 19 more mates, so the measure does not see that damage.

## Weaker than stated

- "Calls are 5.4 times reported nodes": a horizon position is counted at the `alphaBeta` entry and again at the `quiescence` entry (3,874,431 of 23,575,767 on the Classical bench, 19.0 percent for Empyrean I). Without the double count the ratios are 4.49 and 4.36, and moves over reported is 4.35. The node budget of the mate mode is consumed at both entries too. The late move pruning ratio goes from 1.94 to 1.77 and the four rule ratio from 6.35 to 5.37. The signs and the conclusion about the reported counter stand. The repository already records where `nodesVisited` sits.
- "Changing the evaluator barely changes tree size": the geometric mean reproduces (0.97 at depth 10, 1.12 at depth 12), but at depth 12 it is 0.89 [0.74, 1.07] on bench31 and 1.34 [1.04, 1.76] on middle40, and 29 of 71 positions differ by more than 1.5 times. SD 8 noise alone moves 14 to 23 of 71 positions by more than 1.5 times, so single trees are unstable and only the net direction is measured.
- "The four static rules cost mates, about 2.2 times in nodes": for Classical it is mostly razoring (620 against 639 for all four; reverse futility alone 576, p 0.23; null move 574; futility 566). The node equivalent is 1.7 times at 30,000 calls and 2.2 to 2.3 times at 240,000, the latter extrapolated past the largest measured budget from two points. The 30 to 90 times gap comes from another position set.
- Held out set B: rows 1,000 to 1,499 are new for Classical with razoring off, but the record of 2026-12-19 had already run them with and without razoring on the network path (334 to 375 at 1,000,000 nodes). The positions were known to respond to razoring removal.

## Confirmed by recomputation

- Parity 31 of 31 with both evaluators (console record).
- Calls against reported ratios per rule, including the wrong sign for the quiescence SEE filter (1.47 against 0.94).
- Rule off calls ratios at depth 10, on both position halves. Growth per ply 1.91 base, 2.56 without late move reductions.
- Noise curve at depth 12 and growth per ply 1.90 to 1.88. Pawn keyed ratios. Parent and child SD 34 and 77.
- Mate counts and paired tests of sets A and B. Repeat run 16 of 16 files identical.

## Not recomputed

Extrapolation fits (only the linear 32 percent was checked by hand), the deeper judge column, calls over reported ranges per position, the published comparisons other than moves over calls (0.81) and moves over reported (4.35).

## Deviation from the preregistration

The preregistered second reference (all forward pruning off, depth 5 or less) was computed and is not in the report. It gives lower error rates than the same depth check for most rules (reverse futility 0.02 percent against 1.05), so it does not contradict the report.

## Strongest objection

Neither outcome can weigh evaluation quality against allocation. Tree size at a fixed nominal depth falls when more is pruned, by construction, because selectivity defines what a nominal depth means: without late move reductions the tree is 4.8 times larger and solves fewer mates (548 against 569, 258 against 272). Mates are decided at terminal nodes, so a material and piece square evaluator solves as many as Classical (582 against 569, 269 against 272). The one judged move record in the project (external report of 2026-12-25, section 1) has Empyrean I at 32,000 nodes choosing better moves than Classical at 512,000 with the same search. "Tree size is mainly set by allocation" is close to definitional and does not say what makes Vex's search inefficient.
