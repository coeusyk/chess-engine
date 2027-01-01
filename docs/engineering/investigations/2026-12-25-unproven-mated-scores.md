# Mate scores that nothing proves: reproduction, propagation and regression tests (#495)

Date: 2026-12-25. Baseline: develop `80446563`. Its engine classes are identical to those of `0c9d0f7a` and of `96e180d`, the commit the first log came from. No engine code is changed by this work.

## Result

Futility pruning and losing-capture pruning skip moves at depth 1 and 2. When every move that was searched loses to mate, the node returns a mated score although legal moves were never looked at.

- **Reproduced.** The 89 log rows of the earlier review come back byte for byte, and so do the 298 search results of that run.
- **Both evaluators are affected.** The same 298 searches give 89 such nodes with Classical and 222 with Empyrean I. Legal moves refute 65 and 172 of them at the claimed distance.
- **A false mate reaches the root.** Classical announces `score mate 4` in `1r2k3/5pQp/8/p3q3/4Pp2/6NP/b5P1/3R3K w - - 0 34`, a position from a match game. No mate in 4 exists. The shortest mate is mate in 5. The move, `Qxe5+`, is right, and the distance is wrong. This is one case in 30,596 searches. It replaces the statement of the earlier record that no false mate at a root was shown.
- **No wrong move was found,** and nothing here measures playing strength.
- **All five mechanisms of the issue occur in real searches.** Mechanisms 3 and 5 are rare: one node and four reads in the 6,000 deepest searches.
- **Nine regression tests fail on develop,** each for its stated reason, and are disabled until the correction. Seven control tests pass.
- **Returning alpha is confirmed as insufficient.** With that repair six of the 16 tests fail, and the root still announces the false mate.

## Terms

A score is in the mate range from 99,872 upwards in absolute value (`MATE_SCORE - MAX_PLY`). A negative one says that the side to move is mated, and that needs every legal move to lose. A positive one says that the side to move mates, and one move is enough.

A *source* is a node that skipped a move through one of the two rules and still ends in the mated range. A claim is *unproven* when it rests on a source. An unproven claim can be true. It is *refuted* when legal moves show that no mate exists at the claimed distance.

Scores outside the window are bounds. A mated score at or above beta says "at least this" and claims no mate, so it is counted apart (6 of all sources).

## Reproduction

The logging patch published with the earlier review was applied to develop in a separate folder and run as described there: 300 positions of [positions.tsv](2026-12-25-external-research-review-data/mated-scores/positions.tsv), `go nodes 200000`, 64 MB hash, one thread, a new game before each position. The first run was on a cloud machine, this one on WSL2.

| Question | Answer |
|---|---|
| Exact reproduction | 89 of 89 rows, same content and order. The 298 scores, depths, node counts and lines are identical too |
| Differences caused by the instrumentation | none. The logging builds and the plain develop build give identical search results with both evaluators |
| Nondeterminism | none seen. The runs are deterministic with one thread and a node limit |
| Missing inputs | none. Two of the 300 positions have a single legal move, and the engine answers those without a score, as in the first run |
| Rows that did not reproduce | none |

The 89 rows are an integrity check of the log. The defect is established separately, by refuting the claims.

### Refuting the claims

`MateProof` tries every legal move with Vex's move generator and uses no evaluation and no search code. It agrees with the archived solver on all 70 claims of the first log. That includes the 12 longer ones that had rested on one solver. The python-chess check of the earlier review agrees on the 58 claims it covers.

| Rule that skipped a move | Window at entry | Classical refuted / true | Empyrean I refuted / true |
|---|---|---|---|
| Futility | ordinary | 27 / 7 | 94 / 12 |
| Both rules | ordinary | 25 / 0 | 71 / 4 |
| Losing capture | alpha already mated | 13 / 17 | 7 / 34 |
| **All rows** | | **65 / 24** | **172 / 50** |

"Refuted" is about the claimed distance. In 54 of the 65 Classical rows and 122 of the 172 Empyrean I rows no mate exists within 8 plies. In the others the side to move is mated a little later. One example corrects the earlier record: in `8/7k/3P2p1/r6p/1r5P/6p1/R4bP1/7K w - - 0 46` the capture `Rxf2` delays the mate by one move and does not avoid it.

### Is anything else producing such claims?

A second build logged every mate claim up to 6 plies that rests on no source. All 40,099 distinct claims with Classical and all 38,630 with Empyrean I are true. The log is taken where the move loop of `alphaBeta` ends, so a score from quiescence search is covered through the node above it. In these searches the two rules are therefore the only origin seen. A separate reading of the code found one more possible origin that no run hit. Quiescence search does not test the fifty-move rule, and quiet answers to checks can reach it there, so a mate could be claimed in a game that is already drawn. No position for it is known.

Later: positions for it were found and quiescence now tests the rule, see [the record of 2026-12-29](2026-12-29-quiescence-fifty-move.md).

## How an unproven score travels

Two larger samples were drawn from finished match games to see the effect near mates: one position per decisive game, uniformly from the last 16 plies. They are enriched on purpose, so their rates do not describe ordinary positions.

| Run | Evaluator | Searches | Sources | Root moves scored by an unproven mate (refuted) | Root scores that are unproven mates (refuted) |
|---|---|---|---|---|---|
| Mixed positions, 200,000 nodes | Classical | 298 | 89 | 0 | 0 |
| | Empyrean I | 298 | 222 | 1 (0) | 0 |
| Late positions A, 200,000 nodes | Classical | 3,000 | 866 | 22 (1) | 0 |
| | Empyrean I | 3,000 | 2,110 | 15 (0) | 0 |
| Late positions B, 200,000 nodes | Classical | 9,000 | 2,531 | 57 (12) | 2 (1) |
| | Empyrean I | 9,000 | 5,690 | 51 (18) | 1 (0) |
| Late positions A, 1,000,000 nodes | Classical | 3,000 | 5,021 | 23 (1) | 1 (0) |
| | Empyrean I | 3,000 | 10,509 | 18 (0) | 1 (0) |

Eleven of the 187 root-move claims are further than 8 plies away, which is where the common check stops. The one in the mixed run was proved separately, as was the unproven root score of the deep Classical run. The other ten are not decided.

### Search results inside the tree

The parent of a source sees a mate in its favour. At a null-window node it cuts at once and returns a mating score. A principal variation node searches the move again with its full window, and the rules are off in the node below. Its own parent usually has another move with an ordinary score, and the claim ends there. In the 298 mixed searches 83 of 89 Classical claims and 204 of 222 with Empyrean I were repeated by exactly one ancestor. The longest chain in the runs at 200,000 nodes had six.

The claim climbs further when the alternatives lose too. Once the first move of a principal variation node loses to mate, its other moves are searched against that mate, and the positions two plies below them have a mated alpha. Futility pruning is off in such a window. Losing-capture pruning is not, and one skipped capture is then enough to refute the whole move.

One example for each rule, followed to the first ancestor with an ordinary score:

| | Futility, Classical | Both rules, Empyrean I | Losing capture, Classical |
|---|---|---|---|
| Source | `6k1/1b3p1p/1p4p1/1P6/P7/2b5/4rPPP/2R3K1 w`, ply 8 | `7k/5Qb1/7p/3pP2P/p1p2P2/2q1B3/6RK/8 b`, ply 8 | `1rb2r1k/pp1Nb1p1/2pp2Q1/6Np/3P3P/4P1P1/PP3P2/R1B1K2R b KQ`, ply 7 |
| Depth, window | 2, (-305, -304) | 2, (-515, -514) | 1, (-99991, -99990) |
| Skipped moves that avoid the claim | 13 quiet moves, for example `h3` | `Qxe5` | `Bxg5` |
| Source returns | -99990 | -99990 | -99991 |
| Ancestors that repeat it | 1 | 1 | 3, two of them principal variation nodes |
| First ordinary ancestor | ply 6, -305 | ply 6, -514 | ply 3, -234 |

### Transposition table

In the mixed runs every source stored its score as an upper bound, and the parent a lower bound. Exact entries occur too, at principal variation nodes higher up. In the mixed runs 95 table hits with Classical and 233 with Empyrean I met such an entry. None of them cut, because `applyTtBound` refuses mate-range scores since #287. The best move of the entry still orders the moves.

Singular extension reads stored scores without that guard (mechanism 5). At 1,000,000 nodes it read an unproven score three times with Classical, all in one search, and once with Empyrean I. In the Classical search, from `8/B1b5/8/8/PP6/5knp/7K/8 b - - 7 64`, the table held a mate in 5 plies at depth 8 for three positions, one entry with an exact bound and two with a lower bound. The shortest mate takes 7. The test called `Kg3` singular each time and extended it by a ply. Singular tests also read mate scores that are proven: 0.2 to 0.4 percent of the tests on the bench and mixed positions, 0.8 to 1.2 percent on the late ones. Whether they should is a separate question.

The verification search of a singular test meets unproven scores more often than the table does. An alternative move returned one in 1 of 50,053 tests with Classical and 22 of 63,144 with Empyrean I on the mixed positions, and in 729 of 2.5 million and 1,002 of 3.1 million in the deepest runs. An alternative that seems to mate ends the test as "not singular", and one that seems to be mated counts towards "singular", so the extension can be lost or granted wrongly. Both effects are on the depth of a move and create no mate score by themselves.

A node with every move skipped (mechanism 3) stores nothing, and its parent does. In `rBk5/P3P3/1PK5/8/8/8/8/8 b - - 2 56` at ply 12 both legal moves were skipped and the node returned alpha, a mate at ply 9. The parent stored 100,002, which is more than the score of a mate on the board.

### Correction history

The search error of an unproven mate is about 100,000 cp, and one update moves the entry to its cap of 32 cp. Of the 89 updates at sources with Classical, 24 moved the entry to the lower cap from inside the range, 12 of them across zero. Another 33 moved it from the upper cap to the lower one, and 32 found it at the lower cap already. With Empyrean I the numbers are 78 (38 across zero), 76 and 68.

| Bench and mixed runs | Classical bench | Empyrean I bench | Classical mixed | Empyrean I mixed |
|---|---|---|---|---|
| Reads of the correction | 11,856,004 | 12,167,580 | 25,171,322 | 28,762,601 |
| Reads at the cap | 65.7 % | 58.0 % | 61.7 % | 59.0 % |
| Updates | 3,307,524 | 3,113,529 | 8,491,462 | 8,674,810 |
| Updates by any mate-range score | 0.60 % | 0.47 % | 0.84 % | 0.74 % |
| Updates by an unproven mate | 35 | 102 | 156 | 331 |
| Reads whose value would differ without the unproven updates | 187 | 926 | 619 | 1,407 |

The last row keeps the tree fixed and replays the updates without the unproven ones. The effect is confirmed and small. Unproven mates do not explain the saturation: in these four runs they are between 1 in 26,000 and 1 in 95,000 updates, while more than half of all reads are at the cap. The table also supplies the saturation of Empyrean I from raw counters, which the earlier review asked for before any conclusion on direction 2. The Classical bench value equals the earlier one exactly.

### Move ordering and null move

A quiet move that cuts on an unproven score becomes a killer and is rewarded in the quiet history, and the quiet moves tried before it at that node are penalized. That happened 23 times in the mixed runs with Classical and 46 times with Empyrean I. A null move search cut on such a score once and twice, and returned beta, which is an ordinary score.

### Decisions at the root

- **The announced score.** One root score of 30,596 is a refuted mate, the one above. Iterative deepening stops at a mate score, so the engine does not correct it with more time: `go depth 20` ends at depth 6 with the same answer. With both rules switched off (`-Dvex.off=see_prune,futility`) the search announces mate in 5, which is right. python-chess confirms separately that no mate in 4 exists.
- **Rejected root moves.** 30 distinct times a root move was rejected in some iteration by a refuted mate. Each was searched again at the same depth with the two rules off. In 29 cases its value stays below the alpha it was rejected at. In `8/4R3/1Bb5/8/5pPP/5k2/1P5K/3r4 w - - 4 54` with Empyrean I the move `Rc7` was worth -88 against an alpha of -148 and should not have been rejected at that point. The iteration then chose `Rg7` at -5, which is better than both.
- **The played move.** No case was found in which the defect changed it. The comparison covers these samples and one iteration at a time, so it does not exclude such a case.

## Differences between the evaluators

The mechanism is the same, and no source type belongs to one evaluator only. The frequencies differ. On the mixed positions Empyrean I has 2.5 times as many sources, 181 of its 222 in ordinary windows against 59 of 89 for Classical. It also skips more: 1.73 million nodes skipped a move by one of the two rules against 0.98 million, and 832 thousand nodes skipped every move against 159 thousand. The margins of futility pruning were set on the scores of Classical, which is a possible reason and was not examined. Two results were seen with one evaluator only, the refuted root score with Classical and the wrongly rejected better root move with Empyrean I. Single cases do not show that either belongs to its evaluator.

## Regression tests

`engine-core/src/test/java/coeusyk/game/chess/core/search/UnprovenMateScoreTest.java`, with 265 recorded nodes in `engine-core/src/test/resources/regression/unproven-mated-scores.tsv`.

The recorded nodes are searched through the real `alphaBeta` at their recorded depth, ply and window, on a fresh searcher. This gives the recorded score in 88 of 89 Classical rows and 213 of 222 Empyrean I rows. The other ten depend on state the earlier search had built up, and they are left out. A fresh searcher starts with empty tables and histories, no extensions used, no static values from earlier plies and no game history. Repeated rows are kept once. No search code is mocked. The verdict on a mate comes from a solver inside the test that tries every legal move.

| Disabled test | Defect it shows on develop |
|---|---|
| `futilityPruningMustNotHideTheQuietMovesThatAvoidTheMate` | mechanism 4 |
| `losingCapturePruningMustNotHideTheOnlyDefenceInAnOrdinaryWindow` | mechanism 2, Empyrean I |
| `losingCapturePruningMustNotHideTheOnlyDefenceInAMatedWindow` | mechanisms 1 and 2, alpha is mated |
| `aNodeWithEveryMoveSkippedMustNotReturnAMatedAlpha` | mechanism 3 |
| `singularExtensionMustNotFindAStoredMateThatDoesNotExist` | the stored scores mechanism 5 reads, whole search |
| `noRecordedNodeClaimsAMateThatLegalMovesRefute` | all 195 refuted nodes, both evaluators |
| `theRootMustNotAnnounceAMateThatLegalMovesRefute` | the false announcement, whole search |
| `aRootMoveMustNotBeRefutedByAMateThatDoesNotExist` | a rejected root move, whole search |
| `anUnprovenMateMustNotDriveTheCorrectionHistoryToItsCap` | the correction update |

Each carries its own reason. The correction has to enable all nine unchanged. They are shown failing with:

```
mvn -pl engine-core test -Dtest=UnprovenMateScoreTest "-Djunit.jupiter.conditions.deactivate=org.junit.*DisabledCondition"
```

On develop this gives 16 run, 9 failed ([failing-output.txt](2026-12-25-unproven-mated-scores-data/failing-output.txt)). By default 9 are skipped and 7 pass, in about a second.

The seven enabled tests are controls: the recorded verdicts and the solver itself, a proven mate from both sides in an open window, an ordinary one and windows at the mate score, a proven mate at the root, the 50 true nodes with a mated alpha (they must return their recorded score, which is the shortest mate in 42 of them and a longer one in 8, see the correction below), the true nodes in ordinary windows (they must fail low), and the refuted nodes with both rules off, which make no false claim.

Correction of 2026-12-28 (PR #605): this record first called the scores of those 50 nodes exact. The recorded score is what the search returned, and in 8 nodes the legal moves give a shorter mate. There the recorded value is a true upper bound that depends on which mating reply is tried first. The test now asks these 8 for a mate below alpha that the solver confirms, and still asks the other 42 for the recorded score.

The tests were also run against the two repairs that the published evidence patch already contains, in the separate folder:

| Repair | Tests, all 16 enabled | Bench nodes, Classical | Bench nodes, Empyrean I |
|---|---|---|---|
| none | 9 fail | 4,393,349 | 4,511,289 |
| Conservative: no skipping before a score above the mated range | all pass | 4,668,230 (+6.3 %) | 4,865,861 (+7.9 %) |
| Alpha returned in place of the mated score | 6 fail | 4,306,893 (-2.0 %) | 5,220,550 (+15.7 %) |

The Classical ratios confirm the two that the earlier review could only quote. Node counts of 31 positions swing with single positions and are no measure of strength.

## Proposed correction

This section is the proposal as it was approved for implementation. What was built, and where it differs, is in [the record of the correction](2026-12-25-mate-verification.md).

**Candidate: search the skipped moves when the node would otherwise claim to be mated.** When the move loop ends, a node that skipped a move through one of the two rules and whose result is a mated claim runs the loop again with both rules off for that node. "Mated claim" means a best score in the mated range and below beta, or no searched move and a mated alpha. The result then rests on every legal move, whichever window the node has. By induction no parent receives an unproven claim, so the table, singular extension and correction history need no change of their own.

An implementation has to respect these points:

- The second pass starts only when the search is not aborted. For a node with no searched move the test is on the alpha at entry.
- It starts from the state at the beginning of the loop: `bestScore`, `bestMove`, alpha, the length of the principal variation, `moveIndex`, `quietsSeen` and `quietsTriedCount`. Without that, late move pruning would count quiet moves twice, and a cutoff would penalize a quiet move twice.
- The first pass had no cutoff, so it wrote no killer and no history. The move list and its ordering scores belong to the ply and stay valid.
- Work done twice is counted twice in the node counters. That is correct for a node budget and has to be known when counts are compared.

Expected cost: the second pass runs only at sources, 24 of 4.4 million nodes on the Classical bench and 69 of 4.5 million with Empyrean I. The tree can change only after a source, and sources occur in 7 of the 31 bench positions with Classical and in 8 with Empyrean I. The others must keep their exact node counts, which is a sharp check of the implementation. The added work at ordinary nodes is one comparison after the loop. These are expectations from counts and not measurements.

| Alternative | For | Against |
|---|---|---|
| Conservative guard, the same `bestScore` test that late move pruning has | Two conditions, no new state, passes all tests | Changes every node that now skips its first moves: 6 to 8 percent more bench nodes, and the earlier comparison with Classical lost 5 and gained 2 known mates of 319 at 1,000,000 nodes, a fixed budget in which more nodes per depth mean less depth |
| Return alpha | Smallest change | Insufficient: six tests fail, the false announcement stays, and a true mate is lost |
| Mate-window test on losing-capture pruning, plus alpha returned and stored | Closes every mechanism without a second pass | Never measured. Returning alpha alone gave -2.0 percent bench nodes with Classical and +15.7 percent with Empyrean I. It has two parts and gives up the true mates in ordinary windows at that depth. The stored score becomes an ordinary bound that can cut, so other nodes change as well |

The conservative guard is the simplest correct form and is the comparison for the candidate. If the candidate shows no advantage in the checks below, the guard's two conditions are preferable.

## Qualification of that correction

1. **Build** on its own branch behind a `-Dvex.off` key, the conservative guard behind a second one for the comparison. With the keys off, the 31 bench positions give the same move, score, node count and line as develop with both evaluators.
2. **Tests.** The nine disabled tests are enabled unchanged and pass, the seven controls pass, and all suites pass. No mate assertion is loosened, removed or recaptured. A moved node-count pin is recaptured once with its reason.
3. **Diagnosis.** The four runs above are repeated with the diagnostic build on top of the correction. Required: no unproven mate claim, no refuted claim among all claims up to 6 plies, no refuted root score, both evaluators.
4. **Unaffected positions.** Bench positions without a source keep their node counts.
5. **Tactical screen** of `search-development.md`: 1,070 known mates at 1,000,000 nodes with both evaluators. Every lost mate in 3 or less is searched again at 10,000,000 nodes and explained. For #533 no mate in 3 or less that develop finds at 10,000,000 nodes may be missed.
6. **Cost.** The paired native time to depth gate of `performance-regression-gates.md`, both evaluators. The candidate is meant to leave almost every tree alone, so the 1.03 warning and 1.05 failure limits are proposed as binding. The bench has few sources, so the node count to a fixed depth is also compared on the late positions A, where sources are far more frequent, and the share of nodes spent in second passes is reported.
7. **Strength.** Under `strength-testing-policy.md` a correction of a mate score is kind 2, a bounded screen: 1,000 games at the standard control with Classical, the default evaluator. Seed and pass rule are written before the run, the rule fails an estimate below -1.645 standard errors, and the standard error comes from the opening pairs. The policy asks for 2,000 games when a change touches the root or time handling. The candidate changes neither, but it can change when iterative deepening stops at a mate, so 2,000 games are the alternative if step 3 or 5 shows other root scores in more than isolated cases. Empyrean I has 2.5 times as many sources, and a second screen with it is proposed only if steps 3 to 6 show a difference with it. The conservative guard changes far more nodes and would need kind 3, bounds [-10, 0]. Neither test can show a gain, and none is expected. Each match needs its own approval.
8. **Separation.** Nothing is combined with the continuation-history candidate. Its branch, builds and registration stay as they are, and its match is played or withdrawn on its own.

## Limits

- The samples of late positions are enriched with mates. Rates from them describe these samples.
- The solver ignores repetition and the fifty-move rule. That can only make a mate easier to prove, so a refutation stands. A "true" verdict means that the mate exists without those rules.
- The completeness check covers the 298 mixed searches and distances up to 6 plies.
- When several unproven claims meet in one node, the log follows one of them. Chain lengths are therefore lower limits.
- The marks on table entries compare the stored score only. If the table keeps an older entry with the same score, its mark can be replaced by that of the rejected one. The counts of table hits and singular reads can be off by such cases.
- The replay of the correction history keeps the tree fixed. It shows how many reads would have had another value and not what the search would then have done.
- Threads above 1, MultiPV and tablebases were not examined.
- Runs were made on WSL2. No timing was measured and none is claimed.

## Independent review

One read-only review by Gemini Helium at high effort covered the tests, the diagnostic, the search semantics and the proposal. It ran no engine. It found no blocker, five important points and nine minor ones. Each was checked against the code or the data and is resolved.

| Finding | Resolution |
|---|---|
| The test capped every claim at 8 plies, so a correct engine that proves a longer mate through extensions would have failed | The cap applies only when a node hands back its alpha. Every other score is checked at its own distance |
| The proposal did not say what a second pass has to reset | List of conditions added |
| Singular verification searches meet unproven scores, which the record omitted. The entries read were described incompletely | Both added with counts |
| The table of alternatives called an unmeasured repair cheap and left out that the lost mates came from a fixed node budget | Corrected |
| The plan measured cost only on the bench and named no evaluator for the match | Late positions, evaluator, opening pairs and the 2,000 game case added |
| Smaller points on overlapping counts, bounds, penalized quiet moves, fresh searcher state, the mated side of the root test and the denominator in `search-development.md` | Corrected in place, two caveats of the diagnostic added under Limits |

## Data

[2026-12-25-unproven-mated-scores-data](2026-12-25-unproven-mated-scores-data/). `python3 check.py` recomputes the counts above from the files.

| File | Content |
|---|---|
| `events-classical.tsv`, `events-empyrean-1.tsv` | every source and every ancestor that met its claim in the 298 mixed searches: root, line, depth, ply, window, skipped and searched moves, table entry, correction before and after. `S` source, `A` ancestor, `D` root pass that ends on a mate, `R` root move, `C` counter. The field names are in `check.py` |
| `counters.tsv` | the counters of all runs and of the bench |
| `source-claims.tsv`, `refuted-claims-at-8-plies.tsv`, `unmarked-claims.tsv` | the solver's verdicts |
| `root-claims.tsv`, `refuted-root-moves.txt` | every mate at a root, and the comparison of the rejected moves |
| `singular-reads.tsv` | the three reads of mechanism 5 with Classical |
| `sample-late-a.tsv`, `sample-late-b.tsv` | the drawn positions |
| `replay-classical.tsv`, `replay-empyrean-1.tsv` | every source searched again on a fresh searcher: recorded score, score now, score with both rules off |
| `bench-nodes.txt` | bench node counts of the two repairs and the bench positions that contain a source |
| `failing-output.txt` | the nine failures on develop, and the runs against the two repairs |
| `tools/` | the diagnostic as text. `instrument.py` adds the calls of `MateDiag` to a copy of `Searcher.java`. It is meant for a separate folder and never for a branch |

The full logs of the larger runs (24 MB) are kept outside the repository.
