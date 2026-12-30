# Bare-king fix, retained table and the rook ending: implementation plan

> **Status: revision 2, approved by the owner on 2026-12-30** with five amendments and an addendum on evaluation, all of them worked in below. The owner allowed work to go on without another round when the amendments stay in scope, and they do. Execution uses superpowers:executing-plans, one task after the other. Steps are ticked here.

**Goal:** restore the mate with two bishops in a draft PR. Find out whether a better correction exists for the weakness behind it. Find out whether evaluation, search or both explain the rook-bishop failure.

**Starts from:** [the diagnosis of 2026-12-30](https://github.com/coeusyk/chess-engine/blob/docs/release-readiness-v0.10.0/docs/engineering/investigations/2026-12-30-endgame-regression-diagnosis.md).

**Not part of this:** a merge, a release, an exception, a qualification run, a match, any timing, evaluator tuning, network training, a production table change, a general redesign of the table, and any change to an acceptance criterion. The candidate `80d662dc` and the registration `e7f3d45e` stay as they are.

## Constraints

- Two logical CPUs for everything together, pinned, lowest priority, no GPU.
- Every search has a node limit, 2,000,000 a move unless a step says otherwise. The load of the host then changes no result.
- **Eight hours of experiments are a hard ceiling.** Tasks 1 to 3 may use five of them. Two and a half are reserved for task 4 whatever happens before it, and half an hour for checks after the review.
- Diagnostic code lives in the worktree `chess-engine-wt-tt` on `80d662dc` and is never merged. A patch of it is kept.
- Every configuration keeps its raw games and searches, also when it leads nowhere.
- Nothing is chosen or tuned on a corpus position. The four failing positions are searched at the end and only reported.

## Words used for evidence

- **Demonstrated:** a targeted intervention inside the tree changes the outcome, and a matched control does not.
- **Supported:** the change follows from switching a property off, on positions that did not suggest it.
- **Observed:** seen once, or on the data that suggested it.
- **No difference shown** is never written as "equal". Equality needs an interval inside a margin that was set before.

## What earlier studies say about evaluation and search

| Study | Finding | Use here |
|---|---|---|
| [Strength direction, 2026-12-17](../../engineering/investigations/2026-12-17-playing-strength-direction.md) | the same search with a better network gains 446 Elo | general positions, and Empyrean I has taken much of it. No evidence about endings with five men |
| Search efficiency gap, 2026-12-29, tag `archive/search-efficiency-gap-20261229` | against Stockfish the evaluator costs 12 to 13 thousandths of a point a move, the search 7 | match positions with an engine as judge. The same limit |
| [Endgame census, 2026-12-29](../../engineering/investigations/2026-12-29-endgame-error-census.md) | in lost draws Classical scores the losing and a holding move within 12 cp in 48 percent of the cases. An "evaluation" label from static correlation was tested and rejected | applies directly. Static correlation alone may not decide the question |
| [Mop-up reuse, 2026-12-18](../../engineering/investigations/2026-12-18-empyrean-1-mop-up-reuse.md) | in KBBK Classical rises by 24 cp for each step of the king towards the edge | applies. It measured the edge and not the distance to mate |
| [Retained state, 2026-12-15](../../engineering/investigations/2026-12-15-retained-state-endgames.md) | table scores help to keep wins and hurt the defence of draws, the two cancel | applies. It counted outcomes and not speed |

They make evaluation a serious candidate for the rook ending and settle nothing there.

## State when this revision was approved

- The fix and its test are written and pass, and so do engine-core (1,243 tests) and engine-uci (239). Nothing was committed.
- One first batch of task 2 was stopped unfinished, and its partial file was deleted unread.
- A pilot on seed 1 set the margins below: 30 KQK and 30 KRK starts, with the fix and with the table emptied as well (4 minutes).

## Task 1: the bare-king fix, draft PR

A search whose root has a bare king and no pawns uses neither late quiet pruning on the static value nor the continuation history. The root decides once, because such an ending never leaves its class.

**Files:** `Searcher.java` (field `bareKingRoot`) and the new `BareKingRootTest.java`, both in `engine-core/.../core/search`.

| Test | What it pins |
|---|---|
| `aBareKingRootSearchesAsIfBothFeaturesWereOff` | four roots, both colours and both sides to move: nodes, score and move as with both switches off |
| `everyOtherRootUsesBoth` | a pawn or a defending piece on the board: both features act. A lone pawn against a king counts as ordinary, because it can still promote |
| `theDecisionIsTakenAnewForEverySearch` | ordinary, bare, ordinary: the table of the feature is untouched in between and used again |
| `aBareKingRootUsesWhatAnOrdinarySearchLeftBehind` (new) | an ordinary search fills the shared transposition table and the quiet history. The bare-king search after it equals one with both switches off that starts from the same state |

- [x] Tests seen to fail, change made, suites pass
- [x] The two added cases. Without the change 6 of the 11 cases of the class fail, one of the two retained-state cases among them. With it all 11 pass
- [x] KBBK seeds 1 (40 starts) and 2 (80): move, score and depth of every search equal v0.9.0. 120 of 120 games, 2,427 searches
- [x] Transitions: 40 won starts of two bishops against king and pawn, seed 1. Up to the first bare-king root every search equals the candidate (354 of 354). 24 games reach that root, with 271 searches from there on. All 40 games are won by v0.9.0, the candidate and the fix, in 34.1, 30.1 and 30.2 plies. Fix minus candidate: +0.1 plies, interval 3.3 each way
- [x] Outside the class, beyond the bench (800 of 800 searches equal, bench equal; 100 bare-king searches from an empty table equal v0.9.0): 200 ordinary positions from an empty table and 10 sequences of 20 moves with the table kept, both evaluators, 500,000 nodes: move, score, depth and node count equal the candidate. Bench 4,119,334 and 4,010,286
- [ ] Draft PR assigned to the owner. It names the native time to depth and the qualification as not done

## Task 2: why a kept table slows bare-king endings

**2a, which property.** KBBK seed 1, 40 starts, on the candidate. One configuration changes one property of entries written by earlier searches:

| Group | Configurations |
|---|---|
| Control and reference | nothing switched, which has to repeat the candidate's games. Table emptied before each search |
| Scores or moves | no old score. No old move. No old move at the root only |
| Bounds | no exact score. No lower bound. No upper bound |
| Depth | no old score from deeper than asked for. None from the same depth |
| Place | none within two plies of the root. None from three plies on |
| Age and replacement | none older than one search. The running search always replaces old entries |
| Repetition | none for a position that already occurred in the game |
| Quiet history | cleared, table kept |

The fifty-move clock needs no run: the distance lost for each move is compared between clocks 0 to 30, 31 to 60 and above. One follow-up of at most four configurations is allowed when two explanations remain.

**2b, does the evaluation reward progress?** The static score of 2,000 random KBBK positions against the exact distance to mate, which the mop-up study did not measure. Then the same games with an evaluator that adds 2 cp for each ply nearer to mate, from the tables, with the table kept and emptied. The four cells answer the question: when the penalty of the kept table falls below a quarter with that evaluator, the weakness needs a flat evaluation. When at least half stays, it belongs to the table by itself. In between, both. The change of the mop-up size (41.5 plies, one win lost) is on record and is not repeated.

**2c, targeted evidence.** From the games: up to 60 positions where the kept table chose a move that loses distance and an empty table chose a better one. The state before that search is rebuilt by repeating the game. The blamed class of entries is then ignored in one subtree only, once below the better move and once, as the control, below another move of the same rank. The mechanism counts as demonstrated when the first arm restores the better move clearly more often than the second (McNemar, p below 0.01).

**Leading hypothesis:** a deep old score says that the win is there and hides how soon it comes, so early iterations stop preferring the quickest progress.

- [x] 2a, 2b, 2c run. Results on seed 1, 40 starts, candidate 47.8 plies. The four cheapest of the 18 configurations (no old score from three plies on, none older than one search, no old root move, quiet history cleared) were still running at the freeze and cannot change the choice.

| Old entries of the table | Plies | Against the candidate |
|---|---:|---|
| emptied before each search | 33.0 | -14.7 |
| **no score from a deeper search than asked for** | **33.2** | **-14.5, p 0.0002** |
| no score at all, moves kept | 34.4 | -13.3 |
| no exact score | 39.5 | -8.2, p 0.04 |
| no upper bound | 43.1 | -4.6, p 0.27 |
| none for a position that already occurred | 43.8 | -4.0, p 0.36 |
| always replaced by the running search | 43.4, one win lost | -4.9, p 0.31 |
| no old move | 45.4, one win lost | -1.1, p 0.82 |
| no lower bound | 46.1 | -1.6, p 0.71 |
| none within two plies of the root | 49.4 | +1.6, p 0.73 |
| no score from exactly the depth asked for (matched control) | 50.1, one win lost | +2.4, p 0.59 |

- **Fifty-move clock:** the distance lost for each move is already double while the clock is at 30 or below (1.14 against 0.54 plies with an emptied table). The clock is no part of the cause.
- **2b, evaluation:** Classical's static score follows the nearness of mate (rank correlation 0.71 over 2,000 positions, 0.10 to 0.54 within bands of distance), and its best static move is a fastest move in 130 of 300 positions against 43 by chance. With the evaluator that rewards exact progress the kept table still costs 12.5 plies (43.6 against 31.1), 85 percent of the 14.7 without it. By the rule above the weakness belongs to the table. Better progress knowledge alone does not remove it.
- **2c, inside the tree:** the rule below the better move only restores that move in 9 of 60 positions, and below a control move in 14 (McNemar p 0.33). **The local mechanism is not demonstrated.** Added after that result: the rule in the whole tree of that one search, against the matched control rule. The move restored in 15 positions against 8 where only one of the two did it (p 0.21), and the distance left is 0.63 plies shorter (two standard errors: 0.43).
- **Reading:** that deep old scores slow the mate is supported by the ablation, its control and the one-search test. How they do it inside the tree is not established. The leading hypothesis in its local form, one good move hidden by the scores below it, failed its test.
- Follow-up used: the rule together with the fix on KBBK (32.5 plies, longest 43). The rule alone on the pilot sets: KQK 17.7 against 18.3 with the fix, KRK 24.5 against 25.5

## Task 3: held-out comparison

**Before any held-out game** the table "Frozen configurations" below is filled in and committed, with jar hashes and exact flags. It names **one primary alternative**. Only the primary can replace the fix, so no correction for several comparisons is needed. One more variant, the primary together with the fix or without it, may be run and is described only. Nothing is added or changed after the first held-out game.

**References:** v0.9.0, the frozen candidate, the fix, the candidate with an emptied table.

| Set, seed 101, never used | Starts | Measure | Expected precision |
|---|---|---|---|
| KBBK | 160 | plies, with 101 for a win that is not converted. Games above 60 plies | 95 percent interval of about 2.5 plies each way (standard deviation 15.9 in earlier pairs) |
| KBNK | 40 | wins, closest distance to mate reached | 1.8 plies (5.9) |
| KQK, KRK | 60 each | plies as above | 1.3 and 1.1 plies (5.2 and 4.3) |

**Rule.** The primary replaces the fix only when all of this holds. All intervals are two-sided at 95 percent for the paired mean difference, primary minus fix.

1. **Better on KBBK, by an amount that matters.** The mean is at least 4 plies lower, the whole interval lies below minus 2 plies, and at most half as many games as with the fix take more than 60 plies. One full move is 2 plies. The reason for the correction is the distance to the fifty-move limit, so the long games decide whether a second rule in the search is worth having. The fix equals v0.9.0 here by task 1, so this covers both.
2. **No win lost.** On every set the primary keeps every win that the fix keeps. On KBNK it wins no fewer.
3. **Not worse elsewhere.** The upper end of the interval is below plus 2 plies on KQK and on KRK, and below plus 4 plies of closest distance on KBNK. One move cannot endanger a queen or rook mate, which take at most 20 and 32 plies. KBNK is far from any win, so two moves are allowed.
4. **Explained** by task 2, at least as supported.
5. **Contained.** It acts at bare-king roots only. From an empty table the primary equals its own baseline: the frozen candidate when it stands alone, and the fix when it is combined with it. Shown on 100 bare-king and 100 ordinary positions for move, score, depth and node count, and on the bench.

Anything inconclusive leaves the fix in place. A rule that would act on all positions is recorded as a lead for search development and is not recommended here.

- [x] Frozen configurations committed
- [ ] Sets run, rule applied
- [ ] If the primary passes: its implementation and test seams are written into this plan and **presented to the owner before the production fix changes**

### Frozen configurations

Frozen on 2026-12-30 before the first held-out game. Nothing below changes afterwards.

| Role | Build | Flags |
|---|---|---|
| v0.9.0 (first 40 KBBK starts, to confirm that the fix equals it) | `old.jar` edd825ba78274706 | none |
| candidate | `new.jar` 11f10351c983d075 | none |
| the fix | `fix.jar` 948e0a006961f508 | none |
| candidate with an emptied table | `tt3.jar` b55524596fc15a1f | `-Ddiag.bare=true -Ddiag.old=clear` |
| **primary alternative** | `tt3.jar` | `-Ddiag.bare=true -Ddiag.old=deeper` |
| variant, described only | `tt3.jar` | `-Ddiag.bare=true -Ddiag.old=deeper -Ddiag.fix=true` |

`tt3.jar` is the candidate with the diagnostic patch 0457716fb8d4f7e9. The judge is `decide.py` 80fc92c6ff9819f5, the runner `task3.sh` 4f72edb02c2600d5.

**The primary alternative.** At a root with a bare king and no pawns, the score of an entry from an earlier search is not used when that entry was searched deeper than the node asks for. Its move still orders the moves. Entries of the running search are used as before, and both features of the fix stay on. It is preferred to the variant because it acts on the property that the exploration singles out and would replace the fix with one condition of the same size.

## Task 4: rook against rook and bishop

Runs whatever tasks 2 and 3 give. The registered first-move test starts a new engine, so entries of earlier searches cannot cause that failure. Entries of earlier iterations of the same search can, and in a played game both can.

**4a, experiments that tell the explanations apart,** before any large batch. 300 random drawn positions with one saving move, seed 201. Exact tables decide what is right.

| Question | Experiment |
|---|---|
| Can the evaluation tell a draw from a loss at all? | static scores of 1,000 drawn and 1,000 lost positions with the defender to move and no capture within 6 plies of best play, for both evaluators: area under the curve. The same after a search of 2,000,000 nodes for 150 and 150 |
| Evaluation, selectivity or both? | the 300 positions in a grid. Evaluator: Empyrean I, Classical, Empyrean I plus 25 cp and plus 100 cp in the direction of the exact result. Search: the candidate, and the candidate without late quiet pruning |
| Where a build fails, what do the scores say? | the saving move and the chosen move searched alone, both builds |

**How the grid is read, fixed now:**

- Late quiet pruning costs draws with the real evaluator and no longer with the corrected one: interaction.
- It costs draws with both: the selectivity is at fault by itself.
- It costs none that can be shown, and a small correction of the evaluator repairs most failures: the evaluation is the limit. Finding an exact correction helpful is no surprise, so the claim rests on the size that is needed and on the gain from ten times the nodes, which 4b gives for comparison.
- Classical against Empyrean I is a real substitution without any oracle and is reported next to it.

**4b, size of the effect of the two features.** The disagreement between paired builds was 8 to 11 percent at 2,000,000 nodes and 5 to 7 percent at 10,000,000 and more. With 1,000 positions that allows an interval of about 1.9 points each way and finds a difference of 2.7 points with 80 percent power. With 300 positions at 20,000,000 nodes it is 2.5 to 3 points and 3.6 to 4.

- [ ] 4a run and read
- [ ] 1,000 positions, seed 201, at 2,000,000 nodes: v0.9.0, candidate, each feature off
- [ ] the first 300 at 20,000,000 nodes: v0.9.0, candidate, candidate without late quiet pruning, candidate that uses no score of a deeper entry within a search
- [ ] Observed disagreement compared with the assumption above. All differences with their intervals. A cost is claimed only when the interval excludes 0 and a second set, seed 203, repeats the sign with an interval that excludes 0. "No material cost" needs an interval inside 3 points each way

**4c, the kept table in the defence.** 40 random drawn starts, seed 202, defended for 40 moves against an attacker that keeps the draw and leaves the fewest saving moves: v0.9.0 and the candidate, table kept and emptied. Draws held, with intervals.

If 4a shows that a part cannot answer its question, the part is dropped and its time goes to the open question. That decision is written down here.

- [ ] 4c run
- [ ] A general mechanism is named only in the words defined above. A correction is described as a lead unless it is general, and none is tuned to a position

## Task 5: decision, review and record

Required whatever the result.

- [ ] The four corpus positions with the recommended correction, reported and not used for the choice
- [ ] Record `docs/engineering/investigations/2026-12-30-retained-table-and-rook-ending.md` with scripts, raw data, checksums and the diagnostic patch. Entry in `dev-entries/misc.md`
- [ ] One independent review, read-only, with `agy` and Gemini Helium at high effort, of the primary evidence, the implementation and the recommendation. Confirmed findings are fixed once
- [ ] PR updated, CI checked, worktrees and processes of the study removed
- [ ] Report: the recommended correction, the release blockers that remain, the limits of the evidence and the next decision for the owner

## Budget

| Task | Plan, hours | Limit |
|---|---:|---:|
| 1 | 0.5 | |
| 2 | 1.25 | |
| 3 | 1.75 | tasks 1 to 3 together 5 |
| 4 | 2 | 2.5 reserved |
| 5 | 0.25 | 0.5 |

Task 2 ends early when the control fails or when no property explains half of the effect of an emptied table. Task 3 is then skipped and the fix stays. Task 4 and task 5 are not touched by that.

## Execution record

- **Approved revision:** revision 2, the commit that adds this file. Approval of the owner on 2026-12-30: the investigation, the implementation and its test seams, sequential execution, the ceiling of eight hours
- **Progress and time used:** 2.5 hours by the clock up to the freeze (pilot, task 1, task 2)
- **Deviations:** the test in the whole tree of one search was added after 2c had failed. The evaluator of 2b caches its distances, which the first games were repeated with (3 of 3 equal). Task 1 needed no run of its own for v0.9.0 on the sets other than KBBK
- **Next action:** task 3, held-out games
- **Final review:** pending
