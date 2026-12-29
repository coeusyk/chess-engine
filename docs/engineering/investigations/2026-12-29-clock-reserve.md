# A reserve of 200 ms for a clock without an increment: criterion not met

2026-12-29. Refs #601. Branch `fix/no-increment-clock-reserve`, on #603. **The complete measurement of #601 was repeated, and one of 24 games at 10+0 without lag still runs out of time. Criterion 3 is not met, as for #603. The candidate is not merged, and its value was not changed after the measurement.**

## The change

#603 makes the floors under the limits follow the increment. Without one, the last moves of a long game get the shortest limits, 1 ms soft and 5 ms hard, and still cost a few milliseconds more. The candidate keeps 200 ms for them: where a floor of 50 ms acted before #601 and the increment is 0, the limits are those of a clock with 200 ms less.

- **The value was fixed before the measurement,** from the projection in the [clock study](https://github.com/coeusyk/chess-engine/blob/fe9ddeab/docs/engineering/investigations/2026-12-28-no-increment-clock-limits.md) (#607). There 150 and 200 ms kept every side, also with 5 ms for each late move. The larger one was taken for its margin.
- **No share of the clock.** Below about 665 ms the limits are the shortest ones in any case, so a fixed reserve ends by itself on a short clock. A share that protects the same point takes more from every clock above it.
- **What does not change:** limits with an increment of 1 ms or more (those of #603, and from 50 ms on those of develop), every clock where no floor acted, `movetime`, node and depth limits. Tests compare the limits over a grid of clocks, moves, overheads and both sides.

## The measurement

The script, the positions, the settings and the order are those of #603's measurement, on native Windows with an exclusive host: 10+0 with 24 games and 60+0 with 18, up to 200 moves a side, six games at a time. It counts time only. [Data](2026-12-29-clock-reserve-data).

| Setting | Lag | Games out of time, #603 | With the reserve | Median move at which it happens |
|---|---|---|---|---|
| Classical 10+0 | 0 | 1 of 24 | **1 of 24** | 188 and 193 |
| Classical 60+0 | 0 | 0 of 18 | 0 of 18 | |
| Empyrean I 10+0 | 0 | 0 of 24 | 0 of 24 | |
| Empyrean I 60+0 | 0 | 0 of 18 | 0 of 18 | |
| Classical 10+0 | 10 ms | 9 | 12 | 104 and 114 |
| Classical 10+0 | 20 ms | 13 | 10 | 81 and 88 |
| Classical 60+0 | 10 ms | 5 | 8 | 130 and 135 |
| Classical 60+0 | 20 ms | 4 | 13 | 102 and 107 |
| Empyrean I 10+0 | 10 ms | 14 | 15 | 102 and 113 |
| Empyrean I 10+0 | 20 ms | 14 | 8 | 81 and 86 |
| Empyrean I 60+0 | 10 ms | 6 | 11 | 122 and 135 |
| Empyrean I 60+0 | 20 ms | 10 | 8 | 100 and 109 |

- **With lag nothing is solved.** The counts go up and down with the number of games that get that far (the games are not the same in both measurements). The move at which it happens is the fairer figure: 5 to 13 moves later in each setting. No reserve of this size pays for 10 ms on every move.
- **Search time.** Sides with 60 moves or more searched 860 ms in the moves below a clock of 1.65 s at 10+0 without lag, against 1,185 with #603 (Classical, medians), and 1,247 against 1,203 with Empyrean I. Over the whole game it was 9.28 s against 9.55 s and 9.67 s against 9.61 s. The projection said at most 200 ms a game. The games differ, so these are no exact costs.
- **Native time to depth 13:** 0.980 (Classical) and 0.987 (Empyrean I) against develop, equal nodes. Fixed depth does not pass through the clock rule.

## Why the projection was wrong

In the game that failed (game 10, Classical, 193 moves), one side made 111 moves below 665 ms and needed 6.0 ms for each on average, 24.5 ms at most, 13 of them more than 10 ms. The projection was made with 5 ms for each as its hardest case. 111 moves at 6 ms are 666 ms, and the clock had 665. The other side of the same game had 25 ms left. The next side in the order of time left ended a full game with 57 ms.

So the reserve moved the end of the clock by a few moves and did not remove it. What decides is the cost of a move at the shortest limits, which is 4 to 6 ms with single moves of up to 53 ms, and not the share of the clock above them.

## Acceptance criteria of #601

| Criterion | Result |
|---|---|
| Limits with an increment of 50 ms or more unchanged over a grid | met |
| 200 moves at the hard limit at 10+0, 60+0, 180+0 and 60+0.01 without using up the clock | met in the model |
| No side out of time at 10+0 and 60+0 without lag | **not met**, 1 of 24 at 10+0 with Classical |
| Fixed depth output unchanged | met |

## What is left to decide

The criterion asks for 200 moves a side at 10+0. A larger reserve would very likely pass the same games, and choosing it from them would be tuning on the sample. That was ruled out before. Open to the owner: the horizon of the criterion, a cheaper move at the shortest limits, or leaving the clock as #603 or develop has it.
