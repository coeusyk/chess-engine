# Internal iterative reduction: measured, built, blocked

Date: 2026-12-25. Baseline: develop `722c336a`. Candidate: `feat/internal-iterative-reduction`, built and screened at `65ae7b08`, with the fifty-move guard added in `63b7e2eb`.

**Update of 2026-12-26: this form of the rule is rejected.** The [follow-up](2026-12-26-ply-109-under-internal-iterative-reduction.md) traced the failure below to a late discovery that one table collision starts. A variant that reduces only at PV and expected cut nodes is kept as an unplayed candidate. The text below is the state before that study.

**The candidate is blocked and is not ready for a match.** CI fails one mate assertion on it: at ply 109 of the game 2500 position the cold search proves the mate in six at depth 13, and the bound of `MateTtRepetitionRegressionTest` is 12. The bound is unchanged, and no variant of the rule was tried against it. The search development protocol also says that a different discovery depth is not by itself a reason to reject. Which of the two applies to a rule that lowers nominal depth on purpose is the owner's decision. Nothing here measures playing strength.

## The rule

A node of remaining depth 4 or more with no move from the transposition table is searched one ply shallower. A node in check and a singularity verification search keep their depth. PV nodes, null-move children and reduced children are not excluded, because one condition on the table move is the simplest form that tests the idea. Switch: `-Dvex.off=iir`. The minimum depth is the single value chosen before any measurement of the built rule, and nothing was tuned.

## Where the search calls go

Measured on 31 bench positions at depth 13 and 40 middlegame positions at depth 12, with Classical and Empyrean I. A call is one entry into alpha-beta or quiescence. A share is the calls inside such a node, not a saving.

| Finding | Range over the four sets |
|---|---|
| Alpha-beta calls ended by reverse futility pruning, and handed to quiescence | 31 to 43 percent, and 24 to 44 percent |
| Calls inside a node of depth 4 or more that had no table move | 39 to 60 percent |
| Calls inside a check-extended node | 52 to 73 percent |
| Calls inside failed aspiration passes | 16 to 36 percent |
| Calls spent on moves tried before the cutting move | 35 to 38 percent, although expected cut nodes cut on the first move 91 percent of the time |
| Reduced probes that fail high | 0.6 to 0.7 percent, and 89 to 90 percent of probes are already at reduced depth 1 |
| Table move from an upper bound, at depth 4 and more | the node cuts 7 to 15 percent of the time, against 95 to 97 percent for a lower bound move |
| Table key present at a quiescence call, and would end it | 1.8 to 3.8 percent, and 1.3 to 2.8 percent |

## Six prototypes

A union of subtrees cannot say what a rule would save, so each mechanism was switched on as a measurement prototype. Call ratios are to the same depth against the unchanged search, as a geometric mean per position, in the order bench Classical, bench Empyrean I, middlegame Classical, middlegame Empyrean I. Mates are the known-mate set at 200,000 nodes, lost and gained, with mates in 3 or less in brackets.

| Prototype | Call ratios | Mean | Classical mates | Empyrean I mates | Outcome |
|---|---|---|---|---|---|
| Internal iterative reduction | 0.81 0.83 0.88 0.73 | 0.81 | 596 to 618: 7 / 29 (2 / 7) | 629 to 672: 5 / 48 (1 / 7) | chosen |
| Late quiet moves skipped when the static value is not above alpha | 0.90 0.88 0.77 0.73 | 0.82 | 596 to 593: 7 / 4 (3 / 3) | 629 to 633: 3 / 7 (0 / 1) | kept as the fallback |
| Quiet moves that can be taken with gain skipped, depth 6 and less | 0.88 0.84 0.92 0.84 | 0.87 | 596 to 593: 7 / 4 (3 / 0) | 629 to 634: 2 / 7 (0 / 0) | dropped, short mates |
| No check extension when the checker can be taken with gain | 0.84 0.92 0.95 0.79 | 0.87 | 596 to 590: 18 / 12 (12 / 4) | 629 to 636: 14 / 21 (8 / 2) | dropped, short mates |
| The same quiet rule, depth 3 and less | 0.99 0.93 1.03 0.85 | 0.95 | not run | not run | dropped, too few calls saved |
| Old table move kept at a fail low | 0.90 1.01 0.97 0.89 | 0.94 | not run | not run | dropped, too few calls saved |

The bar on calls (mean ratio at most 0.90 and no set above 0.97) was fixed after the counts existed, so it is not a blind rule. The bar on mates (drop on a net loss with sign test p below 0.05, or a net loss of 3 or more mates in 3 or less) was written before any prototype ran on the mate set. A first rule, which ranked mechanisms by the union shares above, was dropped before the prototypes.

Internal iterative reduction had the lowest call ratio and the most gained mates, and it reads neither history nor the static value. It is direction 5 of the search development order and was taken out of order for that reason.

## Built and screened

- With the switch off, the 31 bench positions give develop's moves, scores, node counts and lines with both evaluators. With it on, the 71 positions give the prototype's lines.
- Bench nodes to depth 13: 4,393,349 to 3,400,012 with Classical and 4,511,289 to 3,597,490 with Empyrean I.
- 1,070 positions with 1,050 known mates at 1,000,000 nodes. Classical: 730 to 766 (8 lost, 44 gained, sign test p = 4e-07), mates in 3 or less 554 to 559. Empyrean I: 771 to 794 (14 lost, 37 gained, p = 0.0018), mates in 3 or less 559 to 563. No error, illegal move or desync.
- One mate in 3 newly missed with each evaluator (`mates-354` with Classical, `mates-51` with Empyrean I). Develop reports a mate in 4 at depth 5 there, and the candidate finds the shortest mate in 3 at depth 6 with 10,000,000 nodes.
- Mate lines of the candidate: 609 (Classical) and 610 (Empyrean I) end in mate at the claimed distance, 163 and 190 are cut short. One claim is false: `mates-670` is a mate in 5 and both develop and the candidate report a mate in 4. That is the defect of #495 and is not caused by this change.
- CI on `65ae7b08`: 1,059 engine-core tests, 4 failures, 15 skipped, and engine-uci not reached. One failure is the mate assertion above. The other three pin the shape of the tree (the five node counts with two of their moves or scores, one best move, and one node count in the switch test). They are recaptured in `e07d356d`, each with its reason. CI on `b60c4974` then failed only the ply 109 assertion of 1,059 engine-core tests, and engine-uci was not reached there. Run locally, its 176 tests pass with 9 skipped.

## Ply 109: what the deeper discovery costs

The question is whether the candidate needs more work to prove the mate, or only calls the same work by a higher depth. Settings: the test's own (Hash 64, warm-up from ply 93, contempt 50) and 17 that change one factor (Hash 8, 16, 32 and 128, warm-up start ply 85 to 107, contempt 0 and 20). The 17 settings used on 2026-12-17 were not recorded, so this set covers the same ranges and is not the same list.

**Cold table, it needs more work.** The warm-up start does not apply to a cold search, so there are 7 distinct searches.

| Hash, contempt | Develop: depth, calls | Candidate: depth, calls |
|---|---|---|
| 64, 50 | 10, 3,759,246 | 13, 17,069,363 |
| 8, 50 | 10, 3,981,243 | 13, 13,856,482 |
| 16, 50 | 10, 3,895,563 | 14, 57,847,997 (a mate in 7 first, at depth 13 after 15,585,496) |
| 32, 50 | 10, 3,916,579 | 13, 15,588,953 |
| 128, 50 | 10, 3,745,964 | 13, 18,777,660 |
| 64, 0 and 20 | 10, 3,759,250 and 3,759,246 | 13, 17,069,363 both |

Calls until the mate in six is proved are 3.5 to 14.9 times develop's, geometric mean 5.2.

**Warm table, three searches in a row on each of the 18 settings, 54 per build.** Develop proves a mate in six in 42 and stops at a mate in seven in 12. The candidate proves a mate in six in 43 and stops at a mate in seven in 11. No search of either build misses a mate or plays e6f6, and every line ends in checkmate. The first warm search takes a geometric mean of 0.76 times develop's calls (fewer in 14 of 18, from 0.16 to 3.06 times).

Why the cold search of this position costs so much more was not traced.

## Native cost to the same depth

Paired time to depth 13 on the 31 bench positions, native Windows, 7 rounds, candidate built from `5e639ad3` against develop. The guard added later leaves these 31 trees unchanged.

| Evaluator | Time ratio, median of the 7 pair ratios | Nodes, develop to candidate | Nodes per second ratio, of the two median speeds |
|---|---|---|---|
| Classical | 0.799 | 4,393,349 to 3,400,012 | 0.964 |
| Empyrean I | 0.781 | 4,511,289 to 3,597,490 | 1.021 |

It is less work behind the same nominal depth and no speedup. The candidate searches fewer nodes under the same depth number because that number now means less, and each node costs about what it did. The performance gate passes and is only advisory for a change that alters the tree on purpose.

## Fixed nodes and endings

These describe the guarded candidate against develop. Neither shows a change in decision quality.

80 middlegame positions (40 of the breakdown and 40 new) at 1,000,000 nodes. The reference move is develop's own search of 20,000,000 nodes, so agreement leans toward develop.

| Evaluator | Mean depth, develop to candidate | Deeper, shallower | Agreement with the reference, develop and candidate |
|---|---|---|---|
| Classical | 13.24 to 13.74 | 38, 3 | 53 and 57 of 80 |
| Empyrean I | 12.98 to 13.54 | 44, 8 | 62 and 57 of 80 |

The 100 bare-king endings of the continuation history check, with Empyrean I at 200,000 nodes a move, each build also defending: each build mates in 92 and draws 8 KBNK by the fifty-move rule, not the same 8. Mean moves to mate where both mate, develop and candidate: KQK 6.8 and 6.8, KRK 11.0 and 10.8, KBBK 15.1 and 16.3, KBNK 24.9 and 27.4. The equal KBNK total hides a change of positions: each build mates in 17, only 12 of them in both, so 5 mates are lost and 5 gained, and the two KBNK means cover those 12.

## Open defect of the present form

On a reduced node the quiet history bonus and malus still use `depth`, not `effectiveDepth`, and are one ply too large. Every other use after the reduction takes the reduced depth. Develop has the same mismatch for check extensions, with the opposite sign: there the history sees one ply less than the node searches.

The code is not changed now. A change would alter the screened tree, and the candidate is blocked. The smallest correct form reduces the depth that the history sees wherever the node is reduced, and nowhere else: a history depth that starts at `depth`, loses one together with `effectiveDepth`, and goes to `updateHistory` and `penalize`. Passing `effectiveDepth` itself would also change check-extended nodes, so the tree with the switch off would no longer be develop's. That form needs its own screen.

## The fifty-move horizon

A node is stored only when `halfmoveClock + depth + 16` is below 100, with the depth really searched. The premise of the rule, that the next visit finds a table move, is therefore false near the horizon. An earlier and shallower iteration can still have stored a move while clock plus that depth was below 84. From a clock of 83 nothing is stored at any depth, and every node of depth 4 or more that is not in check is reduced at every visit. The screen does not show this, because its positions are far from the horizon.

The other paths that store nothing do not matter. An aborted node belongs to a search that is ending. The ply bound returns before the reduction, and a node near it stores the depth that fitted. No node of depth 3 or more skips all its moves. Table cuts, tablebase hits and static pruning leave before the reduction. A refused store leaves a deeper entry of the same position, which has a move.

The guard: the gate also requires `!fiftyMoveSensitive(clock, depth)` at the unreduced depth. Wherever clock plus depth stays below 84, the tree is then the unguarded tree. The halfmove clock at ply 109 is 3, so the guard cannot change the result above.

Decision rule, written into the report script before the test ran. Test set: 100 known mates of distance 5 or less and 56 won endings (32 bare-king mates, 12 KPK, 12 KPPKP), each at halfmove clocks 0, 70, 80 and 90, with develop, the candidate and the guarded candidate, Classical. A mate is searched once with 1,000,000 nodes. An ending is played out with 200,000 nodes a move against develop as the defender. A win is a reported mate for the side to move, or a play-out that ends in mate. Comparisons are paired at clocks 80 and 90.

- The guard is adopted unless it wins fewer pairs than develop or than the unguarded candidate with sign test p below 0.05, or a line is wrong, or a mate search at clock 0 differs from the unguarded one.
- A measured loss from the missing guard is claimed only if the unguarded candidate loses against develop with p below 0.05.

**Result: the guard is adopted by the rule, and no loss from its absence was measured.**

| Wins | clock 0 | 70 | 80 | 90 |
|---|---|---|---|---|
| Known mates of 100: develop, unguarded, guarded | 78, 79, 79 | 78, 79, 79 | 75, 77, 77 | 78, 77, 77 |
| Won endings of 56: develop, unguarded, guarded | 52, 52, 52 | 41, 42, 42 | 35, 36, 35 | 27, 29, 27 |

Paired at clocks 80 and 90: the unguarded candidate against develop lost 8 and gained 12 (p = 0.50), the guarded candidate against develop lost 2 and gained 3 (p = 1), and the guarded against the unguarded lost 10 and gained 7 (p = 0.63). No line was wrong, no move was illegal, and no mate search at clock 0 differed between the two candidates. So the premise is false near the horizon on paper, and this test does not show that it costs wins. The unguarded candidate converted two more endings than the guarded one at clock 90, which is not a significant difference.

Checks of the guard itself: its two new assertions fail without it, three mutants of the gate (no check condition, no switch, no table move condition) are each caught by a test, all 71 positions give the unguarded lines with both evaluators, and 221 searches of the screen (every one with clock plus depth of 50 or more, and every tenth of the rest) give the same move, score, depth, line and node count.

## Withdrawn numbers

Two numbers from the first probe were wrong: "quiet moves that hang the piece" (24.7 of 33.9 million calls) and "58 percent of calls under an extension whose checker can be taken". The probe read `evaluateSquareOccupation`, which returns the occupant's value minus the opponent's gain, so "above zero" meant nearly every piece. Corrected: takeable quiet moves at depth 1 to 3 raise alpha 0.07 to 0.28 percent of the time against 0.9 to 3.1 percent for the others, and checked nodes under a takeable checker hold 30 to 45 percent of the calls.

## Independent review

A read-only review of `b60c4974` checked the code, the saved tables and the statistics, and ran no engine. It confirms the placement of the reduction, the fifty-move guard (16 covers all four kinds of extension), the absence of new shared state under Lazy SMP, and the screen, fifty-move and prototype numbers from the raw files. It found the following.

| Finding | Disposition |
|---|---|
| Blocking: the cold mate in six at ply 109 comes at depth 13 against a bound of 12 | Known and open. The bound is unchanged, and the decision is the owner's |
| Material: history updates use `depth` on a reduced node | Recorded above as an open defect. Not changed, because the fix needs its own screen |
| Material: the singularity exclusion is tested at the package-private gate only | Open. A mutant that passes no singularity flag at the call site survives the reduction tests and the three shape pins. The verification searches its replies at half the node's depth less one, so they reach the minimum depth of 4 only under a node of depth 10 or more, and the tests that pin node counts search to depth 8. No test at the public seam was written |
| Minor: the comment on the P5 pin did not say where `c1b2` is listed as winning, and the probe did not compare `c1c2` | The comment now names the notes that list it. No comparison with `c1c2` was made |
| Minor: the clock 0 comparison of the fifty-move report left out the node count | The count is now compared. No search differs, so the decision is unchanged |
| Minor: the parity of the switch against develop was run on the build without the guard | Run on the guarded build: with the switch off, all 31 bench positions give develop's lines with both evaluators |

A second read-only review covered the commits after `b60c4974` and found nothing blocking. It asked for three corrections, all made above: the KBNK endings that the two builds mate in common, the rounding of the Empyrean I mean depth, and the two different aggregations of the native cost table. It also confirmed why the call-site mutant survives, the open history defect and the ending counts.

## Not measured

Playing strength, more than one thread, long time controls. The `search-regression` test profile passes its 3 tests. The raw outputs, the probe patch and the scripts are kept outside the repository.
