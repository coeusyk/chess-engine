# Bounds from the mate distance

**The registered clause on longer mates is not met.** On develop `a417664c` the candidate reports a larger share of mates longer than the mate file than develop does on all four sets, as it did on `22735a51`: 27 of 927 against 19 of 728 (screen, Classical), 25 of 929 against 18 of 768 (screen, Empyrean I), 23 of 455 against 12 of 335 (held out, Classical) and 21 of 454 against 17 of 372 (held out, Empyrean I). On develop `7b347c2b` it is not met either, again on all four sets. The owner decided on 2026-12-28 that the criterion stays as it is, unmet, and that the change is a search improvement that needs competitive qualification. On 2026-12-29 the owner admitted it to two matches under an [exception](#the-exception-for-longer-mates). They are [registered](#registration-of-the-two-matches) at the end of this record. **The gain test with Empyrean I accepted H0 on 2026-12-29 after 6,712 games** ([result](#result-of-the-gain-test-2026-12-29)). The change is rejected as registered, the check with Classical was not played, and nothing is merged.

Date: 2026-12-28. Candidate for #533 and #401, draft pull request #598. Develop `22735a51`. No match was played, and nothing here is a strength or speed claim. Apart from the native time to depth gate below, every number of Vex is a move, score, line or call count of one thread at a fixed depth or call limit, with a new game before each position. The one exception is the reference check of mates reported shorter than the mate file, where Stockfish 17.1 ran with 4 threads for 20 seconds. A call is one entry into alpha-beta or quiescence.

The candidate was later carried onto develop `a417664c`. Everything up to "Reproduction" was measured against `22735a51`. The section "On develop a417664c" at the end says what was repeated and what does not carry over.

## Question

A study of the cost of mate search (branch `lab/c1-mate-cost`) found that once a mate score is in the window every static pruning is off, and nothing limits a line by the mate already in hand. Can two rules that follow from the rules of chess remove that cost without changing what the search concludes elsewhere?

## Rule

Both sit behind one switch, `-Dvex.off=mate_distance`, in `Searcher.alphaBeta`.

1. **Node bound.** Below the draw and ply limit returns and above the table probe, `alpha` becomes at least `-MATE_SCORE + ply` and `beta` at most `MATE_SCORE - ply - 1`. The node returns `alpha` when the two meet.
2. **Move bound.** While `alpha >= MATE_SCORE - ply - 3`, a move that gives no check is skipped before any other test. A node that fails low on such an `alpha` claims `alpha`.

**What the correction history does not learn.** With the rule on, a mate score that cuts on a mated `beta`, or that fails low on a winning `alpha`, is not written to the correction history. A closed or floored node returns its `alpha`, a value of the window and not of the position, and the nodes above pass it on in exactly these two forms. A mate score that raises `alpha` or lies below `beta` is learned as before. The one loss beside window values is a mate score that a search happens to find exactly on such an edge.

PV status is taken from the window as it arrives, so the rules that depend on it (the table cut inside the principal variation of #267, and every pruning gate) see the node as its parent did. The original alpha, against which the stored bound is decided, is taken after the node bound, so the stored bound describes the window that was searched. One consequence: a mate in one that reaches the narrowed beta is stored as a lower bound where it was stored as exact before. The value is the same, and mate scores from the table never cut a node (#287).

The two rules are two commits, so the second can be dropped.

A move skipped by the move bound still advances `moveIndex`, as the moves skipped by the prunes of the loop do. The first check searched after it is therefore probed with a zero window before the full one, and a cut by it is not counted in `firstMoveCutoffs`. This is a known small cost. It is not changed, because a change to the search would need all the evidence below again.

## Why it is exact

- At ply `p` the side to move can be mated no sooner than now (`-MATE_SCORE + p`) and can mate no sooner than with its next move (`MATE_SCORE - p - 1`). Every other score (evaluation, draw, tablebase) lies between them. When the window arrives above that range, `alpha` is a true upper bound. When it arrives below, the returned `-MATE_SCORE + p` is a true lower bound.
- A move that gives no check cannot mate at once. The earliest mate after it is the mover's next move, at ply `p + 3`, a score of `MATE_SCORE - p - 3`. It therefore cannot raise an `alpha` that has that score. The check test is `Board.givesCheck`, which `GivesCheckDifferentialTest` compares with making the move. A missed check would hide a mate, not invent one.
- A skipped move is only known not to exceed `alpha`. The fail-soft score of the checks that were searched says nothing about it, so the node may not report a lower upper bound than `alpha`.

Exact means exact about mate scores. The search is selective and keeps state, so a tree whose windows hold mate scores changes in more than the skipped work: the table, the histories and the move order differ afterwards.

## The points of the plan

| Point | Answer | Evidence |
|---|---|---|
| Off by one | A mate one ply shorter than the one in hand is found, for the side that mates and the side that is mated, at both bounds | five exactness tests in `MateDistanceBoundTest`, and the mutants below |
| Fail low and fail high | A closed node returns `alpha` before anything is stored. When the window arrived above the range the value is an upper bound, when it arrived below a lower bound. A parent reads it as that bound and may store it | the two node bound rows of `aNodeThatCannotChangeTheResultCostsOneCall` |
| Table | A closed node stores nothing. A node whose moves were all skipped returns before the store, so no entry is replaced. A node that searched checks and failed low stores the best check as hash move with the upper bound `alpha`, as any fail low stores its best searched move | same test (table stays empty) |
| Mate verification (#584) | A skipped move is never part of a mated claim: the node claims `alpha`, a winning score. The move bound stands before the two prunes whose skips are verified, and a check is never pruned | floor in `alphaBeta`, `UnprovenMateScoreTest` |
| Draws | The node bound stands below the draw and ply limit returns, so checkmate on the hundredth halfmove, repetition, the fifty-move rule and insufficient material return as before | placement in `alphaBeta` |
| Tablebase scores | `TB_WIN_SCORE` is `MATE_SCORE - 256` and the ply is below 128, so the values lie inside the range at every node | constants |
| Singular search, null move | Neither guard changes its answer. An infinite bound already counts as a mate window, so narrowing it to a mate score changes no gate, and a finite bound outside the mate range is never narrowed. A singular child can now be answered by the node bound, with a bound that is true | `isMateWindow`, 55 and 51 identical positions below |
| Reported line | No reported line was illegal or wrong. Truncated lines are a smaller share of the mate lines reported than on develop, on all four sets | known-mate tables |
| `go mate` | Depths after a longer mate are cheap. The search now reaches the last depth, and the UCI layer still holds the best move until `stop` | `goMateHoldsTheBestMoveAfterTheLastDepth`, after-mate tables |
| Several threads, MultiPV | The rules hold no state, and every thread reads the same switch. The second line of MultiPV is the longer mate and both lines end in mate | `theSecondLineOfMultiPvIsTheLongerMateAndBothLinesEndInMate` |

## Acceptance criteria of the plan

| | Criterion | Result |
|---|---|---|
| C1 | Key off gives develop's lines | met: 71 of 71 with each evaluator |
| C2 | Key on: every position without a mate score in a window is identical | met: 55 of 55 (Classical), 51 of 51 (Empyrean I) |
| C3 | All suites pass with no assertion changed | suites pass, but not without changes to existing tests, listed below |
| C4 | Known mates: no illegal or wrong line | met |
| C4 | No mate shorter than the true distance | met: three reports are shorter than the mate file, and Stockfish 17.1 gives the shorter mate in all three |
| C4 | No mate in 3 or less newly missed, more gained than lost | met |
| C4 | Longer mates per mate found not above develop's rate | **not met** on any of the four sets, see below |
| C5 | Each mutant fails a test | met |
| C6 | No allocation in the search | met by reading: two bounds, one comparison per move and `givesCheck`, which the pruning gates already call |
| C7 | Native time to depth | passes with both evaluators (advisory here, since the tree changes), see below |

## Results

Code measured: `adb33bc5` (both bounds) against develop. The node bound arm is the same code with the move bound and its floor cut out by `patch.py`. Actions run 52176355539. An earlier run, 52170138885, measured the candidate before the correction history rule above covered the plies above a closed or floored node; its figures are given only where that comparison says something.

The known mates come first in moves played, then in mates reported. A mate that develop does not report is often not a missed one, because develop already returns the mating move, so the count of reports overstates the gain.

### Known mates, 1,000,000 calls, Hash 64

Two sets. The screen is the 1,070 positions of the Empyrean I qualification (1,050 known mates), on which the study chose the move bound. The held-out set is 500 further mates (rows 1,000 to 1,499 of the mate file), which chose neither rule.

"Plays" means that the returned move is the first move of a mate that one of the three builds reported for that position and evaluator, which also counts a mate that an unfinished iteration supplied. "Found" means that the last completed depth reports a mate. The "Plays" definition has two limits: a winning first move on which none of the three builds reported a mate is not counted, and the first move of a longer mate counts the same as that of a shortest one. "Truncated" counts the mate lines of the whole set that end before the mate, out of all mate lines reported, so on the screen it also covers the 20 positions that are not known mates. The call ratio is over the n positions on which both that build and develop report a mate.

| Set, evaluator, build | Plays | Plays gained, lost | Found | In 3 or less | Found gained, lost | Exact, longer, shorter than the file | Truncated of mate lines reported | Calls of the mate iteration over develop |
|---|---|---|---|---|---|---|---|---|
| Screen, Classical, develop | 838 | | 729 | 554 of 586 | | 708, 21, 0 | 161 of 735 | 1 |
| Screen, Classical, node bound | 917 | 79, 0 | 874 | 578 | 145, 0 | 847, 26, 1 | 162 of 880 | 0.168 [0.153, 0.186], n=729 |
| Screen, Classical, both | 933 | 96, 1 | 932 | 579 | 203, 0 | 897, 34, 1 | 162 of 938 | 0.090 [0.081, 0.101], n=729 |
| Screen, Empyrean I, develop | 861 | | 769 | 558 of 586 | | 751, 18, 0 | 187 of 775 | 1 |
| Screen, Empyrean I, node bound | 915 | 54, 0 | 880 | 578 | 111, 0 | 855, 25, 0 | 185 of 886 | 0.220 [0.201, 0.240], n=769 |
| Screen, Empyrean I, both | 933 | 72, 0 | 932 | 579 | 163, 0 | 903, 29, 0 | 187 of 938 | 0.115 [0.102, 0.128], n=769 |
| Held out, Classical, develop | 403 | | 342 | 233 of 254 | | 327, 15, 0 | 72 of 342 | 1 |
| Held out, Classical, node bound | 440 | 37, 0 | 418 | 249 | 76, 0 | 397, 20, 1 | 69 of 418 | 0.169 [0.148, 0.193], n=342 |
| Held out, Classical, both | 455 | 52, 0 | 455 | 251 | 113, 0 | 428, 25, 2 | 69 of 455 | 0.087 [0.074, 0.102], n=342 |
| Held out, Empyrean I, develop | 424 | | 373 | 242 of 254 | | 358, 15, 0 | 79 of 373 | 1 |
| Held out, Empyrean I, node bound | 448 | 25, 1 | 435 | 249 | 62, 0 | 415, 20, 0 | 80 of 435 | 0.209 [0.186, 0.236], n=373 |
| Held out, Empyrean I, both | 454 | 31, 1 | 454 | 251 | 82, 1 | 428, 26, 0 | 79 of 454 | 0.105 [0.090, 0.123], n=372 |

- In moves played the gain is 96 and 72 on the screen against 203 and 163 reports, and 52 and 31 held out against 113 and 82. The smaller figure is the safer one.
- The one mate lost in reports is `mates-1007` of the held-out set with Empyrean I: develop reports a mate in 4, the candidate does not within the limit and returns another move.
- Shorter than the file: `mates-181` and `mates-1037` (file 6, Stockfish 5) and `mates-1184` (file 4, Stockfish 3), Classical only. These are errors of the file.

**The rule for keeping the move bound**, fixed before the held-out set was first run: the move bound stays only if the mate iteration on that set costs at most 0.75 of the node bound alone with both evaluators, and no more moves are lost than gained against the node bound alone. Otherwise the candidate is the node bound alone.

| Held out, both against the node bound | Calls of the mate iteration | Moves played gained, lost |
|---|---|---|
| Classical, 418 positions both report | 0.468 [0.434, 0.503] | 15, 0 |
| Empyrean I, 434 positions both report | 0.479 [0.447, 0.513] | 7, 1 |

Outcome: the rule passes and the move bound stays. The earlier run gave the same verdict (0.47 and 0.48, moves 16, 0 and 7, 1).

**Longer mates.** The registered clause asks that the share of reported mates that are longer than the file does not exceed develop's.

| Set, evaluator | Develop | Both bounds | On the positions both report: longer with the bounds, on develop |
|---|---|---|---|
| Screen, Classical | 21 of 729 (2.88 percent) | 34 of 932 (3.65) | 20, 21 of 729 |
| Screen, Empyrean I | 18 of 769 (2.34) | 29 of 932 (3.11) | 16, 18 of 769 |
| Held out, Classical | 15 of 342 (4.39) | 25 of 455 (5.49) | 13, 15 of 342 |
| Held out, Empyrean I | 15 of 373 (4.02) | 26 of 454 (5.73) | 17, 15 of 372 |

The clause fails as written. The excess comes from the mates develop does not report at all, of which 7 to 11 percent are reported longer than the file. On the same positions the two searches differ by at most two. The clause is not changed. On 2026-12-28 the owner decided that it stays unmet as registered. A later count of what develop reports for those newly found mates with a larger budget is under "Longer mates: who else reports them long" below. It does not change the status of the clause.

### Parity, bench31 at depth 13 and middle40 at depth 12

| | Classical | Empyrean I |
|---|---|---|
| Positions whose develop tree has no mate window, identical | 55 of 55 | 51 of 51 |
| Positions with a mate window, identical | 5 of 16 | 6 of 20 |
| Calls, both bounds over develop, geometric mean (95 percent bootstrap) | 0.951 [0.908, 0.988] | 0.891 [0.786, 0.982] |
| Calls, ratio of sums | 0.924 | 0.725 |

The instrumented builds that count calls give the same lines as the plain builds on all 71 positions.

### Depths after the first mate

`go mate 1` on every eighth known mate of three or more (90 positions), two further depths, at most 30,000,000 calls and 90 seconds. Ratio of the calls of the two depths, over the 57 positions where develop completed both.

| Build | Completed, Classical and Empyrean I | Ratio, Classical | Ratio, Empyrean I |
|---|---|---|---|
| Develop | 57, 57 | 1 | 1 |
| Node bound | 80, 81 | 0.031 [0.020, 0.046] | 0.031 [0.019, 0.050] |
| Both | 84, 86 | 0.006 [0.004, 0.010] | 0.006 [0.004, 0.011] |

Cumulative calls at the end of each depth from the first mate, two further depths for ply 109 and three for the others. Every build reports the same mate at every depth (mate in 3, 3 and 6). The develop search of Classical gomate-2 ended at its limit (100,000,000 calls or 300 seconds) one depth short.

| Position | Develop | Node bound | Both |
|---|---|---|---|
| Classical, gomate-1 | 109,056, 7,069,780, 12,101,948, 48,160,738 | 9,584, 13,229, 16,736, 20,243 | 9,252, 9,917, 10,558, 11,199 |
| Classical, gomate-2 | 1,978,863, 16,245,333, 35,295,339 | 88,050, 88,816, 89,588, 90,362 | 81,806, 81,929, 82,052, 82,175 |
| Classical, ply 109 | 3,759,250, 8,114,275, 18,713,430 | 1,148,318, 3,487,843, 8,073,069 | 474,961, 1,146,896, 2,073,798 |
| Empyrean I, gomate-1 | 138,189, 1,076,610, 6,909,301, 11,832,876 | 9,108, 12,528, 15,948, 19,370 | 6,955, 7,584, 8,213, 8,842 |
| Empyrean I, gomate-2 | 1,122,668, 4,165,749, 15,614,442, 36,956,276 | 83,017, 83,824, 84,636, 85,448 | 46,400, 46,533, 46,666, 46,799 |
| Empyrean I, ply 109 | 1,404,718, 3,933,111, 9,533,196 | 754,538, 2,531,503, 6,097,862 | 442,202, 1,022,510, 1,838,537 |

### Correction history writes of a mate value

Raw write counts, and in brackets their share of all correction history writes of the same build and set. The totals of the earlier run are not in the data folder, so its column has counts only. The 71 parity positions are bench31 and middle40. 16 of them with Classical and 20 with Empyrean I have a mate window.

| Set, evaluator | Develop | Node bound | Both | Both, floored node alone kept out (earlier run) |
|---|---|---|---|---|
| Screen, Classical | 634,904 (6.37%) | 389,406 (5.15%) | 505,107 (6.51%) | 3,710,940 |
| Screen, Empyrean I | 581,189 (5.68%) | 450,863 (4.96%) | 562,813 (6.15%) | 3,180,851 |
| Held out, Classical | 295,435 (6.88%) | 199,407 (6.68%) | 235,067 (8.26%) | 1,796,559 |
| Held out, Empyrean I | 304,777 (6.90%) | 202,345 (6.20%) | 225,715 (7.30%) | 1,683,933 |
| 71 parity positions, Classical | 38,090 (0.68%) | | 26,716 (0.50%) | 30,946 |
| 71 parity positions, Empyrean I | 91,646 (1.50%) | | 30,452 (0.53%) | 34,582 |

The first form of the candidate kept only the floored node's own value out. A closed child handed its parent a mate score of the window, the parent and the plies above learned it, and on the mate sets the raw count of such writes was about six times develop's. One write of a mate value moves a pawn entry to its cap of 32 centipawns. With the rule above the raw counts are below develop's on every set. The share is not: on the four mate sets it is slightly above develop's, because the bounds lower the total of all writes by more than the mate writes. On the parity positions both fall. The table lives for one search, and the effect of either form on a result was not measured.

### The mating-threat leaf extension off (diagnostic)

The plan asked for this arm. It was not run with the first measurement. At a leaf whose `alpha` is a winning mate the search extends one ply, which happens only in mate windows and could be a source of the cost that the bounds remove. The arm cuts that extension out of develop and out of the candidate, on the screen, the after-mate set and the named positions. It is not part of the candidate.

| Screen at 1,000,000 calls, and the calls of the two depths after the first mate | Classical | Empyrean I |
|---|---|---|
| Develop without it against develop: found | 729 to 847 | 769 to 863 |
| Longer than the file | 21 to 48 | 18 to 46 |
| Calls of the mate iteration | 0.398 [0.379, 0.419], n=726 | 0.393 [0.374, 0.413], n=766 |
| Calls after the first mate | 0.308 [0.262, 0.378], n=57 | 0.306 [0.268, 0.355], n=56 |
| Both bounds without it against both bounds: found | 932 to 965 | 932 to 965 |
| Longer than the file | 34 to 68 | 29 to 63 |
| Calls of the mate iteration | 0.809 [0.786, 0.834], n=927 | 0.794 [0.772, 0.818], n=929 |
| Calls after the first mate | 0.675 [0.573, 0.802], n=84 | 0.716 [0.610, 0.854], n=85 |
| Both bounds without it against develop without it: found | 847 to 965 | 863 to 965 |
| Calls of the mate iteration | 0.188 [0.174, 0.204], n=845 | 0.239 [0.222, 0.256], n=863 |

Observed: without the extension both builds spend fewer calls on mates and report more of them, and about twice as many longer ones or more. The bounds still cut the mate iteration to about a fifth or a quarter on a build without it. Inference: the extension is a real part of the cost of mate search on develop and does not explain the effect of the bounds. Whether it should go is a separate question, not settled by mate counts.

### Tests before and after

The tests were written first.

| Commit | CI run | Result |
|---|---|---|
| `70a1163b`, tests only | 52168259077 | 4 failures: the three rows of `aNodeThatCannotChangeTheResultCostsOneCall` and the correction history test. Every exactness test passes |
| `2dfb4497`, node bound | 52169262809 | the move bound row and the correction history test fail, and so do five existing tests in three classes (below) |
| `f2a4984d` | 52170080595 | one existing test fails: 49 stops inside a verification where it asks for 50 |
| `f1dd1739` | 52171070147 | passes |
| `ff16072d`, tests only | 52176230821 | the three rows of `aMateValueTakenFromAWindowBelowIsNotLearnedByTheCorrectionHistory` fail |
| `adb33bc5` | 52177571225 | passes |

The first test commit holds the depth 1 case of the floor's correction history test. The depth 6 case came with the move bound. The UCI test of the last depth did not run in the failing CI runs, because a failure in `engine-core` skips `engine-uci`. The mutant run below shows that it fails without the rule.

### Mutants

One change at a time in a copy of `Searcher.java`, then `MateDistanceBoundTest`, `UciGoMateTest` and `UnprovenMateScoreTest` (run 52176355539). The unchanged code fails none of the 54 tests. "Window value rows" are the three rows added with the wider correction history rule.

| Mutant | Tests of the new class that fail | Others that fail |
|---|---|---|
| No rule at all | the three one-call rows, the floor's correction history test at both depths, the window value rows, and the UCI last-depth test | none, every exactness test passes |
| Upper node bound one ply tighter | mate with the next move, faster mate against the node, quiet mate in two | 2 of `UnprovenMateScoreTest` |
| Lower node bound one ply tighter | checkmated node, mate with the next move, faster mate against the node, quiet mate in two, one one-call row | 2 of `UnprovenMateScoreTest` |
| Move bound one ply earlier | quiet mate in two | 2 of `UnprovenMateScoreTest` |
| Check test inverted | mate with the next move, faster mate against the node, quiet mate in two, one one-call row | 1 of `UciGoMateTest`, 2 of `UnprovenMateScoreTest` |
| Floor removed | claims no less than a skipped move, floor's correction history test at depth 1 | none |
| Correction history rule removed | floor's correction history test at both depths, the window value rows | none |
| Rule without the cut on a mated `beta` | the window value rows | none |
| Rule without the fail low on a winning `alpha` | floor's correction history test at both depths, the window value row two plies up | none |
| Mate verification of #584 never runs | | 13 of `UnprovenMateScoreTest` |

The table above is the run before the review below. The review showed further mutants that every one of these tests passed. Run 52181643726 repeats the runner with the tests added for them: the unchanged code fails none of the 60 tests, each of the ten mutants above still fails at least one, and so does each of these seven.

| Mutant | The one test that fails |
|---|---|
| Correction history threshold at the node's own ply (`MATE_SCORE - ply - 5`) | the window value row four plies up |
| Move bound only where `alpha` equals the threshold | the one-call row one ply above it |
| A floored fail low stored as exact | `aFlooredNodeThatSearchedItsChecksStoresAnUpperBound` |
| A floored fail low stores another score | the same test |
| Captures and promotions without check are not skipped | `aCaptureOrPromotionThatGivesNoCheckIsSkippedToo` |
| En passant checks are skipped | `aMateByEnPassantIsFoundWhenAlphaHasReachedTheMoveBound` |
| The skip condition reads the `alpha` of entry | `aQuietMoveIsSkippedOnceAnEarlierMoveHasRaisedAlphaToTheMoveBound` |

### Existing tests that changed

| Test | Change | Reason |
|---|---|---|
| `SearchSwitchesTest` | the pinned key list has sixteen keys | new key |
| `SearchSwitchEffectTest` | the new key runs on the position of the mate verification | the bounds act only where a window holds a mate score |
| `SearchSwitchExclusivityTest` | an observable for the new key | every key needs one |
| `MateTtRepetitionRegressionTest` | the ordering comparison counts interior and quiescence nodes, not interior nodes alone (on `a417664c` this comes from its own branch) | the node bound cuts off at the mating move in both orders, which then have the same number of interior nodes |
| `UnprovenMateScoreTest`, three tests that drive recorded nodes | run with the mate distance bounds off, assertions unchanged (replaced on `a417664c`, see below) | one recorded node holds the window -99991 to -99990 at ply 12, below the lowest score of that ply (-99988), so the node bound answers it with no move searched. The third test also counted 49 stop points inside a verification where it asks for 50. That is a count for the nodes it samples and not for this node, see below |
| `UnprovenMateScoreTest`, `aNodeWithEveryMoveSkippedMustNotReturnAMatedAlpha` and `singularExtensionMustNotFindAStoredMateThatDoesNotExist` | run with the mate distance bounds off, assertions unchanged (the second is develop's method again on `a417664c`, see below) | both passed on this branch with the mate verification removed, so they guarded nothing: the recorded window of the first lies below the lowest score of its ply, so the node bound answers that node with no move searched, and the second search no longer stores the false entry. With the bounds off the tree is develop's, where both fail without the verification. On `a417664c` the statement about the second search no longer holds, see "Tests on this branch" |

The plan expected `UnprovenMateScoreTest` unchanged. The recorded claim of that node (mated at ply 9, seen from ply 12) cannot arise with the node bound. The mutant that removes the verification shows that the class still guards it.

### Native time to depth

Run after the review, on native Windows on 2026-12-28 under an exclusive host lock: the production bench, 31 positions at depth 13, 7 rounds with rotating order, five builds in one session, judged by `tools/bench_gate.py`. The value is the median over rounds of candidate time over reference time, with the lowest and highest round, and more than 1.05 fails. The reference is develop `22735a51` (jar `bb64287f2a15d57c`), the candidate is `b407dd30` (jar `686d2ac27194e784`). Preflight CPU was 1.7 and 1.4 percent with 14,303 and 13,450 MiB free.

| Build | Classical | Empyrean I | Same node count as develop |
|---|---|---|---|
| Both bounds | 0.963 (0.948 to 0.973), pass | 0.980 (0.950 to 0.993), pass | no: 4,143,079 and 4,580,152 |
| Develop a second time, the noise of the session | 1.004 (0.997 to 1.014) | 0.994 (0.966 to 1.014) | yes |

For this change the gate is advisory, because the tree differs in positions with mate scores and the saving sits in those positions. The node rate is 0.981 and 0.999 of develop's, so the time per node is about the same, or a little higher with Classical. This is no strength claim.

## The two unmerged selective rules (#593 and #588)

From the study, measured on develop `63c497ad` with the node bound alone, on the screen. Lost and gained mate reports against develop, without the bound and with it in both builds.

| Rule | Classical | with the bound | Empyrean I | with the bound |
|---|---|---|---|---|
| Node type reduction (#593) | 4, 32 | 18, 16 | 9, 35 | 4, 21 |
| Late quiet static pruning (#588) | 10, 9 | 18, 7 | 11, 10 | 12, 19 |

The churn of single mates stays with the bound, so it is not a matter of the cost of mate search. Part of the net gain in mates of #593 was the cost of the mate iteration: the net of the reports fell from +28 and +26 to -2 and +17. On moves played the same comparison goes from +10 to -1 with Classical and from +3 to +7 with Empyrean I, so the statement holds for Classical and not for Empyrean I.

## Independent review

Final review of `b407dd30` by Gemini Helium at high effort, read only: nothing blocking. It found the search code of `adb33bc5` sound in exactness, the #584 verification, table safety, abort handling and the correction history rule, and agreed that the change is a search candidate that needs a match.

- **Taken:** the three test gaps (correction history range, move bound above the threshold, and the floored node's table entry, captures and promotions, special checks and an `alpha` raised inside the node), by the tests of the second mutant table. In this record, also taken: raw writes against shares, labels and n in the tables, the reason given for one of the two tests of #495, "one thread" against the Stockfish check, and the limits of "Plays".
- **Documented, not changed:** `moveIndex` advancing on a skipped move (see Rule).
- **Nothing to change:** a real mate score that falls exactly on `alphaOrig` or `beta` is not learned, as stated under Rule.
- **Not checked by the review:** it built and ran nothing, and saw neither the pull request nor the CI logs.

No line of engine code changed after the reviewed commit.

## What it does not do

- It prunes nothing inside the mate distance. The rest of the cost of a long mate lies there. The study's arm that keeps static pruning on in mate windows finds at least as many mates and reports far more of them longer, and it is not exact.
- It does not touch quiescence, and it does not end an iteration at the first mate.
- It does not help a mate that a rule prunes away before it is seen (null move in zugzwang, reverse futility on a defender), or a won ending that is not converted.
- A `go mate` with another limit (time or nodes) on a longer mate can now end at the last depth before that limit.

## Open

- The longer-mate clause of C4 is not met. The owner preserved it on 2026-12-28.
- Strength. The tree changes wherever a window holds a mate score (11 of 16 and 14 of 20 such positions), so this is a change of the search tree under the project's rules. A match needs its own approval, which the owner gave on 2026-12-29.
- The time per call of the move bound on its own. The native session measured both bounds together.
- The class is no longer open: the owner decided on 2026-12-28 that this is a search improvement that needs competitive qualification. See "Classification" below.
- Whether the mating-threat leaf extension should stay, which the diagnostic arm does not settle.

## Reproduction

The data folder `2026-12-28-mate-distance-bounds-data/` holds the printed summary, one table per set (`screen.tsv`, `heldout.tsv`), the after-mate and named positions (`after.tsv`), the scripts and `SHA256SUMS`. The scripts run from the `lab/` folder of branch `lab/mate-distance`, where a push to the branch starts the run: `build.sh` builds develop and the candidate commit, `patch.py` cuts out the move bound or the leaf extension for an arm, `instrument.py` adds the counts, `run.sh` and `measure.py` search, `aggregate.py` joins the shards and `mutants.py` runs the mutants. Raw rows are in the artifacts of run 52176355539 for 14 days. Call counts, moves and lines do not depend on the clock. The caps of the after-mate searches (90 seconds) do.

## On develop a417664c (2026-12-28)

The registered longer mate clause is not met on any of the four sets on this baseline either. The figures are under "Known mates on a417664c".

Develop `a417664c` contains late quiet pruning on the static value (#588), which acts in the same move loop. The candidate of pull request #598 (`79987505`) was merged with it on a second branch, `feat/mate-distance-bounds-a417664c`, and #598 is unchanged. The engine code measured here is that of `3d0eee60`. The merge had conflicts where both changes added a switch, a field, a key list entry and a dev entry, and both sides are kept. Neither rule was altered.

### Where the two rules meet

Line numbers are of `Searcher.java` at `3d0eee60`. The question was whether a move skipped by late quiet pruning (`canPruneLateQuietOnStatic`) can meet the move bound, the floor of a fail low, the mate verification of #584 or `moveIndex` in a way neither change covered. Read from the code, it cannot.

| Meeting point | Why |
|---|---|
| Move bound (line 1710) | It runs first in the loop, while `alpha >= MATE_SCORE - ply - 3`, which is at least 99,870. Late quiet pruning (line 1776) returns false once the absolute value of `alpha` reaches `TB_WIN_SCORE - MAX_PLY` = 99,616 (lines 69 and 2161). Both can never hold, and `alpha` never falls within a node |
| Floor of a fail low (lines 1978 to 1980) | It needs `alphaOrig` at or above the same threshold, so `alpha` was there from the first move and late quiet pruning skipped nothing at that node |
| Mate verification (lines 1696 and 2191 to 2194) | Late quiet skips are not counted in `skippedCount`. They happen only after a searched move scored above the mated range (line 2161), so the node cannot claim to be mated afterwards. During the verification pass the best score is still a mated one, and the rule returns false |
| `moveIndex` (lines 1711 and 2233) | Moves skipped by the move bound advance it, and late quiet pruning reads it. Once the move bound is active late quiet pruning is off for the rest of the node, so it never reads an index that such a skip advanced |
| Windows that hold a mate score | The rule looks at `alpha` and not at `beta`, but it runs only outside the principal variation, where the window is one wide (line 1420). A mate `beta` then means an `alpha` of at least 99,871, and a mated `beta` an `alpha` of at most -99,873. The rule is off in both |

The separation rests on two constants, `TB_WIN_SCORE` and the longest mate. No test compares them.

### Longer mates: who else reports them long

This count is of the old baseline (`22735a51` and `adb33bc5`). The 561 cases (position and evaluator) that the candidate reported at 1,000,000 calls and develop did not were searched again on develop at 6,000,000 calls, and the 15 that the candidate had reported longer than the file and develop still missed at 40,000,000.

- At 6,000,000 calls develop reports 380 of the 561, 365 of them with the same mate distance the candidate had at 1,000,000. Among the 380, develop reports 36 longer than the file and the candidate 33.
- The candidate reported 48 of the 561 longer than the file. Given the larger budgets, develop reports 37 of these longer too, 10 at the file's distance and 1 not at all.

So most of the excess in the share sits in positions that develop also reports long once it finds them. The budgets differ on purpose, so this says something about the positions and is no comparison at equal cost. The registered clause compares the shares at 1,000,000 calls, where the bounds reach positions develop does not. **It is not met, and stays recorded as not met.** The node bound alone also has a higher share than develop on all four sets of the table above, so the excess is not specific to the move bound. The table and the script are in `composition/` of the data folder.

### Repeated here

All deterministic, on a shared container. No time or node rate from it is used.

- **Suites.** `engine-core` 1,100 tests and `engine-uci` 203, no failure, 6 and 9 skipped.
- **Key off.** The 31 bench positions at depth 13 give the move, score, node count and line of `a417664c` with both evaluators, 31 of 31. With `middle40` at depth 12 added, 71 of 71.
- **Key on.** Every position whose develop tree has no mate window is identical, 56 of 56 with Classical and 49 of 49 with Empyrean I. Of those with a mate window 7 of 15 and 7 of 22 are identical. No position that differs prints a mate score. Calls of both bounds over develop on the 71 positions: geometric mean 0.973 and 0.950, ratio of sums 0.962 and 0.882. The bench total with Classical is 4,598,870 nodes on develop and 4,484,374 merged.
- **Correction history writes of a mate value** on the 71 positions: develop 40,877 and merged 35,052 with Classical (0.72 and 0.64 percent of all writes), 43,927 and 27,068 with Empyrean I (0.81 and 0.51).
- **Mutants.** The runner of this record with five entries added. The unchanged code fails none of 68 tests, and each of the 22 mutants fails at least one. They include the correction history guard widened to every mate value, and each of its two halves widened alone, which every targeted test passed before the row added below. Two entries were added after a review of this branch: a node with every move skipped left unverified while the bounds are on, which the ply 9 search of `aNodeWithEveryMoveSkippedMustNotReturnAMatedAlpha` catches, and the constructed interrupted case with it, and a floored fail low that claims `alpha + 1`, which fails 16 tests, the singular extension test among them. The output is the run on the tree with the three interrupted cases.

Files are in `a417664c/` of the data folder.

### Tests on this branch

| Test | State against #598 |
|---|---|
| `MateTtRepetitionRegressionTest` | the metric change is examined and merged from its own branch, `test/mate-tt-ordering-metric`, where it passes on `a417664c` and still fails with the table move dropped. On the merged code the two orders have 2 interior nodes each and 1 against 8 quiescence nodes |
| `UnprovenMateScoreTest`, the drivers of recorded nodes | run as configured, except at the one node the mate distance closes (of 265). It is named, asserted to be the only one, and searched with the bounds off with the same assertions, in `withTheVerificationOffEveryRecordedFalseClaimComesBack`, `aMatedClaimRestsOnEveryLegalMoveAndNoMoveIsSearchedTwice`, `withoutTheTwoRulesNoRecordedNodeMakesAFalseClaim` and `noMatedScoreComesFromSkippedLateQuiets`. With the bounds on, the claim of that node holds in the last two without any search |
| `UnprovenMateScoreTest`, `anInterruptedVerificationStoresNothingAndRestoresTheState` | develop's sample, assertions and threshold of 50, run with the bounds off. See "Interrupted verification" |
| `UnprovenMateScoreTest`, `aStopAtAnyEntryOfAnyRecordedNodeLeavesNothingBehind`, `aStopInsideAnyVerificationLeavesNothingBehindWithTheMateDistanceBoundsOff` and `aStopInAVerificationThatStartsWithNoMoveSearchedLeavesNothingBehind` | new: every recorded false claim, stopped as configured at every node entry and with the bounds off at every entry inside a verification, and one constructed node whose verification starts with no move searched, stopped as configured. See "Interrupted verification" |
| `UnprovenMateScoreTest`, `aNodeWithEveryMoveSkippedMustNotReturnAMatedAlpha` | searches the recorded node with the bounds off, because with them on it would guard nothing there. It also searches the same position and window as configured at ply 9, where the window is open. That window is constructed, not recorded. Before this second search was added, leaving out the verification for a node with every move skipped while the bounds are on passed all 25 tests of the class (`597af6df`) |
| `UnprovenMateScoreTest`, `singularExtensionMustNotFindAStoredMateThatDoesNotExist` | develop's method, not edited here. It guards the verification of #495 in the configured search: with only the verification off, one of its three positions holds a mate in 5 that legal moves refute. With late quiet pruning off as well, the three are clean. At `79987505` they were clean with only the verification off, which is why #598 runs the test with the bounds off. It also fails when the floor of a fail low is changed to claim `alpha + 1` |
| `MateDistanceBoundTest` | new: a mate found inside the window is still learned by the correction history, one row for the side that mates and one for the side that is mated |
| The three tests of #588 in `UnprovenMateScoreTest` | unchanged. With the guard on the best score removed from late quiet pruning, `lateQuietsAreSearchedWhileEveryMoveBeforeThemWasMated` fails with the bounds on as it does on develop |
| `trueMatesInAMatedWindowKeepTheirScore` | not edited, #605 edits it. The class passes with that edit applied on top |

**Interrupted verification.** `anInterruptedVerificationStoresNothingAndRestoresTheState` takes every eighth recorded false claim, stops its search after each number of node entries in turn, and asks for at least 50 stops after which `mateVerificationsForTesting()` is above zero. As configured this branch gives 49 on that sample. A second run as configured that only had to be above zero was not accepted by the owner, who asked for the invariant, the coverage of the original test and deterministic cases. Passing the tests of this section says what a stopped search leaves behind. It does not qualify the change, whose unmet criterion and open measurements are listed below.

What must hold. A node in its verification holds a mated claim that rests on moves it has not searched. When the search is stopped there:

1. The node keeps nothing of the claim. It stores no table entry and writes no correction history, quiet history or killer.
2. Nothing else is searched. No node above it enters another node or makes another move, and none of them writes anything.
3. Board, key and evaluator are as before the call.

The value a stopped call returns means nothing: every caller tests `aborted` before it reads it (the move loop, razoring, null move pruning, the singular test, quiescence and the root, read from the code).

What the count of 50 measures. A count above zero says that some verification had begun. It is also true after that verification has ended, and inside one of a node further down. To tell these apart the stops of the sample were classified by watching the moves, since a node turns to its skipped moves between two of its own moves. The probe that did this ran in a scratch copy and is not committed. The same holds for the other counts of this section that a test does not assert.

| Search of the sample | Stops counted | Inside the recorded node's own verification | Inside one further down only | After one had ended |
|---|---|---|---|---|
| Develop `a417664c`, and this branch with the bounds off | 496 | 496 | 0 | 0 |
| This branch as configured | 49 | 49 | 0 | 0 |

So on this sample every counted stop did fall inside the recorded node's verification. The 49 are a smaller sample of the same thing: the 25 searches have 352 node entries as configured and 3,041 on develop.

The test is back in develop's form, with develop's sample, assertions and threshold, and runs with the bounds off. Three new cases stop searches, one stop to a search. Two take all 195 recorded false claims. The third takes one constructed node: the only recorded node whose verification starts with no move searched is closed by the node bound as configured, so the case uses the same position and window at ply 9, where the window is open. It has two legal moves, both captures and both skipped in the first pass, and the first one the verification searches cuts off.

| Case | Stops | Inside the node's own verification | Inside one further down only | Nodes stopped inside their own |
|---|---|---|---|---|
| Every recorded node as configured, at every node entry | 5,225 | 1,743 | 2 | 193 of 195 |
| Every recorded node with the bounds off, at every entry inside a verification | 2,687 | 2,685 | 2 | 194 of 195 |
| The constructed node at ply 9 as configured, at every node entry | 2 | 1 | 0 | 1 of 1 |

At each stop: no further node is entered and no move is made, nothing is stored and neither history nor killer changes until the call returns, the recorded node has no table entry, and board, key and evaluator are restored. One uninterrupted search of each node also checks that no node stores or learns anything between two of its moves. The change to the skipped moves lies between two moves, and a stopped search runs like the uninterrupted one up to the stop, so this covers what a node wrote before it was stopped. The histories and killers are compared with their values at the stop and not with zero. At one node as configured, and at three with the bounds off, a node below has finished and lowered a correction history entry of the side to move before the stop, and a comparison with zero fails there without any fault. The test watches from outside (it stands in the searcher's evaluator field, counts table stores with the table's own diagnostics and reads the histories and killers), so no production code was added.

Beyond the checks at each stop, the two cases over every recorded node assert that a node is stopped inside its own verification if and only if its uninterrupted search makes a move among its skipped moves, that at least 150 nodes are, and that at least 500 stops fall inside. With the bounds off, at least one node also has to start its verification with no move searched. The constructed case asserts that its node does, and that a stop falls inside. The figures of the table are not asserted. They are node counts, and an earlier form of these cases that pinned them failed with no fault present when a review switched off quiescence SEE pruning or the check extension. Each other search switch was turned off in turn in a scratch copy (not committed). The three new cases pass, except with futility pruning, SEE pruning or mate verification off. There a floor or a coverage assertion fails, because the pass over the skipped moves then runs at fewer nodes (11 or 12 with futility pruning off, 97 with SEE pruning off, none with the verification off) or, at the constructed node, not from the start. No check on what a stopped search leaves failed under any switch.

The two nodes that are not stopped inside their own verification run none:

- `rBk5/P3P3/1PK5/8/8/8/8/8 b - - 2 56` is closed by the node bound. As configured it has one entry and no verification. With the bounds off it is searched and stopped 193 times inside its own.
- `3q4/6pk/6p1/p2B4/2P3P1/3p3K/P6Q/R7 b - - 0 25` (Empyrean I) has 7 entries in both trees. A node below it searches its skipped moves first and takes its claim back, so the recorded node has no mated claim left to check. Its two stops inside that verification below are the 2 of the table.

Fault detection. `a417664c/interrupt_mutants.py` plants 38 faults, one at a time, in what `alphaBeta` and `quiescence` do around an abort: the returns after an aborted child, what is kept of the aborted node, what is put back, what happens as a node turns to its skipped moves, and the stop itself. Each fault runs against develop's test on develop, develop's test on this branch, the form of the test at `597af6df`, the three new cases and the kept test. The output is `a417664c/interrupt_mutants.txt`.

| Test | Faults it fails on, of 38 |
|---|---|
| Develop's test, on develop and on this branch | 17 |
| The form at `597af6df` | 17 |
| Develop's form kept on this branch, bounds off | 17 |
| Every recorded node with the bounds off | 29 |
| Every recorded node as configured | 27 |
| The constructed node as configured | 18 |
| The two cases as configured together | 30 |

On this branch develop's test, run as configured, fails its threshold with no fault at all, so a fault under which only the threshold fails is not counted for it. The 17 are failures of its other assertions.

The cases as configured fail on every fault that develop's test fails on, and on every fault that the case with the bounds off fails on. They fail on one more, the abort return of a quiescence evasion. That covers the three faults of a verification that starts with no move searched: a claim stored, a claim learned and a move not taken back only in that state. The case over every recorded node passes all three as configured, because no recorded node reaches the state there, and the constructed node is what catches them.

Thirteen faults that the cases as configured catch pass develop's test, on develop too:

| Fault | What the new cases see |
|---|---|
| The abort after a child is ignored, in both passes or only in the skipped moves (two faults) | the quiet history changes after the stop |
| The abort after a quiescence child is ignored, at all three places or only after an evasion (two faults) | a node is entered after the stop |
| The quiet history is penalised or rewarded on an abort (two faults) | the quiet history changes after the stop |
| The aborted move is stored as a killer | the killers change after the stop |
| The abort flag is cleared and the claim returned | a node is entered after the stop |
| A stopped node or a stopped quiescence node searches on (two faults) | a node is entered after the stop |
| A claim is stored or learned, or a move is not taken back, on an abort only when no move was searched (three faults) | a write after the stop, or the evaluator or the board not restored |

Eight faults pass everything. Four change only what an aborted call returns, which every caller discards, or a condition that never decides:

- The abort after razoring is ignored. An aborted quiescence on `(alpha, alpha + 1)` cannot return above `alpha`, so the node returns at once either way.
- The aborted verification returns another score.
- It breaks out of the move loop and leaves the store behind its guard.
- The guard of the store no longer tests the abort flag.

The other four are faults that the recorded searches do not reach or cannot see:

- The abort is ignored in the skipped moves only while no move has been searched. The one node that reaches this skips only captures, so the aborted child's return cuts off and only the returned value differs. With a quiet skipped move the cut off would store a killer and reward the quiet history, and no recorded node has that. Develop's test does not fail on it either.
- The abort after a capture, or after a pawn capture, is ignored in quiescence (two faults).
- A node whose first pass is aborted goes on to its skipped moves. No recorded search is stopped in its first pass with skipped moves waiting and a mated best score.

Not exercised. No null move is made and no singular search runs in these searches (the recorded nodes are at depth 1 or 2; counted with temporary counters), so those two abort paths are not covered here. All 195 recorded windows are null windows and no late move reduction is made, so the checks of the abort flag before the late move reduction and principal variation re-searches never run with an abort. Of the three abort returns of quiescence, only the one after an evasion is shown to be covered by a fault planted there alone. Razoring runs five times in the uninterrupted searches of each setting. The cases call `alphaBeta` directly, so the abort handling of the root is not covered. One thread only. With the three cases `engine-core` runs 1,103 tests with no failure, 6 of them skipped.

The shifted sample. An earlier commit of this branch (`bfd17d3c`) left the closed node, the 22nd of 195, out of the list. It was never one of the sampled nodes. Leaving it out shifted every later member of the sample, every eighth of the other 194 gave 113, and the test passed for that reason alone. Over the eight ways to take every eighth node the count is 195 to 524 with the bounds off and 49 to 331 with them on (probe of the same loop, not committed), so the figure belongs to the sample and is not a property of the search.

**The owner's decision on these tests.** `search-development.md` says that no expectation other than the two kinds of tree shape pin is changed on a candidate's branch, and that one that looks wrong is examined on its own branch. This branch changes six tests of `UnprovenMateScoreTest` against develop: the four drivers that run the closed node with the bounds off, the interrupted driver and `aNodeWithEveryMoveSkippedMustNotReturnAMatedAlpha`. No assertion was removed. The changes name `Feature.MATE_DISTANCE`, which develop does not have. The owner decided on 2026-12-28 that tests that depend on the candidate's switch may stay on its branch. The decision does not cover a lower threshold for the interrupted driver, which the owner did not accept. What the driver asserts is under "Interrupted verification".

### Known mates on a417664c

**The registered clause on longer mates is not met, on all four sets.** The share of reported mates that are longer than the file is higher with both bounds than on develop.

| Set, evaluator | Develop | Node bound | Both bounds | Registered clause (both against develop) |
|---|---|---|---|---|
| Screen, Classical | 19 of 728 (2.61 percent) | 25 of 866 (2.89) | 27 of 927 (2.91) | NOT MET |
| Screen, Empyrean I | 18 of 768 (2.34) | 25 of 885 (2.82) | 25 of 929 (2.69) | NOT MET |
| Held out, Classical | 12 of 335 (3.58) | 19 of 420 (4.52) | 23 of 455 (5.05) | NOT MET |
| Held out, Empyrean I | 17 of 372 (4.57) | 20 of 432 (4.63) | 21 of 454 (4.63) | NOT MET |

The same reports split into the positions develop also reports and the newly found ones:

| Set, evaluator | On the positions develop and both bounds report: longer with both, on develop | Longer only with both, only on develop (exact sign test) | Newly found with both bounds: longer |
|---|---|---|---|
| Screen, Classical | 17, 19 of 728 | 1, 3 (p 0.62) | 10 of 199 |
| Screen, Empyrean I | 17, 18 of 768 | 0, 1 (p 1) | 8 of 161 |
| Held out, Classical | 10, 12 of 335 | 0, 2 (p 0.5) | 13 of 120 |
| Held out, Empyrean I | 15, 17 of 372 | 0, 2 (p 0.5) | 6 of 82 |

The split describes where the longer reports sit. The registered clause compares the shares over everything each build reports, and by that comparison it is not met. The split does not change the status.

**The run.** Actions run 52239365890 on `lab/mate-distance-a417664c` (commit `cf07ef7a`), finished with success. It built develop `a417664cbb9fcc1c828ae5528f7d7a8ea82a0dec`, both bounds (`3d0eee60d0cf36ee8fe73467d43027516fdf91b7`, whose main sources are those of this branch) and the node bound alone (the same commit with the move bound and its floor cut out by `patch.py`), all three with the counts of `instrument.py`. The jar hashes are in `a417664c/summary.txt`. Each position was searched with `go nodes 1000000` (the 1,000,000 calls of the tables above), Hash 64, one thread, a new game before it, with Classical and with Empyrean I. The sets are the screen (1,070 positions, 1,050 known mates, 586 of them in 3 or less) and the held-out set (500 known mates, 254 in 3 or less). Every build, set and evaluator is complete.

The counts, shares, sign tests and call ratios of this section were computed again from the per position table, whose hash is the one the run printed, and they equal the printed summary. The correction history writes and the Stockfish scores are not in that table and are taken from the printed summary.

"Plays" and "found" are defined as above, and "plays" keeps its two limits. It is not a proof that the returned move forces mate. The p values are exact two-sided sign tests on the positions where only one of the two builds has the property, over the known mates, with no correction for the number of comparisons.

| Set, evaluator, build | Plays | Plays gained, lost against develop (p) | Found | In 3 or less | Found gained, lost against develop (p) | Exact, longer, shorter than the file | Truncated of mate lines reported | Calls of the mate iteration over develop |
|---|---|---|---|---|---|---|---|---|
| Screen, Classical, develop | 839 | | 728 | 552 of 586 | | 709, 19, 0 | 160 of 734 | 1 |
| Screen, Classical, node bound | 913 | 75, 1 (2e-21) | 866 | 580 | 139, 1 (2e-40) | 840, 25, 1 | 163 of 872 | 0.172 [0.156, 0.189], n=727 |
| Screen, Classical, both | 928 | 90, 1 (7.4e-26) | 927 | 580 | 199, 0 (2.5e-60) | 899, 27, 1 | 164 of 933 | 0.091 [0.081, 0.102], n=728 |
| Screen, Empyrean I, develop | 854 | | 768 | 558 of 586 | | 750, 18, 0 | 187 of 774 | 1 |
| Screen, Empyrean I, node bound | 914 | 62, 2 (2.3e-16) | 885 | 580 | 117, 0 (1.2e-35) | 860, 25, 0 | 185 of 891 | 0.222 [0.202, 0.243], n=768 |
| Screen, Empyrean I, both | 929 | 75, 0 (5.3e-23) | 929 | 581 | 161, 0 (6.8e-49) | 904, 25, 0 | 187 of 935 | 0.116 [0.104, 0.130], n=768 |
| Held out, Classical, develop | 401 | | 335 | 233 of 254 | | 323, 12, 0 | 71 of 335 | 1 |
| Held out, Classical, node bound | 439 | 38, 0 (7.3e-12) | 420 | 249 | 85, 0 (5.2e-26) | 400, 19, 1 | 68 of 420 | 0.166 [0.144, 0.193], n=335 |
| Held out, Classical, both | 455 | 54, 0 (1.1e-16) | 455 | 251 | 120, 0 (1.5e-36) | 431, 23, 1 | 68 of 455 | 0.086 [0.072, 0.102], n=335 |
| Held out, Empyrean I, develop | 420 | | 372 | 242 of 254 | | 355, 17, 0 | 78 of 372 | 1 |
| Held out, Empyrean I, node bound | 446 | 26, 0 (3e-08) | 432 | 249 | 60, 0 (1.7e-18) | 412, 20, 0 | 79 of 432 | 0.213 [0.189, 0.238], n=372 |
| Held out, Empyrean I, both | 454 | 35, 1 (1.1e-09) | 454 | 251 | 82, 0 (4.1e-25) | 433, 21, 0 | 78 of 454 | 0.106 [0.091, 0.122], n=372 |

- **Lines.** No reported mate line of any build was illegal, mated at another ply than stated or was otherwise wrong. The check replays the line, tests each move for legality and tests for checkmate at the stated ply. It does not test repetition or the fifty-move rule, and a truncated line cannot be checked to its end.
- **Mates in 3 or less.** None is newly missed against develop, in moves played or in mates reported, by the node bound or by both, on any of the four sets. So there is nothing to search again at 10,000,000 calls.
- **Shorter than the file.** Two positions, both with Classical only, reported by the node bound and by both: `mates-181-row562178` (screen, file 6, reported 5, Stockfish 17.1 gives mate in 5) and `mates-1184-row404504` (held out, file 4, reported 3, Stockfish 17.1 gives mate in 3). Stockfish ran in the same Actions run with 4 threads, 512 MB and 20 seconds per position. The labels of the file are wrong for these two, and the fixture is unchanged. The third such position of `22735a51`, `mates-1037`, is reported as a mate by no build here.

**Positions lost in moves played.**

| Against | Set, evaluator | Position | Mate in the file | What happens |
|---|---|---|---|---|
| Both bounds against develop | Screen, Classical | `mates-294-row699227` | 5 | develop returns a mating move without reporting a mate, both bounds return another move. The node bound alone reports mate in 5 and plays it |
| Both bounds against develop | Held out, Empyrean I | `mates-1278-row321860` | 5 | the same pattern |
| Node bound against develop | Screen, Classical | `mates-745-row405043` | 6 | develop returns a mating move without a report, the node bound another move. Both bounds report mate in 6 and play it |
| Node bound against develop | Screen, Empyrean I | `mates-655-row763213`, `mates-665-row684313` | 6, 6 | the same pattern |

In mates reported, both bounds lose none against develop. The node bound alone loses one, `mates-75-row903654` (screen, Classical, mate in 6), where it still returns the mating move.

**The rule for keeping the move bound** (mate iteration at most 0.75 of the node bound alone on the held-out set with both evaluators, and no more moves lost than gained against it):

| Held out, both against the node bound | Calls of the mate iteration | Moves played gained, lost | Rule |
|---|---|---|---|
| Classical, 419 positions both report | 0.468 [0.434, 0.506] | 17, 1 | PASS |
| Empyrean I, 431 positions both report | 0.465 [0.433, 0.499] | 9, 1 | PASS |

The move bound stays. The moves played that both bounds lose against the node bound alone are `mates-273`, `mates-294`, `mates-544` and `src-28-ChestUCI_23102018.epd-L32` (screen, Classical), `mates-223` and `mates-705` (screen, Empyrean I), `mates-1370` (held out, Classical) and `mates-1278` (held out, Empyrean I). `src-28` is a mate in 3 that develop does not find either, so it is not one of the "newly missed" above.

**Correction history writes of a mate value**, raw count and its share of all correction history writes of the same build, set and evaluator. No registered rule reads them.

| Set, evaluator | Develop | Node bound | Both bounds |
|---|---|---|---|
| Screen, Classical | 627,303 (6.66%) | 443,966 (6.12%) | 562,482 (7.65%) |
| Screen, Empyrean I | 607,076 (6.07%) | 434,760 (5.09%) | 549,440 (6.58%) |
| Held out, Classical | 294,089 (8.38%) | 182,345 (7.91%) | 240,198 (10.18%) |
| Held out, Empyrean I | 306,806 (7.50%) | 190,349 (6.77%) | 234,540 (7.93%) |

As on `22735a51`, the raw counts with both bounds are below develop's on every set and the shares are above them.

**Every registered rule, on a417664c.**

| Rule | Result | Evidence |
|---|---|---|
| C1. Key off gives develop's lines | PASS, 71 of 71 with each evaluator | local run, "Repeated here" |
| C2. Key on: every position without a mate score in a window is identical | PASS, 56 of 56 and 49 of 49 | local run, "Repeated here" |
| C3. All suites pass with no assertion changed | NOT MET as written. The suites pass and no assertion was removed, but the pinned key list, the metric of `MateTtRepetitionRegressionTest` (on its own branch) and the way six tests of `UnprovenMateScoreTest` run had to change. What the interrupted driver asserts for the configured search is under "Interrupted verification" | "Tests on this branch" |
| C4. No illegal or wrong line | PASS on all four sets | lab run |
| C4. No mate shorter than the true distance | PASS, the two below the file are confirmed by Stockfish 17.1 | lab run |
| C4. No mate in 3 or less newly missed, more gained than lost | PASS on all four sets, in moves played and in mates reported | lab run |
| C4. Longer mates per mate found not above develop's rate | **NOT MET on all four sets** | lab run |
| C5. Each mutant fails a test | PASS, 22 of 22 | local run |
| C6. No allocation in the search | PASS by reading, not measured | as above |
| C7. Native time to depth | not run on `a417664c`. Advisory for a change of the tree | |
| Move bound keep rule, held out | PASS with both evaluators | lab run |

The tactical screen of `search-development.md` also asks to list a false mate report, a repetition or fifty-move error, a mate in 3 or less missed and a significant net loss. None showed, within the limit of the line check above.

Files are in `a417664c/` of the data folder: `screen.tsv` and `heldout.tsv` (the per position table), `summary.txt` (the printed summary), `aggregate.py`, `build.sh`, `run.sh` and `SHA256SUMS`. The other scripts of the run, `instrument.py`, `measure.py`, `patch.py` and `shorter.py`, are identical to those of the parent folder. The log of the run expires, these files are the record of it.

### What does not carry over

- The known-mate tables, the searches after the first mate, the named positions, `go mate`, the leaf extension arm and the correction history counts on the mate sets are of `22735a51`. Run 52239365890 repeated the known mates and their write counts only.
- **The native time to depth does not carry over.** It compared `b407dd30` with `22735a51`. Reference and tree are both different now. It is advisory for this change in any case.
- The CI runs above are of the old branch. The merged branch has had no CI run yet.
- The review by Gemini Helium was of `b407dd30`. The merged code has had no independent review and is pending external independent verification (Gemini Helium).

### Classification

The owner decided on 2026-12-28 that this is a search improvement that needs competitive qualification: the matches of `search-development.md`, each approved by the owner, before any merge. The unmet longer mate criterion is preserved. The reasons for the class:

- No violation of a rule of chess, of a reported score or line, of the protocol or of a stated contract has been reproduced on develop that this change repairs. The exactness tests pass with and without the bounds.
- The rule of `strength-testing-policy.md` for a correction asks for such a reproduction and a test that fails without the change. It lists a pruning condition among improvements, and says that in doubt a change is an improvement.
- The tree changes in positions whose printed lines hold no mate score: on `a417664c` 8 of 71 with Classical and 15 of 71 with Empyrean I differ, none of them printing a mate.
- Mate counts and node counts do not show strength at equal time. No match was played.

### Before a match

This list was written for `a417664c`. The section on develop `da1ae749` below meets it.

Whether a match may start while the longer mate clause is unmet, and each match itself, are the owner's decisions. No match is registered here.

The test changes of #605 and of `test/mate-tt-ordering-metric` (#610) are separate and merge first. A registration then needs:

- **The reference is develop at the launch of the match.** The candidate is carried onto that commit.
- **New jars**, one of that develop and one of the candidate on it, with their SHA-256. No jar of #598, of the lab run or of the native time to depth run stands in for them.
- **The checks of `search-development.md` for that pair**: key off gives develop's lines, the suites pass, and the cost is reported (time and nodes on the bench positions, time per node, memory, allocation). On `a417664c` only node and call counts of the cost were measured. If develop's engine code has changed since `a417664c`, the tactical screen is repeated too.
- **Two matches, in this order.** First Empyrean I on both sides with the vector module, SPRT [0, 10], alpha = beta = 0.05, at most 8,000 games. Then, only if the first accepts H1, Classical with [-10, 0], at most 8,000 games. Both at 5+0.05, one thread, Hash 16, six games at once, paired openings, on native Windows or the qualified WSL2 setup, one match at a time, each with its own seed that was never used and the launch note of `strength-testing-policy.md`.

## On develop `da1ae749` (2026-12-29)

Develop now has continuation history (#602), which searches another tree, the long game history (#597), the ordered root fallback (#608), the fail high answer (#609) and the two test branches this one waited for (#605, #610). No engine file conflicted, and neither bound was altered. The counts below were made on `7b347c2b` against the merge `d9600555`, on GitHub Actions while the development host played another match. Every search in them is cut by a call count or a depth with one thread. What came to develop after `7b347c2b` acts only on a search that the clock or a stop cuts, so it leaves these searches as they are. To confirm that, the set was run a second time on the builds of the two matches, develop `da1ae749` and this branch with it merged. The table of all 1,570 positions with both evaluators is the same file to the byte (SHA-256 `15c8f1547ef79fb4a72fd9c2ac3bcad1d8dc4c739b12816df3d49830438376db`), and the parity report, the checker's report and both fault matrices are the same as well. Outputs are in [7b347c2b/](2026-12-28-mate-distance-bounds-data/7b347c2b), the second run's identities in [da1ae749/](2026-12-28-mate-distance-bounds-data/da1ae749).

**Suites on this branch with develop `da1ae749`:** engine-core 1,170 tests (6 skipped), engine-uci 213 (9 skipped), chess-engine-api 46 and engine-tuner 210 (1 skipped), no failure. Before that two tests of `FailHighAnswerTest` failed, because the bounds change trees that hold a mate score and two recorded cuts of #609 had moved. The same positions and moves show the two cases at 7,860 nodes (before 10,000) and 2,440 (before 2,928). They were found with the root logger on the bounds without #609, and the eight planted faults of #609 are still caught. No assertion was changed.

### The exception for longer mates

**The registered clause is not met on any of the four sets, and stays recorded as failed.** The owner allows the matches under an exception that holds only while fresh evidence supports its reason: the higher share comes from newly found mates and not from solved positions that became worse. On this develop it does: with the bounds there are 11, 7, 9 and 10 more longer reports in the order of the table, and the newly found mates bring 10, 7, 11 and 11. On the positions that both builds solve, one set (screen, Classical) has one more longer report with the bounds, 16 against 15, and the others have as many or fewer.

| Set, evaluator | Longer than the file: develop | Both bounds | On the mates both report: develop | Both bounds | Only longer with the bounds / only longer on develop | Newly found: longer |
|---|---|---|---|---|---|---|
| Screen, Classical | 15 of 734 (2.04 percent) | 26 of 928 (2.80) | 15 of 734 | 16 | 2 / 1 | 10 of 194 |
| Screen, Empyrean I | 15 of 769 (1.95) | 22 of 925 (2.38) | 15 of 768 | 15 | 1 / 1 | 7 of 157 |
| Held out, Classical | 14 of 338 (4.14) | 23 of 457 (5.03) | 14 of 338 | 12 | 1 / 3 | 11 of 119 |
| Held out, Empyrean I | 16 of 369 (4.34) | 26 of 451 (5.76) | 16 of 369 | 15 | 0 / 1 | 11 of 82 |

Of 37 more longer reports in the four sets together, 39 are newly found mates, and the positions that both builds solve give 2 fewer. Four of those positions became longer and six became shorter. No mate in 3 or less is newly missed. This describes where the longer reports are. It does not turn the failed clause into a pass, and a match won under the exception does not either.

### Known mates

`go nodes 1000000`, Hash 64, one thread, a new game before each position, 1,050 known mates in the screen and 500 held out. "Plays" is defined as above.

| Set, evaluator | Moves played, develop to both | Gained, lost | Mates reported, develop to both | Gained, lost | Calls of the mate iteration, both over develop |
|---|---|---|---|---|---|
| Screen, Classical | 840 to 929 | 89, 0 | 734 to 928 | 194, 0 | 0.090 [0.081, 0.102] |
| Screen, Empyrean I | 858 to 926 | 68, 0 | 769 to 925 | 157, 1 | 0.118 [0.106, 0.131] |
| Held out, Classical | 405 to 457 | 52, 0 | 338 to 457 | 119, 0 | 0.090 [0.076, 0.106] |
| Held out, Empyrean I | 412 to 451 | 39, 0 | 369 to 451 | 82, 0 | 0.107 [0.092, 0.124] |

The one mate no longer reported is `mates-703-row1099740` (mate in 6, Empyrean I). The mating move is still played.

| Registered rule | Result on `7b347c2b` |
|---|---|
| Key off gives develop's lines | PASS, 71 of 71 positions with each evaluator, bench31 at depth 13 included |
| Positions without a mate window identical with the key on | PASS, 54 of 54 (Classical) and 49 of 49 (Empyrean I). No position that differs prints a mate score |
| No illegal or wrong line | PASS |
| No mate shorter than the true distance | PASS. `mates-1184-row404504` is reported in 3 and the file says 4. Stockfish 17.1 gives mate in 3 in the same run |
| No mate in 3 or less newly missed, more gained than lost | PASS on all four sets, in moves played and in mates reported |
| Longer mates per mate found not above develop's rate | **NOT MET on all four sets**, see above |
| Move bound keep rule, held out | PASS, 0.461 and 0.471 of the node bound's calls against a limit of 0.75, moves gained and lost 15 and 1, 10 and 1 |
| Each mutant of the rule fails a test | PASS, 22 of 22, and none of the 68 tests fails without a fault |
| All suites pass with no assertion changed | NOT MET as written, as before: six tests of `UnprovenMateScoreTest` differ from develop, which the owner accepted for this branch. The suites pass |

**The checker of #613, reported beside these rules and not in their place.** `tools/mate_moves.py` on the 1,070 positions of the screen gives no blocking finding (exit status 0) and no false mate report of either build. The shortest mating move is selected in 893 positions by develop and 965 with the bounds (Classical, 78 gained and 6 lost of 1,008 resolved), and in 908 and 963 (Empyrean I, 56 gained and 1 lost of 1,009). A longer forced mating move is selected in 71 and 26, and in 68 and 29. Moves that lose the win are 3 for either build with each evaluator. The judge was Stockfish 17.1.

### Interruption tests and planted faults

`interrupt_mutants.py` with develop `7b347c2b` gives the matrix of `a417664c` again. Of 38 faults planted around the abort, develop's test fails on 17, the cases as configured together on 30 and the case with the bounds off on 29. Every fault that develop's test or the bounds off case reports is reported by the cases as configured. The same eight faults pass everything, for the reasons given above. The counts of stops in the tests are floors and were not changed.

**Not exercised:** these tests start the node search directly, and the continuation tables of #602 are only in use inside a full search. So no test looks at them after an abort. By reading, an aborted node returns before any reward or penalty is written, for the continuation tables as for the quiet history.

### Cost

| Measure | Classical | Empyrean I |
|---|---|---|
| Nodes of the bench, 31 positions at depth 13 | 4,119,334 to 4,081,595 (0.991) | 4,010,286 to 4,359,274 (1.087) |
| Calls to a fixed depth, 71 positions, geometric mean over develop | 0.959 | 0.904 |
| Correction history writes on those positions, all and of a mate value | 5,369,935 to 5,330,959, 33,210 to 26,356 | 5,431,128 to 5,397,956, 46,693 to 30,658 |
| Native time to depth 13 over develop, bench positions, median of 7 rounds | 1.002 (0.970 to 1.024) | **1.100 (1.059 to 1.139)** |
| Nodes per second over develop in the same runs | 0.990 | 0.991 |

**With Empyrean I the native time to depth is above the limit of 1.05 of the gate.** The gate binds changes that keep the tree, and for a change of the tree it is advisory, so this stops nothing and is reported as it is. The cause is the tree: 8.7 percent more nodes on the bench at nearly the same speed per node. Nearly all of it is one position. In the counts of the parity run 6 of the 31 bench positions change with Empyrean I, and `bench31-29` alone goes from 978 thousand to 3.5 million calls, 2.56 of the 2.72 million more. Over all 71 positions of that run the calls fall by 14 percent in total with Empyrean I and by 5 percent with Classical, where a few other positions get much cheaper. So the bench total says little about the usual cost in either direction. Whether the change pays at equal time is what the matches measure. Develop against itself gave 0.995 and 0.997 in the same session. The session used the bounds on top of develop `ea35fde3` with the fail high answer (#609), which leaves a search to a fixed depth as it is.

No object is allocated in the search. That is from reading the code and was not measured.

### Where the bounds meet continuation history

Read from the code. The move bound skips a move at the head of the loop, before the move is counted as a quiet, made or added to the quiets that were tried. So a skipped move is neither penalised in the quiet history nor in the continuation tables. Rewards go to the move that causes a beta cut, which has been searched. The window that the node bound narrows is not read by the move ordering. #608 acts at the root of a search that completed nothing, where no window holds a mate score. #609 acts at the root, on a cut by the clock, and plays no fail high whose score is a mate score. So a value that the bounds take from a mate window cannot become its answer.

### Registration of the two matches

The owner approved both matches on 2026-12-29, the second only after the first has accepted H1 in a valid run, and the merge only if both are valid and accept.

| Item | Gain test | Check with Classical |
|---|---|---|
| Question | Is the change stronger with Empyrean I? | Is a loss of 10 Elo with Classical rejected? |
| Evaluator, both sides | `EvalType=NNUE`, `StrictNnue=true`, `empyrean-1.nnue`, `vex-own-1`, vector module | `EvalType=Classical` |
| Bounds, alpha = beta = 0.05 | [0, 10] | [-10, 0] |
| Maximum | 8,000 games | 8,000 games |
| Seed | 20261252 | 20261253 |
| Order | first | only after H1 in a valid gain test. `launch.ps1` refuses without that verdict |

| Item, equal for both | Value |
|---|---|
| NEW / OLD | `mate-distance.jar`, this branch with develop `da1ae749` merged / `develop.jar`, develop `da1ae749`. A positive Elo means that the change is stronger |
| Setting | 5+0.05, one thread, Hash 16, concurrency 6, native Windows, cutechess-cli 1.5.1 through `tools/sprt.ps1` with strict inputs |
| Adjudication | `-resign movecount=5 score=400 twosided=true` and `-draw movenumber=40 movecount=8 score=10`, as in the matches of #588 and #602 |
| Openings | `noob_3moves.epd`, `plies=4`, random order, each opening played with both colours |
| Host | exclusive reservation, no other match, the quiet host check, at least 8,192 MiB free at the start, pressure and memory recorded |
| H1 | the log likelihood ratio reaches the upper bound in a valid run. In the gain test it shows a gain and not its size. In the check it rejects a loss of 10 in favour of none and is no gain |
| H0, or the maximum without a boundary | not accepted. An inconclusive result is no acceptance |
| Void | the runner fails, a hash or an argument differs from the prepared record, or more than 5 percent of the host samples are disturbed. No game of a void run is counted |
| Held | a crash, stall or illegal move of either side, or more than 10 games lost on time. It comes before the void rule. No verdict is read until the cause is known |
| Stop | at the first crash, stall or illegal move, above 10 games lost on time, or 8 hours after the start. The approved session ends at 10:26 AM IST on 2026-12-29, and a match that is still running is stopped at 10:10 AM. It is then incomplete, whatever its score, and no verdict is read. It is not resumed: the project has no approved way to continue an ordinary SPRT, and the segmented form is approved for the bounds [0, 5] only. It can only be played again from the first game, with the owner's word |

| Identity | SHA-256 |
|---|---|
| NEW | `d5fe59623873139c053d4516735db497afe1626e1ee7a507e01f05e6cf4f802d` |
| OLD | `d53b03359bdeb89c2b17da3cdc72bfa190f88b99236a798ef477a65473b350d0` |
| `empyrean-1.nnue` | `490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748` |
| `noob_3moves.epd` | `2011193b4854e9a8cfdc05312ca2dbaffa6ceae3abbdee20e2ead2a18a603347` |
| `cutechess-cli.exe` 1.5.1 | `8889f9582dc688c567704cf083f6025baf77f791cde903698c70b3420caf5d7e` |

**Expected length of the gain test.** Wald's approximation, with the 45 percent of draws of the recent matches with Empyrean I, gives about 3,500 games at a true 0 Elo, 5,800 at +5 and 3,500 at +10, at about 1,500 games an hour. The check has the same lengths at -10, -5 and 0.

**Seeds.** Both were searched on 2026-12-29 in the history of every ref and in every match folder of the host, and neither was found. A seed that has been played was found by the same search.

**Scripts.** They are in [da1ae749/](2026-12-28-mate-distance-bounds-data/da1ae749). `run_match.sh` reserves the host, checks it and records its load. `watch_match.sh` runs beside the match and carries out the stops of the table. `judge_sprt.sh` applies the table after the end. It was tried on the two finished matches of #602, whose result is known, and on copies of their logs with a stop, a crash line and an accepted H0.

```bash
# QUIET_HOST, VEX_LOCK, VEX_PWSH, JAVA (the JDK folder) and CUTECHESS are set
bash run_match.sh gain            # then the same with classical, only after an accepted gain test
bash watch_match.sh "$PWD" gain
bash judge_sprt.sh gain
```

### Result of the gain test (2026-12-29)

**H0 accepted, in a valid run: a gain of 10 Elo with Empyrean I is not supported.** The change is not accepted. It ran once, as registered, from 5:37 to 9:58 AM IST.

| Item | Value |
|---|---|
| Games | 6,712 counted, of at most 8,000. NEW won 1,944, lost 1,907 and drew 2,861 |
| Log likelihood ratio | -2.99, lower bound -2.94 |
| Estimate | score 0.50276, +1.97 Elo, standard error 3.15 from 3,355 complete pairs, 95 percent interval -4.2 to +8.1. A sequential test stops on its data, so the size is not an unbiased estimate |
| By colour | 0.5100 with White, 0.4955 with Black |
| Pairs that scored 0, 0.5, 1, 1.5 and 2 points | 261, 780, 1,238, 812, 264 |
| Validity | runner exit 0, `COMPLETE_BOUNDARY`, 0 of 484 host samples disturbed, no game lost on time by either side, no crash, stall or illegal move. Five games were in flight at the boundary and are not counted, and two finished games have no partner because of that |
| Memory | 9,227 MiB free at the start, 3,255 MiB at the lowest. No swapping in the virtual machine and no time loss |
| Recount | a second count of the PGN, with code that shares nothing with the match tools, gives the same wins, losses and draws |

**How to read it.** By the protocol an H0 at [0, 10] does not show harm, and a small real gain can end here. The interval includes zero and gains of up to about 8 Elo. The change finds more known mates with far fewer calls, and with Empyrean I at 5+0.05 that did not turn into the gain it was tested for. Why is not known. That most games are adjudicated or decided before a mate is near is a possible reason and was not examined.

**The check with Classical was not played,** because it needed an accepted gain test. Nothing is known about the strength of the change with Classical. The longer mate clause stays failed.

`match.pgn` has SHA-256 `4f063497e4496eb3eebc5281f8fd300e46f84421ffccce1b0abc027a0ac2364f`, `match.log` `b61ba7225843448777967ab36bd78febca5b27c40c04e541740cb09352e4884c`. They are kept in the run folder on the match host and in the second drive backup. The printed verdict and the host judgement are beside the launcher in [da1ae749/gain](2026-12-28-mate-distance-bounds-data/da1ae749/gain).

### Independent review (2026-12-29)

Gemini Helium at high effort reviewed the merged code, the interruption tests with their faults, the measurements and this registration, read only. It counted the tables again from the raw files and ran no engine. Nothing was blocking. It confirmed the code point by point, the counts of the exception and the explanations of the eight unseen faults.

| Finding | Disposition |
|---|---|
| Material. The exception's reason was stated for every set, and on one (screen, Classical) the positions both builds solve have 16 longer reports against 15 | Corrected. The excess per set and the one position are stated |
| Material. The launchers do not check the host, the memory, the stops or the order of the matches | The first three are in `run_match.sh` and `watch_match.sh`, which the reviewer did not have. The Classical launcher now refuses without an accepted gain test |
| Material. No raw file for the native times and the bench nodes with Empyrean I | Added (`native-classical.json`, `native-empyrean.json`) |
| Minor. The opening paragraphs still said that no match is registered | Corrected |
| Minor. A wrong switch name in a log entry, and no entry for this develop | Corrected and added |
| Minor. The ledger row leaves out the cost with Empyrean I | Added |
| Minor. `mate_moves.txt` is missing from the checksums | Added |
| Minor. The interruption tests do not look at the continuation tables of #602 | Stated under "Not exercised" |
| Minor. The launchers do not check `JAVA`, `plies=4` was not in the registration, and with Classical the files are not hashed again after the match | `plies=4` is added. The Java path is read in the prepared arguments. The jars are hashed by hand after the Classical match |
