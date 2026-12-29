# Preregistration: where the search efficiency gap of Vex comes from

Written 2026-12-29, before any harness was run. Later changes are appended under "Addenda" with their reason. Baseline: develop `629a3abc`, last release v0.9.0 `d6e7c94d`. No game is played, no candidate is built, nothing on develop changes. Every search has one thread and runs on WSL2. Counts are the evidence. Times are exploratory and are no native Windows result.

## What is new here

Earlier work compared engines on different positions, in different units or by nominal depth (tenfold study of 2026-12-15, node accounting of 2026-12-29), and measured Vex's waste classes against itself (studies of 2026-12-28). Neither separated the search from the evaluator across engines. This study does, by running the same evaluator under each search at an equal number of moves made.

Closed directions stay closed: table replacement, pruning margin corrections, #493, #587, #593, a quiescence table probe, ProbCut and the multicut in the forms that were tried, the tenfold target. A result here reopens one only if it changes the original reason.

## Questions, measures and rules

**Q1. Growth.** For each engine with its default evaluator (Vex also with Empyrean I): cumulative moves at each completed depth. Growth per ply = sqrt(M(d) / M(d-2)), geometric mean over positions that completed both depths, with a 95 percent bootstrap interval over positions. Reported by depth and by amount of work done, because the same depth is not the same search in two engines.

**Q2. Concentration.** Share of the total work and of the excess growth held by the worst tenth of positions, the spread between positions, and growth by game phase. "Widespread" means that the median position of Vex grows faster than the median position of Stockfish 19 by at least 80 percent of the difference between the geometric means.

**Q3. Progress.** Develop against v0.9.0 with both evaluators: ratio of moves at equal depth (same engine family, so depth is nearly comparable, and the change of rules between them is named), and move quality at equal moves.

**Q4. Quality at equal work.** Budgets of 10,000, 30,000, 100,000, 300,000 and 1,000,000 moves. Every distinct move is judged from its child position by an engine that is not one of the compared ones (PlentyChess 8.0.0, primary) and by Stockfish 19 (secondary, not independent of the Stockfish arms). Loss = best judged move of the position minus the played move, in expected score of the judge's own win, draw and loss figures. This is the preference of a reference engine and not proven correctness. Proven correctness is measured apart, on tablebase positions with at most five pieces.

**Equivalent work factor** of arm A over arm B at budget N: the factor f so that B at N*f has the loss A has at N, by interpolation of B's loss against log budget (monotone fit). Beyond the measured range it is reported as a bound and not extrapolated.

**Q5. Search or evaluator.** Two by two: search of Vex or Stockfish 19, evaluator Empyrean I or Stockfish's network, at each budget. Search part = mean over evaluators of the paired difference in loss between searches. Evaluator part likewise. Interaction reported. chess22k's search with Empyrean I is a third, simple search. The scale of a foreign evaluator is fixed by one factor that equates the mean absolute static value on a calibration set that is not used elsewhere. Sensitivity: the factor times 0.7 and 1.4 at one budget.

Reading rule, on the paired bootstrap interval at 100,000 and 300,000 moves:
- The gap is **mostly evaluator** if the evaluator part is at least twice the search part at both budgets, and **mostly search** in the opposite case. Otherwise it is shared.
- A **search gap exists** only if the interval of the search part excludes 0 with both judges.

**Q6. Which part of the search.** Only if a search gap exists. Stockfish 19 with Empyrean I is taken apart towards Vex in named groups, one at a time and all together. "All together" is the check of the explanation: if it is not close to Vex (within a quarter of the gap), the groups do not explain the gap, and that is reported as the result. A group is a **demonstrated source** if removing it alone costs at least a quarter of the search gap at 100,000 or 300,000 moves with an interval that excludes 0 with both judges. Up to 12 groups are tested, so a single one just past 0 is not called demonstrated: the rule asks for the size as well.

**Q7. What Vex could drop.** Each of Vex's own rules switched off alone, at equal moves. A rule is a candidate for removal only if quality without it is not worse at both budgets (upper end of the interval of the added loss below 0.001 expected score).

**Q8. Is anything worth building?** An opportunity is proposed only if (a) it is a demonstrated source, (b) it is not a closed direction or the evidence changes why it was closed, and (c) its size at equal moves corresponds to at least a tenth of a doubling. If none qualifies, the report says so.

## Sets

- Growth: bench31 and middle40 (used by the earlier studies) and 129 positions of the quality set.
- Quality: 3,000 positions from recorded matches, one per game at most, sampled with a fixed seed, at least two legal moves, judged within +-300 centipawns.
- Tablebase: 600 positions with five pieces where at least one legal move keeps the result and at least one gives it away.
- Calibration of scales: 5,000 other positions.

## Power

The earlier clock study put one doubling of work at about 0.004 to 0.005 expected score per move. With 3,000 positions and a standard deviation of paired differences near 0.05 to 0.08, the standard error is 0.001 to 0.0015. So differences of about half a doubling or more are visible, and a single feature worth a few Elo is not. A null for one group is "not large", never "useless".

## Stop

The study stops when Q1 to Q8 have an answer, or when a question needs native timing or games. Neither is started here.

## Addenda

**A1, 2026-12-29, before any quality run.** The plan to have the harnesses built in parallel and checked independently was not approved. They were built one after another without an independent review. The download of PlentyChess was part of that plan and is dropped with it. The judges are therefore:

- Primary: Stockfish 18, already installed on the host, 2,000,000 nodes for the position after each move.
- Secondary: the unpatched Stockfish 19 build, 1,000,000 nodes, on the moves of the main arms.

Neither is independent of the arms that use Stockfish's search or network, so the size of the evaluator part and of the search part may be too large. Comparisons between Vex, its last release and chess22k are not touched by this. The tablebase set stays as the proven check. Where the reading rules say "both judges", these two are meant, and agreement of the two is weaker evidence than it would be with an unrelated engine.

**A4, 2026-12-29, after the first judge's interim figures for Q4 to Q6 were seen, so these are additions and not preregistered tests.**

- *Independent judge, a sensitivity check.* Bagatur 5.5c, already installed on the host for the earlier calibration work (jar hash as in `tools/external-engines.json`), has its own search and its own network, trained on its own games. It judges 600 random positions among those where the two arms chose different moves at 300,000 moves, once for the search comparison (Stockfish 19 against Vex, both with Empyrean I) and once for the evaluator comparison (Vex with Stockfish's network against Vex with Empyrean I). 1,500,000 nodes for the position after each move, one thread, no book, no tables. It prints bounds and no win, draw and loss figures, so its score is turned into an expected score by 1 / (1 + 10^(-cp/400)). Only the direction is read from it. Stockfish 18 stays the primary judge.
- *Evaluator swaps inside a search.* The checks before the runs compared single positions. Here every 50th evaluation made during searches of 100,000 moves on the 31 bench positions is written down with its position and evaluated again by a different implementation. This covers the side to move, the incremental updates and null moves.
- *Growth of the knocked out searches.* The growth set is run for every knock-out, for all together, and for all together but one, to see whether the difference in growth comes from a few parts.
- *Putting one group back.* Two arms on the quality set at 100,000 and 300,000 moves: all groups replaced but `lmrctx`, and all but `shallow`, the two largest single effects of the interim figures. They ask what one group is worth in a search that is otherwise like Vex's, which the single knock-outs do not say.

**A3, before any quality run.** To keep the runs bounded, all arms get the budgets 10,000 to 300,000, and 1,000,000 only for the arms expected to be weaker, where the equivalent work factor needs it: Vex develop with both evaluators and with Stockfish's network, and chess22k's own. The primary judge searches 1,000,000 nodes after each move instead of 2,000,000. As a check of the judge, 500 positions on which the two searches with Empyrean I chose different moves at 300,000 moves are judged again at 5,000,000 nodes.

**A2, same time as A1.** The harnesses were checked before use: Vex develop and v0.9.0 give the documented totals of moves with both evaluators, Stockfish 19 its official bench and the unpatched build's nodes and moves on 31 of 31 positions, chess22k the unpatched build's totals. A knock-out `qsel` (Vex's choice of quiescence moves) was added to the list. Scale factors by the rule of Q5, 4,651 positions: 2.7035 Stockfish units and 0.8448 chess22k units for one centipawn of Empyrean I.
