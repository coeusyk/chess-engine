# Verification of the study of candidates that ended on mate expectations

2026-12-27. Read-only check of `REPORT.md`, `prereg.md`, the lab branch `lab/f1-blocked-by-mates` (head `92c8672a`) and the raw outputs of runs 52169891723, 52173835381, 52175080863 and 52176646408. No engine, build or test was run locally and no extra lab run was made, because the open points were decided by files already present.

## Verdict

The measurements hold. Two readings built on them do not, and one is incomplete.

### Refuted: the reason given for discounting the history reductions' item

The report (Answer) and the structured result say that the item is the same thing develop does by itself on the warm repeat (mate in 7). The failing assertion is the first warm search, `MateTtRepetitionRegressionTest.java:129`, not the repeat (line 141, which permits 13 plies, that is mate in 7). In `ply-hist-1.txt` the first warm search gives mate in 7 (score 99987) and the repeat mate in 6 (99989). In `ply-dev-0.txt` the first warm search gives mate in 6 and the repeat mate in 7. The test forbids at line 129 what history does and permits at line 141 what develop does. The item stands as a failure of its own kind.

### Weaker than stated: #593 and the reason it is on hold

The hold of 2026-12-26 (`2026-12-26-node-type-depth-reduction.md`, section on the go mate failure) rests on twelve times the nodes for a mate in 3. On the same position (`gomate.txt`, run 52175080863), calls to the first mate:

| Setting | develop | #593 | ratio |
|---|---|---|---|
| no bound | 1,978,863 | 20,764,120 | 10.5 |
| bound | 88,050 | 5,402,181 | 61 |

The absolute cost falls, so the wall-clock test would pass. The excess over a develop with the same bound grows. The Answer compares #593 with bound (5.4 million) against develop without bound (35 million), which hides this. #593 also finds the mate at depth 11 where develop finds it at 9, with and without the bound. No class of the preregistration catches this, because the test that sees it limits time and not depth. #587, classed "not clean" for a discovery delay, is at 35 times on the same position. "Clean technical record" for #593 therefore means only that no test with a depth or score expectation failed.

Also not said: the minimum form of #593 was first picked with the ply 109 case in view (its own document, "Why these node types"), so its passing that assertion is no independent evidence, and the 1,050 screen positions were already its own qualification gate.

### Weaker than stated: the classes are not the preregistered ones

`prereg.md` puts any suite failure of the mate cost or mate distance kind that remains with the bound under "Rejected for its own reason". The report classes the items of #490 and of the history reductions as mate distance, so by the written rule both are "rejected for its own reason", like #494 and #587. The label "clean mate sets, one mate-distance item" was added after the data and has no amendment. Separately, the written falsification rule for the hypothesis (moves played or a mate cost test) is met only by #493; for #494 and #587 the argument is that the bound does not clear their failures.

## Smaller points

- #494 "root mate found a ply later (7 for 6)": no run of this study searched that position at depth 7. The figure comes from the record of #494 on an older base. Only the depth 6 score of 1709 is re-measured. Unverified on `22735a51`.
- #587 is unrestricted internal iterative reduction, which the common brief lists as closed. Neither the report nor the result says so where #587 is read. Nothing proposes to reopen it.
- "Gains in reported mates were mostly a cost effect in Classical": true for #593 (+23 -23 with bound) and #587 (+30 -27). #494 keeps +32 -17 (p 0.044).
- Razoring off: the 240,000 call result is confirmed. At 1,000,000 calls over all 1,550 positions with the bound, reported mates are still +44 -23 (p 0.014). Moves played are near the ceiling (479 to 489 of 500), so that measure had little power either way.
- Not in the conclusions: with Empyrean I and the bound, #593 reports a longer mate than develop on 12 positions and a shorter one on 3 (sign p about 0.035, not preregistered, one of many comparisons). #587 is 13 against 5.

## Confirmed

- Ports: the changed `src/main` lines of all six patches equal the candidates' own diffs against their merge bases (one blank line differs for history). For #490 and history there is no count comparison, only the line equality and the candidates' own tests.
- Suites: 1,268 tests and 15 skipped per arm, failure counts beyond develop as in the report's table, own tests pass (2, 2, 3, 5, 7, 6). The four adapted classes of #593 differ from develop only by the added parameter; 36 of 36 and 34 of 36.
- Mates: all 46,500 rows recomputed. Every count, discordant pair and p value of both tables matches. No reported mate without a mating move. 1,550 distinct positions, no overlap between screen and held out. #493 Classical with bound: +3 -21, screen +2 -15, held out +1 -6.
- Later or not at all: the counts of the report's table match `again.txt`.
- Entry counts for the longer mate match `gomate.txt`. Razoring at 240,000 matches `razor240.txt`.
- No `e6f6` in any ply output. #490's returned -99984 is below alpha -99944, so it is a true upper bound.
- Zugzwang 003: final moves as reported.
