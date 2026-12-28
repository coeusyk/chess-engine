# Preregistration: continuation history on develop a417664c

Written 2026-12-28 after the merge was resolved and the pins were read, and before any run of the checks below. Later changes are appended with a reason and nothing above them is rewritten.

## Question

Does the frozen rule of continuation history (key `cont_hist`, engine diff unchanged), merged with develop `a417664c`, pass the checks of `docs/engineering/search-development.md` that need no game? New since `4da982fe`: develop skips late quiets on the static value (`late_quiet_static`, PR #588), and the rule reads the index of a move, which continuation history changes.

## Rivals

1. A quiet that the rule skips reaches the history context or the penalised list. Predicted: a mismatch of the context check.
2. The new order puts a saving or mating quiet late, where it is now skipped and not only reduced. Predicted: a loss in moves played, or a short mate that stays missed at ten times the budget.

## Checks

The same as for `4da982fe`, same scripts, positions and budgets: suites, key off against develop (31 and 40 positions), the context check at every node (71 positions and 1,550 mates), 1,550 known mates at 1,000,000 calls, calls to a fixed depth. Added:

- with `late_quiet_static` off the build equals the earlier build `4da982fe` on the 71 positions;
- skipped late quiets counted on the 71 positions, develop and candidate (reported, no limit);
- native time to depth 13, 7 rounds, 31 positions, both evaluators, with develop against itself in the same rounds. The candidate changes the tree on purpose, so the 1.05 limit is advisory by the protocol. A result above 1.05 is reported as a gate failure all the same and put to the owner.

## Stop rule

The build is reported as not qualified on any of these:

1. A suite fails for a reason that is not a pin of the tree's shape.
2. With either evaluator, over all 1,550 positions, the candidate plays fewer mating moves than develop with an exact sign test p below 0.05.
3. A mate in 3 or less that develop reports or plays at 1,000,000 calls and the candidate does not is still missed by the same measure at 10,000,000 calls.
4. The context check finds one mismatch or does not finish.
5. Key off differs from develop in one info line.
6. A false mate line or an illegal move of the candidate.

## Appended after the first run

- The judge of moves played is Stockfish 18, installed here, and not the 17.1 of the earlier runs. Both builds are judged by it, so the comparison is within one definition. Totals against the earlier runs are not exact comparisons.
- Shard 0 of the screen ended without rows: Stockfish 18 crashes on `held-mates-1228-row498650`, a composed board with more pieces than a game can have, and the thread's later jobs failed with it. No verdict and no count of this shard was seen. The judge now starts again and asks Stockfish 16 for the move that crashed it. Shard 0 is run again, shards 1 and 2 are complete and stay.

## Not decided here

Whether a match is played. No match is started by this work.
