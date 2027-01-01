# Time by effort: studied on node budgets, dropped before building

Date: 2026-12-26. Baseline: develop `722c336a`. Direction 3 of [search development](../search-development.md). No engine code is changed by this work, and no match was played. Data and scripts: [2026-12-26-time-by-effort-data](2026-12-26-time-by-effort-data/MANIFEST.md).

## Question and result

The idea is to stop a clock search earlier when most of its nodes went to one root move. Stopping earlier always saves time, so the rule only has value if, at the same average budget, it changes fewer final moves than simpler ways of saving that time.

It does not beat the rule Vex already has. On 1,478 held out positions the effort rule changed 0.12 points fewer moves than the current stability rule scaled down to the same budget, with a one sided 95% lower bound of -0.50 points. With NNUE it was not ahead at all (2.25% against 2.23%). The registered decision is to drop it.

It does beat a plain uniform cut, with no stability rule and no effort rule: 2.55 points fewer changed moves, lower bound +1.71. The stability rule beats that cut by about the same amount, so this is not an argument for a second rule.

## How the clock is used today at 5+0.05

Measured from the PGN files of two saved matches that ran the current `TimeManager` (native host, concurrency 6). Clocks are rebuilt from the move times, which are rounded to 10 ms from 100 ms on.

| | Classical, 1,000 games | NNUE, 1,956 games |
|---|---|---|
| searched moves | 119,340 | 243,070 |
| total time / total soft limit | 1.28 | 1.30 |
| moves past the soft limit | 72% | 74% |
| moves at or within 5 ms of the hard limit | 22.2% | 27.3% |
| mean time spent, soft limit, hard limit (ms) | 119, 93, 163 | 115, 89, 154 |

A PGN does not show how much of a move went into an iteration that never finished. The node simulation does, on the fit half: the last iteration was cut in 12.0% (Classical) and 16.5% (NNUE) of moves, that work was 9.0% and 11.7% of all search calls, and it was 57% and 56% of the calls of the moves that were cut. The simulation is calmer than the matches (time over soft limit 1.177 and 1.205 against 1.282 and 1.302, hard limit reached 12.0% and 16.5% against 22.2% and 27.3%), so these shares are probably low. The native measurement of #356 found the last iteration cut in 25 to 26% of searches with the stability rule in place.

## Method

- One position per game from the two matches, each with the clock it had at that move. Fit and held out halves by source game: 500 and 500 Classical, 978 and 978 NNUE.
- Each position was searched once with a budget of 1,000,000 calls (main search and quiescence entries), with a temporary root logger in `Searcher`. The log holds each finished iteration and each finished root move, so a search cut at any smaller budget can be replayed, partial root result included.
- Calls stand in for time. One constant per evaluator turns the limits of `TimeManager.configureClock` into calls: 4,174 per ms Classical and 2,961 NNUE, set so that the mean depth of the simulated current rule equals the mean depth in the PGN.
- The rule: after a finished iteration at depth D or more, if the share of nodes under the best root move is at least T, the soft limit is multiplied by F, on top of the stability scale. 30 cells, one chosen on the fit half: T 0.7, F 0.6, D 6 (D 8 gives the same numbers there).
- A changed move is a move that differs from the one of the full budget search: plain soft and hard limits, no stability rule, no effort rule.
- The controls are matched to the effort rule's mean calls: the plain rule with both limits scaled, and the current rule with both limits scaled. A third, the current rule with only the soft limit scaled, was registered as reported and not decisive.

The plan was hashed before any data. One amendment followed before any simulation: the plan calibrated the node clock by move time, which cannot work because the simulated time hardly depends on the constant, so depth is used instead. The first logging run was stopped at 500 and 387 positions to free the host for a match, below the planned 600. The held out half was not evaluated then. Only fit half descriptions were seen (clock constant, share tables), no cell of the grid, and the rest was logged later with the same scripts.

## Held out half

| | Classical (500) | NNUE (978) |
|---|---|---|
| calls saved against the current rule | 9.2% | 8.7% |
| changed moves: effort rule | 2.20% | 2.25% |
| changed moves: current rule scaled to the same budget | 2.60% | 2.23% |
| changed moves: current rule, soft limit only scaled (reported) | 2.00% | 1.64% |
| changed moves: plain uniform cut | 4.92% | 4.72% |
| changed moves: current rule at its full budget | 1.20% | 1.02% |

Shortening the soft limit of every search by the same factor changed fewer moves than choosing the searches by share (control minus effort rule: -0.47 points, lower bound -1.08). The margin of the chosen cell on the fit half was 1.06 points, and on the held out half it shrank to 0.40 (Classical) and -0.02 (NNUE).

The effort rule shortens the soft limit only, while the deciding control scales the soft and the hard limit. That control changed more moves than the one that scales the soft limit only (2.60 against 2.00% and 2.23 against 1.64%), so the effort rule was held against the easier of the two and still did not beat it. The mismatch does not weaken the drop.

## The share does carry information

On the fit half, over iterations from depth 6 near a stop decision, the share separates iterations whose move is the full budget move from the others with an area under the curve of 0.64 (Classical) and 0.62 (NNUE). The rate rises from 50 to 67% at shares under 0.4 to about 83 to 90% between 0.8 and 0.95, and falls back to 80% above 0.95. Much of this is what the stability count already knows. With the move stable for three or more depths, a share of 0.8 or more still raises the rate, from 83.0 to 90.2% (Classical) and from 82.7 to 88.3% (NNUE), but that did not turn into fewer changed moves at an equal budget. Iterations of one position are not independent, and these figures are descriptions.

## What this does not show

- **A changed move is not a worse move.** Both child positions of every changed move were searched to 1,000,000 calls. Mean loss against the full budget move: effort rule -0.7 cp over 11 moves (Classical) and +9.6 cp over 22 (NNUE), scaled current rule +4.8 cp over 13 and +4.3 cp over 22. The counts are too small to rank the arms.
- **The test is not sensitive to small gains.** The effort rule and the scaled current rule differ in only 33 of the 1,478 held out positions (32 by more than one half, and one by a fraction that comes from interpolating the control), and the standard error of their difference is 0.38 points. An observed difference of 0.63 points would have passed. A true difference of 0.95 points would have been found with 80% probability, against a rate of changed moves of 2.35% for the control. A smaller real gain is not excluded.
- **Calls are not time.** Speed differs between positions, and the simulation is calmer than the matches (above).
- **The hash table is cold.** A game carries it from move to move. Positions were set from FEN, without repetition history.
- **One time control decided.** With the clock constant halved, the effort rule changed 3.20 and 4.29% against 4.12 and 4.22% for the scaled current rule. Doubled, 0.60 and 2.15% against 1.00 and 3.48%, but 186 of 500 and 149 of 978 searches ran into the end of the logs there, so those figures carry no conclusion. Whether the share helps at a longer time control is open.
- **One form of the rule.** One threshold, one factor, shortening only, and one definition of the share (the root pass that completed the iteration). Giving more time when the share is low was not studied.
- **The simulator is only partly verified.** Against the real search, the hard limit and the partial root result gave 0 different moves in 200 positions, 79 of them decided by a partial result. That check covers Classical only and no other part of the simulation. NNUE was not checked, and the soft limit and the stability scale were compared with the code by reading.
- **Some rebuilt clocks are wrong.** 7 of the 1,956 sampled NNUE positions have a clock at or below zero (the lowest -212 ms), and in 1% of the NNUE games the rebuilt clock reaches -42 ms or lower, although neither match lost a game on time. The simulation gives such a position a budget of 1 ms. Rounding of the PGN times is the likely cause and was not verified. 35 held out positions have a clock of 100 ms or less, and the effort rule and the scaled current rule differ in 1 of them.
- Nothing here is an Elo statement.

## Correction after the held out half was seen: the scale clamp

`TimeManager.setStabilityScale` clamps its value to [0.4, 2.0], and `sim()` in `analysis.py` did not clamp the product of the stability scale and F. The registered rule said that F multiplies the soft limit on top of the stability scale, without saying whether the product goes through that setter, and nothing was built. A rule written on the existing setter would be clamped. The clamp can only touch the 10 cells with F = 0.4 (20 rows of the grid, one per evaluator), where 0.4 times 0.75 or 0.85 falls below 0.4. The lowest product of the chosen cell is 0.45.

The fit grid was run again with the clamp (`correction.py`), after the held out half had been seen. **The chosen cell is the same, T 0.7, F 0.6, D 6 with a margin of +1.06, so the held out half was not evaluated again and the decision stays.** The other 20 cells are unchanged. With the clamp the F = 0.4 cells save less and their margins move, to between -0.31 and +0.27 points against -1.12 to +0.10 before. Margins are in points of positions on the fit half, savings are Classical and NNUE, and the rows are D = 6 (D = 8 gives the same clamped margins):

| T, at F = 0.4 | margin as registered | margin with clamp | saving as registered | saving with clamp |
|---|---|---|---|---|
| 0.6 | +0.00 | -0.06 | 19.4%, 24.0% | 15.9%, 18.7% |
| 0.7 | -1.06 | -0.31 | 14.9%, 18.8% | 11.6%, 14.6% |
| 0.8 | -1.12 | +0.27 | 10.0%, 14.2% | 7.7%, 10.9% |
| 0.9 | -0.42 | +0.20 | 6.3%, 10.8% | 4.9%, 8.2% |
| 0.95 | -0.51 | -0.15 | 4.8%, 9.5% | 3.9%, 7.0% |

The registered grid stays in `fit-grid.tsv` and the clamped one is in `fit-grid-clamped.tsv`.

## Independent review

A read only review of the record ran `check.py`, which reproduced the chosen cell, the held out numbers and the decision. It compared the clock formula, the stability scale, the mate stop and the partial root replay with the code, confirmed the `go movetime` observation below by reading, and checked that no game is in both halves. It could not rerun the analysis from the raw logs, which are not committed. It found nothing blocking, one material defect (the clamp, above) and three minor points, all taken up above: 32 against 33 differing positions, the unstated scope of the simulator check, and the negative rebuilt clocks. It also pointed out the mismatch between the effort rule and the deciding control.

## Seen on the way

Read in the code and not examined: the stability scale also applies to a `go movetime` search, which can therefore return before its time.
