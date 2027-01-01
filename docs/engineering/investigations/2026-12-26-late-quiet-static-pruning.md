# Late quiet pruning on the static value: gain with Empyrean I, check with Classical passed

Date: 2026-12-26. Baseline: develop `722c336a`. Candidate: `feat/late-quiet-static-pruning`. The rule was built, screened and timed at `3bf982ed` and reviewed at `154b99d1`. Later commits fix a parameter that acted with reductions off (`e4a24a47`), recapture three pins of the shape of the tree (`d1cb8ece`) and add a test of the guard against mated scores (`3db69eb3`).

**Status: accepted for develop.** The build was screened and timed, and both were done again after it took develop with #584, #589 and #590 ([section](#after-the-merge-of-develop)). The registered gain match with Empyrean I was played on 2026-12-28 and accepted H1 ([result](#result-of-the-gain-match)): 4,082 games, +9.8 Elo (1.9 to 17.7). The check with Classical accepted H1 at [-10, 0] on the same day ([result](#result-of-the-check-with-classical)): 1,650 games, no loss of 10 Elo, and no claim of a gain. Parity and the screen of known mates were repeated on the integrated source ([section](#before-the-merge)). The sections up to the registration were written before the match, and nothing in them measures playing strength.

## The rule

At a node outside the principal variation, a quiet move that late move reductions would reduce (depth 3 or more, move index 4 or more, not a killer or the table move, the node not in check, the move not checking) is skipped before it is made when

```
staticEval + 40 * max(0, depth - 1 - reduction) <= alpha
```

It is also off for a side with only pawns, with alpha at a mate or tablebase score, and while every searched move of the node has a mated score. Skipped moves count for the move index. Switch: `-Dvex.off=late_quiet_static`. The switch `lmr` turns reductions off and leaves this rule on. No reduction is taken then, so the margin covers all of `depth - 1`.

The reduced search keeps at least one ply (`reducedDepth = max(1, childDepth - reduction)`), and the margin does not: it is 0 when the reduction takes the whole depth, which at depth 3 it does for every reducible move. The code keeps this form because it is the one that was reviewed, screened and timed.

The neighbouring rules stay. Futility pruning acts at depth 1 and 2, and this rule from depth 3. Late move pruning overlaps at depth 3 only and acts whatever the static value. Internal iterative reduction, built on another branch, acts on a large part of the same nodes. Each is measured against develop, and their effects are not expected to add up.

## The margin

The form is that of the patch in the [external review of 2026-12-25](2026-12-25-external-research-review.md), section 3, with no other value tried. That review found that the margin does not change the number of saved calls: the saving is the same with 0, 40 and 400 cp per ply, and about 78 percent of the skips have no ply left. The margin does matter for what is skipped. Recomputed from the review's 14,678 audit records (Empyrean I, zero-window labels, unweighted record counts), skipped moves that the audit search finds raising alpha:

| Node depth | Without the margin | With 40 cp per ply |
|---|---|---|
| 3 to 4 | 34 of 2,744 | 34 of 2,726 |
| 5 to 7 | 14 of 4,083 | 2 of 3,602 |
| 8 and more | 10 of 4,225 | 1 of 2,846 |

The counts are small and the labels come from zero-window searches, which the review itself calls noisy.

## Why the time falls while the counted nodes hardly change

The `nodes` an engine reports are not the calls it makes. `alphaBeta` increments the node count only after the draw checks, the handoff to quiescence at depth 0, the table cut, the tablebase probe, reverse futility pruning, razoring and the null move have all failed to return. Quiescence calls are counted apart and are not in `nodes`. A child that reverse futility pruning cuts has been made on the board, reported to the evaluator, tested for check, looked up in the table, evaluated and checked for a legal move, and it is in no reported figure.

The rule skips such a move before it is made. A parent whose static value is not above alpha mostly has children whose static value is well above their beta, and reverse futility pruning would have cut them at once. So the rule mainly removes calls that were never counted. The call counts of an instrumented build whose lines are identical to the candidate's on all 71 positions show this (`calls.tsv`):

| Set | Search calls | Returns by reverse futility pruning | Reported nodes |
|---|---|---|---|
| 31 bench positions, depth 13, Classical | 23,882,976 to 20,223,026 (-15%) | 6,783,935 to 2,759,413 (-59%) | 4,393,349 to 4,465,734 (+1.6%) |
| 31 bench positions, depth 13, Empyrean I | 24,467,413 to 20,929,609 (-14%) | 7,504,375 to 3,008,321 (-60%) | 4,511,289 to 4,301,040 (-4.7%) |
| 40 middlegame positions, depth 12, Classical | 18,863,616 to 14,560,221 (-23%) | 5,574,256 to 1,950,435 (-65%) | 3,260,258 to 3,033,935 (-6.9%) |
| 40 middlegame positions, depth 12, Empyrean I | 33,935,791 to 17,472,999 (-49%) | 6,764,466 to 3,006,820 (-56%) | 4,451,825 to 4,071,725 (-8.5%) |

On the bench the fall in reverse futility returns (4.0 and 4.5 million) is larger than the net fall in calls (3.7 and 3.5 million), because the changed tree makes some other kinds of call more often. The geometric means of the per position call ratios are 0.90, 0.88, 0.77 and 0.73 in the order of the table. The middlegame figure with Empyrean I also loses 5.5 million handoffs to quiescence and 6.8 million quiescence calls, so there the saving is not only cheap cuts.

The consequence for reading other figures: nodes per second rises (1.09 with Classical and 1.11 with Empyrean I in the timed session) because there are fewer uncounted calls for each counted node. It is not faster code, and the two builds do not search the same tree. A saved call with Empyrean I also saves a network evaluation, which fits the larger time saving with that evaluator. The cost of each kind of call was not measured.

## Parity

On the build of `3bf982ed` (`parity.txt`), lines compared without their time fields:

- Key off: develop's move, score, node count and line on the 31 bench positions at depth 13, with Classical and Empyrean I.
- Key on: the lines of a build of the review's patch on those 31 positions and on 40 middlegame positions at depth 12, with both evaluators. The same 71 lines as the instrumented prototype used for the call counts.

The final commit, with its parameter fix, gives the screened build's lines on all 71 positions and develop's lines on the 31 with the key off, with both evaluators (`parity-final.txt`). The screen and the timing therefore hold for it.

## Screen

1,070 positions with 1,050 known mates at 1,000,000 nodes, one thread, Hash 64 (`screen-summary.txt`, changed positions in `screen-changed-mates.tsv`). The develop side is the run made for the internal iterative reduction screen with the same jar.

| | Classical | Empyrean I |
|---|---|---|
| Known mates found, develop and rule | 730 and 729 | 771 and 771 |
| Lost and gained, exact paired sign test | 10 and 9, p = 1.0 | 11 and 11, p = 1.0 |
| Mates in 3 or less found, of 586 | 554 and 552 | 559 and 559 |
| Mate lines that reach the mate, develop and rule | 574 and 574 | 589 and 589 |
| Mate lines cut short | 162 and 161 | 188 and 188 |
| Illegal moves, errors | none | none |

One claim is shorter than the known mate, `mates-670` (4 against 5) with Classical, and develop makes the same claim. It is the defect of #495 and not caused by this rule.

The two mates in 3 that the rule newly misses at 1,000,000 nodes are `mates-287` and `mates-354`, both with Classical. They were searched again at 10,000,000 nodes (`recheck-10m.jsonl`), and both have verified lines:

| Position | Develop | With the rule |
|---|---|---|
| `mates-287` | mate in 4 at depth 7 | mate in 4 at depth 7 |
| `mates-354` | mate in 4 at depth 5 | mate in 3 at depth 6, the shortest |

In both positions the mover is already far ahead on the static value (+1746 and +2435 cp). A likely reason for the later discovery is that alpha rises above that value once a large gain is found, and quiet moves that set up the mate are then skipped. That was not traced.

## Depth at a node limit

`go nodes 1000000` on the 40 middlegame positions, one thread, Hash 64, a new game for each position. The reference move is develop's own at 20,000,000 nodes. The limit is consumed at every entry of `alphaBeta` and quiescence, so unlike the reported `nodes` it counts the calls that the rule removes.

| | Classical | Empyrean I |
|---|---|---|
| Mean depth reached, develop and rule | 13.20 and 13.72 | 12.88 and 13.38 |
| Positions deeper and shallower, of 40 | 22 and 6 | 18 and 5 |
| Positions with another best move | 9 | 5 |
| Best move agrees with the reference, develop and rule | 29 and 29 | 30 and 31 |

The rule reaches about half a ply more for the same budget. Agreement with a longer search of develop is a coarse measure on 40 positions, leans towards develop because the reference is its own search, and shows no difference in either direction.

## Cost

Native Windows, one quiet host, 7 rounds with the order of the builds rotated, `--bench` at depth 13 over 31 positions. The same session timed the internal iterative reduction candidate, so its rows are in the raw files too (`cost-classical/`, `cost-empyrean/`). Develop jar `e0ebee3c`, rule jar `c4e35470` built natively from `3bf982ed`.

| | Classical | Empyrean I |
|---|---|---|
| Time, rule over develop, median of 7 rounds | 0.934 | 0.860 |
| Range of the rounds | 0.917 to 0.947 | 0.844 to 0.874 |
| Median time, develop and rule | 8,793 and 8,200 ms | 10,039 and 8,605 ms |
| Reported nodes, develop and rule | 4,393,349 and 4,465,734 | 4,511,289 and 4,301,040 |

The review asked for this measurement before any match: a ratio with Empyrean I that is not below 0.95 would have left a match nothing to measure. The ratio is 0.860. The regression gate reports a pass, and it is advisory for a change that alters the tree on purpose.

## After the merge of develop

On 2026-12-26 develop took the correction that searches skipped moves before a node claims to be mated (#584, key `mate_verify`) and the widened engine-uci sweep (#589). The branch took both. **The rule itself did not change, and the two mechanisms do not touch:** the rule skips only after a move with a score above the mated range, and the best score of a node never falls, so a node that skipped a move by this rule can never be one that claims to be mated. Its skips therefore do not go into the list that the correction searches.

Everything above this section belongs to the build before that merge, **the timing included**. Parity and the screen were run again against develop with #584 (`after-584/`).

| Check on the merged build | Classical | Empyrean I |
|---|---|---|
| Key off, 31 bench positions at depth 13 | 31 identical, 4,387,839 nodes | 31 identical, 4,660,948 nodes |
| Key on, reported nodes on the same positions | 4,598,870 (+4.8%, before the merge +1.6%) | 4,210,493 (-9.7%, before the merge -4.7%) |
| Known mates found at 1,000,000 nodes, develop and rule | 729 and 728 | 769 and 768 |
| Lost and gained, exact paired sign test | 10 and 9, p = 1.0 | 11 and 10, p = 1.0 |
| Mates in 3 or less found, of 586 | 554 and 552 | 558 and 558 |
| Illegal moves, errors | none | none |

### Single mates behind the totals

The totals hide that 21 mates which develop finds are missed and 19 others are found. They are nearly all the mates of the first screen (40 of the 41 changed positions there), so the pattern belongs to the rule. All 40 were searched again at 10,000,000 nodes with both builds (`after-584/recheck-10m.tsv`).

| At 10,000,000 nodes | Classical | Empyrean I |
|---|---|---|
| Lost at 1,000,000, found again by the rule | 7 of 10 | 10 of 11 |
| Gained at 1,000,000, found by develop too | 8 of 9 | 10 of 10 |

- **Still missed with the rule, found by develop:** `mates-516` (known mate in 4), `mates-493` (5) and `mates-750` (5) with Classical, and `mates-950` (6) with Empyrean I. The rule reports a winning score in all four (+1087 to +3120 cp).
- **Still missed by develop, found with the rule:** `mates-75` (6) with Classical.
- **The two mates in 3 that the rule newly misses** are again `mates-287` and `mates-354`. At 10,000,000 nodes both builds report a mate in 4 for the first. For the second the rule reports the mate in 3 and develop a mate in 4.

So most changes are a mate found earlier or later. Four against one that stay missed is a small number and points in the wrong direction for the rule. By the protocol a longer mate that is missed is reported and does not stop a candidate.

### The four mates still missed at 10,000,000 nodes

The four were searched again with the two jars of the proposed match, at most 400,000,000 nodes and three table sizes (`lost-mates/`). **The rule finds all four in every setting.** With its key off it gives develop's depths and node counts.

| Position (known mate) | Develop finds it at depth, Hash 16, 64, 128 | The rule finds it at depth | Mate reported, develop and rule | Moves to mate after the move played at 10,000,000 nodes, develop and rule |
|---|---|---|---|---|
| `mates-493` (5) | 7, 7, 7 | 10, 10, 10 | 6 and 5 | 4 and 7 |
| `mates-516` (4) | 6, 6, 6 | 9, 9, 9 | 5 and 4 | 4 and 5 |
| `mates-750` (5) | 7, 7, 7 | 9, 10, 10 | 5 and 5 | 4 and 5 |
| `mates-950` (6) | 12, 10, 12 | 11, 14, 9 | 6 and 6 or 7 | 5 and 5 (same move) |

The last column is Stockfish 18 at depth 30.

- **No incorrect result.** No mate is reported shorter than it is, every move played still forces mate, and the scores before the discovery are winning. The guards of the rule (no alpha and no best score in the mated or mating range) are not touched by these positions.
- **No short-mate requirement is violated.** The protocol asks for an explanation of missed mates in 3 or less. These are mates in 4 to 6, and the two newly missed mates in 3 are found at 10,000,000 nodes.
- **They share one pattern: the mate is found two to three depths later with Classical, for a cost.** Finding a mate costs a large iteration in both builds, because pruning is off in mate windows, and that cost grows with the depth. The rule meets it later, so the iteration that would prove the mate does not fit into 10,000,000 nodes. The study of internal iterative reduction found the same (`2026-12-26-ply-109-under-internal-iterative-reduction.md` on the branch of #587). The likely start is a quiet preparing move of the attacker that is skipped because the static value is below a rising alpha. That is read from the rule and was not traced.
- **`mates-950` shows no direction.** It moves with the table size in both builds, and the rule is earlier than develop at two of three sizes.

This is an ordinary trade of search quality: a longer forced win can be seen some depths later, and in exchange other mates are found earlier. It adds a known weakness, slower mates against a lost opponent, and no reason to hold the match. Whether the exchange pays is what the match measures.

### Cost of the build for the match

The branch then took the correction of `go movetime` (#590), which no search on a clock or a depth can see. The two jars of the proposed match were built from that state and timed: develop as of `e97c10de`, whose tree is that of develop after #590 (`ae50e6bc`), and the rule on top of it. Native Windows, exclusive and quiet host, 7 rounds, `--bench` at depth 13, 9,751 and 9,909 MiB free at the start (`match-build/`).

| | Classical | Empyrean I |
|---|---|---|
| Time, rule over develop, median of 7 rounds | 0.957 | 0.811 |
| Range of the rounds | 0.951 to 0.959 | 0.795 to 0.823 |
| Median time, develop and rule | 9,025 and 8,605 ms | 10,538 and 8,580 ms |
| Key off against develop, 31 bench positions | identical | identical |
| Key on against the screened build | identical | identical |

The screen above therefore holds for the jar of the match. Against the older pair of builds the ratio with Classical is less favourable (0.934 before) and the one with Empyrean I more (0.860 before). With Empyrean I it is develop that takes longer since #584, and the rule's own time is nearly the same (8,605 and 8,580 ms, two sessions). These are times to a fixed depth on 31 positions and no evidence of strength.

An independent review (Gemini Helium, high effort) of the merge, of this section up to here and of the registration found nothing blocking. It tried to refute that a node which skipped by this rule cannot claim to be mated, and confirmed it. Two wording points of the registration are taken in. The cost of the match build came after it.

### Again after `go movetime 0` was fixed

Develop then took #592, which answers `go movetime 0` instead of ending the process. The registration asks for a new build, parity and screen whenever engine code moves, so all three were done (`match-build-2/`).

- Only `UciApplication` differs between each new jar and the one it replaces. The change is in the reading of a `movetime` below 1, which no match on a clock sends.
- With the key off, 31 of 31 bench positions are develop's with each evaluator.
- All 1,070 screen positions give the same move, score, depth, line and node count as before, with both builds and both evaluators. The 728 and 768 known mates and every statement on single mates above hold for the new jars.
- The native timing above was measured with the earlier pair and was not repeated.

## Review and CI

This section describes the branch before the merge of develop.

An independent review of `154b99d1` found nothing blocking.

- **The guard against mated scores was held only by a gate test.** With the guard removed, the searches from real positions still passed, because their replies fail high before they find the mate. `3db69eb3` adds a position where the four pawn moves tried first allow a mate in one and the only defence is a later rook move, and White has only pawns, so neither reverse futility pruning nor the null move can end a reply early. It passes in CI, and with the guard removed it fails: Classical reports being mated (-99,997).
- **The margin has no floor of one ply.** Kept, and stated above and in the Javadoc.
- **The tablebase window is tested on alpha only.** Outside the principal variation beta is alpha + 1, so this differs from the two-sided test at one value of alpha, 99,615. Tablebase scores are returned as plus or minus 99,744 without adjustment for the ply, so none takes that value. Unchanged.
- **Singularity verification searches and the fifty-move horizon are not excluded.** Late move pruning and futility pruning do not exclude them either. A quiet move that would force a fifty-move draw can be skipped when the static value is far below alpha. Unchanged, and not measured.

CI on `154b99d1` ran 1,063 engine-core tests with 4 failures and 15 skipped, none of them a mate assertion, and did not reach engine-uci.

- Three failures pin the shape of the tree and are recaptured in `d1cb8ece`: four of the five node counts of `NodeCountRegressionTest` with two of their scores, one node count in `SearchSwitchEffectTest`, and the best move of `SearchRegressionTest` E5, from a2a6 to a2e2. After a2e2 neither the rook nor the pawn can be taken and Black is not stalemated, so White keeps rook and pawn against a bare king. A depth probe after the move (Classical, Hash 64, one thread, 25 s) reports a mate in 9 for White at depth 14 with the rule and a mate in 8 at depth 13 on develop. After a2a6 neither build reports a mate in that time (depth 18 and 15 reached).
- The fourth was a fault in the build: `LMR_LOG_DIVISOR_X100` changed a search with `lmr` off, because the rule still read the reduction table. `e4a24a47` takes no reduction then. With `lmr` on, which is production, nothing changes.

CI on `75565210` ran 1,065 engine-core tests with no failure and 15 skipped, so the fix, the recaptured pins and the guard test pass. engine-uci ran 176 tests with one failure, `UciInfoLineTest.multiPvKeepsEveryLineExceptADiscardedFirstOne`: its sweep of 30 cuts never discarded a first line. Every assertion about the engine's output passed. What failed is the check that the cuts reach the case at all. It is not a pin of the shape of the tree, so under the search development protocol it is not changed on this branch and is examined on its own, `fix/multipv-cut-sweep`, against its history and on develop.

The sweep was counted before anything was changed, with rules fixed before the count. A fixture was to be called thin if develop discards a first line in 4 or fewer of the 30 cuts. A second position was to be the first of the sibling sweep's positions and of the bench positions with at least 5 such cuts and 5 cut later lines on develop.

| Cuts that discard a first line, of 30 | develop | this rule | internal iterative reduction |
|---|---|---|---|
| The position of the test | 1 | 0 | 1 |
| The added position (`r3r1k1/2p2ppp/...`, third of `NodeCountRegressionTest`) | 6 | 6 | 3 |

So the fixture was thin on develop by itself, and the case was reached there by a single cut. `36b46e0e` on `fix/multipv-cut-sweep` adds the second position and keeps the first and every assertion. It passes on develop and on this candidate. The candidate branch still fails that test until the fix reaches develop.

After the host was free the affected engine-core tests were repeated (131 run, 0 failures, 10 skipped), and the search regression profile passed (3 tests, WAC 20 of 20).

## What the numbers do not show

- **Parity** shows that the trees are the intended ones. It says nothing about whether they are better.
- **Call counts and node counts** are not strength. Fixed-depth node counts have pointed the wrong way in this engine before.
- **The mate screen** is a weak test of this rule, because most solutions run through checks, which the rule never skips. It does not test quiet defences, fortresses or zugzwang with pieces on the board. A build of the rule without its guards took 55 percent more nodes on one zugzwang position (report of the review, not repeated here).
- **The time to depth** is one host, one session, one thread, one depth and 31 positions. It does not predict Elo, and it does not cover long time controls or several threads.
- **The margin table** is one evaluator, zero-window labels and small counts.
- **The recheck** is two positions.

## Proposed match registration

**Approved by the owner and played on 2026-12-28 as written here.** The text of this section is the one from before the match. The match follows the gain test of [search development](../search-development.md).

| Item | Value |
|---|---|
| Question | Is the rule stronger than develop at equal time with Empyrean I? |
| New and old | NEW is `late-quiet-2.jar`, the first `-engine`, built from `7f176089` of this branch, SHA-256 `7ba35d61e8290be4b023c24939cad93fc5771867df2fa907672b62c9fc6ee509`. OLD is `develop-63c497ad.jar`, SHA-256 `cfd8e2ffca73b512847179a8b403b2c970fc1689c03c34400ac68b70844e9838`, the engine of develop `63c497ad`. Both replace the pair of `ae50e6bc` by the rule for a moved develop below. A positive Elo means that the rule is stronger. The launch script pins both hashes (`match-build/launch.ps1`) |
| Options | identical on both sides, no `-Dvex.off` on either. `EvalType=NNUE`, `StrictNnue=true`, `empyrean-1.nnue` with SHA-256 `490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748`, `--add-modules jdk.incubator.vector` |
| Test | SPRT, elo0 = 0, elo1 = 10, alpha = beta = 0.05, bounds of the log likelihood ratio -2.944 and +2.944 |
| Hypotheses | H0: the gain is 0 Elo. H1: the gain is 10 Elo |
| Maximum | 8,000 games, about 5.3 hours. The run cannot be resumed, so it needs one undisturbed window of that length |
| Conditions | native Windows, 5+0.05, concurrency 6, one thread, Hash 16, the default draw adjudication of the launcher and resignation judged by both sides (`ResignTwoSided`) |
| Openings | `noob_3moves.epd`, SHA-256 `2011193b4854e9a8cfdc05312ca2dbaffa6ceae3abbdee20e2ead2a18a603347`, random order, each opening with both colours, seed 20261238. The seed occurs in no record on any branch and in no match folder |
| Host | exclusive reservation, quiet host check, mean CPU at most 15 percent and at least 8,192 MiB available at the start, memory and pressure recorded during the match. No memory is allocated to pass the check |
| Void when | a hash differs from the launch script, the validator rejects the archive, or one side loses more than 5 games on time |
| Prediction | unknown effect. By the simulation in the protocol a true gain of 5 Elo passes about one time in three, 8 Elo two times in three and 10 Elo five times in six. At a true 0 or 10 Elo about 4,750 games are expected |

**How each end is read, fixed now:**

1. **H1 accepted:** a gain is shown, and it is not a gain of 10. The Classical check at [-10, 0] with at most 8,000 games and a new seed comes next, under its own approval. Nothing is merged before it.
2. **H0 accepted:** a gain of 10 Elo is not supported. The rule is not merged. That does not show harm.
3. **8,000 games without a boundary:** inconclusive. The rule has no demonstrated gain and is not merged.
4. **Stopped early for any other reason:** no result, whatever the ratio was at that moment.

No interim reading decides anything, there is no extension and no second seed, and the margin of 40 cp is not changed after a result.

**Before the start:**

- If develop has moved in engine code, build settings or the network since the merge named above, the branch takes it, and parity with the key off and the known-mate screen are repeated.
- If continuation history or another search candidate is merged first, the same applies, and the question is then asked against the engine that contains it.

## Result of the gain match

**H1 accepted at 4,082 games.** By the reading fixed above, a gain is shown with Empyrean I at 5+0.05, and it is not shown to be a gain of 10.

| Item | Value |
|---|---|
| Score of NEW | 1,172 wins, 1,057 losses, 1,853 draws, 51.41 percent |
| Log likelihood ratio | 2.97, upper bound 2.944 |
| Elo | +9.8, 95 percent interval 1.9 to 17.7 from single games, 2.0 to 17.6 from the 2,040 complete pairs of openings |
| Pairs, by points of NEW out of 2 | 0: 128, 0.5: 481, 1: 742, 1.5: 526, 2: 163 |
| Archive | the validator reports `COMPLETE_BOUNDARY`. No game was abandoned and none was lost on time. Five games were in flight at the boundary and are not counted, and two finished games have no partner because of that |
| Play | 12.81 against 12.66 plies of mean depth, 0.1168 against 0.1169 s a move, longest move 0.30 s |
| Host | start check passed. 4 of 299 one minute samples were disturbed by load inside WSL (1.3 percent, limit 5). Mean CPU of the host 40.9 percent, least available host memory 3,387 MiB, no swapping |
| Time | 2 h 41 min on 2026-12-28 |
| Files | `match.pgn` `36a32b3a67e92275`, `match.log` `bc8d384acd32d4b8`, provenance `6da873d97c537f0d` (first 16 digits of SHA-256), kept with the monitor files outside the repository. Both jars, the network, the book, the arguments and the launch script had the registered hashes |

What it does not show:

- A sequential test that stops at its upper bound overstates the size on average. The interval is the usual one and is not corrected for the stop. The size of the gain is therefore uncertain, and its sign is what the test decides, at an error rate of 5 percent if the true gain is 0.
- It is one evaluator, one time control, one thread and self-play. Classical, long time controls and other opponents are not covered.
- The four known mates in 4 to 6 that stay missed at 10,000,000 nodes stay missed. The match says that the rule pays on balance, and not that it costs nothing.

While the match ran, develop took #595, which changes the handling of a malformed position in the UCI layer and not the search. Both match jars are from before it.

## Proposed check with Classical

**Authorized on 2026-12-28 as registered here, before the first game.** The protocol asks for it before any merge, because the rule reads the static value and the two evaluators do not share a scale of errors.

Everything is as in the registration above, except:

| Item | Value |
|---|---|
| Question | Does the rule lose strength with Classical? |
| New and old | the same two jars, so that both tests judge one build. `EvalType=Classical` on both sides in place of the three network options |
| Prepared files | the arguments were written and nothing was played: `arguments.json` `b5fa7c172b292030`, `launch.ps1` `7d338207aaf7c082` (first 16 digits of SHA-256). They differ from those of the gain match in the evaluator options, the two bounds, the output path and the seed only |
| Test | SPRT, elo0 = -10, elo1 = 0, alpha = beta = 0.05, at most 8,000 games, about 5.3 hours at the maximum |
| Openings | the same book, seed 20261243, which occurs in no record on any branch and in no match folder |
| H1 accepted | a loss of 10 is rejected in favour of no loss. It is not a proof of zero regression, and a small loss can pass. The rule can then be proposed for a merge |
| H0 accepted | a consequential regression with Classical. The merge stops, and whether the rule is used with Empyrean I alone is a separate decision of the owner |
| 8,000 games without a boundary | inconclusive, no merge on this evidence |

Before a merge the branch takes develop as it is then, and parity with the key off and the screen of known mates are repeated.

## Result of the check with Classical

**H1 accepted at 1,650 games.** By the reading fixed above, a loss of 10 Elo is rejected in favour of no loss. It is not a proof of zero regression, and it does not show a gain with Classical.

| Item | Value |
|---|---|
| Score of NEW | 527 wins, 487 losses, 636 draws, 51.21 percent |
| Log likelihood ratio | 2.99, upper bound 2.944 |
| Elo | +8.4, 95 percent interval -4.7 to 21.6 from single games, -4.6 to 21.5 from the 825 pairs of openings. The interval contains 0 |
| Pairs, by points of NEW out of 2 | 0: 78, 0.5: 166, 1: 298, 1.5: 204, 2: 79 |
| Archive | the validator reports `COMPLETE_BOUNDARY`, 825 complete pairs. No game was abandoned and none was lost on time. Five games were in flight at the boundary and are not counted |
| Play | 12.63 against 12.45 plies of mean depth, 0.1183 s a move on both sides, longest move 0.26 and 0.27 s |
| Host | start check passed. 1 of 124 samples was disturbed, by processor use of the host (0.8 percent, limit 5). Mean CPU of the host 40.6 percent, least available host memory 7,857 MiB, no swapping |
| Time | 1 h 7 min on 2026-12-28 |
| Files | `match.pgn` `9c1d0cbe3182e9a4`, `match.log` `ac492e7a79f29615` (first 16 digits of SHA-256), kept with the monitor files outside the repository. Both jars, the book, the arguments and the launch script had the registered hashes |

The two matches are separate tests with two evaluators and are not pooled.

## Before the merge

The branch took develop `22735a51` (`b5d3e969`), which adds #595. Every class of the integrated jar equals the jar of the matches, except `Board` and the three `UciApplication` classes that #595 changes. Against develop only `Searcher` and `SearchSwitches` with their nested classes differ. The checks were run again (`merge-check/`):

| | Classical | Empyrean I |
|---|---|---|
| Key off against develop, 31 bench positions | identical | identical |
| Key on against the match build, 31 bench positions | identical | identical |
| 1,070 screen positions against the match build: move, score, depth, line, nodes | identical | identical |
| Known mates reported at 1,000,000 nodes, develop to rule | 729 to 728 | 769 to 768 |
| Illegal moves | 0 | 0 |

## Open

- The size of the effect with Classical is unknown. The check rules out a loss of 10 at its error rate, and a small loss can pass it.
- Whether the rule and the other search candidates add up is unknown. Each was measured against develop alone.

The raw outputs of the screen and of the node-limit runs, and the scripts, are kept outside the repository. These come from files that are not in the data folder: the margin audit table (the review's audit records), the geometric means of the per position call ratios, the node-limit table, the depth probe of E5 and the static values of `mates-287` and `mates-354`.
