# Where the remaining search efficiency gap of Vex comes from

Date: 2026-12-29. Develop `629a3abc`, last release v0.9.0 `d6e7c94d`, Stockfish 19 `edb0d9db`, chess22k 1.14 `189434c0`. **No game was played, no candidate was built and no engine code on develop is changed.** Every search used one thread and a 64 MiB table on WSL2 and was stopped by a count of moves. The counts are the evidence. Speeds were taken on a shared WSL host, are exploratory and say nothing about native Windows. Plan, scripts, patches and raw data: [2026-12-29-search-efficiency-gap-data](2026-12-29-search-efficiency-gap-data/README.md).

## Short answers

| Question | Answer |
|---|---|
| How fast do the trees grow? | Between 300,000 and 6,000,000 moves one more ply costs Vex 1.79 times the work, chess22k 1.48 times and Stockfish 19 1.32 times. |
| What changed since v0.9.0? | Develop reaches the same depth with 20 to 25 percent fewer moves. At equal work it also plays better with Classical. With Empyrean I the measured gain is about as large as its uncertainty. |
| Is the gap to Stockfish 19 search or evaluator? | Both. With Stockfish 18 as judge the evaluator accounts for 12 to 13 thousandths of expected score per move and the search for 7. |
| Does Vex's fast growth cost move quality? | That could not be shown. chess22k's search with the same network grows far more slowly and chooses moves of the same quality. |
| Which part of the search matters for quality? | The pruning of moves at shallow depth is the only group that met the rule fixed in advance. Reductions that use history come second. The attribution as a whole missed its own check, so it is a direction and no proof. |
| Is anything worth building? | One search candidate qualifies: let the history score decide in the existing skipping of late quiet moves. It is already on the list of directions. Its value in Vex is unproven and only a match can settle it. |

## Method

The unit is one move made on the board by the search, in the main search or in quiescence. It is Stockfish's own node count and chess22k's move count. Vex's UCI node count is a different unit and is not used. The three engines were instrumented with the same counters ([HARNESS.md](2026-12-29-search-efficiency-gap-data/HARNESS.md)).

Depth is not comparable between engines, because each one decides what a ply means through its reductions and extensions. The main measure is therefore the quality of the chosen move after an equal number of moves made. Growth and branching factors serve as diagnostics.

- **Growth:** 200 positions, searched up to depth 40 or until an iteration passed 5,000,000 moves.
- **Quality:** 3,000 positions from recorded matches, a separate search for each budget of 10,000 to 300,000 moves and 1,000,000 for four arms. Stockfish 18 judged every distinct move with 1,000,000 nodes for the position after it. The loss of a move is the expected score of the best judged move minus its own. This is the preference of a reference engine and does not prove which move is correct.
- **Search against evaluator:** the searches of Vex and Stockfish 19 each ran with Empyrean I and with Stockfish's network. chess22k's search also ran with Empyrean I.
- **Parts of the search:** Stockfish 19 with Empyrean I, with 14 groups of its rules replaced by Vex's rule or removed. This was done one group at a time and with all together, and then with all but one.
- **Vex's own rules:** 15 rules switched off one at a time.

All quality figures below are thousandths of expected score per move, with 95 percent bootstrap intervals over positions. A difference of about 2 to 2.5 can be seen, which for Vex is somewhat less than one doubling of the work. A single rule worth a few Elo cannot be seen.

## Growth by depth

Geometric mean of the moves made up to each completed depth:

| Engine | 8 | 10 | 12 | 14 | 16 | 20 | Growth per ply, 300,000 to 6,000,000 moves |
|---|---|---|---|---|---|---|---|
| Stockfish 19 | 2,846 | 6,657 | 16,515 | 48,133 | 141,999 | 604,420 | 1.316 [1.298, 1.334] |
| Stockfish 19, Empyrean I | 3,153 | 7,226 | 20,241 | 60,128 | 164,606 | 747,402 | 1.348 [1.328, 1.368] |
| chess22k | 11,350 | 32,670 | 84,558 | 217,068 | 508,327 | 2,061,417 | 1.482 [1.457, 1.508] |
| chess22k, Empyrean I | 12,366 | 36,342 | 98,998 | 246,941 | 585,203 | 2,069,647 | 1.500 [1.476, 1.525] |
| Vex develop, Classical | 16,292 | 58,736 | 205,075 | 671,606 | 2,015,205 | | 1.794 [1.759, 1.831] |
| Vex develop, Empyrean I | 16,831 | 61,008 | 210,587 | 674,234 | 1,984,314 | | 1.793 [1.757, 1.829] |
| Vex v0.9.0, Classical | 20,076 | 74,536 | 255,063 | 863,123 | 2,508,034 | | 1.813 [1.777, 1.852] |
| Vex v0.9.0, Empyrean I | 20,147 | 75,143 | 262,841 | 869,394 | 2,369,313 | | 1.791 [1.754, 1.828] |

The last filled cells of a row cover fewer positions (the counts are in `results/growth.txt`). Growth over two depths, sqrt(M(d) / M(d-2)), is there too for every depth. It stays between 1.79 and 1.90 for Vex develop from depth 8 to 16 with either evaluator. In Stockfish it falls from about 1.7 at depth 14 to 1.35 at depth 22.

The difference is widespread. Vex with Empyrean I grows faster than Stockfish 19 on 99 percent of the positions, and the difference of the medians is 90 percent of the difference of the means. It holds with many pieces on the board and with few.

## Progress since v0.9.0

| Develop against v0.9.0 | Classical | Empyrean I |
|---|---|---|
| Moves to depth 12 | 0.804 [0.758, 0.855] | 0.801 [0.751, 0.854] |
| Moves to depth 15 | 0.747 [0.702, 0.794] | 0.750 [0.706, 0.795] |
| Quality gained at 100,000 moves, Stockfish 18 / 19 as judge | +5.2 [2.0, 8.5] / +6.0 [2.7, 9.3] | +1.7 [-1.0, 4.3] / +2.0 [-0.8, 4.6] |
| Quality gained at 300,000 moves, Stockfish 18 / 19 as judge | +3.1 [0.2, 6.1] / +3.9 [0.9, 6.9] | +2.1 [-0.2, 4.5] / +1.4 [-0.9, 3.8] |

With Classical, develop at 100,000 moves plays as well as v0.9.0 does with 2.4 times as many (1.5 to more than 3). The rate of growth per ply is unchanged. What fell is the amount of work at each depth, and the counters show why: a zero window loop that fails low at remaining depth 4 to 8 now makes 8 to 11 moves where v0.9.0 made 20 to 24. The cause is the skipping of late quiet moves on the static value (#588). With that one rule off, develop makes 20 to 22 again, the same as v0.9.0 at each of these depths on the quality set.

## Move quality at equal work

Mean loss per move, Stockfish 18 as judge:

| Arm | 10,000 | 30,000 | 100,000 | 300,000 | 1,000,000 |
|---|---|---|---|---|---|
| Stockfish 19 | 16.5 | 10.7 | 7.8 | 4.5 | |
| Vex develop, Stockfish's network | 25.1 | 18.9 | 15.4 | 11.4 | 9.0 |
| Stockfish 19, Empyrean I | 35.6 | 27.2 | 21.7 | 16.8 | |
| chess22k, Empyrean I | 40.1 | 31.6 | 26.3 | 23.0 | |
| Vex develop, Empyrean I | 42.3 | 34.7 | 28.1 | 23.3 | 19.6 |
| Vex v0.9.0, Empyrean I | 45.5 | 34.7 | 29.8 | 25.4 | |
| chess22k | 46.9 | 37.2 | 33.2 | 29.2 | 25.4 |
| Vex develop, Classical | 60.1 | 51.2 | 42.9 | 38.4 | 34.0 |
| Vex v0.9.0, Classical | 63.0 | 53.8 | 48.2 | 41.5 | |

The gap between Vex with Empyrean I and Stockfish 19, taken apart:

| Judge, budget | Search part | Evaluator part | Whole gap |
|---|---|---|---|
| Stockfish 18, 100,000 | 7.0 [5.2, 8.7] | 13.3 [11.1, 15.6] | 20.2 [17.3, 23.3] |
| Stockfish 18, 300,000 | 6.7 [5.2, 8.1] | 12.1 [10.1, 14.1] | 18.8 [16.2, 21.5] |
| Stockfish 19, 100,000 | 7.7 [5.9, 9.4] | 12.7 [10.5, 15.0] | 20.4 [17.6, 23.4] |
| Stockfish 19, 300,000 | 7.1 [5.6, 8.6] | 12.1 [10.2, 14.2] | 19.2 [16.5, 22.0] |

The two parts add up: no interaction is different from 0. The ratio is 1.7 to 1.9, below the factor of 2 that the plan asked for before calling the gap mostly evaluator, so by that rule it is shared. In units of work, Vex with Empyrean I needs about 5 times as many moves (2.5 to 9.9) to match what Stockfish's search does with the same network at 100,000 moves. The two evaluator steps are larger than the measured range: more than 10 times at 100,000 moves from Empyrean I to Stockfish's network in Vex, and more than 10 times from Classical to Empyrean I. The second one fits the 308 Elo of Empyrean I over Classical in the v0.9.0 match.

On 600 tablebase positions every arm keeps the proven result in 98 to 100 percent of the cases at both budgets, where a random legal move keeps it in 52 percent. The set is too easy to rank the searches. It does show that none of them is broken in simple endings.

### Are the judges fair?

Stockfish 18 and 19 are relatives of one side. Bagatur 5.5c has its own search and a network trained on its own games. It judged 600 random positions from each comparison on which the two arms chose different moves at 300,000 moves:

| Comparison | Stockfish 18 | Stockfish 19 | Bagatur 5.5c |
|---|---|---|---|
| Stockfish's search over Vex's, both with Empyrean I | +16.7 [7.6, 25.6] | +17.4 [8.1, 26.5] | +17.5 [10.7, 24.7] |
| Stockfish's network over Empyrean I, both in Vex | +29.1 [20.3, 38.2] | +28.7 [19.6, 37.7] | +21.4 [14.6, 28.6] |

These are means over the positions where the arms differ, so they are larger than the figures above. The search gap is confirmed. The evaluator gap is confirmed in direction and comes out smaller, so the two Stockfish judges may favour their own network to some degree. That the evaluator part is larger than the search part rests on the two Stockfish judges. Bagatur's scores are turned into expected scores by a generic formula, so its sizes are rough. A repeat with 5,000,000 nodes on 500 positions of the search comparison agrees with the first judgement (correlation 0.92, +19.2 against +16.2).

## Growth and quality have different sources

Each row replaces one group in Stockfish 19 with Empyrean I. The share of growth is the part of the difference to Vex in the logarithm of growth per ply. The loss is quality lost at equal work, and the loss of the whole search gap on this scale is 6.4 to 6.9.

| Group, as it is in Vex or absent | Share of growth | Loss at 100,000 / 300,000, Stockfish 18 | Loss at 100,000 / 300,000, Stockfish 19 |
|---|---|---|---|
| Reductions only from depth 3 and the fifth move | 24% [18, 30] | 0.0 / +1.3 | +0.5 / +0.6 |
| Null move conditions and depth | 21% [16, 25] | +1.5 / -0.3 | +2.3 / -0.7 |
| No reduction of captures, of checks or in check | 14% [9, 19] | +0.7 / +1.6 | +0.8 / +0.9 |
| Check extension | 9% [5, 13] | +1.6 / +1.2 | +1.3 / +0.6 |
| Internal iterative reduction absent | 6% [2, 10] | +0.1 / +0.4 | +0.5 / +0.2 |
| Choice of quiescence moves | 4% [0, 9] | +0.5 / +0.1 | +1.2 / +0.1 |
| **Shallow pruning** | 2% [-2, 7] | **+2.4 [0.3, 4.7]** / +1.9 [-0.0, 3.8] | **+2.7 [0.5, 5.0]** / +1.1 |
| Capture and pawn history absent | 2% [-2, 7] | 0.0 / +0.7 | +0.1 / +0.4 |
| Table cutoffs in quiescence absent | 2% [-1, 6] | +0.7 / +0.8 | +0.1 / +0.5 |
| **Reductions without history and node context** | 1% [-4, 5] | +1.6 / **+2.8 [1.0, 4.6]** | +0.9 / +1.7 [-0.2, 3.6] |
| Singular extension of one ply, no multicut | -2% [-6, 2] | +1.0 / +1.4 | +0.9 / +0.6 |
| Table value and depth adjustments absent | -2% [-7, 3] | -1.1 / -1.0 | +0.1 / -1.7 |
| ProbCut absent | -4% [-8, 0] | -1.8 / -0.5 | -1.7 / -0.6 |
| Correction history absent | -17% [-22, -12] | +0.9 / +1.2 | +1.2 / +1.0 |
| All 14 | 87% [78, 97] | +9.1 [6.3, 12.0] / +9.2 [6.7, 11.8] | +8.9 [6.0, 11.9] / +8.2 [5.9, 10.7] |

**Growth.** Four groups carry most of what can be assigned: where reductions start, the null move, captures and checks exempt from reductions, and the check extension. None is above a quarter. The single shares add up to 60 percent and all groups together give 87, so a good part is interaction. The other direction shows the same: with all groups replaced but the singular one, growth rises to 132 percent of the difference. The disparity of 1.79 against 1.32 therefore has a few leading causes and no single one.

**Quality.** The four groups that drive growth have no loss at equal work that can be told from 0. The two groups with a visible loss contribute 1 and 2 percent of the growth. A search that spends less on each ply reaches a larger depth number, and that alone was not worth measurable quality here. The comparison with chess22k says the same from outside: growth 1.50 against 1.79 with the same network, and a difference in quality of -1.8 [-4.7, 1.1] and -0.3 [-2.6, 1.9] for Vex.

**The check of the attribution failed.** With all 14 groups replaced, Stockfish's search loses 9.1 and 9.2, about 140 percent of the gap to Vex. The plan allowed a deviation of a quarter. The hybrid is a somewhat worse search than Vex (by 2.7 at both budgets, interval [-0.4, 5.8] and [0.2, 5.4]). Stockfish's numbers are tuned around its own rules, and Vex's rules are not at their best among them. The single rows are measurements inside Stockfish and do not say what a rule would be worth in Vex.

Two arms were added after interim figures had been seen, to ask what one Stockfish group is worth in a search that otherwise has all of Vex's groups:

| One group given back to the search with all 14 replaced | Stockfish 18, 100,000 / 300,000 | Stockfish 19, 100,000 / 300,000 |
|---|---|---|
| Shallow pruning | +4.9 [2.2, 7.8] / +4.3 [2.0, 6.7] | +4.8 [2.1, 7.7] / +3.7 [1.3, 6.1] |
| Reductions with history and node context | +3.5 [0.7, 6.4] / +2.6 [0.5, 4.9] | +3.4 [0.6, 6.5] / +2.0 [-0.3, 4.3] |
| The first one compared with Vex itself | +2.2 [-0.6, 5.0] / +1.6 [-0.7, 4.0] | +2.5 [-0.5, 5.3] / +2.3 [-0.1, 4.8] |

Shallow pruning is worth more in the search that resembles Vex than in Stockfish's own. The last line is the caution: that hybrid is not shown to be better than Vex.

## Vex's own rules

Each rule switched off alone, with Empyrean I, Stockfish 18 as judge. A rule could go only if the upper end of its added loss stayed below 1.0 at both budgets. **None qualifies.** The largest losses are the exchange test in quiescence (+3.0 [0.3, 5.6] at 100,000) and reverse futility (+2.8 [0.3, 5.3] at 300,000). Late move reductions cost nothing measurable when switched off (+0.6 [-2.3, 3.5] and 0.0 [-2.4, 2.5]). Since #588 they touch only 11 percent of the moves in the main search, against 33 percent in v0.9.0 and 54 percent in Stockfish. All 15 rows are in `results/quality.txt`.

## Where the moves go

Mean over positions at the last depth completed before 1,000,000 moves. The classes overlap and must not be added.

| | Stockfish 19 | chess22k | Vex, Classical | Vex, Empyrean I | v0.9.0, Empyrean I |
|---|---|---|---|---|---|
| Moves made by quiescence, % | 8.7 | 13.7 | 13.7 | 10.7 | 8.5 |
| Below root passes that failed, % | 52.1 | 21.9 | 13.1 | 23.7 | 27.8 |
| Below moves tried before the cutting move, % | 46.5 | 39.2 | 39.8 | 38.2 | 34.8 |
| Cut on the first move, % of cuts | 86.0 | 80.7 | 89.7 | 89.6 | 89.5 |
| Below null move searches, % | 3.3 | 24.3 | 37.7 | 37.7 | 34.7 |
| Below repeats after a reduction, % | 30.5 | 23.3 | 19.6 | 17.8 | 18.0 |
| Below singular searches, % | 18.7 | 0 | 14.1 | 15.2 | 12.8 |
| Moves per loop that fails low | 4.7 | 8.3 | 6.3 | 5.4 | 8.0 |
| Extension plies per 100 main calls | 10.0 | 7.0 | 15.4 | 17.0 | 12.0 |
| Evaluations per move | 0.50 | 0.89 | 0.99 | 0.95 | 0.96 |
| Evaluations of positions already in the table, % | 0 | 7.6 | 11.1 | 12.4 | 10.0 |

Move ordering and failed windows, the usual suspects, are no worse in Vex than in Stockfish. Vex cuts on the first move more often and spends less below failed root passes. Its largest excess is the null move: 38 percent of its moves lie below null move searches, against 3 in Stockfish. Replacing Stockfish's null move by Vex's gives no consistent loss of quality, so this excess is demonstrated as work and unproven as a weakness.

The one computation that is plainly repeated is the static evaluation of a position whose table entry exists, 12 percent of all evaluations. Storing it in the table was examined on 2026-12-10, predicted to save one or two percent of the time and not recommended. This count gives no reason to reopen that.

## Are the evaluator swaps valid?

- **Calibration.** One factor, 2.70 Stockfish units for one centipawn of Empyrean I, equates the mean absolute value over 4,651 positions. It is a compromise: 3.3 fits the opening, 2.2 fits endings and 1.7 fits values near 0. The correlation of the two evaluators is 0.86.
- **Pruning thresholds.** They see a foreign evaluator through that factor. Changing the factor by 0.7 or 1.4 moved the loss by -1.4 to +0.4 at 100,000 moves, none different from 0, in both directions of the swap. The conclusions do not depend on the exact factor. Vex itself uses the same margins for both of its evaluators, although Empyrean I's values are about 1.5 times as large as Classical's.
- **Perspective and incremental updates.** Every fiftieth evaluation made inside real searches was computed again by a second implementation: 30,524 for Empyrean I in Stockfish, 65,140 in chess22k and 57,749 in Vex, with either side to move and with evaluations below null moves among them. They agree except in endings of at most 4 pieces with a bare king, which Vex gives to Classical on purpose. All 54,230 comparable values of Stockfish's network in Vex agree with Stockfish.
- **What is not the same.** Stockfish's network runs in Vex without the optimism term, and a swapped evaluator in Stockfish gets no damping by the fifty-move counter. Vex evaluates positions in check with Stockfish's network (7 percent of the sampled evaluations), which Stockfish never does. The swaps are good enough for the split between search and evaluator, and too coarse for a claim about one margin.

## Reading by the rules of the plan

| Rule | Outcome |
|---|---|
| Widespread if the medians hold at least 80 percent of the difference in growth | Widespread, 89 to 95 percent |
| Mostly evaluator if its part is at least twice the search part | Shared, ratio 1.7 to 1.9 |
| A search gap exists if the interval excludes 0 with both judges | It exists |
| The groups explain the gap if all together come within a quarter of it | They do not. They overshoot by 20 to 42 percent |
| A group is a demonstrated source with a quarter of the gap and an interval above 0 with both judges | Shallow pruning at 100,000 moves (38 and 42 percent). With 14 groups tested this alone is weak. The added arm supports it |
| Removal candidates | None |
| Opportunity: a demonstrated source, a direction that is open, at least a tenth of a doubling | Shallow pruning qualifies. Its loss inside Stockfish is roughly 0.8 of a doubling, with an interval that nearly reaches 0 |

## What follows

**The evaluator is the larger lever at equal work.** The headroom was measured with Stockfish's network, which is no candidate for Vex and ran at a third of the speed in this harness. The result ranks the two sources. It proposes no training.

**Changes that only reduce work have no quality evidence behind them.** Starting reductions earlier, a lighter null move search or fewer check extensions would make the depth number grow faster. Each was measured here at equal work and none showed a gain that can be told from 0. The null move formula (#493), internal iterative reduction (#587) and the node type reductions (#593) stay closed, and so does a table probe in quiescence.

**One search candidate is justified.** Vex already skips a late quiet move when the static value plus 40 centipawns for each ply left after the reduction does not exceed alpha. The rule treats all late quiet moves alike. Stockfish's version of the same test shifts the remaining depth by the history of the move and drops moves with very poor history outright. Vex has computed that history score by then, because it ordered the moves with it. This is the third step of direction 1 in [search-development.md](../search-development.md) (history pruning). The evidence suggests taking it before the second step (reductions from history). The order is a decision of the owner.

What the evidence does not say: the group that was measured also contains the exchange test for quiet moves, margins for captures and razoring. How much of its effect belongs to history is unknown. The prior written down for history pruning on 2026-12-28 was a gain of 7 Elo with a standard deviation of 5, from other engines.

**The smallest experiment that could validate it** has one changed term, behind its own `-Dvex.off` key. In `canPruneLateQuietOnStatic` the depth left after the reduction is raised or lowered by the move's history score. The rule as it is on develop is the control. The known mate screen comes first, because #587 and #593 both failed on a known mate. After it comes the standing match of the protocol, [0, 10] with Empyrean I. The equal work comparison of this study cannot replace the match: it did not resolve the whole step from v0.9.0 to develop with Empyrean I. At [0, 10] a true gain of 8 Elo passes two times in three and one of 5 once in three, so a negative result would not close the direction for small gains.

The study ends here. What remains needs games or native timing, and each of these is a separate decision.

## Limits

- Equal moves are not equal time. Stockfish evaluates half as often per move, and the speed of the engines differs. No figure here converts into Elo.
- The judges express a preference. Two of three are related to one of the engines compared.
- The budgets end at 300,000 moves for most arms, about 0.2 seconds of native Vex at the speeds of the [develop benchmark](2026-12-29-develop-benchmark.md). Nothing is known here about long time controls or several threads.
- The knock-outs measure an interacting system. Their losses must not be added, and a rule moved into another engine need not bring its measured value along. The sum of the single losses is too uncertain (8.1, from -12 to 29) to test additivity.
- The independent judge, the swap check inside searches, the growth of the knock-outs and the two arms with one group given back were added after interim quality figures had been seen. They are marked as addenda in the plan.
- The planned primary judge, PlentyChess, was not installed, and Stockfish 18 took its place before any quality run. The harnesses had no independent review. They are held by the parity checks in HARNESS.md, and the headline figures were recomputed by a second script that shares no code with the analysis (`check/recompute.py`).
- One arm was started twice by mistake when the runs were moved to fewer processors. Its partial output was deleted and the arm ran again from the start. All finished arms were checked for missing and double rows.
