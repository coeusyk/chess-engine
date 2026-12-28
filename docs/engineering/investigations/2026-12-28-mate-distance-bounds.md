# Bounds from the mate distance

Date: 2026-12-28. Candidate for #533 and #401, draft pull request #598. Develop `22735a51`. No match was played, and nothing here is a strength or speed claim. Apart from the native time to depth gate below, every number of Vex is a move, score, line or call count of one thread at a fixed depth or call limit, with a new game before each position. The one exception is the reference check of the three mates reported shorter than the mate file, where Stockfish 17.1 ran with 4 threads for 20 seconds. A call is one entry into alpha-beta or quiescence.

The candidate was later carried onto develop `a417664c`. Everything up to "Reproduction" was measured against `22735a51`. The section "On develop a417664c" at the end says what was repeated, what is pending and what does not carry over.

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

The clause fails as written. The excess comes from the mates develop does not report at all, of which 7 to 11 percent are reported longer than the file. On the same positions the two searches differ by at most two. Whether the clause should compare equal positions is for the owner, it is not changed here. A later count of what develop reports for those newly found mates with a larger budget is under "Longer mates: who else reports them long" below. It does not change the status of the clause.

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
| `UnprovenMateScoreTest`, `aNodeWithEveryMoveSkippedMustNotReturnAMatedAlpha` and `singularExtensionMustNotFindAStoredMateThatDoesNotExist` | run with the mate distance bounds off, assertions unchanged (the second also runs as configured on `a417664c`, see below) | both passed on this branch with the mate verification removed, so they guarded nothing: the recorded window of the first lies below the lowest score of its ply, so the node bound answers that node with no move searched, and the second search no longer stores the false entry. With the bounds off the tree is develop's, where both fail without the verification |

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

- The longer-mate clause of C4.
- Strength. The tree changes wherever a window holds a mate score (11 of 16 and 14 of 20 such positions), so this is a change of the search tree under the project's rules. A match needs its own approval.
- The time per call of the move bound on its own. The native session measured both bounds together.
- Whether the change counts as an improvement or a correction. The proposed class and its reasons are under "Classification" below, and the owner decides.
- Whether the mating-threat leaf extension should stay, which the diagnostic arm does not settle.

## Reproduction

The data folder `2026-12-28-mate-distance-bounds-data/` holds the printed summary, one table per set (`screen.tsv`, `heldout.tsv`), the after-mate and named positions (`after.tsv`), the scripts and `SHA256SUMS`. The scripts run from the `lab/` folder of branch `lab/mate-distance`, where a push to the branch starts the run: `build.sh` builds develop and the candidate commit, `patch.py` cuts out the move bound or the leaf extension for an arm, `instrument.py` adds the counts, `run.sh` and `measure.py` search, `aggregate.py` joins the shards and `mutants.py` runs the mutants. Raw rows are in the artifacts of run 52176355539 for 14 days. Call counts, moves and lines do not depend on the clock. The caps of the after-mate searches (90 seconds) do.

## On develop a417664c (2026-12-28)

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
- **Mutants.** The runner of this record with three entries added. The unchanged code fails none of 65 tests, and each of the 20 mutants fails at least one. They include the correction history guard widened to every mate value, and each of its two halves widened alone, which every targeted test passed before the row added below.

Files are in `a417664c/` of the data folder.

### Tests on this branch

| Test | State against #598 |
|---|---|
| `MateTtRepetitionRegressionTest` | the metric change is examined and merged from its own branch, `test/mate-tt-ordering-metric`, where it passes on `a417664c` and still fails with the table move dropped. On the merged code the two orders have 2 interior nodes each and 1 against 8 quiescence nodes |
| `UnprovenMateScoreTest`, the drivers of recorded nodes | run as configured, except at the one node the mate distance closes (of 265). It is named, asserted to be the only one, and searched with the bounds off with the same assertions, in `withTheVerificationOffEveryRecordedFalseClaimComesBack`, `aMatedClaimRestsOnEveryLegalMoveAndNoMoveIsSearchedTwice`, `withoutTheTwoRulesNoRecordedNodeMakesAFalseClaim` and `noMatedScoreComesFromSkippedLateQuiets`. With the bounds on, the claim of that node holds in the last two without any search |
| `UnprovenMateScoreTest`, `anInterruptedVerificationStoresNothingAndRestoresTheState` | every eighth of all 195 recorded false claims, starting at the first, as on develop. With the bounds off the threshold of 50 is asserted unchanged. The same sample is also searched as configured, with the same assertions at every stop and a count that must be above zero. See "The 49 stops" |
| `UnprovenMateScoreTest`, `aNodeWithEveryMoveSkippedMustNotReturnAMatedAlpha` | runs with the bounds off. With them on it would guard nothing |
| `UnprovenMateScoreTest`, `singularExtensionMustNotFindAStoredMateThatDoesNotExist` | runs twice, with the bounds off and as configured, with the same three table assertions. Only the first guards the verification of #495. The second fails when the floor of a fail low is changed to claim `alpha + 1` |
| `MateDistanceBoundTest` | new: a mate found inside the window is still learned by the correction history, one row for the side that mates and one for the side that is mated |
| The three tests of #588 in `UnprovenMateScoreTest` | unchanged. With the guard on the best score removed from late quiet pruning, `lateQuietsAreSearchedWhileEveryMoveBeforeThemWasMated` fails with the bounds on as it does on develop |
| `trueMatesInAMatedWindowKeepTheirScore` | not edited, #605 edits it. The class passes with that edit applied on top |

**The 49 stops.** The record above gave fewer table entries under the bounds as the reason the interrupted driver missed its threshold of 50. That was incomplete. The test takes every eighth of the recorded false claims and counts the stops that fall inside a verification. The eight possible first nodes give:

| First node | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---|---|---|---|---|---|---|---|---|
| Bounds off | 496 | 196 | 350 | 195 | 330 | 524 | 299 | 297 |
| Bounds on | 49 | 113 | 245 | 81 | 330 | 331 | 299 | 297 |

So the count belongs to the sample that starts at the first node, and the threshold of 50 is a check that this sample reaches verifications. It is not a property of the search. The assertion that a stopped search leaves no correction entry depends on the sample too. With the bounds off it fails for one node of the samples that start at the third, fourth and sixth node, and with them on at the third. Those are nodes below which the search finishes a node and learns from it before the stop.

An earlier commit of this branch (`bfd17d3c`) left the closed node, the 22nd of 195, out of the list. It was never one of the sampled nodes. Leaving it out shifts the sample after it, every eighth of the other 194 gives 113, and the driver passed for that reason alone. The full list is restored. The threshold is asserted with the bounds off, which is the tree of develop, and the run as configured claims only that some searches were stopped inside a verification (49). The offset figures come from a probe of the same loop that is not committed.

**For the owner.** `search-development.md` says that no expectation other than the two kinds of tree shape pin is changed on a candidate's branch, and that one that looks wrong is examined on its own branch. This branch changes seven tests of `UnprovenMateScoreTest` against develop: the four drivers that run the closed node with the bounds off, the interrupted driver, `aNodeWithEveryMoveSkippedMustNotReturnAMatedAlpha` and `singularExtensionMustNotFindAStoredMateThatDoesNotExist`. No assertion was removed and no threshold lowered, but the threshold of 50 is not asserted for the configured search. The changes name `Feature.MATE_DISTANCE`, which develop does not have, so a separate branch for them would have to sit on top of the candidate. The owner accepts them as part of the candidate or asks for them to be examined apart, as was done for `MateTtRepetitionRegressionTest`.

### Pending from the lab run

Branch `lab/mate-distance-a417664c` builds `a417664c`, `3d0eee60` and that code without the move bound, and searches the screen and the held-out set at 1,000,000 calls with both evaluators. The rules are the registered ones. No figure of it is recorded here yet.

| Item | On `a417664c` |
|---|---|
| Known mates: moves played and mates reported, gained and lost, exact sign tests | pending |
| No illegal or wrong line | pending |
| No mate shorter than the true distance | pending |
| No mate in 3 or less newly missed, more gained than lost | pending |
| Longer mates per mate found not above develop's rate | pending. Not met on `22735a51`, and that stays recorded whatever the new run gives |
| Move bound keep rule on the held-out set | pending |
| A mate in 3 or less newly missed, searched again at 10,000,000 calls (tactical screen) | pending, needed only if the run lists one |

### What does not carry over

- The known-mate tables, the searches after the first mate, the named positions, `go mate`, the leaf extension arm and the correction history counts on the mate sets are of `22735a51`. The lab run repeats the known mates and their write counts only.
- **The native time to depth does not carry over.** It compared `b407dd30` with `22735a51`. Reference and tree are both different now. It is advisory for this change in any case.
- The CI runs above are of the old branch. The merged branch has had no CI run yet.
- The review by Gemini Helium was of `b407dd30`. The merged code has had no independent review and is pending external independent verification (Gemini Helium).

### Classification

A search improvement that changes the tree, so it needs competitive qualification: the matches of `search-development.md`, each approved by the owner, before any merge.

- No violation of a rule of chess, of a reported score or line, of the protocol or of a stated contract has been reproduced on develop that this change repairs. The exactness tests pass with and without the bounds.
- The rule of `strength-testing-policy.md` for a correction asks for such a reproduction and a test that fails without the change. It lists a pruning condition among improvements, and says that in doubt a change is an improvement.
- The tree changes in positions whose printed lines hold no mate score: on `a417664c` 8 of 71 with Classical and 15 of 71 with Empyrean I differ, none of them printing a mate.
- Mate counts and node counts do not show strength at equal time. No match was played.
