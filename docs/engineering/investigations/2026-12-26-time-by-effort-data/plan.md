# Time by effort: plan, fixed before any share or decision data was seen

Source state: branch `feat/time-by-effort` at develop `722c336a`. Data below (positions, node logs, shares, changed decisions) did not exist when this file was written. The only data already seen were earlier published measurements (#356: 25 to 57 percent of clock searches lose the last iteration to the hard limit) and the format of the saved PGN files.

## Questions

1. Use of the allotment at 5+0.05 under the current `TimeManager`: share of the soft limit used per move, moves that reach the hard limit (both from saved match PGN files, native times), and time in the unfinished last iteration (node simulation below).
2. Does the share of nodes spent on the best root move in the last finished iteration predict that the move will not change?
3. Does an effort rule beat the fair controls at equal average budget?

## Data

- One position per game, chosen at random (seed 20261226) among the searched moves of that game, from two saved matches that ran the current time management at 5+0.05: the Classical screen of 2026-12-25 (`mate-verify-584`, 1,000 games) for the Classical evaluator and the network head match of 2026-12-23 (`h512-heads`, 1,956 games) for NNUE. Positions with fewer than 2 legal moves or a mate score in the PGN are skipped.
- Each position keeps its own clock state (remaining time and move number, rebuilt from the PGN times).
- Fit half and held out half by source game (even and odd position in the shuffled list). One position per game, so no game is in both.
- N per evaluator: as many as fit in the host time before the exclusive match of about 22:00Z (pilot decides), at least 600, at most the number of games.
- Search per position: fresh `Searcher`, 16 MB hash, contempt 0, one thread, fixed budget of 1,000,000 calls (alphaBeta plus quiescence entries). NNUE uses `empyrean-1.nnue`.
- Logged per finished iteration: calls so far, best move, score, share. Logged per finished root move: calls so far, best move so far, whether it is exact. The second log reproduces the partial root result of a search cut by the hard limit.
- Share: nodes (`nodesVisited + quiescenceNodes`) under the best root move divided by all nodes of that root pass, for the pass that completed the iteration. Root counters only, the same quantity an implementation would read.

## Node clock

`TimeManager.configureClock` gives soft and hard limits in ms. They are turned into calls with one constant k (calls per ms) per evaluator, set on the fit half so that the mean time of the simulated current rule equals the mean PGN time of the same moves. The simulation then follows `Searcher`: stop before an iteration when used calls reach soft times scale, abort inside an iteration at the hard limit with the partial root rule, stability scale from depth 5 as in the code, stop on a mate score.

## The rule

After a finished iteration at depth d >= D, if share >= T, the soft limit is multiplied by F, on top of the stability scale. It only shortens.

Grid: T in {0.6, 0.7, 0.8, 0.9, 0.95}, F in {0.4, 0.6, 0.8}, D in {6, 8}. 30 cells. One cell is chosen for both evaluators on the fit half.

## Controls and measures

- Reference (the full budget search): plain soft and hard limits, no stability, no effort.
- E: current rule (stability) plus the effort rule.
- U (uniform cut): plain rule, soft and hard both multiplied by c.
- S (stability rule alone): current rule, soft and hard both multiplied by c.
- S soft: current rule, only the soft limit multiplied by c (the effort rule with T = 0). Reported, not decisive.
- Each control's c is set so that its mean calls used equals that of E on the same positions.
- Measure: positions whose final move differs from the reference move.

Fit criterion: among cells that save at least 5 percent of the current rule's mean calls with both evaluators, the cell with the largest value of min over evaluators of (min(changed U, changed S) - changed E), in percent of positions.

## Decision on the held out half

The rule is built only if all of the following hold.

1. It saves at least 5 percent of the current rule's mean calls with both evaluators.
2. It changes fewer decisions than U and fewer than S, with each evaluator.
3. Pooled over both evaluators, the paired difference (control minus E) has a one sided 95 percent bootstrap bound above zero, for U and for S.

Otherwise: stop, write a short negative record, build nothing. No second grid, no other definition of share and no other cell after the held out half was seen.

## Reported as description only

- Probability that the best move of a finished iteration equals the final move of the 1,000,000 call search, by share bin and by the stability count.
- Held out results at k/2 and 2k (shorter and longer time controls).
- Agreement with the final move of the 1,000,000 call search for each arm.
- Static loss of changed moves: score difference of the two child positions by a longer search of Vex.

## Limits known in advance

Calls stand in for time (speed differs between positions). The hash table is cold, a game carries it from move to move. No repetition history (positions are set from FEN). A changed decision is not a worse decision. Nothing here is an Elo statement.
