# Bounds from the mate distance

Date: 2026-12-28. Candidate for #533 and #401, draft pull request #598. Develop `22735a51`. No match was played, and nothing here is a strength or speed claim. Every number is a move, score, line or call count of one thread at a fixed depth or call limit, with a new game before each position. A call is one entry into alpha-beta or quiescence.

## Question

A study of the cost of mate search (branch `lab/c1-mate-cost`) found that once a mate score is in the window every static pruning is off, and nothing limits a line by the mate already in hand. Can two rules that follow from the rules of chess remove that cost without changing what the search concludes elsewhere?

## Rule

Both sit behind one switch, `-Dvex.off=mate_distance`, in `Searcher.alphaBeta`.

1. **Node bound.** Below the draw and ply limit returns and above the table probe, `alpha` becomes at least `-MATE_SCORE + ply` and `beta` at most `MATE_SCORE - ply - 1`. The node returns `alpha` when the two meet.
2. **Move bound.** While `alpha >= MATE_SCORE - ply - 3`, a move that gives no check is skipped before any other test. A node that fails low on such an `alpha` claims `alpha`.

**What the correction history does not learn.** With the rule on, a mate score that cuts on a mated `beta`, or that fails low on a winning `alpha`, is not written to the correction history. A closed or floored node returns its `alpha`, a value of the window and not of the position, and the nodes above pass it on in exactly these two forms. A mate score that raises `alpha` or lies below `beta` is learned as before. The one loss beside window values is a mate score that a search happens to find exactly on such an edge.

PV status is taken from the window as it arrives, so the rules that depend on it (the table cut inside the principal variation of #267, and every pruning gate) see the node as its parent did. The original alpha, against which the stored bound is decided, is taken after the node bound, so the stored bound describes the window that was searched. One consequence: a mate in one that reaches the narrowed beta is stored as a lower bound where it was stored as exact before. The value is the same, and mate scores from the table never cut a node (#287).

The two rules are two commits, so the second can be dropped.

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
| C7 | Native time to depth | not run, the host was in use |

## Results

Code measured: `adb33bc5` (both bounds) against develop. The node bound arm is the same code with the move bound and its floor cut out by `patch.py`. Actions run 52176355539. An earlier run, 52170138885, measured the candidate before the correction history rule above covered the plies above a closed or floored node; its figures are given only where that comparison says something.

The known mates come first in moves played, then in mates reported. A mate that develop does not report is often not a missed one, because develop already returns the mating move, so the count of reports overstates the gain.

### Known mates, 1,000,000 calls, Hash 64

Two sets. The screen is the 1,070 positions of the Empyrean I qualification (1,050 known mates), on which the study chose the move bound. The held-out set is 500 further mates (rows 1,000 to 1,499 of the mate file), which chose neither rule.

"Plays" means that the returned move is the first move of a mate that one of the three builds reported for that position and evaluator, which also counts a mate that an unfinished iteration supplied. "Found" means that the last completed depth reports a mate.

| Set, evaluator, build | Plays | Plays gained, lost | Found | In 3 or less | Found gained, lost | Exact, longer, shorter than the file | Truncated lines | Calls of the mate iteration over develop |
|---|---|---|---|---|---|---|---|---|
| Screen, Classical, develop | 838 | | 729 | 554 of 586 | | 708, 21, 0 | 161 | 1 |
| Screen, Classical, node bound | 917 | 79, 0 | 874 | 578 | 145, 0 | 847, 26, 1 | 162 | 0.168 [0.153, 0.186] |
| Screen, Classical, both | 933 | 96, 1 | 932 | 579 | 203, 0 | 897, 34, 1 | 162 | 0.090 [0.081, 0.101] |
| Screen, Empyrean I, develop | 861 | | 769 | 558 of 586 | | 751, 18, 0 | 187 | 1 |
| Screen, Empyrean I, node bound | 915 | 54, 0 | 880 | 578 | 111, 0 | 855, 25, 0 | 185 | 0.220 [0.201, 0.240] |
| Screen, Empyrean I, both | 933 | 72, 0 | 932 | 579 | 163, 0 | 903, 29, 0 | 187 | 0.115 [0.102, 0.128] |
| Held out, Classical, develop | 403 | | 342 | 233 of 254 | | 327, 15, 0 | 72 | 1 |
| Held out, Classical, node bound | 440 | 37, 0 | 418 | 249 | 76, 0 | 397, 20, 1 | 69 | 0.169 [0.148, 0.193] |
| Held out, Classical, both | 455 | 52, 0 | 455 | 251 | 113, 0 | 428, 25, 2 | 69 | 0.087 [0.074, 0.102] |
| Held out, Empyrean I, develop | 424 | | 373 | 242 of 254 | | 358, 15, 0 | 79 | 1 |
| Held out, Empyrean I, node bound | 448 | 25, 1 | 435 | 249 | 62, 0 | 415, 20, 0 | 80 | 0.209 [0.186, 0.236] |
| Held out, Empyrean I, both | 454 | 31, 1 | 454 | 251 | 82, 1 | 428, 26, 0 | 79 | 0.105 [0.090, 0.123] |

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

The clause fails as written. The excess comes from the mates develop does not report at all, of which 7 to 11 percent are reported longer than the file. On the same positions the two searches differ by at most two. Whether the clause should compare equal positions is for the owner, it is not changed here.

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

| Set, evaluator | Develop | Node bound | Both | Both, floored node alone kept out (earlier run) |
|---|---|---|---|---|
| Screen, Classical | 634,904 | 389,406 | 505,107 | 3,710,940 |
| Screen, Empyrean I | 581,189 | 450,863 | 562,813 | 3,180,851 |
| Held out, Classical | 295,435 | 199,407 | 235,067 | 1,796,559 |
| Held out, Empyrean I | 304,777 | 202,345 | 225,715 | 1,683,933 |
| 71 ordinary positions, Classical | 38,090 | | 26,716 | 30,946 |
| 71 ordinary positions, Empyrean I | 91,646 | | 30,452 | 34,582 |

The first form of the candidate kept only the floored node's own value out. A closed child handed its parent a mate score of the window, the parent and the plies above learned it, and on the mate sets such writes were about six times develop's. One write of a mate value moves a pawn entry to its cap of 32 centipawns. With the rule above they are below develop's on every set. The table lives for one search, and the effect of either form on a result was not measured.

### The mating-threat leaf extension off (diagnostic)

The plan asked for this arm. It was not run with the first measurement. At a leaf whose `alpha` is a winning mate the search extends one ply, which happens only in mate windows and could be a source of the cost that the bounds remove. The arm cuts that extension out of develop and out of the candidate, on the screen, the after-mate set and the named positions. It is not part of the candidate.

| Screen at 1,000,000 calls, and the calls of the two depths after the first mate | Classical | Empyrean I |
|---|---|---|
| Develop without it against develop: found | 729 to 847 | 769 to 863 |
| Longer than the file | 21 to 48 | 18 to 46 |
| Calls of the mate iteration | 0.398 [0.379, 0.419] | 0.393 [0.374, 0.413] |
| Calls after the first mate | 0.308 [0.262, 0.378] | 0.306 [0.268, 0.355] |
| Both bounds without it against both bounds: found | 932 to 965 | 932 to 965 |
| Longer than the file | 34 to 68 | 29 to 63 |
| Calls of the mate iteration | 0.809 [0.786, 0.834] | 0.794 [0.772, 0.818] |
| Calls after the first mate | 0.675 [0.573, 0.802] | 0.716 [0.610, 0.854] |
| Both bounds without it against develop without it: found | 847 to 965 | 863 to 965 |
| Calls of the mate iteration | 0.188 [0.174, 0.204] | 0.239 [0.222, 0.256] |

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

### Existing tests that changed

| Test | Change | Reason |
|---|---|---|
| `SearchSwitchesTest` | the pinned key list has sixteen keys | new key |
| `SearchSwitchEffectTest` | the new key runs on the position of the mate verification | the bounds act only where a window holds a mate score |
| `SearchSwitchExclusivityTest` | an observable for the new key | every key needs one |
| `MateTtRepetitionRegressionTest` | the ordering comparison counts interior and quiescence nodes, not interior nodes alone | the node bound cuts off at the mating move in both orders, which then have the same number of interior nodes |
| `UnprovenMateScoreTest`, three tests that drive recorded nodes | run with the mate distance bounds off, assertions unchanged | one recorded node holds the window -99991 to -99990 at ply 12, below the lowest score of that ply (-99988), so the node bound answers it with no move searched. Fewer entries also leave 49 stop points inside a verification |
| `UnprovenMateScoreTest`, `aNodeWithEveryMoveSkippedMustNotReturnAMatedAlpha` and `singularExtensionMustNotFindAStoredMateThatDoesNotExist` | run with the mate distance bounds off, assertions unchanged | both passed on this branch with the mate verification removed, so they guarded nothing: the first searches the node above, and the second search no longer stores the false entry. With the bounds off the tree is develop's, where both fail without the verification |

The plan expected `UnprovenMateScoreTest` unchanged. The recorded claim of that node (mated at ply 9, seen from ply 12) cannot arise with the node bound. The mutant that removes the verification shows that the class still guards it.

## The two unmerged selective rules (#593 and #588)

From the study, measured on develop `63c497ad` with the node bound alone, on the screen. Lost and gained mate reports against develop, without the bound and with it in both builds.

| Rule | Classical | with the bound | Empyrean I | with the bound |
|---|---|---|---|---|
| Node type reduction (#593) | 4, 32 | 18, 16 | 9, 35 | 4, 21 |
| Late quiet static pruning (#588) | 10, 9 | 18, 7 | 11, 10 | 12, 19 |

The churn of single mates stays with the bound, so it is not a matter of the cost of mate search. Part of the net gain in mates of #593 was the cost of the mate iteration: the net of the reports fell from +28 and +26 to -2 and +17. On moves played the same comparison goes from +10 to -1 with Classical and from +3 to +7 with Empyrean I, so the statement holds for Classical and not for Empyrean I.

## What it does not do

- It prunes nothing inside the mate distance. The rest of the cost of a long mate lies there. The study's arm that keeps static pruning on in mate windows finds at least as many mates and reports far more of them longer, and it is not exact.
- It does not touch quiescence, and it does not end an iteration at the first mate.
- It does not help a mate that a rule prunes away before it is seen (null move in zugzwang, reverse futility on a defender), or a won ending that is not converted.
- A `go mate` with another limit (time or nodes) on a longer mate can now end at the last depth before that limit.

## Open

- The longer-mate clause of C4.
- Strength. The tree changes wherever a window holds a mate score (11 of 16 and 14 of 20 such positions), so this is a change of the search tree under the project's rules. A match needs its own approval.
- Native time to depth (C7), and the time per call of the move bound.
- Whether the change counts as an improvement or a correction.
- Whether the mating-threat leaf extension should stay, which the diagnostic arm does not settle.

## Reproduction

The data folder `2026-12-28-mate-distance-bounds-data/` holds the printed summary, one table per set (`screen.tsv`, `heldout.tsv`), the after-mate and named positions (`after.tsv`), the scripts and `SHA256SUMS`. The scripts run from the `lab/` folder of branch `lab/mate-distance`, where a push to the branch starts the run: `build.sh` builds develop and the candidate commit, `patch.py` cuts out the move bound or the leaf extension for an arm, `instrument.py` adds the counts, `run.sh` and `measure.py` search, `aggregate.py` joins the shards and `mutants.py` runs the mutants. Raw rows are in the artifacts of run 52176355539 for 14 days. Call counts, moves and lines do not depend on the clock. The caps of the after-mate searches (90 seconds) do.
