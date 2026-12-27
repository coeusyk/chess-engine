# Where the search effort goes: the studies of 2026-12-28

Date: 2026-12-28. Refs #401. Develop `63c497ad`, and for one study `22735a51`, whose search is the same. Ten studies of the search and of the routes to a stronger Vex, run while a registered match held the development host. **No game was played by any of them, and nothing here is a strength or speed claim.** Every engine number is a move, score, line, node count or call count of one thread at a fixed depth or limit, or a test result. No search code on develop is changed by this work. Data, preregistrations, checks and scripts: [2026-12-28-where-the-search-effort-goes-data](2026-12-28-where-the-search-effort-goes-data/README.md).

## Questions and short answers

| Question | Answer |
|---|---|
| Where do the search calls go? | Ordering waste and late quiet moves are both large. How much of either could be avoided is far smaller or unknown. |
| Is the tree large because of the evaluator or because of the selectivity rules? | At equal nominal depth the rules set its size. This is close to true by definition and does not say what makes the search inefficient. |
| Is much work repeated that the table could have saved? | No. About 3 to 6 percent of calls, and no change that was built saved calls at the match budget. |
| Why are some known mates found late? | No single rule. On mates selected for being slow, most calls are in the iteration that reports the mate. When in it the mate score arrived was not recorded. |
| Can the cost of that iteration be reduced? | Yes, by any of three changes, so it has more than one part. Bounds from the mate distance are the candidate, with its own record (#598). |
| Were candidates stopped because mate search is expensive? | Only the two `go mate` time limit failures. The other recorded failures remain. |
| What does the known mate screen measure? | Reported mates, which is mostly the cost of finishing and proving a mate. It is blind to cost on positions it solves, and a change of move order alone moves it. |
| Is another architecture worth an experiment now? | No. |

## Method

### The Actions lab

The development host was playing a match and could run no engine, so engines ran on GitHub Actions from temporary `lab/**` branches that are never merged.

- A push to the branch starts `lab.yml`. The job builds the branch and develop as two jars, runs the study's script once per shard (at most 6 at once, 4 threads and 16 GB each, 120 minutes at most) and keeps the output for 14 days.
- One engine source serves every arm. Each variation or instrument sits behind a switch or a patch, so an arm differs from develop in one thing.
- Parity with the match baseline was shown in two ways. The develop jar built on the runner has SHA-256 `cfd8e2ffca73b512...`, the same as the baseline jar pinned for the registered match (read in the build log of one run each of seven studies). And each instrumented build, with its instrument off or passive, gave develop's move, score, node count and line on the 31 bench positions. The study of candidates on `22735a51` patched its jars and showed parity by lines on 71 positions and by the pinned node counts instead.
- **What it can decide:** moves, scores, lines, node and call counts at a fixed depth or limit, and test results that do not depend on time. It can reject a hypothesis about the tree.
- **What it cannot decide:** wall time, node rate, the time to depth gate, anything under a clock, and strength. The runner is shared. A test with a time limit passes or fails by the machine.

### Preregistration and checks

Each study wrote its question, a rival explanation, the measure, the rule that would falsify it and the budget before its first run, and appended later changes. Several analyses were added after data were seen, and where that bears on a number it is said below. Seven studies then had an adversarial check of their own, which recomputed from the raw files and tried to break the result. The three architecture studies were judged together by one separate review.

The first reading of a study was often wrong in a way the check found. This record states the corrected reading, and the [table of corrections](#readings-the-checks-corrected) says what was first claimed. The studies also [departed from their preregistrations](#departures-from-the-preregistrations) in places.

**Review of this record:** an independent review of commit `06266fe7` (Gemini Helium, high effort) recomputed eight central figures, all of which agreed, and returned two blocking, seven material and four minor findings. One correction round followed, with no second review. It added the stop and prune arms and the move order of #598's leaf extension arm to the mate cost section, Empyrean I to the candidates, the departures from the preregistrations and two data tables. It narrowed the wording on razoring off, on the aspiration and ordering oracles, on five rows of the falsification table, on the hybrid and baselines studies, on the third definition of a played mate, on the table size result and on the move order range.

### Terms

- **Call:** one entry into alpha-beta or quiescence, which is what `go nodes` counts. A position at the horizon is counted twice, once by each.
- **Reported nodes:** the UCI `nodes` value, which leaves out quiescence and nodes that are left before move generation.
- **Known mate screen:** 1,070 positions, 1,050 of them with a known mate, 1,000,000 calls each, Hash 64. **Held out:** 500 further mates (rows 1,000 to 1,499 of the mate file).
- **Reported mate:** the last completed depth has a mate score for the side to move. **Played mate:** the move returned is a mating move. Three definitions of "mating move" were used and they give different counts, see [below](#what-the-known-mate-screen-measures).
- **Sets:** bench31 (31 positions), middle40 (40 middlegame positions). Evaluators: Classical and the network Empyrean I. Ratios are geometric means over positions with a 95 percent bootstrap interval, unless marked otherwise.

## What a node count counts

Reported nodes are not the work done. On the bench at depth 13 the search made 5.37 calls per reported node with Classical and 5.38 with Empyrean I. Without the double count at the horizon it is 4.49 and 4.36, figures taken from the study's check and not backed by a committed table. Per position at depth 12 the ratio ran from 2.8 to 23.4. Moves made, null moves included, were 4.35 times reported nodes with both evaluators.

The factor depends on what is changed, so reported nodes can give the wrong size for a comparison and, in one case, the wrong sign. With one rule switched off at depth 10 (Classical):

| Rule off | Calls ratio | Reported nodes ratio |
|---|---|---|
| Late move pruning | 1.94 | 1.04 |
| Reverse futility | 1.80 | 2.46 |
| Quiescence SEE filter | 1.47 | 0.94 |
| Razoring | 1.00 | 1.14 |
| Reverse futility, razoring, futility and null move together | 6.35 | 9.48 |

The time to depth gate and the signature identity checks do not depend on this.

## Where the calls go

Every call of a search was attributed to its cause on 30 bench positions (the start position is left out because of an instrument defect) and 40 middlegame positions, at depths 10 to 23.

Each call counted once, by the outermost cause on its path, mean share in percent:

| Cause | bench31 Classical | bench31 Empyrean | middle40 Classical | middle40 Empyrean |
|---|---|---|---|---|
| in no waste class | 33.3 | 29.7 | 31.6 | 26.9 |
| moves searched before the cutting move | 23.4 | 16.0 | 23.9 | 19.2 |
| failed aspiration pass | 14.9 | 30.5 | 16.7 | 29.1 |
| null search that did not cut | 10.2 | 8.9 | 8.8 | 8.1 |
| zero window probe before a full window search | 10.5 | 8.5 | 10.9 | 9.3 |

- **Ordering waste is large as a count:** all calls below a move tried before the cutting move are 35 to 39 percent of the total. 89 to 90 percent of cut nodes cut on the first move, and plain quiet moves, 6 to 8 percent of the cuts, carry 56 to 61 percent of the waste.
- **What a better order would save is much less:** on the preregistered measure the saving was 22, 1, 22 and 27 percent in the four columns. Against other baselines, added later, it was 10 to 38 percent. It depends on the evaluator, the positions and the baseline. The oracle tried first, at each node, the move that had cut there in an earlier search of the same root. It was keyed by the position alone, so it carried moves across depths and windows, later iterations of the earlier search included, and it did not shrink the tree on 5 to 12 positions of a column. It is neither a buildable order nor a strict bound.
- **Late quiet moves are a large part of the tree:** removing them in hindsight removes 19 to 44 percent of calls. This is the size of that part of the tree and **not** avoidable work: at a node that fails low these are the moves alpha-beta has to search to prove its bound, so the removal is unsound pruning.
- **Where pruning stops:** at zero window nodes that fail low, 3.3 to 8.4 of 23 to 32 legal moves are tried at depth 1 to 3, and every legal move from depth 4. A reduced late quiet costs 1.2 to 1.5 calls at depth 4 to 6, where a deeper reduction has little to remove, but 10 to 13 calls at depth 9 and above, where such moves hold 7 to 10 percent of all calls.
- **No saving was shown for failed aspiration passes, in which 18 to 36 percent of calls sit.** The window oracle centred each window on the score the same depth had ended with in an earlier search. It did not remove the failed passes (4.83 to 4.13, 9.80 to 9.40, 4.12 to 4.22 and 7.15 to 6.25 a search) and on bench31 with Empyrean I it gave 1.45 times the calls. Aspiration switched off gave 0.97 to 1.04 times the calls, with intervals of about 0.73 to 1.30, which cannot exclude a 20 percent effect either way.
- **No consistent saving for failed null searches:** not trying null move where the same node had tried it in an earlier search without a cut gave 0.85 to 1.30 times the calls.
- Reduced searches that are repeated cost 3 to 4 percent.
- **Quiescence** holds 24 to 29 percent of calls. A table would have answered nodes carrying under 1 percent of all calls, and repeated positions carry about 2 percent.

## What sets the size of the tree

Calls at depth 10 with one rule off, over calls with all rules, on 71 positions (Classical, then Empyrean I): reverse futility, razoring, futility and null move together 6.35 and 6.80; late move reductions 4.77 and 4.52; late move pruning 1.94 and 1.95; reverse futility 1.80 and 2.37; quiescence SEE filter 1.47 and 1.33; null move 1.41 and 1.38.

Error added to the static value inflates the tree only when it is large. At depth 12, a standard deviation of 16 centipawns gave 1.07 [0.98, 1.16] times the calls with Classical and 0.97 [0.89, 1.06] with Empyrean I, and 64 centipawns gave 1.59 [1.45, 1.75] and 1.20 [1.03, 1.35]. The growth of calls per depth hardly moved (1.90 without noise, 1.88 at 64 centipawns, Classical). The share of Classical's tree that its own error causes could not be identified: the estimate ran from 8 to 32 percent with the assumed form. The preregistered idea that error matters through a parent and its child disagreeing failed: error shared by parent and child still caused half to three quarters of the inflation.

Changing the evaluator left the geometric mean at equal depth close to 1 (0.97 at depth 10, 1.12 at depth 12), but single positions differ widely: at depth 12 it was 0.89 [0.74, 1.07] on bench31 and 1.34 [1.04, 1.76] on middle40, and 29 of 71 positions differed by more than 1.5 times.

**The limit of all of this:** a nominal depth is defined by the selectivity rules, so more pruning gives a smaller tree at that depth by construction. Without late move reductions the tree is 4.8 times larger and solves fewer mates. Mates are decided at terminal nodes, so a material and piece-square evaluator solves about as many as Classical. Neither measure can weigh evaluation quality against selectivity.

## Repeated work and the table

On 71 positions at 1,000,000 and 5,000,000 calls, Hash 16 and 128:

- 34 to 45 percent of calls lie under a node whose position had already been searched to at least that depth.
- Only 3.0 to 3.5 percent (1,000,000 calls) and 4.2 to 6.2 percent (5,000,000 calls) lie under a node that a memory which never forgets would have cut. The rest are searches again because the stored bound does not fit the window, which no memory could have answered. That same category is also the largest part of the would-cut calls (about 2 to 2.6 percent of all calls), and no variation addressed it.
- No variation saved calls at 1,000,000. Calls to the same depth, over develop: read-only table probe in quiescence 1.092 [1.014, 1.182]; storing the returns of null move, razoring and reverse futility 1.075 [1.014, 1.138] (by table size 1.097 and 1.094 with Classical, 0.995 and 1.118 with Empyrean I, where there are no razoring returns to store); a fail low keeping the old table move 1.043 [0.983, 1.111]; aspiration off 1.020 [0.924, 1.128] on the geometric mean, although its summed calls are 1.49 times develop's.
- Both mate screens were level for the quiescence probe (729 to 729 with 11 lost and 11 gained, 769 to 769 with 8 and 8).
- A table of 2^24 entries (Hash 256) against 2^20 (Hash 16) saved about 8 percent at 5,000,000 calls: 0.921 [0.856, 0.997], with an upper bound that reaches 1 with another bootstrap seed. Against Hash 128 the larger table saved nothing (1.099 and 0.974), and the mean over all four cells is 0.976. At 1,000,000 calls it saved nothing either. It is not evidence for a change, and table replacement stays closed.

The preregistered hypothesis (at least 10 percent of calls repeated and avoidable, and one mechanism saving 5 percent) is not supported. The falsification rule asked for an avoidable share under 5 percent at Hash 16 and 1,000,000 calls. The main search gives 3.5, but with quiescence repeats added (an upper bound) Classical gives 5.2 [4.0, 6.8], so by that reading the rule is not met.

## Ordering signals and late quiet moves

A separate study recorded one in 61 of the quiet moves that late move reductions reduce (about 427,000 per evaluator) and asked which inputs predict that such a move raises alpha. It changed no tree. Log loss as a ratio to a model of depth, move index and the improving flag:

| Inputs added | Classical | Empyrean I |
|---|---|---|
| butterfly history | 0.998 | 1.000 |
| butterfly and two continuation histories | 0.962 | 0.961 |
| expected node type | 0.973 | 0.975 |
| board inputs (piece, pawn attacks, destination hangs) | 0.940 | 0.942 |
| static value against alpha, correction | 0.850 | 0.841 |
| everything known before the move | 0.764 | 0.749 |

Boosted trees did no better than added terms on the same inputs.

The judgement of the study then applied the condition of the static late quiet rule (#588), which the study had not included. The rule already skips 72 to 74 percent of the sampled moves, and on what is left each input known before the move adds only 0.3 to 2.5 percent. The proposal of one reduced depth built from these terms therefore does not survive as proposed. Three limits keep the history figures weak evidence: the histories were cold (a new game per position), the labels are the present search's own verdicts, and this counts moves and not calls. It lowers the expectation from history terms and is not a reason to drop them. #588 was in its registered match while these studies ran, and no result of that match is used here.

## The cost of mate search

Once a mate score is in the window the search differs in three ways, and the mate cost study had an arm for each: nothing bounds a line by the mate already in hand, the root goes on to prove its other moves, and static pruning and null move are off. On the screen at 1,000,000 calls, with the code of the study (Classical / Empyrean I):

| Arm | What it changes | Reported | Played (second definition) | Longer than the file | Calls of the mate iteration over develop | Calls of two depths after a first mate, over develop |
|---|---|---|---|---|---|---|
| develop | nothing | 729 / 769 | 910 / 925 | 21 / 18 | 1 / 1 | 1 / 1 |
| node bound | bounds the window at each node by the mate distance | 873 / 878 | 959 / 957 | 26 / 25 | 0.168 / 0.219 | 0.031 / 0.031 |
| both bounds | also skips moves without check when only a check can raise alpha | 933 / 929 | 970 / 970 | 35 / 28 | 0.090 / 0.115 | 0.006 / 0.006 |
| `stop` | ends the root iteration at the first winning mate score | 865 / 881 | 950 / 952 | 94 / 70 | 0.145 / 0.145 | 0.068 / 0.075 |
| `prune` | keeps static pruning and null move on for mate scores, no bound | 953 / 933 | 972 / 974 | 146 / 54 | 0.117 / 0.198 | 0.025 / 0.050 |

- **Each change alone removes most of the cost**, so the parts overlap and the study does not apportion it. No arm was built to be shipped except the node bound and both bounds, which are the two of #598. `stop` and `prune` are diagnostics, and both report far more mates longer than the file. A fifth arm applied the node bound in quiescence too, gained nothing and was dropped.
- **A fourth part** was not in the study. [The record of #598](https://github.com/coeusyk/chess-engine/blob/b407dd30/docs/engineering/investigations/2026-12-28-mate-distance-bounds.md) ran it: without the mating threat leaf extension, which acts only in mate windows, develop's mate iteration takes 0.398 (Classical) and 0.393 (Empyrean I) times its calls, and about twice as many of its reported mates are longer than the file.
- **Late mates:** on the 60 traced per evaluator, the iteration that first reports the mate grew by a median of 177 and 176 times over the one before it, against 2.4 times for ordinary iterations, and held a median of 98 percent of the calls spent to find the mate. These positions were selected for being slow (not found in 1,000,000 calls, found in 10,000,000), which favours a large jump, and the study never recorded when inside that iteration alpha became a mate score. Its check named the mate window as the rival explanation from the code, without measuring it.
- **The effect on moves is much smaller than on reports, and how much smaller depends on the definition of a played mate.** Under the second definition the net gain in moves is 28 to 34 percent of the gain in reports. Under the third it is 3.5 to 10.4 percent for the node bound (10.4 and 9.1 percent with Classical on the screen and on 1,550 mates, 4.6 and 3.5 with Empyrean I, from the study of candidates on `22735a51`). Under the first it is 37 to 54 percent in the record of #598.
- With every selective rule off, develop, the node bound and both bounds reported the same mate distance on all 741 positions that all three solved, which fits the argument that the two rules are exact and does not prove it.

The move bound was not preregistered, was chosen on the same positions it was reported on, and in the prototype wrote its window values into the correction history. The candidate built from the study (#598, draft) guards that write and tests both rules on held-out mates. Its figures supersede the ones above and are not repeated here. It is a candidate, not accepted.

## Why known mates are found late

The study took mates that develop does not find in 1,000,000 calls but finds by 10,000,000 (170 with Classical, 160 with Empyrean I) and traced 60 of each along the solution line, in the iterations before the discovery.

- No rule is the first block in a quarter of the cases on the preregistered half. Of 360 traced iterations, a rule blocked the line in 129, the search went off the line in 155, the line ran past the horizon in 72, and 4 followed it to the end. Among the 129, reverse futility at the defender is half (64).
- With one rule off at line positions only, calls to discovery fell to 0.84 [0.66, 1.02] and 0.73 [0.49, 0.99] without reverse futility, and to 0.58 [0.42, 0.78] and 0.80 [0.62, 1.00] with the line move ordered first (Classical, Empyrean I). A few positions carry these means.
- Late move reduction is rarely the first block on the line (3 of 360) but sits upstream of it in 63. Side lines were never switched.
- Lateness is usually not a depth deficit of several plies: the discovery depth is 4 or more above the mate length less the checks in 4 and 2 of 60.
- **The traced iterations are not where the calls go.** Most calls are in the discovery iteration, which the trace left out, and in 93 of 170 and 94 of 160 of these positions develop already returns the mating move at 1,000,000 calls. For those the move is not late, only the mate score is.

A guard derived from the leading block (no reverse futility when the enemy attacks three or more squares of the king zone) raised reported mates from 751 to 770 (24 gained, 5 lost) and from 790 to 833 (50 and 7), at 1.00 to 1.36 times the summed calls to depth 13. It is not judged on moves played: of the gains whose move is known, develop already returned the mating move at 1,000,000 calls in 9 of 20 and 14 of 34. It was not built as a candidate and was not measured with the mate bounds. The harness of this study counts 751 and 790 mates for develop where the other studies count 729 and 769. The difference was not reconciled, so these totals are compared only with each other.

## What the known mate screen measures

**It counts reported mates, and a report needs the mate iteration to finish.** On the screen and the held-out set together (1,550 mates) develop reports 1,071 with Classical and already plays a mating move in 1,508. The node bound alone raises reports to 1,291 and played mates to 1,528.

"Played" depends on which moves count as mating, so a count is only comparable under one definition:

| Definition | develop, Classical, screen (of 1,050) |
|---|---|
| 1: first move of a mate reported by one of three builds (from the record of #598, not backed by a table committed here) | 838 |
| 2: first move of a mate reported by any of six arms (check of the mate cost study) | 910 |
| 3: the move mates, by the rule below (study of candidates) | 1,020 |

The first two call a different winning move wrong for every arm. Under the third a returned move counts when it mates at once, when a mate line of any arm that replays to checkmate at the reported distance starts with it, or when Stockfish 17.1 (one thread, Hash 128, at most 3,000,000 nodes, that move alone at the root) returns a winning mate score for it that is not an upper bound. Every other case counts as not played, an unproved move included. A replayed line and a node capped mate score do not prove that the mate is forced. The definition depends on the compared builds only through their lines, and at 1,020 of 1,050 it has little room to show a gain: it shows losses well and gains poorly. The 838 of verified lines in `blocked-by-mates/mate-distances.txt` is another measure over 1,550 positions and is not definition 1.

**A change without intent moves the screen.** Develop with equally ordered moves permuted, four seeds: of 1,050 mates, 688 (Classical) and 734 (Empyrean I) were found under all five orders, 271 and 247 under none, 91 and 69 under some. A permutation lost 17 to 27 and gained 18 to 27 mates with Classical (16 to 20 and 12 to 20 with Empyrean I), for a net of +1, +3, 0, +5 (-8, +2, -1, +3). It failed "gained at least lost with each evaluator" in 2 of 4 seeds, and with Classical always lost a mate in 3 or less that was still missed at 6,000,000 calls.

**It is blind to cost on the positions it solves.** 7 to 12 mates found by both sides cost a permutation 4 times or more without the screen seeing it. #593 passed the screen and then ran out of the 30 seconds of `UciGoMateTest` in CI. No statistic over the whole set separated #593 from a permutation: over mates both find it took 0.87 times the calls and had fewer large slowdowns than a permutation has. On the failing position itself it was slower under most move orders, a median 4.95 times develop's calls over 25 orders and 5.42 over 9 fresh ones. The failure was therefore not bad luck on that position, and it is no sign of a general slowdown. The CI run is what caught it, after the development host had passed it.

A rule for judging one position that already raised an alarm (9 move orders each, median at least 3 times develop's, one sided rank sum p at most 0.01) is not established: its only hit on #593 is the position it was made on, it fired on none of 79 held-out positions for #593, it fired in 2 of 158 develop against develop comparisons, and its false alarm rate for a change that means nothing is not known.

## Candidates that stopped on mate expectations

The candidates that had ended on a mate test or a mate figure were ported to `22735a51` and run with and without the node bound, on the test suites and 1,550 mates per evaluator. The working idea was that the cost of mate search had stopped standard features. It is mostly false.

Mates on 1,550 positions with the bound on both sides, against develop (gained, lost), played by the third definition:

| Candidate | Classical reported | Classical played | Empyrean I reported | Empyrean I played | What remains with the bound | By the preregistered rule |
|---|---|---|---|---|---|---|
| #493, adaptive null move | +7 -38 | +3 -21 (p 0.00028) | +17 -33 (p 0.033) | +6 -7 | loses mates of its own with Classical | rejected, stays closed |
| #494, reductions aware of the principal variation | +32 -17 | +4 -4 | +25 -23 | +9 -3 | ply 109 and ply 123 expectations, a forced capture root mate found a ply later | rejected |
| #587, internal iterative reduction | +30 -27 | +3 -4 | +35 -19 (p 0.04) | +7 -2 | cold ply 109 mate at depth 13 where 12 is allowed | rejected |
| #490, quiet queen promotions | +8 -5 | +1 -0 | +10 -9 | +2 -1 | one recorded node window returns a looser, still true mated bound | rejected on that one mate distance fixture |
| history reductions (`archive/lmr-history-aware`) | +3 -5 | +1 -0 | +7 -9 | +0 -2 | warm ply 109 reports mate in 7 for mate in 6 | rejected on that one mate distance fixture |
| #593, node type depth reduction | +23 -23 | +5 -3 | +28 -11 (p 0.0095) | +5 -2 | no mate test fails | no own reason |
| razoring off | +44 -23 (p 0.014) | +7 -9 | already off | already off | no mate test fails | no own reason, see below |

- **The loss of played mates of #493 is Classical only:** 3 gained and 21 lost, against 6 and 7 with Empyrean I. Its reported mates fall with both. The study did not reopen the candidate and it stays closed.
- #587 is unrestricted internal iterative reduction. Its draft pull request rejects it, and the list of closed directions in the protocol page does not name it.
- **The narrow part that is a cost effect:** the `go mate` time limit that failed #493 and put #593 on hold. With the bound, the calls the test waits for fall from 329 million to 0.9 million for #493 and from 167 million to 5.4 million for #593. Develop with the same bound needs 0.09 million, so with both sides bounded the two are at 9.9 and 60 times develop.
- **The hold on #593 is not resolved.** With both sides bounded it needs 61 times develop's calls to its first mate on that position (5,402,181 against 88,050), against 10.5 times without the bound, and finds the mate at depth 11 where develop finds it at 9. A wall clock test would now pass, and the excess over develop is larger. "No own reason" above means only that no test with a depth or score expectation failed. Its passing of the ply 109 assertion and of the screen is not independent, since both were used to shape or qualify it.
- **#490 and the history reductions** fall under "rejected for its own reason" by the rule as written, although each has a single item that is not a lost mate. A softer reading was added after the data. Whether such an item should count is for the owner. #599, the rebuilt promotion ordering, has its own record and is not judged here.
- **Razoring off for Classical** had gained 26 and lost 7 held-out mates, counted as solved within the recorded length at 240,000 calls. With the node bound the same measure gives +14 -12, and moves played on 1,550 positions with the bound are 7 gained and 9 lost. Reported mates at 1,000,000 calls still show +44 -23 (p 0.014) with the bound, and moves played are near their ceiling. There is no demonstrated gain on moves played, and strength is not measured. These measures do not reject it either.

The readings are for the node bound alone, not for the code of #598.

## Other routes

Three studies asked whether something other than more search features is worth an experiment. None played a game.

- **Hybrid with a neural search** (from saved moves on 962 reused development positions): not a development direction now. Graded by Stockfish, the moves of a public network at 400 evaluations scored 0.0068 and 0.0082 higher in expected score (two graders) than those of Vex at 1,000,000 visits. This is not a game or strength result. With one grader picking between the network's move and Vex's and the other scoring, the choice added about 0.003 over the network's own move. As a place to spend more search, the positions where a second Vex search (two lines) names another first move were about as good as an equal number of the positions where the network disagrees. Without that thinning the network's larger set collected 0.0008 to 0.0022 more. Both comparisons were added after the data. The question turns on one unmeasured fact, how many evaluations per move such a network gets on the GPU of the host. Measuring it needs software the owner decided not to install for #581 at present.
- **Redesign of the search decisions:** the single price for a late quiet move fails as proposed (above). Correcting a reduced depth from the value after the move has little to act on: after the static rule, 78 percent of the moves left are already at depth 1. Staged move generation is a separate speed item whose tree preserving part has a ceiling of about 4 percent of time, under the noise line of the gate.
- **Simple routes:** the queue of standard search features survives as the default. It is the ledger's own order in other words, and it is a match programme, not an experiment. Its expected Elo figures rest on an assumed prior. In a simulation that assumes a prior of mean 4 and standard deviation 7 Elo per candidate, a cap of 16,000 games in place of 8,000 at [0, 10] raises expected adopted Elo over 12 candidates by about 9 percent (6 percent with a higher draw rate). Its preregistered rule, at least 10 percent from some design, is met by [0, 5] with a cap of 20,000 (19 and 16 percent), not by the 16,000 cap. Either needs a tooling qualification and an owner decision. A screen of 4 threads against 1 is the only proposal that would be measured in games. None was played, and it needs approval.

The judgement: **no architecture experiment is worth running now.**

## Readings the checks corrected

| First reading | Corrected reading | How it was found |
|---|---|---|
| Ordering waste and late quiets are two avoidable sources of similar size | The late quiet figure removes moves the proof needs. It is the size of part of the tree, not avoidable work | the removal was read in the instrument's code |
| A better order would save 21 to 40 percent | 22, 1, 22 and 27 percent on the preregistered measure, which the first report left out | recomputed from the records |
| Network knowledge finds about 6 percent more mates | **Refuted.** Razoring is off on the network path. Against Classical with razoring off, Empyrean I gains 20 and loses 36 of 1,000 (604 against 620) | routing read in `Searcher`, mate files paired |
| Razoring off gains known mates and is a candidate for removal | The 26 and 7 do not survive the node bound and there is no demonstrated gain on moves played. Reports at 1,000,000 calls still show +44 -23. Strength is not measured | the later study with the node bound and moves played |
| Static value pruning errs no more often than search decisions | The two samples differ in margin size, and by margin band the comparison goes both ways. The same measure misses the damage of razoring | recomputed by margin band |
| The four static rules cost mates, about 2.2 times in nodes | With Classical it is mostly razoring: 1.7 times at 30,000 calls, 2.2 to 2.3 at 240,000, the latter extrapolated. With Empyrean I, where razoring is off, removing the four adds 28 mates of 1,000 against 70 | per rule arms |
| Calls are 5.4 times reported nodes | 4.49 and 4.36 without the double count at the horizon. The signs stand | recomputed |
| Changing the evaluator barely changes tree size | True of the geometric mean only | per position spread |
| Work is repeated but cheap because unstored reverse futility nodes are cut again at once | **Wrong in calls.** Those repeats hold 0.5 to 0.7 percent. The gap is searches whose stored bound does not fit | decomposition by calls |
| A fail-low table move is worse than none, and repairing it could save about 1 percent | Neither is shown: the node groups differ and the call weight was not measured | depth matched comparison |
| No counterfactual, and avoidable work under 5 percent | The 10 percent hypothesis is not supported either way. With quiescence repeats added, one cell reaches 5.2 percent, above the 5 percent line of the falsification rule | rule re-read against the data |
| Ordering the solution move first is the largest line effect | Not for Empyrean I, where reverse futility is larger | the study's own table |
| No rule reaches a quarter of first blocks | One half of one evaluator has reverse futility at 25.3 percent. The preregistered half holds | recomputed |
| Late mates are late finds | In more than half, the mating move is already returned and only the report is late | the excluded iteration was measured |
| The mate bounds gain 204 and 160 mates and lose none | True of reports only. On moves played 62 gained and 2 lost, 49 and 4 (both bounds) | move returned instead of score |
| Part of #593's mate gain was mate cost | True of reports (+28 and +26 become -2 and +17). On moves played +10 becomes -1 with Classical, but +3 becomes +7 with Empyrean I | the same comparison on moves |
| The history reductions' item is what develop does itself on a warm repeat | **Wrong.** The failing assertion is the first warm search, where develop gives mate in 6 and the candidate mate in 7. The repeat, where develop gives 7, is allowed 7 | the test's lines against both outputs |
| #593 has a clean record and its hold was a cost effect | The hold is not resolved: 61 times develop's calls with both bounded | calls of both sides compared under one setting |
| #490 and the history reductions have clean mate sets | By the preregistered rule both are rejected. The softer label was added after the data | rule re-read |
| The single position rule raised no false alarm in 43 | In one direction only. The other direction gives 1 of 43, and there is no true positive out of sample | labels swapped |
| The `go mate` assertion fails a neutral change about 1 time in 40 to 1 in 6 | It can fail one, but the upper figure is not supported: on the interval the test limits, 1 of 24 orders was above 3 times | interval used by the test |

Smaller ones: the late quiet study's best move changes could not be attributed to the removal; the table study's mate screen row for Empyrean I transposed lost and gained (14 lost, 23 gained); one claim about #494 (a root mate at depth 7 for 6) rests on its older record and was not measured on `22735a51`.

## Hypotheses and what their rules decided

"Falsified" below means that the rule written for it was met.

| Hypothesis | Outcome |
|---|---|
| One class of waste dominates the calls | not decided by its own rule; two sources are large and neither dominates |
| Failed aspiration passes and failed null searches are avoidable work | not preregistered and not decided; no saving was shown |
| The table forgets a material share of useful work (10 percent of calls) | not supported; the falsification rule is met on the main search share and not with quiescence repeats added |
| A read-only table probe in quiescence saves calls | its prediction failed: 1.092 times the calls, where a ratio of 0.90 or lower was expected |
| Evaluation noise is a material part of the tree | not decided by its own rule: neither falsified (the upper bound with Classical is 1.16 against a limit of 1.10) nor supported |
| Selectivity rules move the tree more than noise does | supported by its rule, and close to true by definition |
| Error that parent and child do not share is what costs | its prediction failed (no number had been set for "much less") |
| One selectivity rule on the solution line delays late mates | falsified on the preregistered half |
| A heavier tail of #593 shows on the whole screen | falsified |
| The twelvefold `go mate` cost of #593 was one draw from a wide distribution | not falsified by its rule, since develop's own orders also exceed 3 times (3 of 25). The rival, that the slowdown is systematic on that position, is supported |
| Candidates ending on mate expectations were stopped by mate cost | falsified by the written rule for #493 only. #494 and #587 keep depth and distance failures with the bound, #490 and the history reductions one item each |
| A nonlinear model is needed to choose late quiet reductions | falsified, with trees that were badly fitted to a rare label |

## Departures from the preregistrations

The preregistrations, with their addenda, are in the data folder.

| Study | Departure | Recorded as an amendment |
|---|---|---|
| effort | the preregistered ordering ratio was left out of the first report in favour of one against a later baseline | the added runs are, the replacement is not |
| late discovery | the quiet solution line was Vex's own, where Stockfish's was preregistered | no |
| evaluation or selectivity | the second reference for pruning errors was computed and left out of the report | no |
| mate cost | the move bound arm was added and the quiescence arm dropped after the first screen, with no held-out set | no |
| blind spot | the first single position rule was rejected and replaced by one devised on the data that rejected it | yes |
| candidates | a softer label than "rejected" was given to two candidates after the data | no |
| redesign | more repeats were run than the one allowed | no, only the study's report says so |

## What has not been measured

- The strength of anything here. No game was played.
- Time per call, native time to depth and memory of any variation.
- Behaviour at the depths and table pressure of real games beyond what the budgets above cover, and at several threads.
- What slows the side lines that late mates lose time in.
- Whether the quiescence probe's deeper leaf values are worth Elo.
- Defensive sight: every mate position is one with a mate to play, apart from five zugzwang positions.
- Whether quiet, non-mating decisions are found late. The 22 rows collected for it support no conclusion: an outside judge preferred the later move in 8 of 9 with Classical and 4 of 13 with Empyrean I, and the solution line used was Vex's own, not the judge's as preregistered.
- The reverse futility king guard on moves played and on the engine with the mate bounds.
- Why #593 searches its failing position so much longer.
- Evaluations per move of a public network on the host's GPU.

## What follows for the order of directions

**The order, the acceptance criteria and the thresholds of [search development](../search-development.md) do not change on this evidence.**

- Direction 1 (quiet history) keeps its place. Ordering waste is large as a count and what a better order saves is uncertain. Recorded inputs make history the weakest useful predictor of a late quiet raise, on cold histories and counted in moves. Only the continuation history match can say what it is worth.
- Direction 6 (reduction at expected cut nodes): the hold on #593 stands.
- Direction 7 (table in quiescence): the read-only form saved no calls and its direct ceiling is 1 to 2 percent of calls. Any value would have to come from the deeper leaf values, which only a match shows.
- Closed directions stay closed: #493, #587, table replacement, and the others listed in the ledger.
- The mate bounds (#598) are a separate candidate. They change how cheaply mates are reported and `go mate`, and on moves chosen their effect is smaller than the reports suggest.
- For the owner to know, with no change proposed: the loss of played mates that the study of candidates found for #493 is with Classical only, and #493 stays closed.
- For measurement: quote calls and not reported nodes when a change's cost is described, report played mates beside reported ones (proposed in the protocol page, for the owner to decide), and judge a suite criterion on a CI run.

Other work of the same period has its own records and is only linked: [#591](https://github.com/coeusyk/chess-engine/pull/591) (the answer after a fail high), [#597](https://github.com/coeusyk/chess-engine/pull/597) (a game longer than the history arrays), [#598](https://github.com/coeusyk/chess-engine/pull/598) (bounds from the mate distance) and [#599](https://github.com/coeusyk/chess-engine/pull/599) (quiet queen promotions).
