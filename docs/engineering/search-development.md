# Search development: standing protocol and ledger

Search is the primary research direction since 2026-12-23. The work is continuous: it is not a phase, it has no end point, and a rejected candidate ends that candidate and not the programme. Phase 26 (`dev-entries/phase-26.md`), open since 2027-01-01, is about networks and the default evaluator and contains no search work. This page is the plan for every routine search candidate. A candidate gets one branch, one row in the ledger below and one short dev entry, and no plan of its own.

The page covers changes that alter the search tree on purpose. Tree-preserving optimizations, correctness corrections, evaluation changes, networks and releases have their own rules in `strength-testing-policy.md` (its section "What binds a change" tells the classes apart) and `performance-regression-gates.md`. The production qualification of networks is not affected by anything here.

## One candidate, step by step

1. **Choose.** Take the next direction from the order below. State the mechanism, check in the code that Vex lacks it, and check the ledger for an earlier attempt. One family at a time.
2. **Build** on its own branch, behind a `-Dvex.off` key. With the key off, the 31 bench positions must give the same move, score, node count and line as the reference, with both evaluators.
3. **Test correctness.** All suites pass. Two kinds of pin describe the shape of a search and move by design: node counts, and the best moves in `SearchRegressionTest`. They are recaptured once, each with its reason, and a new best move needs a depth probe or a tablebase that shows it does not give up a win or a draw. No other expectation is changed on a candidate's branch. One that looks wrong is examined on its own branch, against its history, and not to let one candidate through.
4. **Measure the cost** (advisory, see below).
5. **Run the tactical screen** (see below).
6. **Play.** Each match needs the owner's approval, the launch note of `strength-testing-policy.md`, and a seed that was never used.
7. **Record** the result in the ledger, whatever it is. A rejected branch gets an archive tag.

One independent review covers a risky change or a batch of routine ones. Reviews are not repeated.

## Cost measurements

Time to a fixed depth and node counts at a fixed depth are advisory for a change that alters the tree on purpose. They do not predict strength here: persistent quiet history visited 18.7 percent more nodes at depth 13 and gained 21 Elo, and quiescence capture ordering visited 1.3 percent fewer and showed no gain. The equal-time match decides.

Always measured and reported: total time and nodes on the bench positions, time per node, memory, allocation in the search, and any cost at startup or per `go`. Cost that a better implementation would avoid is removed before a match is proposed. By the time-odds slope of this engine (about 123 Elo per halving of the clock), one percent of speed is worth a little under 2 Elo.

The 5 percent failure limit stays binding for tree-preserving changes. The production resource limits in "What binds a change" of the testing policy bind every change.

## Tactical screen

This section applies from its merge on, to candidates registered after it. Candidates registered before it, among them #591, #598, #599 and #602, and the successors #609 (of #591) and #612 (of #598), keep the rules they were registered under. For the screen those are the rules of this section [as it was before the merge](https://github.com/coeusyk/chess-engine/blob/fc9ab02fd2e2b662fbb67ef36966ba96f1b20792/docs/engineering/search-development.md#tactical-screen), with the preregistered rules in the record of each candidate, and a repeat of their checks on a newer develop is judged by them too. No finished experiment changes its disposition.

The known-mate set (1,070 positions, 1,050 of them with a mate distance in the file, `step1.py tactics` in the data folder of `2026-12-18-empyrean-1-qualification`) runs at 1,000,000 nodes with Classical and with Empyrean I, on the reference and on the candidate. `tools/mate_moves.py` then looks at the move each build selected. It proves what it can under the rules of chess (fifty-move rule, third repetition with the game history, stalemate), checks every proof with python-chess and takes neither the file's distance nor a mate score as evidence. The method and its limits are in the [record of 2026-12-28](investigations/2026-12-28-verified-mating-moves.md).

For each position with a known mate, per evaluator, for reference and candidate:

| Category | Meaning |
|---|---|
| 1. Shortest mating move selected | Proved to force mate in the shortest distance. That distance is proved too. Where it could not be established, the move is not counted here |
| 2. Longer forced mating move selected | Proved to force mate in more moves than the shortest, with the distance |
| 3. Winning move without a proven mate | No mate proved within the exploration bound, and winning according to the judge. Beside it: judged not winning (the tactical losses), or no mate proved and not judged |
| 4. False mate announcement | A reported mate that is disproved, by either build. A report of mate in k moves claims that the mate comes within k, so a winning report is false only when the returned move does not force mate within k, a report of being mated only when some legal defence is not mated within k, and a mate that comes sooner than k makes neither of them false. It comes on top of the move's category |
| 5. Unresolved proof | The prover's budget ran out, at the shortest distance, at a longer bound, or for a report. Never a success and never a failure, with one reading that is not an exception to that: a move left unresolved at a longer bound is already proved not to be shortest and counts so in the primary comparison. It is never counted as a proved longer mate or as not mating |

The **exploration bound** for longer mates is the shortest distance plus 4 moves. It is set by the prover's cost. It is not a tolerance and not a threshold. A longer mate lands in category 3.

The **judge** is an external UCI engine at 1,000,000 nodes, one thread, with its hash cleared for every move. Its name and binary hash are printed. It says whether a move is winning (a mate score, or at least +200 centipawns), which is an engine's evaluation and no proof. The tool also prints the counts at +100 and +500. Stockfish 17.1 was used to set this rule up.

### Primary comparison

Category 1, "shortest mating move selected", paired by position, with the exact two-sided sign test. No extra moves are accepted. The two sides must have been searched at the same node limit: the tool gives no verdict otherwise, and prints the limit, which is 1,000,000 here. The tool prints it over the positions resolved on both sides, then the smallest and largest p over every way the unresolved ones could turn out (the same move on both sides turns out once). The verdict is a significant net loss or gain (p below 0.01), no significant difference, or **undetermined** when the ways the unresolved positions can turn out do not all give one verdict. It names the positions to resolve. An undetermined result is resolved with a larger `--budget` before anything else is decided.

Comparisons that also accept mates up to 1, 2, 3 or 4 moves longer than the shortest are printed as sensitivity analyses. They decide nothing.

### What follows from a finding

| Finding | Class | Consequence |
|---|---|---|
| Illegal move, or no move | defect | The candidate stops until it is fixed |
| False mate announcement of the candidate, winning or being mated | defect | As above, also when the reference makes one on the same position. The tool says which it is: **inherited** when the reference's report on the same row is false in the same direction (winning, being mated or mate 0, whatever the move and the distance), **new** when it is not, **origin unresolved** when the proof on the reference's report ran out. An inherited defect is not a regression of the candidate, and it is reported as a defect of develop too. The label never lifts the block |
| A mate report whose line is wrong, or whose first move is not the move returned | defect | The candidate stops until it is fixed |
| A repetition or fifty-move error, from any source | defect | The candidate stops until it is fixed |
| False mate announcement of the reference alone | defect of the reference | Printed as such. It does not stop the candidate |
| A mate report that stays unresolved | unresolved | Of the candidate: resolved with a larger budget before a match is proposed (exit status 3). Of the reference alone: listed, and it changes no status |
| Mated sooner than reported: a build reports being mated in k and the returned move is mated in fewer than k | diagnostic | Listed with the position, the move, the reported distance and the proved one, for reference and candidate. A proof that stays unresolved is listed as unresolved. Neither changes the exit status. The report itself is judged as in category 4, and its line as in the row on wrong lines: a line that plays out a mate after another number of plies than the report says is a defect |
| A mate in 3 or less that the reference reports or solves by a mating move and the candidate does not. A candidate move whose proof is unresolved is listed too and marked so | regression to explain | Searched again at 10,000,000 nodes and explained before a match is proposed |
| A significant net loss (p below 0.01) in the primary comparison | regression to explain | Lost positions searched again at 10,000,000 nodes and explained before a match is proposed |
| Primary comparison undetermined | no verdict | Resolved first |
| Positions gained and lost, tactical losses, every changed position | listed | Read, one by one |
| Mates reported gained or lost, depth and nodes of the mate iteration, truncated lines, wrong labels | diagnostic | Reported |
| Sensitivity analyses | diagnostic | Decide nothing |

A different discovery depth or node count is never a reason to reject.

The tool's exit status is 0 with no blocking finding, 1 with a blocking finding in the candidate, 3 when something is unresolved (a report of the candidate, or the primary comparison) and 2 when there is no verdict at all (rows that do not match, or a failed check of the prover). A lost short mate, a significant net loss or "mated sooner than reported" does not change the status.

### What the screen cannot see

- The positions have a halfmove clock of 0 and no game history, so the screen does not exercise an engine's handling of repetition or of the fifty-move rule. The prover's own handling is tested in `tools/tests/test_mate_moves.py`.
- It is made of known mates. A tactic that wins without mate, a defence and a quiet decision are not measured, apart from what legality and report checks catch on the other rows.
- One node budget. It says nothing about time or strength.
- A mate longer than the exploration bound counts as no mate proved.
- A negative verdict above 3 moves rests on the prover and on the reference jar's move generator, and so does a shortest distance above 4.

### Commands

```
python -I docs/engineering/investigations/2026-12-18-empyrean-1-qualification-data/step1.py tactics REFERENCE.jar NETWORK.nnue MATES.tsv reference.jsonl
python -I docs/engineering/investigations/2026-12-18-empyrean-1-qualification-data/step1.py tactics CANDIDATE.jar NETWORK.nnue MATES.tsv candidate.jsonl
python tools/mate_moves.py reference.jsonl candidate.jsonl --reference-jar REFERENCE.jar --candidate-jar CANDIDATE.jar --judge STOCKFISH --cache verdicts.jsonl
```

`--cache` saves time on a second look. The cached verdicts are not checked again: they are read as they stand when they name the same prover file, the same `mate_moves.py` and the same jar. A run that repeats a result independently leaves `--cache` out.

`MATES.tsv` is the mate list of the Empyrean I qualification, which is not in the repository. The reference jar is the pinned reference build, and its move generator does the proofs. When the candidate is a `-Dvex.off` key of the reference jar, run the second command with `JAVA_TOOL_OPTIONS=-Dvex.off=KEY` and leave out `--candidate-jar`. The tool needs python-chess and Java 21.

## Matches

| | Gain | Classical check |
|---|---|---|
| Evaluator, both sides | Empyrean I, with the vector module | Classical |
| Bounds, alpha = beta = 0.05 | [0, 10] | [-10, 0] |
| Maximum | 8,000 games | 8,000 games |
| When | first | only after the gain test accepts H1 |

Conditions are the standard ones: 5+0.05, one thread, Hash 16, six games at once, paired openings, native Windows or the qualified WSL2 setup, one match at a time, with the identity, isolation, fault and adjudication checks of the policy.

How to read them:

- **H1 at [0, 10]** shows a gain. It does not show a gain of 10. In a simulation with the formula of the policy and the maximum of 8,000 games, a true gain of 3 Elo passes about one time in six, 5 one time in three, 8 two times in three and 10 five times in six. Of the runs with a true gain between 3 and 8, a quarter to a third end without a decision.
- **H0 at [0, 10]** means that a gain of 10 is not supported. It does not show harm, and a small real gain can end here.
- **The maximum without a boundary** is inconclusive, and the change has no demonstrated gain.
- **H1 at [-10, 0]** rejects a loss of 10 in favour of no loss. It tolerates a small one: in the same simulation a true loss of 3 Elo passes more than half the time (57 percent) and a loss of 5 about one time in three. It is not proof of zero regression and is never reported as such.
- **A consequential regression with Classical** (H0 at [-10, 0]) stops the merge. Whether the change is adopted then is a separate owner decision.

A change that reads scores or score margins needs evidence with both evaluators, because the two do not share a scale of errors.

Refinements worth about 3 Elo cannot be resolved one at a time (about 27,000 games at [0, 5]). Three to five related ones are tested as one group, and a rejected group is dropped and not taken apart.

After about five accepted changes, or before a release: 2,000 games against the last release, 1,000 games at 20+0.2, and the endgame checks. The measured total is reported, never the sum of single results.

## Three states

- **Released** is what users have. Only the owner releases.
- **Develop** holds accepted search changes.
- **The research network** is chosen by network matches. An accepted search change does not reopen a verdict on a network, and the production requirements stay as they are.

## Order of directions

1. Quiet history: continuation history (accepted), then history pruning, then reductions from it
2. Correction history: on against off, then a repair (#267). It is next if the first family fails
3. Time by effort: stop early when most nodes went to one root move
4. Capture history, and reducing late losing captures
5. Internal iterative reduction
6. Reduction at expected cut nodes
7. Transposition table in quiescence, read-only first
8. ProbCut

Notes from the [external review of 2026-12-25](investigations/2026-12-25-external-research-review.md). The order does not change:

- **Direction 1:** the ledger has a new experimental candidate, skipping late quiets when the static value is not above alpha. It keeps its own row and its own question. When history pruning is built, the same rule without history is also its control.
- **Direction 2:** the saturation of the correction history is measured for both evaluators from raw counters. On the 31 bench positions 65.7 percent of the reads are at the cap with Classical and 58.0 percent with Empyrean I. Unproven mated scores ([#495](investigations/2026-12-25-unproven-mated-scores.md)) are 1 in 94,501 and 1 in 30,525 of the updates on the bench, at most 1 in 23,561 in any of the ten runs, and do not explain it. The [saturation study of 2026-12-26](investigations/2026-12-26-correction-history-saturation.md) found no change of pawn-key colouring, decay or signal filter that met its rule for predicting a 30,000 node search by the same engine, with correction history off, better than the present table, so no repair is chosen. Whether the pawn index carries information is undecided by its follow-up rule. The direction stays as written, on against off first.

**Direction 3** was studied on logged node budgets on 2026-12-26 and dropped before building ([record](investigations/2026-12-26-time-by-effort.md)). At an equal average budget the effort rule changed no fewer moves than the current stability rule scaled down. The share of nodes does predict whether the move will stay, and much of that is already in the stability count. Calls stood in for time, one time control was decided on, and a true difference under about one point of positions was likely to be missed. A native timed measurement or a study at a longer time control would be new evidence.

**Studies of 2026-12-28** ([record](investigations/2026-12-28-where-the-search-effort-goes.md)): thirteen studies of where the search effort goes, of two search rules, of the clock and of other routes, none of which played a game. The order and the criteria of this page do not change. No architecture experiment was found worth running. The reported node counter is not a measure of the work done, so the record suggests quoting search calls when a change's cost is described.

**Search efficiency study of 2026-12-29** ([record](https://github.com/coeusyk/chess-engine/blob/803d94d2a14ca29b7d78479c2aca1286cc342afd/docs/engineering/investigations/2026-12-29-search-efficiency-gap.md), tag `archive/search-efficiency-gap-20261229`): Vex, Stockfish 19 and chess22k compared after an equal number of moves made. No game was played. It moves history pruning ahead of reductions from history in direction 1 and changes nothing else on this page. The six result files can be reproduced from the archived data, but the full engine output is lost ([log entry of 2026-12-30](../../dev-entries/misc.md)).

- The gap to Stockfish 19 is shared between search and evaluator by the registered criterion. The evaluator is the larger measured part under the Stockfish judges.
- A lower branching factor alone has not been shown to improve the quality of the moves.
- The attribution to parts of the search failed its registered check: all groups together overshoot the gap. Shallow pruning was the one group that met the rule for a demonstrated source, and it contains more than history.
- None of the 15 search rules that were switched off qualified for removal.
- History in the skipping of late quiets is therefore the next search candidate. Its value in Vex is unproven, and it is neither built nor qualified before the upcoming release.

Closed until there is materially new evidence: the tenfold speed target, the four-man rule, the pruning-margin corrections for the network, parameter tuning campaigns, the null-move formula of #493, and table replacement.

## Ledger

Elo figures are self-play with Classical at 5+0.05 unless stated, with 95 percent intervals where the record has them. Screens and non-regression runs are not tests for a gain. Figures are never added up.

| Candidate | Record | Test | Result | Verdict |
|---|---|---|---|---|
| Principal variation search window | phase 21 | SPRT [0, 10], 13,118 games | +6.6 +/- 4.6 | released |
| Reverse futility pruning | #360 | SPRT [0, 5], 979 games | +51.5 +/- 18 | released |
| Persistent quiet history | #352 | SPRT [0, 5], 2,390 games | +21.3 +/- 11.1 | released |
| Late move pruning | phase 22 | SPRT [0, 5], 1,567 games | +30.7 (17.2 to 44.3) | released |
| Time stability correction | #380 | screen, 2,000 games | +17.4, standard error 6.2 | released |
| Root order from the table | #489 | screen, 2,000 games | +13.2 (2 to 25) | released |
| Partial root result | #383 | screen, 2,000 games | +2.4, standard error 6 | released |
| Pin-aware static exchange | #262 | non-regression, 5,713 games | +5.9 (-1.5 to 13.3) | released |
| No table cut inside the principal variation | #267 | non-regression, 1,280 games | +11.7 +/- 15 | released |
| Quiet queen promotions | #490 | screen, 1,000 games | +22.3 (5.7 to 38.9) | deferred. Failed under an older mate test, can be tried again |
| Improving flag at ply 2 | #468 | SPRT [0, 5], 10,000 games | +0.6 +/- 5 | inconclusive |
| Four tuned margins | #480 | SPRT [0, 5], 10,000 games | +3.1 +/- 5 | no demonstrated gain |
| Quiescence capture ordering | #267 | SPRT, stopped at 5,005 games | -1.8 +/- 8 | not merged |
| Table replacement policy | #290 | SPRT [0, 10], 3,552 games | -1.7 +/- 9 | rejected |
| Adaptive null-move reduction | #493 | none | mates found far later | rejected as written |
| Reductions aware of the principal variation | #494 | none | failed mate tests | closed, the general idea is not rejected |
| Reductions from quiet history | `archive/lmr-history-aware` | none | same mate one iteration later | never played, belongs to direction 1 |
| Quiet history split by side | `archive/persistent-side-history-352` | none | mates lost in one test game | never played |
| Continuation history, order of quiets only | `feat/continuation-history` (frozen, base `0c9d0f7a`) and `feat/continuation-history-22735a51` (the same rule on develop `22735a51`) | SPRT [0, 10] of the frozen build, void. SPRT [0, 10] with Empyrean I of the build on `a417664c`, 1,149 games. SPRT [-10, 0] with Classical of the same build, 411 games | **+21.8 (7.1 to 36.6) with Empyrean I, H1 accepted**, build on develop `a417664c`. With Classical H1 accepted: no loss of 10. Its +50.2 (23.5 to 77.6) is not an established gain, because the check was not a gain test. Both tests stopped early, so both sizes are likely overstated. No result for the frozen build: its run is void by its host check (6 of 29 samples disturbed, limit 5 percent). Rebuilt build against develop `22735a51`: nodes at depth 13 on bench31 0.929 with Classical and 0.976 with Empyrean I, no loss in mating moves played at 1,000,000 calls (p = 0.73 and 0.25), native time to depth 13 1.012 with Classical and 0.996 with Empyrean I, where develop against itself gave 1.008 and 1.007. Frozen build against its own base: 1.2 to 1.8 percent more time. On develop `a417664c`, with late quiet pruning: mating moves played 1,499 to 1,499 and 1,523 to 1,521, native time 0.957 and 0.977 | accepted by an explicit exception of the owner, merged with #602. One condition of its stop rule is met on two mates in 3 that neither build finds ([record](investigations/2026-12-28-continuation-history-requalified.md)). The owner admitted it to its gain test, seed 20261246, as an explicit exception, which is no pass of the qualification. **Gain shown with Empyrean I.** **The check with Classical passed.** `mates-801` is accepted as a known tactical regression, which stays unresolved |
| Countermove heuristic | #476 | none | 1.0 percent fewer nodes | archived, continuation history covers it |
| Longer thinking after a fail low | #521 | none | 17 changed decisions, about level | archived |
| Late quiets skipped when the static value is not above alpha | [review of 2026-12-25](investigations/2026-12-25-external-research-review.md), section 3; [record of 2026-12-26](investigations/2026-12-26-late-quiet-static-pruning.md); branch `feat/late-quiet-static-pruning`, key `late_quiet_static` | SPRT [0, 10] with Empyrean I, 4,082 games; SPRT [-10, 0] with Classical, 1,650 games | **+9.8 (1.9 to 17.7) with Empyrean I, H1 accepted.** With Classical +8.4 (-4.7 to 21.6), H1 accepted: no loss of 10, no gain shown. On develop with #584: key off gives develop's lines. Known mates at 1,000,000 nodes 729 to 728 with Classical (10 lost, 9 gained) and 769 to 768 with Empyrean I (11 and 10). At 10,000,000 nodes 4 of the 21 lost mates stay missed and 1 of the 19 gained ones stays missed by develop. The two mates in 3 missed with Classical (`mates-287`, `mates-354`) are found there. Time to depth 13 on a quiet native host 0.957 of develop with Classical and 0.811 with Empyrean I. On the build before #584: 0.934 and 0.860, search calls on the bench 0.85 and 0.86, mean depth at 1,000,000 nodes 13.20 to 13.72 and 12.88 to 13.38 | gain shown with Empyrean I and the check with Classical passed. Accepted, merged with #588 |
| Time by effort: shorter soft limit when most nodes went to one root move | [record of 2026-12-26](investigations/2026-12-26-time-by-effort.md) | none | simulation on logged node budgets, 1,478 held out positions: 0.12 points fewer changed moves than the current rule at the same budget, lower bound -0.50 | dropped before building |
| Aspiration fail-high carry-forward (the move that failed high is searched first in the next pass, left out of #489) | [2026-12-25](investigations/2026-12-25-aspiration-carry-forward.md) | none | calls to a fixed depth on 71 positions with each evaluator: geometric mean of the four set means 0.982 against a declared bar of 0.97, total calls up 0.9 percent | dropped before the mate screen, strength not measured |
| Skipped moves searched before a node claims to be mated | [#495](investigations/2026-12-25-mate-verification.md) | screens, 1,000 games with Classical and 2,000 with Empyrean I | -11.1, standard error 8.3, and +5.7, standard error 5.6, both PASS. A correction and no strength candidate. No unsupported mate claim left in 30,596 searches, bench nodes -0.1 percent with Classical and +3.3 with Empyrean I, known mates 730 to 729 and 771 to 769. Native time to depth 1.012 PASS with Classical, **1.061 FAIL** with Empyrean I | merged as #584 under an explicit owner exception of 2026-12-26 to the failed gate. Non-regression is not shown |
| Bounds from the mate distance: the window is clipped to what the ply allows, and moves that give no check are skipped when only a check can raise alpha (#612, before it #598) | [2026-12-28](https://github.com/coeusyk/chess-engine/blob/ffc252da76754193685a5595c496f02b80d22279/docs/engineering/investigations/2026-12-28-mate-distance-bounds.md), in the tag `archive/mate-distance-bounds-612` | SPRT [0, 10] with Empyrean I, 6,712 games | **H0 accepted, +2.0 (-4.2 to +8.1).** A gain of 10 is not supported, and no harm is shown. The check with Classical was not played. Known mates played went from 840 to 929 (Classical) and 858 to 926 (Empyrean I) of 1,050, none lost, with the mate iteration at 0.09 and 0.12 of develop's calls. The registered clause on longer mates was not met on any of four sets. Native time to depth 1.002 and 1.100, the second nearly all from one bench position | rejected as registered, not merged. Finding more mates is a tactical improvement and is no competitive acceptance. The exception to the longer mate clause permitted the matches and accepted nothing |
| Answer after a fail high (a cut iteration plays the move that failed high and was not searched again, where that is another move than today's and no move of the cut pass scored above its bound) | [2026-12-26](investigations/2026-12-26-answer-after-a-fail-high.md) | screen, 2,000 games with Empyrean I | +16.2, standard error 5.8, PASS against a fixed -9.2: no large regression, no gain claimed. Before it: offline study of 658 cuts: the failing move agrees with the full search in 261 positions, today's move in 97, static loss lower by 31 cp, 0.55 changed moves per 100 (0.16 with Classical). Second check: Stockfish 18 prefers the failing move by 0.029 expected score (0.016 to 0.042), undecided with Classical alone, and the printed bound holds in 48 percent of the later searches. On develop `ae50e6bc`: 651 of the 658 cuts, all other 1,200 cuts as develop, same bench nodes, known mates 729 to 729 and 769 to 769 | #356 amended by the owner on 2026-12-26, for a cut by the clock only. The clock only form was qualified again on 2026-12-27 (replay, fixed depth and UCI behaviour on shared runners), and its replay and fixed depth were repeated after develop `22735a51` was merged. On develop `a417664c` (with #588, 2026-12-28) the replay of the same 1,858 cut points changes 237, each as a marked bound with another move, and fixed depth equals develop. On develop `ea35fde3` (with #602 and #608, 2026-12-29) it changes 144, fixed depth and the known mates equal develop, and and the screen was played on that develop. Accepted, merged with #609. Classical was not screened |
| The root's first move as the answer of a search that scored no root move | [2026-12-28](investigations/2026-12-28-unscored-root-fallback.md) | screen, 2,000 games with Empyrean I | +4.3, standard error 5.6, PASS: no large regression, no gain claimed. The changed answer was not reached in any of the 241,308 moves. The evidence for the answer is a position study, 1,400 positions judged by Stockfish 17.1: mean gain 110 to 158 cp over the first generated move, in four cells. Fixed depth equals develop, native time to depth 1.003 with Classical and 1.005 with Empyrean I | accepted, merged with #608. Classical was not screened |
| Draw rules in quiescence: the fifty-move rule, a stalemate with 8 pieces or fewer before the delta cut, bishops on one square colour as dead material (#625, from #617 and #618) | [2026-12-29](investigations/2026-12-29-draw-rules-candidate.md) | screen, 1,000 games with Classical | -6.6, standard error 8.8, PASS against -14.5: no large regression, and a small one is not excluded. A correctness correction: 0 false mate claims in 60,000 searches near the fifty-move limit, develop makes 12. Bench nodes equal develop, native time to depth 0.998 with Classical and 1.010 with Empyrean I | accepted, merged with #625. Empyrean I was not screened |
| Internal iterative reduction: a node of depth 4 or more without a table move is searched one ply shallower (#587) | [2026-12-26](https://github.com/coeusyk/chess-engine/blob/80a3961a/docs/engineering/investigations/2026-12-26-ply-109-under-internal-iterative-reduction.md), in the tag `archive/internal-iterative-reduction-587` | none | the mate at ply 109 of `MateTtRepetitionRegressionTest` needs iteration 13 instead of 12. The mate screen gained 36 of 1,050 with Classical and 23 with Empyrean I, on an older develop | rejected, archived |
| The same reduction at principal variation and expected cut nodes only (#593) | [2026-12-26](https://github.com/coeusyk/chess-engine/blob/9559f343/docs/engineering/investigations/2026-12-26-node-type-depth-reduction.md), in the tag `archive/node-type-depth-reduction-593` | none | a mate in 3 of `UciGoMateTest` takes 1,569,388 nodes instead of 135,662. The second look after #588 is the [study of 2026-12-28](investigations/2026-12-28-where-the-search-effort-goes.md): the slowdown holds over 25 move orders, median 4.95 times | closed, archived |
| Quiet queen promotions ordered with the captures (#599, a port of #490) | [2026-12-27](https://github.com/coeusyk/chess-engine/blob/54c7adea/docs/engineering/investigations/2026-12-27-quiet-promotion-order.md), in the tag `archive/quiet-queen-promotion-599` | none | stopped by its registered rule on one expectation of `UnprovenMateScoreTest`, which #605 has changed since. It acts in 0.3 to 0.4 percent of entries, and the mate screen gives 729 to 735 and 769 to 775, not significant | deferred, archived. A return needs a new registration, a new screen on the develop of that day and an approved gain test |
| Razoring off for Classical | [studies of 2026-12-28](investigations/2026-12-28-where-the-search-effort-goes.md#candidates-that-stopped-on-mate-expectations) | none | solved within the recorded length at 240,000 calls on 500 held-out mates: 26 gained and 7 lost, 14 and 12 with the mate distance bound. With the bound at 1,000,000 calls on 1,550 mates: moves played 7 and 9, reported mates 44 and 23 (p 0.014) | no demonstrated gain on moves played, strength not measured, not built as a candidate |
| Read-only table probe in quiescence | [studies of 2026-12-28](investigations/2026-12-28-where-the-search-effort-goes.md#repeated-work-and-the-table) | none | 1.092 times the calls to the same depth at 1,000,000 calls, known mates level | saves no calls, strength not measured, not built as a candidate |
| Reverse futility skipped when the enemy attacks the king zone | [studies of 2026-12-28](investigations/2026-12-28-where-the-search-effort-goes.md#why-known-mates-are-found-late) | none | reported mates 751 to 770 and 790 to 833 on that study's harness, 1.00 to 1.36 times the calls to depth 13, not judged on moves played | lab form only, neither accepted nor rejected |
| ProbCut | [studies of 2026-12-28](investigations/2026-12-28-where-the-search-effort-goes.md#probcut-d03b78c4), commit `d03b78c4`, patch in the record's data folder | none | calls to a fixed depth 0.940 [0.859, 1.023] with Classical and 0.865 [0.735, 0.998] with Empyrean I (borderline, the upper end is at 1 within bootstrap noise), singular extensions 26 to 43 percent fewer, four assertions that are not pins of the tree's shape fail (three on a singular extension, one on null move pruning) | stopped before a match by its own rule, strength not measured |
| Multicut of the singular search when `singularBeta >= beta` | [studies of 2026-12-28](investigations/2026-12-28-where-the-search-effort-goes.md#multicut-of-the-singular-search-8a6d852c), commit `8a6d852c`, patch in the record's data folder | none | the move loops it would skip hold 1.30 and 0.93 percent of calls against a bar of 2. Calls to a fixed depth 0.960 [0.871, 1.035] and 0.871 [0.755, 0.977], the second undecided | stopped before a match at its gate on the skipped move loops, which does not bound the saving, strength not measured |
