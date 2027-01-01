# b4-eval-or-search: preregistration (written before the first run)

## Question

Is what looks like inefficient search in Vex caused by how effort is allocated, by the quality and noise of the evaluation, or by how nodes and depth are counted?

## Hypotheses and predictions

H-noise (evaluation inconsistency drives a material part of the tree). Deterministic zero-mean noise added to the static value raises search calls at equal depth steeply already at sizes near the intrinsic parent-child inconsistency of the evaluator, lowers the first-move cut rate and raises re-searches and aspiration passes. Averaging the two evaluators (less independent error) lowers calls.

H-quality (what the evaluator knows drives it, not its noise). A smooth but weak evaluator (material and piece-square only) and the two real evaluators differ much in calls and pruning error rate, in an order that follows knowledge and not smoothness.

H-allocation (selectivity rules decide the tree). Removing one selectivity rule changes calls at equal depth by factors far larger than any change of evaluator or any realistic noise change. Pruning error rates are high enough, or low enough, to show slack in either direction.

H-counting (artefact). Reported `nodes` differ from search calls and moves made by a factor that varies with position, evaluator or configuration, so that a comparison of reported nodes gives another size or sign than a comparison of calls.

The rivals are not exclusive. The result is an attribution, not a choice of one.

## Positions

`lab/bench31.fens` and `lab/middle40.fens`, 71 positions, fresh searcher per position (as after ucinewgame), one thread, Hash 16, fixed depth.

## Measures

Search calls (alphaBeta plus quiescence entries), moves made, reported nodes, first-move share of beta cutoffs, late move reduction re-search rate, aspiration fail passes. Geometric mean over positions of the ratio to the baseline of the same evaluator, 95 percent interval from a bootstrap over positions.

Pruning errors: a reservoir sample of at most 3 decisions per rule and depth per position (depth at most 8). Node rules (reverse futility, razoring, null move) are redone at the same depth and window with only that rule off at that node. Move rules (futility, late move pruning, losing capture pruning, late move reduction fail low) search the child at full depth. A violation is a bound that does not hold. Controls: moves and nodes decided by a real search, redone the same way. Second reference at depth 5 or less: all forward pruning off.

Noise levels (standard deviation in centipawns): 0, 8, 16, 32, 64, two seeds. Depth 12 for noise, 10 for ablation, 11 for the pruning samples.

## Falsification rules

- H-noise is falsified as a material driver if SD 16 (two seeds) raises calls by less than 10 percent (upper bound of the interval) with both evaluators.
- H-noise is supported if SD 16 raises calls by 25 percent or more (lower bound) with both evaluators.
- H-allocation is supported over H-noise if at least one single rule changes calls by more than the SD 64 noise does.
- H-counting matters for internal comparisons if for some configuration the reported-node ratio and the call ratio differ in sign, or differ by more than 1.15 times.
- The extrapolation to zero inconsistency is reported only as a range over at least two functional forms. If the forms fit the measured points and disagree by more than a factor of two on the share, the data do not separate noise from the rest.

## What these measures cannot show

Nothing here is a strength measurement. Fixed-depth calls have pointed the wrong way in this engine before. A pruning error rate is relative to the engine's own same-depth search, not to the truth.

## Budget

About 100 minutes of wall time. Round 1: parity, noise, ablation, pruning audit in one push.

## Appended changes (nothing above is rewritten)

Round 2, added after reading round 1. Reason: tree size at a fixed depth is not an outcome, and a same-depth recheck is lenient. Added: the first 1,000 rows of the mate file at 30,000 and 240,000 search calls under noise, the material evaluator and ablation; and every sampled decision of depth 5 or less judged four plies deeper with node pruning off at the judged node.

Round 3, added after reading round 2. Reason: white noise changes the size of the error and the parent-child inconsistency together. Added: an error of the same size keyed on the pawn structure (white relative, so parent and child share it after a piece move); more noise seeds and pruning rule combinations on the mates. Prediction before the run: if parent-child inconsistency is what costs, the pawn keyed error inflates the tree much less than white noise of the same size.

Round 4, added after reading round 3. Reason: razoring was picked out of a decomposition made on the first 1,000 mates. Added: rows 1,000 to 1,499 of the same file, not looked at before, taken from the record of 2026-12-19. Prediction before the run: razoring off solves more of them with Classical (two sided sign test below 0.01), and SD 16 noise does not solve fewer.
