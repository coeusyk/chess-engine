# Preregistration: were search candidates stopped by the cost of mate search and not by their own quality?

Written 2026-12-27, before the first run. Develop `22735a51` (search of `63c497ad`). Lab branch `lab/f1-blocked-by-mates`. No match is played and nothing here is a strength or speed claim. Later changes are appended with a reason and never rewritten.

## Question

Which of the candidates that ended on mate expectations failed only because a mate, once seen, cost too much to finish or follow, which of them lose tactical sight for a reason of their own, and which failures are pins of the tree's shape?

## Arms

Each candidate is its own `src/main` diff applied to develop as a patch in `lab/ports/` (no test change): adaptive null-move reduction (#493, `e95b15d7`), reductions aware of the principal variation (#494, `61ac650a`), quiet queen promotions (#490, `3cccf012`), node type depth reduction (#593, `9559f343`), unrestricted internal iterative reduction (#587, `80a3961a`), reductions from quiet history (`archive/lmr-history-aware`, `d228e8cb`). Develop itself. Razoring off (`-Dvex.off=razoring`), Classical only, since the network already runs without it. Every arm without and with the node bound from the mate distance (the node clip of `lab/c1-mate-cost`, behind `-Dlab.mdp=true`).

## Hypothesis and rivals

H (cost): a candidate's failures come from the cost of searching with a mate score in the window. Prediction: the bound removes its failing tests of the time or node limit kind, and on the mate sets the number of mates it plays against develop with the bound shows no significant loss and no more newly missed mates in 3 or less than develop's own churn against a neutral change would explain.

R1 (lost sight): the candidate reduces or prunes the line that holds the mate or the defence. Prediction: with the bound it still plays fewer mates, newly misses mates in 3 or less on moves played, and some of them stay missed at 10,000,000 entries.

R2 (shape pins): the failures are node counts, best moves or scores that move by design. Prediction: the failing tests are the same with and without the bound and assert tree shape.

R3 (the bound is not what matters): the candidate's result against develop is the same with and without the bound, so its old failure was never a matter of mate cost and also not repaired.

The rivals are not exclusive: each failure and each mate is classed on its own.

## Positions

- Screen: the 1,050 positions of the registered 1,070 that have a known mate.
- Held out: the 500 positions of `rows-disjoint.jsonl` (razoring ablation of 2026-12-19, rows 1,000 to 1,499 of the mate file). No value or form is chosen on either set here: every arm is an existing candidate.
- Cost: `bench31.fens` to depth 13 and `middle40.fens` to depth 12.
- Zugzwang (#493 only): the five positions of the Chess Programming Wiki page "Null Move Test-Positions", all of them, chosen before the candidate is run. The third is a pawn ending that the non-pawn material guard excludes from null move, and serves as the control.

## Measures

1. Full engine-core and engine-uci suites per arm and bound setting. Each failing test is classed: mate cost (a time or node limit), mate distance, tree shape pin (node counts, best moves or scores that move by design), or other.
2. 1,000,000 entries per position, Hash 64, one thread, new game before each position, both evaluators. Mates REPORTED (last completed depth has a positive mate score) and mating move PLAYED (the move returned starts a verified mate line of some arm, or Stockfish proves within 3,000,000 nodes that it keeps a forced mate). Each candidate against develop with the same bound setting, exact two-sided sign test on the discordant pairs, screen and held out apart and together. Mates in 3 or less that develop plays and the candidate does not are listed and searched again at 10,000,000 entries.
3. Entries to the fixed depth, candidate over develop at the same bound setting, geometric mean over positions with a 95 percent bootstrap interval, both evaluators.
4. Zugzwang: move and score at every depth to 22 (at most 100,000,000 entries), develop and #493, without and with the bound, both evaluators, with a Stockfish score of every move played.

## Reading rules

For each candidate, on the engine with the bound:

- "Clean technical record": every suite failure is a shape pin, a new switch key or a test of the old rule itself, none is mate cost or mate distance; mates played show no loss against develop at sign p below 0.05 in either evaluator, screen or held out, and the net on the two sets together is not negative beyond 1 percent of develop's mates played; every newly missed mate in 3 or less is played again at 10,000,000 entries.
- "Rejected for its own reason": a significant loss of mates played with the bound, or a newly missed mate in 3 or less that stays missed at 10,000,000 entries, or a suite failure of the mate cost or mate distance kind that remains with the bound, or a wrong move in a zugzwang position that develop gets right and that persists at the greatest depth.
- "Mate cost only": the candidate fails one of the above without the bound and passes it with the bound.
- Anything else is "mixed" and is described item by item.

Falsification of H for a candidate: it remains in "rejected for its own reason" with the bound on moves played or on a mate cost test.

For razoring: the recorded gain (26 gained, 7 lost on the held out rows without razoring, measured on solved within length) is said to remain if razoring off plays more held-out mates than develop, without and with the bound, at sign p below 0.05.

## What these measures cannot show

Strength. A mate screen measures whether a known mate is played at a small fixed budget, on positions with a mate, and nothing about quiet positions or play under a clock. Entries to a fixed depth have pointed the wrong way in this engine before. This study does not reopen the closed null-move formula or any other closed direction, and it proposes no change to any test.

## Budget

About 100 minutes of wall time, one Actions run with the sig, screen, depth, zugzwang and suite shards, and at most one further small run.

## Amendments

1. Added after round 1, because its failures could not be classed without them. Round 2: every position newly missed on moves played (any length, not only mate in 3 or less) is searched again at 10,000,000 entries and then 100,000,000; the ply 109 and ply 123 searches of `MateTtRepetitionRegressionTest` are printed at growing depth limits per arm and bound; the four test files of #593 that differ from develop only by one added reflective parameter are run with that parameter, so that the tests can run at all (no expectation differs). A mate found at a later depth than a test allows is classed with mate distance and written out as discovery depth; the reading rules are unchanged.
2. Added after round 2. Round 3: `go mate 2` to depth 13 on the two longer-mate-only positions of `UciGoMateTest`, because `go depth` stops at the first mate and so does not show the cost of the two further depths the test waits for.
3. The Stockfish reference of measure 2 is version 17.1, one thread, at most 3,000,000 nodes per move, asked only about moves that no verified mate line of any arm starts with.
4. Added after round 2. Round 4: the razoring reading at 240,000 entries on the 500 held-out rows, because the recorded gain of 26 and 7 was measured at that budget and the screen of this study runs at 1,000,000. Measures: solved within the recorded length (the recorded measure), reported, played.
