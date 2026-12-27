# Review of two external research runs on Vex

2026-12-25. Baseline of both runs and of this review: develop `96e180d`. No engine was run for the review, no game was played and no engine code changed.

Two cloud research runs looked at the same commit on 24 and 25 December, independently of each other. Report A (Opus 5.6) proposes a second, policy-based judge at the root. Report B (Sonnet 5.6) proposes conventional search work and found a defect on the way. Both reports are kept in the data folder with their authorship. This page records what survived a check against their raw files and against the records of this repository, and what was decided about each finding.

The review recomputed numbers from saved outputs. That confirms the arithmetic and the selection of rows. It does not reproduce the engine runs behind them. Where a number rests only on the text of a report, this page says so.

## Decisions

Decided by the owner on 2026-12-25.

| Finding | Decision | Where it goes |
|---|---|---|
| Unproven mated scores after shallow pruning | the deferral of 2026-12-11 is lifted for the investigation. Next engine task: reproduction and regression tests. No correction is approved | #495 |
| Saturated correction history | stays direction 2. The saturation is measured again independently before any conclusion about its mechanism, and no redesign is chosen | [search-development.md](../search-development.md) |
| Skipping late quiets when the static value is not above alpha | experimental candidate with its own row in the ledger, not accepted. It can also serve as the control for history pruning | [search-development.md](../search-development.md) |
| Fifty-move rule and the table | deferred until there is evidence that it costs points in games | this page |
| Independent prover for short mates | research hypothesis, separate from the qualification of any network | #533 |
| Exact four-man endings | stay with local tablebase probing, deferred | #524 |
| Extra computation on disagreements with a neural search | own research issue, with a bounded feasibility study and stops. Each run needs approval | #581 |
| Move quality on fixed positions as a screen | rejected as a screen, kept as a diagnostic | this page |

The order of directions in the ledger is unchanged, and so is the rule of one family at a time. The verdicts of Phase 25 and the production requirements are unchanged. The registered match of continuation history is untouched: reference `0c9d0f7a`, candidate `e6047930`, no game played. Between `0c9d0f7a` and `96e180d` no file under `src/main` changed, so the findings apply to the reference engine of that match as well.

## 1. Mated scores without a proof (#495)

Report B instrumented the search and logged every node that skipped a move through futility or losing-capture pruning and then returned a mated score. The input has 300 positions. Two were already over, and the other 298 were searched at 200,000 nodes with Classical. Empyrean I was not tested.

The counts reconcile. The log has 89 rows, which are 70 different pairs of position and distance. An exact solver refuted 49 of the 70 at the stated distance. Those 49 account for 65 of the 89 rows.

The review checked the claims again with separate code and python-chess ([verify_claims.py](2026-12-25-external-research-review-data/mated-scores/verify_claims.py)). At distances 1 and 2 all 58 verdicts agree, 48 false and 10 true. The 12 claims at distances 3 and 4 were not rechecked, and one of them is among the 49.

**A finding that report B does not mention.** The two rules fail in different windows:

Alpha is the value at the entry of the node here and below (`alphaOrig` in the code).

| Rule that skipped a move | Window of the node | False rows | True rows |
|---|---|---|---|
| futility only | ordinary | 27 | 7 |
| futility and losing capture | ordinary | 25 | 0 |
| losing capture only | alpha already in the mated range | 13 | 17 |

Futility pruning refuses mate-range windows, so all its cases sit in ordinary ones. Losing-capture pruning has no such test, and every one of its own cases has a mated score as alpha.

This matters for the repair. Report B recommends returning alpha in place of the mated score and says that this stopped the false claims. For the 52 false rows in ordinary windows that is plausible. For the 13 others alpha is a mated score too, so the parent still receives a mate score that nothing proves. These 13 rows are four positions, one of them logged ten times. In each, a single capture saves the side to move:

| Position | Rows | Returned score | Alpha | Only defence |
|---|---|---|---|---|
| `1rb2r1k/pp1Nb1p1/2pp2Q1/6Np/3P3P/4P1P1/PP3P2/R1B1K2R b KQ - 0 14` | 1 | -99,991 | -99,991 | `Bxg5` |
| `6k1/6P1/4KP1R/8/8/4P2p/6r1/8 b - - 0 62` | 1 | -99,990 | -99,946 | `Rxg7` |
| `8/7k/3P2p1/r6p/1r5P/6p1/R4bP1/7K w - - 0 46` | 1 | -99,993 | -99,991 | `Rxf2` |
| `4q3/1br1b2k/p5R1/1p2N2p/2p1P2p/2P4P/4Q1P1/7K b - - 1 35` | 10 | -99,991 | -99,946 | `Qxg6` |

One example of each mechanism, with the state that the log kept:

| | Futility | Losing capture |
|---|---|---|
| Position | `6k1/1b3p1p/1p4p1/1P6/P7/2b5/4rPPP/2R3K1 w - - 0 22` | `1rb2r1k/pp1Nb1p1/2pp2Q1/6Np/3P3P/4P1P1/PP3P2/R1B1K2R b KQ - 0 14` |
| Depth, ply | 2, 8 | 1, 7 |
| Alpha, returned score | -305, -99,990 | -99,991, -99,991 |
| Skipped | 15 quiet moves | 2 captures |
| Claim | mated in 1 | mated in 1 |
| Legal defence | 13 quiet moves, for example `h3` | `Bxg5`, the only one |

The log has no move history, no list of the skipped moves and no root position. A repeat of the deterministic run has to add them.

**Why a fresh search of such a position can miss the event.** At the root the node is a principal variation node with an open window, and neither rule applies there. The event needs a null window with this alpha, one or two plies of remaining depth, and a static value far enough below alpha. The static value includes the correction history, and the move order depends on the table and on the histories.

**Where the score goes, read from the code of `96e180d`:** the node returns it as a value below alpha and stores it as an upper bound (`Searcher.java:1911`). It also enters the correction history without a mate test (line 1917). The error is about 100,000 cp, which fills the entry in one step. The parent sees a mate in its favour, cuts, and stores a lower bound. Table cutoffs refuse mate-range scores since #287, and singular extension still reads the stored score. A mate score at the root ends iterative deepening.

**Update, same day:** the follow-up [2026-12-25-unproven-mated-scores.md](2026-12-25-unproven-mated-scores.md) repeated the log exactly, tested Empyrean I and found one false mate announcement at a root. It replaces the next paragraph.

**What was not shown.** No false mate at a root and no wrong move in a game. The bounded attempt of 2026-12-11 on #495 found none on 4,147 positions either. The 298 roots of report B gave three root scores of being mated in five moves or fewer, in two positions, all true.

**Two repairs were compared on scratch builds of report B, Classical only:**

| | Nodes to depth 13 | Known mates of 449 at 200,000 nodes | At 1,000,000 nodes |
|---|---|---|---|
| Reference | 4,393,349 | 259 | 319 |
| Conservative: neither rule prunes before a score above the mated range exists | +6.3 % | 259 (1 lost, 1 gained) | 316 (5 lost, 2 gained) |
| Alpha returned in place of the mated score | -2.0 % | 259 (none lost) | not run |

The mate counts are recomputed from [repair-comparison.tsv](2026-12-25-external-research-review-data/mated-scores/repair-comparison.tsv). The two node ratios are from the text of report B's reviewer.

**A candidate for the correction, not built and not verified.** Losing-capture pruning gets the mate-window test that its two neighbours have. A node that skipped a move returns alpha when its best score is in the mated range, and it leaves the correction history alone. After the first half, alpha at such a node is an ordinary score.

Several things are unknown. No build contains the first half, so its cost and its effect on the four positions were never seen. The log was written before the value was replaced, and no run shows what the parents received. The second half also withholds the 7 true rows of the futility rule at that depth. Its ordinary upper bound can still be too low when a skipped move was better, as with every futility cut today. Nodes where every move is skipped return before the counter and were never counted. A correction has to remove unproven mate results while proven mates stay visible, and no mate assertion may be loosened for it. #495 has the test plan.

## 2. Correction history (direction 2)

#267 named the causes in November: no decay, mate scores accepted, any bound accepted, and a pawn key without colour. It was closed with this part classed as a design choice that needs its own match. Nothing in the new material reopens it. The ledger already has the on/off test and the repair as direction 2.

The reported saturation rates use different denominators:

| Source | Evaluator | Search | Counted | At the 32 cp cap | Raw output |
|---|---|---|---|---|---|
| B | Classical | 31 bench positions, depth 13 | all reads, 11,856,004 | 65.7 % | included |
| B | Empyrean I | depth 12 | reads | 55 % | **missing**, not in the archive |
| A | Empyrean I | 800 searches of 100,000 nodes | main search calls not in check | 56 % | **missing**, not in the archive |
| A | Classical | 31 bench positions, one million makes | evaluations | 68 % | **missing**, not in the archive |

The clamp is the same everywhere: an entry of 8,192, which is 32 cp. One update adds the error times 16 per ply of depth, so an error of 512 cp divided by the depth fills an empty entry at once. At depth 5 that is about 102 cp.

Both rates for Empyrean I rest on report text alone. They are close to each other, but they come from different positions and count different things, so they do not confirm each other. An independent measurement with one stated denominator, for both evaluators, comes before any conclusion about the mechanism.

**What the frequencies say about unproven mates.** The run of section 1 logged 89 such nodes in 298 searches and 40.5 million search calls. The bench searches of report B end with 61,671 saturated entries in 31 searches, about 2,000 per search. That argues against unproven mates as the direct and dominant cause. It does not show that they have no effect further on: one such score fills an entry at once, the entry shifts the static value of every later node with the same pawns, and updates in the parents were not counted. The two runs also used different positions. #495 includes the direct count.

One observation is noted for the time when direction 2 is planned. Report A replaced the table by a constant of 21 cp for the side to move and got trees of 0.96 (0.87 to 1.06) of the normal size at depth 12, against 1.08 (0.97 to 1.22) without any correction, on 40 positions. Its raw output is missing as well. A constant is therefore a possible control. No redesign follows from this.

## 3. Late quiet moves with a static value at or below alpha (direction 1)

Report B skips a quiet move that late move reductions would reduce, before it is made, when the static value plus a margin is not above alpha. The margin is 40 cp for each ply of depth that would remain after the reduction, and zero when none would remain. The last build is `pre`, the patch in the data folder. Two earlier builds exist: one applied the rule after making the move, and one had no guard for pawn endings and mated scores. Numbers from an earlier build are marked.

Recomputed from the raw files:

| | Classical | Empyrean I |
|---|---|---|
| Median time ratio, 6 alternating pairs on a shared cloud machine | 0.90 (0.83 to 1.01) | 0.86 (0.83 to 0.90) |
| Search calls on the 31 bench positions, depth 13 | 0.847 | 0.855 |
| Main and quiescence nodes, as reported by the engine | 1.026 | 1.032 |
| Known mates of 1,050 at 1,000,000 nodes | 730 to 729 | 771 to 771 |
| Lost and gained | 10 and 9 | 11 and 11 |
| Mates in 3 or less lost | 2 (`mates-287`, `mates-354`) | 0 |

Both lost short mates are found at 10,000,000 nodes, `mates-354` one ply of search later. All 41 changed positions are listed in the data folder. The clock measurement is an indication at best. The ledger has the reason for caution about node counts: persistent history visited 18.7 percent more nodes and gained 21 Elo.

Most of the saved calls are children that reverse futility pruning would have cut at once. That is why the reported nodes do not fall. On 500 positions the build without guards made 15 to 17 percent fewer calls (report text).

The rule is an established technique, and report B shows by ablation on an earlier build that the margin of 40 cp per ply does nothing for the saving. It is close to late move pruning with a test of the static value.

**Status: experimental candidate, not accepted.** It is interesting for two reasons. The saving in search calls is a claim of its own that can be tested alone. And when history pruning is built, the same rule without history is the simple control that the history term has to beat. If a history rule replaces it one day, its own result is still recorded.

It overlaps with the third step of direction 1 and depends on the move order that continuation history changes, so it is screened again on the engine of the day. Before any match it needs:

- the native paired timing with both evaluators. If the time to depth 13 with Empyrean I is not below 0.95, there is nothing for a match to measure
- the tactical screen, with `mates-287` and `mates-354` explained
- a check of quiet defences and of zugzwang positions with pieces, since `mates-60` took 55 percent more nodes with Empyrean I in the build without guards (report text)
- a decision about pawn moves that the promotion extension would extend, which the rule skips

## 4. The fifty-move rule

At a halfmove clock of 75 and depth 11, queen against rook takes 1,967,641 nodes, and 123,811 at clock 0, a factor of 15.9. Bishop and knight take 4.1 times as many. Rook against knight does not change. The cause is known: from `clock + depth + 16 >= 100` on, the table stores nothing, the best move included, and reverse futility pruning is off (`Searcher.java:1906`, `:1962`).

Two separate things are lost. The stored move only helps the order, and keeping it is safe for the score. On 36 game positions with a clock of 60 or more it reduced the work at depth 13 to 0.85. Reusing scores with the clock in the key reduced it to 0.47, and it has to be shown safe for the clock and for repetitions first.

Exposure is small. In the recorded self-play sets 1.2 to 1.6 percent of the searched moves meet the condition, and most games that get there are drawn. In the four-man endings of 2026-12-23, 82 of 86 lost wins ended by the fifty-move rule, but only 25 of 3,049 games reached such an ending and none was given away. The finding is deferred. It comes back if conversion becomes a goal, with the stored move as the first step.

## 5. Evaluation

Phase 25 stays closed. Classical is the default, Empyrean I is optional, and `h512_s8_a` is a research network. Neither report contains evidence that changes a verdict of the phase.

| Open production failure | What the reports add |
|---|---|
| Short mates (`mates-60`, `mirror-4`), #533 | a prover for mates in 1 to 3, see below |
| Played endings of `h512_s8_a` | the three lost wins have four men, so exact tables would answer them. #524 is deferred |
| Memory above Classical | nothing |
| Threads, longer time controls, external engines for `h512_s8_a` | nothing |

**The prover is a research hypothesis of its own:** does bounded exact verification beside the selective search improve the engine? That can be tested with any evaluator. Whether a certain configuration qualifies for production is another question. An engine with a prover would be a new configuration with a complete qualification of its own under the unchanged requirements, and it would not alter the verdict on `h512_s8_a`.

The attempts so far changed pruning margins and stay rejected, so the idea is new here. The figures of report A have no raw output in the archive: the prover solved `mates-60` and `mirror-4` in 663 and 3,351 made moves, and 88 of 95 short mates that a network had missed with 5 percent of a million-node budget, or 54 with 1 percent. Report B tested a related idea, a mate search on a spare thread, and it changed no result on 160 fresh mate positions. That test ran with Classical only, and its mate search was heuristic, with reductions and losing-capture pruning still on. It is a warning that finding more mates need not change results, and no test of an exact prover. The prototype checks neither the halfmove clock nor repetitions, and it reported two mates that the fifty-move rule turns into draws. #533 lists what a test has to cover: repetition history, the halfmove clock, exact mate distance, resources, and the way a proof would enter the selective search. The prototype is kept as inert text in `mate-prover/`.

Both reports recommend more training data and a stronger network. That is a separate decision and is not taken here.

## 6. Can Vex correct a neural search where the two disagree?

Report A let the 15x192 Leela network search with 400 evaluations and compared it with Vex and Empyrean I on 962 positions. The criteria of the main comparison were fixed first, and the network chose better moves than Vex with a million visits: 0.0068 (0.0042 to 0.0094) and 0.0082 (0.0050 to 0.0113) in win probability per move, by Stockfish 19 and Stockfish 12. This is a search with 400 evaluations. The root prices of report A are a different proposal and use a single evaluation.

A later count was quoted as 14 against 72 strong preferences, of which a hybrid kept 4 and 65. It can be reconstructed exactly: Vex at 256,000 visits against the network at 400 evaluations, both graders above 0.05, and the hybrid is Vex with prices from the network's visit shares. Against Vex at a million visits the counts are 18 and 60, and the hybrid keeps 4 and 57. The hybrid therefore mostly repeats the network and loses most of Vex's better moves.

The review used the same saved moves for a first test of the idea ([analyse.py](2026-12-25-external-research-review-data/disagreement/analyse.py)). It is exploratory and runs on positions that were already used.

| Rule for choosing between the two moves | Gain over the network alone, Stockfish 19 | Stockfish 12 |
|---|---|---|
| One grader picks Vex's million-visit move when it is better by more than 0.02, the other grader scores | +0.0028 (0.0016 to 0.0042) | +0.0031 (0.0017 to 0.0047) |
| Vex's move whenever 256,000 and 1,000,000 visits agree | -0.0038 (-0.0060 to -0.0018) | -0.0049 (-0.0076 to -0.0024) |
| Vex's move whenever the network changed its mind between 100 and 400 | -0.0015 (-0.0029 to -0.0002) | -0.0021 (-0.0038 to -0.0004) |
| Both conditions together | -0.0010 (-0.0023 to +0.0001) | -0.0015 (-0.0032 to +0.0000) |

The first row is an exploratory upper bound under this metric. One grader chooses and the other one scores, which no engine can do during a game, so it is neither an achievable gain nor an Elo estimate. It says that there is room of about 0.003 per move, roughly 40 percent of the network's lead over Vex. The three simple rules lose. They are kept as baselines.

All of these rules are static: they choose between two finished searches. The open hypothesis is a different one, that extra computation triggered by the disagreement and aimed at the disputed moves can improve the decision enough to pay for itself. The saved data cannot test it, because nobody searched the disputed positions again. A separate research issue describes a bounded feasibility study: equal budgets for all arms, ordinary extra search and another trigger as controls, held-out games, and a stop at each stage. No novelty and no Elo is claimed.

## 7. Move quality as a test of search changes

Report B graded 1,500 positions for 15 changes with known match results. Reverse futility pruning, +51.5 Elo in its match, came out last of the 15 with z = -3.04. The rank correlation with Elo was +0.21 (-0.33 to +0.48), and one of 12 placebo readings passed 1.96. Twice the nodes, half the nodes and Empyrean I were told apart.

Such a panel can show gross harm. It neither approves nor eliminates a search candidate here, and the match policy is unchanged. A narrower predictor would need the historical changes as controls and changes it has never seen. For the same reason the offline figures of section 6 carry no Elo claim.

## Rejected or not taken further

| Idea | Reason |
|---|---|
| Learned gate for late quiet moves | beaten by the plain rule of section 3. The learned part saved 2 to 4 percent more calls |
| Audit-fitted gates for reverse futility | 5 percent over a hand margin. A second reviewer's versions all failed the mate gate |
| Smaller reductions from child value and threats | failed its own mate gate by one position, gain only in tactical positions |
| Network trained on Vex's own errors | failed both registered tests at small scale |
| One-look root prices as a feature of their own | passed offline, never played. Hides the only winning move of a pawn ending. Not taken further now |
| Refitting the output layer from a teacher during play | moves did not improve, in either report |
| Reuse of refutations by board footprint | 0.7 to 0.85 percent wrong at 3 percent coverage, its own bar was 0.05 at 20 |
| Fortress certificates | the abstraction is unsound, 0 of 234 positions certified |
| Rust or C++ rewrite | deferred. Both reports put its limit near 125 Elo, from assumed speedups |
| Tenfold speed target | stays closed |

## Where the reports disagree

- **A policy at the root.** Report A measures a gain with one evaluation. Two of its own nine inventors found none on 122 and 165 positions, and in report B a prior from eight times the nodes did not clearly beat plain Vex.
- **A mate prover.** See section 5.
- **What limits Vex.** Report A puts the larger share of the gap on the evaluator, report B sees two gaps of similar weight. Neither separates them cleanly.

## Unresolved

- Whether an unproven mate ever reaches a root or changes a move, with either evaluator.
- What share of the correction updates carries an unproven mate, parents included, and how often the entries are saturated with Empyrean I.
- Whether the time saving of section 3 exists on the native machine.
- Whether aimed computation resolves disagreements better than the same amount of ordinary search.
- Whether smaller loss on graded positions means more points in games.

## Reproduction

From the data folder. The scripts replay saved outputs and need no engine.

```
python reproduce.py                                              # sections 1 to 4 and 7, fails if a number differs
python disagreement/analyse.py disagreement/roots.tsv            # section 6
python mated-scores/verify_claims.py mated-scores/events.tsv     # python-chess, some minutes
sha256sum -c SHA256SUMS
```

A live repeat needs a build of `96e180d` with one of the two patches, which are inert text and not meant for a branch. `instrumentation-and-guards.patch` writes the node log with `-Dadv.log=<file>` and holds the two measured repairs behind `-Dadv.guard`. Its input is `positions.tsv` at 200,000 nodes, 64 MB hash and one thread, with a new game before each position.

**What cannot be reconstructed from this folder:**

| Number | Reason |
|---|---|
| Saturation of 55, 56 and 68 percent, constant of 21 cp | the raw output is in neither archive |
| Node ratios of the two repairs, +6.3 and -2.0 percent | text of report B's reviewer only |
| All results of the mate prover | the raw output is not in the archive. The source is, and it needs an engine build |
| The 160 mate positions of the spare-thread test, the share of moves near the fifty-move limit, the 500-position count of search calls, the 55 percent for `mates-60` | taken from the text. Inputs are in the private archive, not here |
| Moves of the network searches and all grades | saved as results. Repeating them needs the 15x192 Leela network, its search script and three Stockfish versions |
| Verdicts for the 12 mate claims at distances 3 and 4 | original solver only |
| The "rejected" table | conclusions of the reports, read and not recomputed |

## Evidence index

| File in the [data folder](2026-12-25-external-research-review-data/) | Content |
|---|---|
| [manifest.json](2026-12-25-external-research-review-data/manifest.json) | each claim with its source members, hashes, status and omissions |
| [reproduce.py](2026-12-25-external-research-review-data/reproduce.py) | recomputes the principal numbers and fails on a difference |
| [reports/report-a-opus.md](2026-12-25-external-research-review-data/reports/report-a-opus.md), [reports/report-b-sonnet.md](2026-12-25-external-research-review-data/reports/report-b-sonnet.md) | both reports, account and environment details removed |
| `mated-scores/` | node log, both sets of verdicts, input positions, checker, repair comparison, instrumentation patch |
| `late-quiet-pruning/` | patch, raw timings, every outcome of the tactical screen, every mate lost or gained, the two short mates at 10,000,000 nodes, search calls of the bench |
| `correction-history/classical-depth13.txt` | raw counters of the Classical row |
| `fifty-move/` | the four positions at three clocks, table policies on 36 positions |
| `mate-prover/` | source of the prototype, not compiled here |
| `disagreement/` | moves and grades of six players on 962 positions, analysis |
| `move-quality-screen/` | graded differences for 15 changes, controls and placebos, and the original summary |

All positions come from files that are already in this repository, or from searches of them. The archives with the raw dumps, scripts and transcripts are not in Git. They are listed in the manifest under logical names with their hashes. Two private copies exist outside the checkout, the second on another physical disk. On 2026-12-25 the second copy was restored to an empty folder. All original checksums matched, and both evidence archives unpacked to the same files. There is no copy off the machine. The transcripts of run A were never delivered.

## Independent review

One read-only review by Gemini Helium at high effort, of this page, the data folder, the ledger and dev entry, and the texts for #495, #533 and the new issue. It replayed both scripts and the checksums and ran no engine. It found no conflict with the decisions above and no private data. Its findings were checked against the sources, and all of them were accepted:

| Finding | Disposition |
|---|---|
| The new issue said that no engine code is needed, but the existing hybrid needs a build with root prices | corrected. The arm uses a private build that is never merged |
| A file on the two short mates came from the older build that applies the rule after the move | replaced by the results of the build under discussion |
| The margin of the late-quiet rule was described as growing with the reduction | corrected. It grows with the depth that remains |
| Acceptance rules of the new issue mixed thresholds and intervals, and one arm could confound trigger and resolver | rewritten. An arm with extra evaluations on disputes only was added |
| The unit of the held-out test mixed games and positions | one position per starting opening |
| The spare-thread mate search was cited without its limits | limits added: Classical only, heuristic search |
| The test task for #495 did not say how parents recognise an unproven score | a mark is passed up, and empty nodes are counted |
| Numbers from an earlier build without guards were not marked | marked, and the bench counts of the later build added |

## Related records

- [Search development: protocol and ledger](../search-development.md)
- [Strength testing budgets](../strength-testing-policy.md)
- [Short mates and pruning with Empyrean I](2026-12-18-empyrean-1-short-mates-and-pruning.md)
- [Production qualification of `h512_s8_a`](2026-12-23-h512-s8a-production-qualification.md)
- [Mate loss through reverse futility](2026-12-03-rfp-mate-loss.md)
- [Phase 25](../../../dev-entries/phase-25.md)
