# Clock limits without an increment: what #601 asks and what a rule can give

Date: 2026-12-28. Baseline: develop `a417664c`. Studied: the clock rule of PR #603 at `a75d0587`. Related issue: #601. No engine code is changed by this work and no game was played. [The cost of a move](#the-cost-of-a-move) reads times from archived native runs, and since later the same day it has the result of a native timing run. On 2026-12-29 the measurement of #601 was repeated in full and a small fixed reserve was projected from it. Everything else is a model without measured times. Data and scripts: [2026-12-28-no-increment-clock-limits-data](2026-12-28-no-increment-clock-limits-data/).

## Question and answer

PR #603 corrects the clock limits of a game without an increment and leaves #601 open. This study asks which of the acceptance criteria are met, which could be met by any rule that keeps the constraints of the issue, and what a rule would pay for it.

| Criterion | Met by #603 | Possible for a rule that keeps the constraints |
|---|---|---|
| 1. Same limits from 50 ms of increment | yes | yes |
| 2. 200 moves at the hard limit at four controls | yes, with 5 to 51 ms to spare | yes |
| 3. No side out of time at 10+0 and 60+0 without lag | no | not shown impossible. In the model, with every move at its hard limit, a rule can pass it up to 8 ms of cost per move, using hard limits of 1 ms |
| 4. Fixed depth output unchanged | yes | yes |
| Constraint: depth 1 still completes | no, under load | cannot be guaranteed by any finite limit |

* Criterion 3 is not met. That is not the same as impossible. In the model, a rule that changes nothing at a clock where no floor applied, and gives 1 ms wherever one did, completes 200 moves at 10+0 and 60+0 when a move costs up to 8 ms beyond its limit. With 1 ms depth 1 often does not complete if polls are slow. With hard limits of at least 5 ms no such rule takes more than 4 ms at 10+0 or 5 ms at 60+0.
* With every move at its hard limit, #603 has no margin: 1 ms of cost per move ends 10+0 at move 169, 60+0 at 180 and 180+0 at 187.
* A reserve can be placed only where the old floors acted. The two tried here last at least as long as #603 in the model, with limits of 1 to 8 ms below 1,200 ms of clock at moves 40 and 100. In the runs with slow polls, 3 ms of cost per move and 10 or 20 ms of lag, they give more answers without a completed depth than #603.
* Recommendation (a proposal, the decision is the owner's): keep the criteria as they are and leave #601 open.
* A warm engine is charged about 2.3 ms a move at limits of 1 to 5 ms on the native host, and no side ran out of time in 42 replays of 200 moves with either evaluator ([result](#result-of-the-native-run-2026-12-28)). By the rule fixed before the run, #603 as it is can pass without lag. The smallest clock left at 10+0 was 92 ms, so there is no room for lag. **That expectation did not hold.** The measurement of #601 was repeated on 2026-12-29, and at 10+0 without lag one side of 24 games ran out of time at move 188. Criterion 3 is not met ([result](#the-measurement-of-601-repeated-2026-12-29)).
* A fixed reserve of 150 to 200 ms would answer that loss for at most 200 ms of search in a whole game. It does nothing for lag ([projection](#a-small-fixed-reserve-2026-12-29)). It is not implemented.

## Model and assumptions

* **Game length.** A game has at most 200 full moves, 200 for each side, as in the measurement of #601 and in criterion 2. Without an increment no rule can hold for a game without end, because each move takes at least 1 ms from a finite clock.
* **A move** costs its limit (hard or soft, as each table says), plus `c`, a cost the limit does not charge, plus `lag`. `c` has not been measured at the short limits ([The cost of a move](#the-cost-of-a-move)).
* **Survival.** A move is completed when the clock stays at 0 or above. `TimeManagerClockFloorTest` in #603 uses the same convention. Demanding 1 ms or more lowers a count by one where the clock lands on 0.
* **Move Overhead** is the default, 30 ms. Divisions are Java's.
* **Poll rates** of 50, 100 and 300 clock polls per ms, used for depth 1, are assumptions and not timings.
* **Check against the engine.** The model of develop and of #603 was compared with `TimeManager` compiled from `a417664c` and from `a75d0587`, at 1,875,186 limits each (increments 0 to 100 ms, moves 0 to 200, clocks to 600 s). There was no difference. That harness is not committed.

## The criteria

The acceptance list of #601, unchanged:

> - [ ] A test compares the limits with an increment of at least 50 ms against the present rule over a grid of clocks and moves, and finds no difference.
> - [ ] A test plays the clock of a 200 move game at 10+0, 60+0, 180+0 and 60+0.01 with every move at its hard limit, and the clock is never used up.
> - [ ] The measurement above, repeated with the fix, has no side out of time at 10+0 and 60+0, without lag, and the result with 10 and 20 ms of lag is reported.
> - [ ] Fixed depth output is unchanged.

The constraints a fix works under, also unchanged:

> - With an increment of 50 ms or more, the limits stay exactly as they are for every clock and move number. All strength evidence of this project was measured there.
> - Without an increment, or with a small one, the limits stay as they are while the clock is large enough that no floor applies.
> - No move gets less than 1 ms, and depth 1 still completes.

### Criterion 1: met

With an increment of 50 ms or more the floor of #603 is `min(50, increment) = 50`. The soft limit is then `max(soft, 50, 1) = max(soft, 50)`. The hard limit is `max(hard, soft + 50, 5) = max(hard, soft + 50)`, because `soft + 50` is at least 100. The cap of half the clock is unchanged. So the limits equal the old ones for every clock, move number and overhead for which the formula does not overflow. `TimeManagerClockFloorTest` passed here at `a75d0587` (8 of 8), including its grid for this criterion.

### Criterion 2: met

With every move at its hard limit, no cost and no lag, #603 completes 200 moves at all four controls. The clock left after move 200 is small:

Clock left after move 200, ms:

| Control | develop | #603 | route (b) | reserve a=3 | reserve a=5 |
|---|---|---|---|---|---|
| 10+0 | out at move 89 | 5 | out at move 128 | 314 | 380 |
| 60+0 | out at move 99 | 16 | out at move 138 | 321 | 381 |
| 180+0 | out at move 107 | 24 | out at move 146 | 329 | 384 |
| 60+0.01 | 51 | 51 | 51 | 100 | 195 |

Moves completed when every move also costs 1 ms more:

| Control | develop | #603 | route (b) | reserve a=3 | reserve a=5 |
|---|---|---|---|---|---|
| 10+0 | 71 | 169 | 106 | all | all |
| 60+0 | 82 | 180 | 117 | all | all |
| 180+0 | 89 | 187 | 124 | all | all |
| 60+0.01 | all | all | all | all | all |

The same holds if the clock must stay at 1 ms or more. The margin is 5 ms at 10+0, and one extra millisecond per move is more than it holds, as the second block shows. The criterion does not ask for such a margin.

### Criterion 3: not met

The pull request reports, out of 24 games at 10+0 without lag, 0, 1 and 0 games with a side out of time in three runs with the Classical evaluator, and 3, 2 and 6 with Empyrean I (moves 155 to 198). At 60+0 its one run of 18 games had none. The results with 10 and 20 ms of lag are reported, so that half of the criterion is done. The first half is not. These counts were not repeated for this study.

Whether another rule could pass depends on what a real move costs beyond its limit, which has not been measured at the short limits. In the model, with every move at its hard limit and no lag:

* #603 completes 200 moves at 10+0 and 60+0 only for `c = 0`.
* A reserve that allows 3 ms per move (below) does for `c` up to 4 at both, one that allows 5 ms for `c` up to 5.
* The best any rule can do while it changes nothing where no floor applied is `c` up to 8 at both. The rule "1 ms wherever a floor acted" reaches that.
* With every move at its soft limit, which is cheaper, #603 does for `c` up to 3 at 10+0 and up to 4 at 60+0.

The 8 ms is bought with 1 ms limits, and part of it with soft limits that no floor raised (at move 40 and 1,600 ms of clock, a soft limit of 76 ms). The largest `c` in ms with all 200 moves at the hard limit, by what a rule may do where it changes a limit (section O of the tables):

| Shortest hard limit | Limits no floor raised | 10+0 | 60+0 | 180+0 |
|---|---|---|---|---|
| 1 ms | may shorten where the other floor acted | 8 | 8 | 9 |
| 2 ms | may shorten where the other floor acted | 7 | 8 | 8 |
| 3 ms | may shorten where the other floor acted | 6 | 7 | 7 |
| 5 ms | may shorten where the other floor acted | 4 | 5 | 6 |
| 1 ms | each one stays | 6 | 7 | 7 |
| 2 ms | each one stays | 5 | 6 | 6 |
| 3 ms | each one stays | 4 | 5 | 5 |
| 5 ms | each one stays | 2 | 3 | 3 |

These are upper bounds. So the criterion is not shown to be impossible, and how much room there is depends on how short a limit is accepted. No rule can guarantee it either: a stall longer than the clock left flags under every rule.

With lag the picture is different. At the hard limit, 10 ms of lag already ends every allowed rule before move 200 at 10+0 (175), 60+0 (185) and 180+0 (197). At the soft limit 10 ms ends it only at 10+0 (193). The criterion only asks for the lag results to be reported.

### Criterion 4: met

The change is inside `TimeManager.configureClock`. `UciApplication.buildTimeManager` returns no time manager for a `go` command without `wtime`, `btime` or `movetime`, and `BenchRunner` does not use one. The pull request reports identical node counts at depth 13 with both evaluators (4,387,839 and 4,660,948). The bench was not repeated here.

### The constraints: 1 ms, and depth 1

Every limit of #603 is at least 1 ms. "Depth 1 still completes" is not met under load: the pull request reports 30 and 38 answers without a completed depth with clocks of 40 to 600 ms (develop 0 and 1), and 1 and 51 below 40 ms (develop 241 and 190).

No rule that only sets limits can guarantee it. The clock runs from the receipt of `go`, so a stall before the first poll can use up any finite limit. The cap of half the clock gives 1 ms at a clock of 33 ms or less, under the old rule too. Only a search that finishes depth 1 whatever the hard limit says can guarantee it, and then the limit no longer bounds the move.

## The frontier

### Where the old floors act

The old soft floor raised the soft limit, and the old hard floor the hard limit, on every clock below these values:

| Move | Soft, inc 0 | Hard, inc 0 | Soft, inc 10 | Hard, inc 10 |
|---|---|---|---|---|
| 0 | 3200 | 4400 | 2920 | 4120 |
| 10 | 3200 | 4400 | 2920 | 4120 |
| 15 | 2800 | 3850 | 2555 | 3605 |
| 20 | 2400 | 3300 | 2190 | 3090 |
| 25 | 2000 | 2750 | 1825 | 2575 |
| 30 | 1600 | 2200 | 1460 | 2060 |
| 34 | 1280 | 1760 | 1168 | 1648 |
| 35 | 1200 | 1650 | 1095 | 1545 |
| 100 | 1200 | 1650 | 1095 | 1545 |
| 199 | 1200 | 1650 | 1095 | 1545 |

A rule may change limits below them and nowhere else. From move 35 on that is below 1,200 ms (soft) and 1,650 ms (hard) without an increment.

### The rules compared

* **develop**: floors of 50 ms under the soft limit and between soft and hard limit.
* **#603**: floor `max(0, min(50, increment))`, soft at least 1 ms, hard at least 5 ms.
* **route (b)** of the pull request: #603 with a smallest hard limit of `max(5, min(50, clock / 16))`.
* **reserve a=3** and **reserve a=5**: written for this study, not implemented in Java. They act only where an old floor acted and the increment is below 50 ms. With `M` moves left up to move 200, the budget of a move is `(clock + (M - 1) * increment) / M - a`, at least 1 ms. The hard limit is #603's, cut to the budget. A soft limit of 50 ms or more, which no floor raised, is kept, and the hard limit is then at least that.
* **any rule**: not a rule but an upper bound. Where an old floor acted, both limits may be anything from 1 ms up, with no cap of half the clock, chosen with full knowledge of `c` and `lag`. Elsewhere they are develop's. This is the constraint as the issue words it (limits stay while no floor applies). It lets a rule shorten a soft limit that no floor raised, at a clock where only the hard floor acted. #603 and the reserves do not do that, and section O of the tables gives the smaller bound for a rule that may not.

The reserves aim at move 200. That is a choice made for the comparison, and it uses the move number of the game.

### Limits by clock

Soft/hard limit in ms, no increment, at move 40:

| Clock | develop | #603 | route (b) | reserve a=3 | reserve a=5 |
|---|---|---|---|---|---|
| 3200 | 183/336 | 183/336 | 183/336 | 183/336 | 183/336 |
| 1650 | 80/130 | 80/130 | 80/130 | 80/130 | 80/130 |
| 1600 | 76/126 | 76/122 | 76/122 | 76/76 | 76/76 |
| 1200 | 50/100 | 50/70 | 50/70 | 50/50 | 50/50 |
| 1199 | 50/100 | 49/68 | 49/68 | 4/4 | 2/2 |
| 900 | 50/100 | 30/30 | 30/50 | 2/2 | 1/1 |
| 600 | 50/100 | 10/10 | 10/37 | 1/1 | 1/1 |
| 450 | 50/100 | 1/5 | 1/28 | 1/1 | 1/1 |
| 300 | 50/100 | 1/5 | 1/18 | 1/1 | 1/1 |
| 150 | 50/60 | 1/5 | 1/9 | 1/1 | 1/1 |
| 80 | 25/25 | 1/5 | 1/5 | 1/1 | 1/1 |
| 40 | 5/5 | 1/5 | 1/5 | 1/1 | 1/1 |

At move 100, where fewer moves are left, the reserves give more:

| Clock | develop | #603 | route (b) | reserve a=3 | reserve a=5 |
|---|---|---|---|---|---|
| 3200 | 183/336 | 183/336 | 183/336 | 183/336 | 183/336 |
| 1650 | 80/130 | 80/130 | 80/130 | 80/130 | 80/130 |
| 1600 | 76/126 | 76/122 | 76/122 | 76/76 | 76/76 |
| 1200 | 50/100 | 50/70 | 50/70 | 50/50 | 50/50 |
| 1199 | 50/100 | 49/68 | 49/68 | 8/8 | 6/6 |
| 900 | 50/100 | 30/30 | 30/50 | 6/6 | 4/4 |
| 600 | 50/100 | 10/10 | 10/37 | 3/3 | 1/1 |
| 450 | 50/100 | 1/5 | 1/28 | 1/1 | 1/1 |
| 300 | 50/100 | 1/5 | 1/18 | 1/1 | 1/1 |
| 150 | 50/60 | 1/5 | 1/9 | 1/1 | 1/1 |
| 80 | 25/25 | 1/5 | 1/5 | 1/1 | 1/1 |
| 40 | 5/5 | 1/5 | 1/5 | 1/1 | 1/1 |

### What is left when the floors begin

With every move at its hard limit all allowed rules play the same moves until a floor first acts. At that move the clock is `T` and `M = 200 - move` moves are left. The sum of everything those moves cost cannot exceed `T + (M - 1) * increment`, so the average of `limit + c + lag` is at most that divided by `M`. The table gives `T` and `M`, written `T/M`, and after them the average left for the limit itself, in ms. No limit is below 1 ms, so a value below 1 means no rule can do it.

| Control | c | lag 0 | lag 10 | lag 20 | lag 30 |
|---|---|---|---|---|---|
| 10+0 | 0 | 1624/164, 9.90 | 1530/164, -0.67 | 1854/167, -8.90 | 2044/169, -17.91 |
| 10+0 | 3 | 1608/164, 6.80 | 1639/165, -3.07 | 1972/168, -11.26 | 2166/170, -20.26 |
| 10+0 | 5 | 1580/164, 4.63 | 1617/165, -5.20 | 1944/168, -13.43 | 2305/171, -21.52 |
| 60+0 | 0 | 1602/153, 10.47 | 1522/153, -0.05 | 1582/154, -9.73 | 1500/154, -20.26 |
| 60+0 | 3 | 1577/153, 7.31 | 1638/154, -2.36 | 1558/154, -12.88 | 1635/155, -22.45 |
| 60+0 | 5 | 1563/153, 5.22 | 1622/154, -4.47 | 1542/154, -14.99 | 1617/155, -24.57 |
| 180+0 | 0 | 1528/145, 10.54 | 1582/146, 0.84 | 1504/146, -9.70 | 1578/147, -19.27 |
| 180+0 | 3 | 1634/146, 8.19 | 1558/146, -2.33 | 1631/147, -11.90 | 1553/147, -22.44 |
| 180+0 | 5 | 1620/146, 6.10 | 1544/146, -4.42 | 1615/147, -14.01 | 1537/147, -24.54 |
| 60+0.01 | 0 | 1448/152, 19.46 | 1490/153, 9.67 | 1408/153, -0.86 | 1466/154, -10.55 |
| 60+0.01 | 3 | 1424/152, 16.30 | 1465/153, 6.51 | 1524/154, -3.17 | 1442/154, -13.70 |
| 60+0.01 | 5 | 1529/153, 14.93 | 1449/153, 4.41 | 1506/154, -5.29 | 1426/154, -15.81 |

### Where the clock runs out

Moves completed of 200 with every move at its hard limit. "all" means 200.

| Control | c | lag | develop | #603 | route (b) | reserve a=3 | reserve a=5 | any rule |
|---|---|---|---|---|---|---|---|---|
| 10+0 | 0 | 0 | 89 | all | 128 | all | all | all |
| 10+0 | 0 | 10 | 53 | 94 | 73 | 139 | 146 | 175 |
| 10+0 | 0 | 20 | 49 | 73 | 62 | 94 | 96 | 113 |
| 10+0 | 0 | 30 | 47 | 63 | 57 | 76 | 76 | 88 |
| 10+0 | 3 | 0 | 61 | 136 | 91 | all | all | all |
| 10+0 | 3 | 10 | 52 | 86 | 69 | 120 | 124 | 152 |
| 10+0 | 3 | 20 | 48 | 69 | 60 | 87 | 88 | 103 |
| 10+0 | 3 | 30 | 46 | 61 | 55 | 72 | 73 | 83 |
| 10+0 | 5 | 0 | 58 | 118 | 83 | 194 | all | all |
| 10+0 | 5 | 10 | 51 | 81 | 67 | 109 | 112 | 136 |
| 10+0 | 5 | 20 | 48 | 67 | 59 | 84 | 85 | 98 |
| 10+0 | 5 | 30 | 46 | 60 | 54 | 70 | 71 | 80 |
| 60+0 | 0 | 0 | 99 | all | 138 | all | all | all |
| 60+0 | 0 | 10 | 64 | 105 | 84 | 148 | 155 | 185 |
| 60+0 | 0 | 20 | 60 | 84 | 74 | 104 | 106 | 121 |
| 60+0 | 0 | 30 | 58 | 75 | 68 | 85 | 86 | 94 |
| 60+0 | 3 | 0 | 72 | 147 | 102 | all | all | all |
| 60+0 | 3 | 10 | 63 | 96 | 80 | 129 | 134 | 163 |
| 60+0 | 3 | 20 | 60 | 81 | 72 | 96 | 98 | 110 |
| 60+0 | 3 | 30 | 58 | 72 | 67 | 82 | 83 | 93 |
| 60+0 | 5 | 0 | 68 | 129 | 94 | 196 | all | all |
| 60+0 | 5 | 10 | 62 | 92 | 78 | 119 | 123 | 147 |
| 60+0 | 5 | 20 | 59 | 79 | 70 | 94 | 95 | 105 |
| 60+0 | 5 | 30 | 57 | 71 | 66 | 80 | 81 | 89 |
| 180+0 | 0 | 0 | 107 | all | 146 | all | all | all |
| 180+0 | 0 | 10 | 72 | 112 | 91 | 153 | 160 | 197 |
| 180+0 | 0 | 20 | 68 | 92 | 81 | 111 | 113 | 125 |
| 180+0 | 0 | 30 | 66 | 82 | 75 | 94 | 95 | 103 |
| 180+0 | 3 | 0 | 79 | 154 | 109 | all | all | all |
| 180+0 | 3 | 10 | 70 | 104 | 87 | 136 | 141 | 165 |
| 180+0 | 3 | 20 | 67 | 88 | 79 | 105 | 106 | 120 |
| 180+0 | 3 | 30 | 65 | 80 | 74 | 90 | 91 | 98 |
| 180+0 | 5 | 0 | 76 | 136 | 101 | 197 | all | all |
| 180+0 | 5 | 10 | 69 | 100 | 85 | 126 | 130 | 150 |
| 180+0 | 5 | 20 | 67 | 86 | 78 | 101 | 102 | 115 |
| 180+0 | 5 | 30 | 65 | 79 | 73 | 88 | 88 | 95 |
| 60+0.01 | 0 | 0 | all | all | all | all | all | all |
| 60+0.01 | 0 | 10 | 88 | 115 | 110 | 171 | 188 | all |
| 60+0.01 | 0 | 20 | 62 | 79 | 77 | 104 | 109 | 174 |
| 60+0.01 | 0 | 30 | 59 | 71 | 69 | 85 | 88 | 115 |
| 60+0.01 | 3 | 0 | all | all | all | all | all | all |
| 60+0.01 | 3 | 10 | 68 | 91 | 87 | 134 | 146 | all |
| 60+0.01 | 3 | 20 | 61 | 76 | 74 | 97 | 101 | 154 |
| 60+0.01 | 3 | 30 | 58 | 70 | 68 | 81 | 83 | 105 |
| 60+0.01 | 5 | 0 | all | all | all | all | all | all |
| 60+0.01 | 5 | 10 | 66 | 87 | 83 | 122 | 131 | all |
| 60+0.01 | 5 | 20 | 60 | 75 | 72 | 93 | 96 | 139 |
| 60+0.01 | 5 | 30 | 58 | 68 | 67 | 80 | 82 | 100 |

The same with every move at its soft limit is section F of [tables.txt](2026-12-28-no-increment-clock-limits-data/tables.txt). The engine does not stop at the soft limit inside an iteration, so that table is optimistic for soft limits shorter than depth 1.

The largest `c + lag` in ms with which all 200 moves are still completed ("-" means not even at 0):

| Control | Limit | develop | #603 | route (b) | reserve a=3 | reserve a=5 | any rule |
|---|---|---|---|---|---|---|---|
| 10+0 | hard | - | 0 | - | 4 | 5 | 8 |
| 10+0 | soft | - | 3 | 3 | 5 | 6 | 9 |
| 60+0 | hard | - | 0 | - | 4 | 5 | 8 |
| 60+0 | soft | - | 4 | 4 | 6 | 7 | 11 |
| 180+0 | hard | - | 0 | - | 4 | 6 | 9 |
| 180+0 | soft | - | 5 | 5 | 7 | 8 | 13 |
| 60+0.01 | hard | 9 | 9 | 9 | 9 | 9 | 18 |
| 60+0.01 | soft | 9 | 9 | 9 | 9 | 10 | 20 |

At 60+0.01 the increment of 10 ms and the clock left when the floors begin together give about 19 ms a move (section D of the tables). A rule that goes to 1 ms lasts up to `c + lag` of 18. develop, #603, route (b) and the reserves stop at 9, except reserve a=5 at the soft limit, which reaches 10.

The bound is higher than the plain rule "1 ms wherever a floor acted" in five cells, all at 10+0 (108 against 113 moves at 20 ms of lag, 84 against 88 at 30 ms). The floors act below 4,400 ms at move 10 and below 1,650 ms at move 35, so a clock that is kept high can be above the region a few moves later and then has to pay the formula's limits again. In each of the five cells one move that spends 164 to 441 ms, within the cap of half the clock, avoids that (section J).

### Depth 1

Depth 1 makes a number of clock polls before it completes. The distribution was counted with a cold table and the Classical evaluator, on 678 positions from move 80 on of match games ("late") and on 2,130 positions in ten sets taken from the repository's branches, "late" among them ("all"). The set names are in `depth1-polls.tsv`. Late: median 61 polls, 99th percentile 156, largest 222. All: median 102, 99th percentile 486, largest 6,340. The share of positions whose depth 1 does not fit a hard limit, if poll `p` comes `p / rate` ms after `go`:

| Hard limit, ms | late at 50 | late at 100 | late at 300 | all at 50 | all at 100 | all at 300 |
|---|---|---|---|---|---|---|
| 1 | 68.3% | 8.1% | 0.0% | 84.4% | 51.0% | 3.1% |
| 2 | 8.1% | 0.1% | 0.0% | 51.0% | 9.5% | 0.5% |
| 3 | 1.0% | 0.0% | 0.0% | 25.1% | 3.1% | 0.2% |
| 4 | 0.1% | 0.0% | 0.0% | 9.5% | 1.4% | 0.0% |
| 5 | 0.0% | 0.0% | 0.0% | 5.0% | 0.8% | 0.0% |
| 7 | 0.0% | 0.0% | 0.0% | 1.8% | 0.4% | 0.0% |
| 10 | 0.0% | 0.0% | 0.0% | 0.8% | 0.2% | 0.0% |
| 20 | 0.0% | 0.0% | 0.0% | 0.2% | 0.0% | 0.0% |
| 50 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| 100 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |

Setup before the first poll is not counted, which makes these shares too low. A search in a game does not start with a cold table, which can work the other way.

Does a reserve trade forfeits for answers without a completed depth? The next table follows one game with every move at its hard limit and adds up the late share over the moves completed. Each cell is the number of moves completed, then the expected number of answers without a completed depth at 50, 100 and 300 polls per ms.

| Control | c | lag | develop | #603 | route (b) | reserve a=3 | reserve a=5 |
|---|---|---|---|---|---|---|---|
| 10+0 | 0 | 0 | 89: 23, 3, 0 | all: 19, 2, 0 | 128: 23, 3, 0 | all: 0, 0, 0 | all: 1, 0, 0 |
| 10+0 | 3 | 0 | 61: 5, 1, 0 | 136: 5, 1, 0 | 91: 5, 1, 0 | all: 3, 0, 0 | all: 3, 0, 0 |
| 10+0 | 5 | 0 | 58: 3, 0, 0 | 118: 3, 0, 0 | 83: 3, 0, 0 | 194: 20, 2, 0 | all: 11, 0, 0 |
| 10+0 | 3 | 10 | 52: 1, 0, 0 | 86: 1, 0, 0 | 69: 1, 0, 0 | 120: 31, 4, 0 | 124: 52, 6, 0 |
| 10+0 | 3 | 20 | 48: 0, 0, 0 | 69: 0, 0, 0 | 60: 0, 0, 0 | 87: 20, 2, 0 | 88: 30, 4, 0 |
| 60+0 | 0 | 0 | 99: 22, 3, 0 | all: 12, 1, 0 | 138: 22, 3, 0 | all: 0, 0, 0 | all: 0, 0, 0 |
| 60+0 | 3 | 0 | 72: 5, 1, 0 | 147: 5, 1, 0 | 102: 5, 1, 0 | all: 2, 0, 0 | all: 1, 0, 0 |
| 60+0 | 5 | 0 | 68: 3, 0, 0 | 129: 3, 0, 0 | 94: 3, 0, 0 | 196: 13, 1, 0 | all: 5, 0, 0 |
| 60+0 | 3 | 10 | 63: 1, 0, 0 | 96: 1, 0, 0 | 80: 1, 0, 0 | 129: 27, 3, 0 | 134: 46, 5, 0 |
| 60+0 | 3 | 20 | 60: 1, 0, 0 | 81: 1, 0, 0 | 72: 1, 0, 0 | 96: 18, 2, 0 | 98: 28, 3, 0 |

Two effects pull against each other. With no lag and a cost of 0 or 3 ms the reserves have fewer such answers than #603, although they play as many moves or more. With a cost of 5 ms and no lag, or 3 ms of cost and 10 or 20 ms of lag, they fall to very short limits and keep playing. At 50 polls per ms they then give 5 to 52 expected answers without a completed depth, where #603, which ends earlier, gives at most 3.

Part of that difference is the longer game. The same sum over only the moves that #603 completes, at 50 polls per ms:

| Control | c | lag | moves | #603 | reserve a=3 | reserve a=5 |
|---|---|---|---|---|---|---|
| 10+0 | 5 | 0 | 118 | 2.8 | 0.5 | 6.2 |
| 10+0 | 3 | 10 | 86 | 1.4 | 8.1 | 25.9 |
| 10+0 | 3 | 20 | 69 | 0.0 | 7.6 | 17.4 |
| 60+0 | 5 | 0 | 129 | 3.4 | 0.2 | 1.8 |
| 60+0 | 3 | 10 | 96 | 0.7 | 4.5 | 19.8 |
| 60+0 | 3 | 20 | 81 | 0.7 | 8.2 | 16.9 |

With lag, both reserves give more such answers than #603 over the same moves. With 5 ms of cost and no lag they give fewer, except reserve a=5 at 10+0. At 300 polls per ms the late positions fit even 1 ms and the trade disappears. So a reserve does trade forfeits for answers without a completed depth when polls are slow and there is lag. At 5 ms of cost without lag it shows only over the whole of its longer game. Which case a given machine is in was not measured.

## Alternatives for the owner

These are proposals. None is decided.

### A. Keep the criteria and leave #601 open (recommended)

* **Cost.** #601 stays open with criterion 3 unmet. Long games without an increment can still be lost on time, and with lag they are lost early (the pull request's runs with 10 and 20 ms of lag lose from moves 98 and 77 on at 10+0).
* **Wording.** None changes.

### B. A reserve rule, with a study

* **Cost.** Much shorter limits below about 1,200 ms of clock until the last moves before move 200, as in the tables above (at move 40 and 900 ms of clock, 30/30 ms with #603, 2/2 or 1/1 with the reserves). Their effect on move quality and strength is unknown. It needs a registered study with the engine in the loop and a match, and the forfeit measurement repeated on a host whose per move cost is recorded. It can give more answers without a completed depth.
* **Wording.** Criteria 1, 2 and 4 stay, and both reserves pass 1 and 2 in the model. Criterion 3 can stay, but whether a run passes it then also depends on the host.

### C. End the no-forfeit criterion at a stated game length and state the lag

* **Cost.** Games longer than the stated length may still be lost. The length would be chosen after the results are known: the recorded losses of #603 without lag are at moves 155 to 198, so any length up to 154 would exclude all of them. Choosing it that way fits the criterion to the result, so the old runs could not count and a new run would be needed.
* **Wording** (proposed): "The measurement above, repeated with the fix, has no side out of time before move N at 10+0 and 60+0 with no added lag, and the result with 10 and 20 ms of lag is reported." N is for the owner to set.

A is recommended. Nothing here shows that criterion 3 cannot be passed, so there is no ground to reword it. The one route that could pass it (B) has an unmeasured cost in move quality, for time controls that no match of this project used (#601: every one had an increment). B stays open if long games without an increment come to matter.

Separate work, on the branch `fix/unscored-root-fallback`, changes which move is answered when no root move was scored. It softens the cost of such an answer. It changes no limit and meets none of these criteria.

## The reserve statement of #603

The description of #603 and its entry in `dev-entries/misc.md` say that a reserve would have to come from the formula and would change limits that no floor touches. Which floors are meant decides whether that holds:

* **The floors of develop.** The constraint of #601 is about these: limits stay as they are where no floor applies. They act below 1,650 ms from move 35 on (and higher before), far above the clock of about 450 ms where the formula stops allocating. A rule that reserves only there keeps every limit that no floor of develop raised. The two reserves above do that.
* **The floors of #603.** Without an increment the soft limit is at least 1 ms, and the hard limit is at least the soft limit and at least 5 ms. From move 35 on the soft limit is therefore a value of the formula from 465 ms up, and the hard limit from 900 ms up. Below that the hard limit is raised to the soft limit or to 5 ms. A reserve that sits below 1,650 ms changes limits that no floor of #603 raised. Read this way the statement is true.

So a reserve is compatible with the constraint of the issue, which the statement can be read to deny. The entry now says which floors it means. It also said "A floor cannot change that" about the late losses, which is dropped.

## The cost of a move

Criterion 3 turns on what a move is charged when its limit is a few milliseconds. This section says what archived native runs tell about that and describes a native run and its result.

The charge of a move is the time the clock loses for it. `c` is the part of the charge beyond the limit that applied.

### What archived native runs say

The two screens of #495 played 3,000 games at 5+0.05 on native Windows, six at a time, in Cute Chess 1.5.1. With 50 ms of increment develop and #603 give the same limits. [screen_charges.py](2026-12-28-no-increment-clock-limits-data/screen_charges.py) rebuilds both clocks from the times in the PGN files (output in [screen_charges.txt](2026-12-28-no-increment-clock-limits-data/screen_charges.txt)). Cute Chess starts a clock at base plus increment, 5,050 ms here; from 5,000 ms, 330 moves would have been charged more than the clock held. A rebuilt clock is not exact. A time from 100 ms on is printed to 10 ms, so the error adds up over a game and can reach tens of ms in either direction. The times of single moves below 100 ms are exact.

* **No move at a 100 ms hard limit was charged more than 105 ms.** 32,565 moves had that limit at every clock within 60 ms of the rebuilt one. The margin of 60 ms is a choice and not a bound on the rounding. 3,620 of them were charged 100 ms or more, and all of those print as `0.10s`. So a move that ran to that hard limit had `c` of at most 5 ms. A move that stopped earlier says nothing about `c`, and the files do not tell the two apart.
* **No charge of 100 ms or more on short clocks.** 12,151 moves were made with less than 160 ms rebuilt, and the longest took 84 ms. At limits near 50 ms (below) that does not exclude a move some 30 ms over its limit.
* **Little jitter.** No late move was more than 2 ms above the usual value of its side (9,424 moves of 213 sides).
* **The level of `c` late in a game stays open.** The estimate from the rebuilt clocks is 2.8 ms (Empyrean I, standard error 0.6) and 2.9 ms (Classical, 1.2). It is too low by an amount the files do not give. Cute Chess prints 100 to 105 ms as `0.10s` while 99 ms prints as `0.099s`, so every earlier move printed `0.10s` leaves the rebuilt clock high by 0 to 5 ms. With 7 to 8 such moves a side, the estimate may be low by up to about 19 ms.
* **The late limits were about 50 ms, so the screens say nothing about short limits.** With 50 ms of increment a clock settles where a move is charged about 50 ms. In each of 213 sides the median charge of the late moves at the side's usual level is 50 to 59 ms. That figure is `limit + c` and comes from single times, so no rebuilt clock enters it. The rebuilt clocks go down to a hard limit of 22 ms, but they are off by tens of ms for some sides, and no claim here rests on that value.

Four other records bear on short limits:

| Record | Limits | Conditions | Shows | Leaves open |
|---|---|---|---|---|
| [First search budget](2026-12-07-first-search-budget-data/MANIFEST.md), native Windows | 20 and 35 ms | one engine, first search of a new process, no history, 20 runs per limit | median answers after 21.1 and 35.6 ms, longest 23.5 and 37.3 ms | a warm engine, a history, load |
| [First search returns late](2026-11-27-first-search-time-origin.md), native Windows | fixed movetime, no short one | one engine, warm | the answer came 29.6 ms before the movetime, which is 0.4 ms after the limit that leaves (median) | short limits, load |
| [Cold starts](2026-12-07-flux-baseline-and-candidates-data/MANIFEST.md), native Windows | `movetime 1` | one engine, first search of a new process, 40 runs per build, before the fix of the first search budget | no iteration finished, median answer after about 60 ms | anything warm |
| Simulated clock of PR #603 | 1 and 5 ms | six games at a time | about 3 ms of real time per move after move 100 | its record names no host, so it is not used as native evidence |

So no native run has timed a warm engine at a limit of 1 to 5 ms, and only the screens had six games running.

### The run

Written before the run. What it gave is under [Result of the native run](#result-of-the-native-run-2026-12-28).

[overhead_driver.py](2026-12-28-no-increment-clock-limits-data/overhead_driver.py) sends recorded positions to the packaged jar and times each answer from `go` to `bestmove`, in whole milliseconds. No engine move is applied and no game is played. Its positions are the 15 games of 400 plies or more in the Empyrean I screen ([overhead-positions.tsv](2026-12-28-no-increment-clock-limits-data/overhead-positions.tsv)), and each `position` command carries the whole move history. Six streams run at once, each with two engines that take turns (one thread, Hash 16, `ucinewgame` between games), and each engine makes 300 warm-up searches before anything is recorded. Both evaluators are run.

* **Part A, fixed clocks.** 3,000 searches per evaluator at each of 600, 450, 300, 150, 80, 40 and 33 ms without increment, and at 400 ms with 50 ms increment as a control with a 100 ms hard limit. The clocks come in random order, on positions after move 80.
* **Part B, falling clocks.** 24 replays at 10+0 and 18 at 60+0 of those games (the game counts of #601), with both clocks kept for up to 200 moves a side. It counts the sides that run out.
* **Sample size.** 15,000 searches per evaluator fall at limits of 1/5 ms. With a standard deviation of 3 ms, an assumption, the standard error of their mean is 0.025 ms, and it stays below 0.1 ms at 10 ms. The outcomes below are milliseconds apart. If none of them is charged above some value, moves above it are rarer than 1 in 5,000 (at 95%), so a side's last 150 moves would meet one less than 3 times in 100.
* **The driver's own cost.** It first times 2,000 answers of a stub engine that answers at once. The figure is reported and not subtracted.
* **One known bias.** The engine runs with `-Dvex.time.diagnostics=true`, which reports the limits, the completed depth and the engine's own time. That line is written before `bestmove`, so it is inside the charge. It raises every charge by an unmeasured amount. That counts against #603, and through `F1` and `c` it also pushes toward the outcomes that call other rules unable to pass.
* **The `position` command is inside the charge.** It is sent right before `go`, as Cute Chess does, and the engine replays the whole history before it reads `go`. Part A uses histories of 160 to 630 plies (mean 319), longer than the floored part of a 200 move game (mean about 236), so its charge can be somewhat high. The summary prints the charge and the part outside the engine's own time for shorter and longer histories apart.

```powershell
git fetch origin
git switch research/no-increment-clock-limits
mvn -pl engine-core,engine-uci -am clean package -DskipTests "-Dvex.networkDir=<folder holding empyrean-1.nnue>"
python -I docs\engineering\investigations\2026-12-28-no-increment-clock-limits-data\overhead_driver.py --jar engine-uci\target\engine-uci-0.9.0.jar --out <new folder>
```

Native Windows, with nothing else running. The branch changes no code on top of #603, so the jar is the engine of #603. Expect about 25 minutes with the build. That comes from the limits and clocks and was not timed: per evaluator part A and the two warm-ups take about 2.5 minutes, and part B cannot search longer than the clocks it replays, about 7.5 minutes. The output folder gets `summary.txt` (host, hashes, tables and verdicts), `records.tsv` (every answer) and `replays.json`.

### The smallest run that gives the cost

`--overhead-only` runs part A at three settings and stops: 300 ms (limits 1/5), 33 ms (limits 1/1) and the control. The clocks of 450, 150, 80 and 40 ms give the same limits as 300 ms and add only sample, and 600 ms is reported and not used by the rule. With 3,000 searches per setting and the 3 ms of spread assumed above, the standard error of each of the two means at short limits is about 0.055 ms, against thresholds that are milliseconds apart. It gives `F` (from the one clock), `F1`, `c` and the share of unscored answers at those limits. It gives no verdict on #603, because it keeps no falling clock.

This is the run to make first, and it is enough for the owner's question about the cost. Part B is only needed to say that #603 can pass, and the measurement of #601 would have to follow for criterion 3 in any case. If that measurement is rebuilt first, it can take the place of part B.

```powershell
python -I docs\engineering\investigations\2026-12-28-no-increment-clock-limits-data\overhead_driver.py --jar engine-uci\target\engine-uci-0.9.0.jar --out <new folder> --overhead-only
```

By the limits it is about a minute of searching per evaluator, and the build comes on top. Neither was timed on a qualified host.

### Decision rule, fixed before the run

Per evaluator, over the answers with more than one legal move:

* `F`: the mean charge at the clocks with limits of 1/5 ms (450 to 40 ms; 300 ms alone with `--overhead-only`).
* `F1`: the mean charge at 33 ms, where the limits are 1/1 ms.
* `c`: the mean of charge minus 100 over the control answers charged 100 ms or more. With fewer than 100 such answers `c` counts as unknown, and an outcome stands only if it is the same at every tenth of a ms from 0 to 5. Both ends alone are not enough, because the outcome is not monotonic in `c`. A `c` above 5 ms is not covered.
* **Sampling error:** `F` and `F1` are printed with a standard error taken over the recorded games, since the moves of one game are not independent. An outcome stands only if it is the same with each of them two standard errors lower and higher.

For `c` up to 5 ms the study's model turns it into thresholds ([thresholds.txt](2026-12-28-no-increment-clock-limits-data/thresholds.txt), from `overhead_driver.py --thresholds`; nothing in it is measured). Charges are in ms. "Hard use" and "soft use" say which limit a move above the floors takes. Neither is a lower bound. The search can multiply the soft limit by 0.75 when its best move is stable, and a forced move or a found mate ends at once. So a high `F` alone does not show that #603 fails, and the replays of part B decide that. The bound in the last column charges a move above the floors 0.75 of its soft limit. It does not count the moves that end earlier still.

| `c` | #603 plays 200 moves with `F` up to (hard use) | the same (soft use) | 1 ms for each limit that an old floor raised plays 200 moves with `F1` up to | no rule plays 200 moves in the model with `F1` from |
|---|---|---|---|---|
| 0 | 4.0 | 5.0 | 7.4 | 12 |
| 1 | 3.9 | 4.7 | 7.4 | 12 |
| 2 | 3.8 | 4.5 | 7.3 | 12 |
| 3 | 3.7 | 4.3 | 7.3 | 12 |
| 4 | 3.6 | 4.2 | 7.5 | 12 |
| 5 | 3.6 | 4.1 | 7.4 | 12 |

These are tighter than the average budget of 9.9 and 10.5 ms in [What is left when the floors begin](#what-is-left-when-the-floors-begin). That budget is for any rule at any limit; #603 itself spends 30 ms at 900 ms of clock and 10 ms at 600 ms before its limits reach 1/5.

| Outcome | Condition |
|---|---|
| #603 as it is can pass | no side runs out in part B and `F` is at most the soft use value |
| Not settled for #603 | no side runs out in part B and `F` is above that value: the replays and the model disagree |
| #603 is not safe on this host, a rule with shorter limits can pass | a side runs out in part B and `F1` is at most the value of the 1 ms rule |
| #603 is not safe on this host, and in the model no rule plays 200 moves | a side runs out in part B and `F1` is at least 12 ms: with every move where an old floor acted at `F1` and every other at 0.75 of develop's soft limit plus `c`, the clock does not last. This is no proof. At 10+0 and 12 ms the model falls short by only 56 ms, and at 60+0 it falls short only from 16 ms (15 at `c` = 5). A few forced moves or mates found early, which it does not count, can cover that |
| #603 is not safe on this host, other rules not settled | a side runs out in part B and `F1` lies between the two |

#603 counts as able to pass only if both evaluators say so. All of these are about sides that play 200 moves. A game of the #601 measurement can end earlier, so a run of it can have no side out of time by chance, as one of the pull request's runs at 10+0 did. One side that runs out in one replay decides against #603, also when a stall of the host caused it, and no side out in 42 replays of 15 games says little about rare forfeits. "Can pass" is not criterion 3. That asks for the measurement of #601 again, in which the engine plays its own moves on a simulated clock, with the results under lag. The script of that measurement was found on the development computer after this study and is now in the data folder as [no_increment.py](2026-12-28-no-increment-clock-limits-data/no_increment.py), unedited. It writes one line per game, takes the lag as an argument and also drove the games of #603.

With `--overhead-only` there is no verdict. `F`, `F1` and `c` are read against the table of thresholds. `F1` of 12 ms or more says that in the model no rule plays 200 moves, with the reservation of the table above. `F` above the soft use value says that #603 is not expected to pass, which the replays or the measurement of #601 would have to confirm.

A 1 ms limit for every move on which any old floor acted (`one_ms(True)` of [frontier.py](2026-12-28-no-increment-clock-limits-data/frontier.py)) is shorter than the rule of the table and lasts with `F1` up to 9.6 to 9.9 ms. The table keeps the milder rule, so a value between the two stays unsettled.

**Review of the rule, before any native number existed (2026-12-28).** An independent review (Gemini Helium, high effort) recomputed the thresholds, which agreed, and returned three blocking findings: the 1 ms rule was named wrongly, an unknown `c` was tried only at 0 and 5, and "no rule can" claimed more than the model shows. All three are corrected above and in the driver, with the sampling error, the split by history length and the reservation that is now printed beside each verdict. No threshold changed (`thresholds.txt` is the same file). Not taken in: the stub engine is timed alone and not beside six active streams, and the soft use column charges no overshoot past a soft limit. Both make a pass of #603 look a little easier in the model, and the replays of part B, which decide against #603, contain both effects.

### Cute Chess and the driver

Both start and stop at the same points: Cute Chess starts its timer, writes `go` and stops when it reads `bestmove`, in whole milliseconds. They differ in who does it. Cute Chess is one program serving six games, the driver is six processes. The verdict does not rest on the difference, because criterion 3 is judged on a simulated clock as in #601. Matches do depend on it. The control level is the check: Cute Chess charged no move with a 100 ms hard limit more than 105 ms. A control level with nothing above that agrees with Cute Chess as far as those files can tell. They cannot show a difference under 5 ms. Anything finer needs a Cute Chess run whose charges stay below 100 ms, where it prints whole milliseconds. That plays games and is not proposed here.

### What the run gives for PR #608

The fallback of #608 is reached when a search ends with no root move scored and there is more than one legal move. The run records that for every answer: the legal moves (from the positions file), whether an `info` line carried a score, and the completed depth. Part A gives the share at fixed clocks and part B, in the full run, along a falling clock. #608 changes which move is answered, not how often this happens, and how often depends on the limits. A #603 jar gives it under the limits of #603. Part A with a develop jar gives it under develop's, and the driver then prints no verdict.

Existing data: in the two screens all 358,616 searched moves carry a score (the 1,468 moves without one were the only legal move), so the fallback was not reached in them, at late limits of about 50 ms. That is a count for these two matches and not for 5+0.05 in general. The record of PR #608 is where its exposure in all committed games is counted and where a validation workload is proposed. Nothing here replaces it.

### Result of the native run (2026-12-28)

The full run was made once on native Windows 11 (16 logical CPUs, Java 21.0.10, exclusive host lock, 2.3 percent mean CPU before it, at least 6,070 MiB free during it) with the driver as corrected after the review and the jar of #603's engine (`d54b9779018d9655`). A first start stopped before any search, because a data file was missing from the run folder. Records: [`overhead-run`](2026-12-28-no-increment-clock-limits-data/overhead-run).

| | Classical | Empyrean I |
|---|---|---|
| `F`, mean charge at limits of 1/5 ms (14,972 answers, standard error over games) | 2.32 ms (0.07) | 2.32 ms (0.08) |
| `F1`, mean charge at limits of 1/1 ms (2,999 answers) | 2.27 ms (0.07) | 2.25 ms (0.07) |
| largest charge at these limits, fixed clocks | 6 ms | 7 ms |
| `c`, beyond a hard limit of 100 ms (189 and 228 answers) | 1.57 ms, none above 5 | 1.62 ms, none above 5 |
| `F` with which #603 plays 200 moves, hard use and soft use | 3.8 and 4.6 ms | 3.8 and 4.5 ms |
| falling clocks, sides out of time: 10+0 and 60+0 | 0 of 24 and 0 of 18 replays | 0 of 24 and 0 of 18 replays |
| smallest clock left after 200 moves: 10+0 and 60+0 | 122 and 213 ms | 92 and 181 ms |
| **Outcome of the rule** | **#603 as it is can pass** | **#603 as it is can pass** |

- **A move at the shortest limits costs about 2.3 ms.** That is below even the hard use value of 3.8 ms, and below the 3 ms or so that the simulated games of #603 paid on another host. Most of it is outside the engine's own time: 1.7 of 2.2 ms with up to 399 plies of history and 2.5 of 2.9 ms with more. That part contains the replay of the history by the `position` command.
- **There is no room for lag.** After 200 moves at 10+0 the smallest clock left was 92 ms. A side spends about half of such a game at the shortest limits, so 1 ms more a move there would use up most of what is left. The tables above say the same: with 10 ms of lag no limit helps at 10+0.
- **Criterion 3 of #601 stays open.** It asks for the measurement of #601 with the engine's own moves and with lag. The run says that the cost of a move on this host is no reason to expect it to fail without lag. #603 is not merged on this result, and no criterion changes.
- **What it gives for #608.** At limits of 1/5 ms, one of 15,977 answers on falling clocks had no scored root move (Empyrean I, 300 ms on the clock), and none of the 29,944 at fixed clocks. At a clock of 33 ms, where the hard limit is 1 ms, 135 (Classical) and 428 (Empyrean I) of 2,999 had none. So without an increment and with #603 the fallback is reached mostly when the clock is almost gone. No replay reached such a clock.
- The figures belong to this host, six streams and this jar. The driver is not Cute Chess, and the replays use the moves of recorded games.

## Two derivations, compared

The model and the answers about the criteria were derived twice, the second time without sight of the first. Both matched the compiled rule, and both counted the same polls for depth 1 on all 31 bench positions. The differences were settled by exact calculation:

| Difference | Settled |
|---|---|
| Move counts differed by one (develop 89/99/107 against 88/98/106; #603 with 30 ms of lag at 60+0, 75 against 74) | Survival convention: clock 0 or above against 1 or above. Section I. This document uses 0 or above, as the test does |
| One took "1 ms wherever a floor acted" as the upper bound over all rules (108 moves at 10+0 with 20 ms of lag) | It is not an upper bound. The bound is 113, and a sequence reaches it (section J) |
| The cap of half the clock was said to give 1 ms below "about 32 ms", or at "31 ms or less" | 33 ms or less (section A) |
| One said 10 ms of lag forces a loss at 10+0, without naming the other controls | At the hard limit it does at 10+0, 60+0 and 180+0. At the soft limit only at 10+0 |

The first derivation also had a model of typical use (a move takes 1.25 times its soft limit) and reserves of another shape (keep the time for a fixed number of moves back). Neither is used here. The hard table takes the most a limit allows and the soft table a cheaper case, without an assumed factor. The soft table is not a lower end, because the stability scale can stop a search before its soft limit. A reserve that aims at move 200 follows the wording of criterion 2.

## Not verified

* No game was played, and in the model the lag is a constant.
* The native run replays recorded games. The measurement of #601 with the engine's own moves was repeated afterwards, once for each setting.
* The pull request's game counts and answer counts were not repeated. Their driver was missing when this was written and has since been found ([no_increment.py](2026-12-28-no-increment-clock-limits-data/no_increment.py)).
* The bench node counts of criterion 4 were not repeated.
* The reserves, also the fixed one, exist only in the model. Neither their strength nor their behaviour in the engine is known. The stability scale, which changes soft limits during a search, is not modelled in the tables. The bound of the decision rule for "no rule can" allows for its lowest value.
* The poll rates are assumptions. The poll counts are from a cold table and the Classical evaluator only. The harness that counted them is not committed; it was run a second time with identical output.
* A review of this document recomputed the bounds of sections E, F and O by a backward calculation over every clock, written separately, with the same results, and compared the models of develop and #603 with the compiled rule on a second grid of 4,342,536 limits each, with no difference. Neither program is committed.
* [The cost of a move](#the-cost-of-a-move) and its programs were added after that review. A later review recounted the figures from the PGN files, recomputed the thresholds with separate code and corrected the late limits of the screens and the conditions of the rule. The decision rule is pending external independent verification (Gemini Helium). Its rebuild of the clocks takes 1 ms for a move without a time in the PGN, which is a forced move.
* No independent external review was done.

## The measurement of #601 repeated (2026-12-29)

`no_increment.py`, the script of the first measurement, unchanged, with the build of #603 (`a75d0587`, jar SHA-256 `d54b9779018d96556c785a71119301f9159c7da547be8c13a8e74c2786d8ad39`). Native Windows, exclusive host, six games at once, at most 200 moves a side. One run of each setting, in two sessions of the same morning: the first six rows from 9:51 AM IST on, the other six from 11:01 AM.

| Evaluator | Clock | Lag, ms | Games | Out of time | Moves at which it happened |
|---|---|---|---|---|---|
| Classical | 10+0 | 0 | 24 | 1 | 188 |
| Classical | 60+0 | 0 | 18 | 0 | none |
| Classical | 10+0 | 10 | 24 | 9 | 96 to 108 |
| Classical | 10+0 | 20 | 24 | 13 | 80 to 83 |
| Classical | 60+0 | 10 | 18 | 5 | 116 to 136 |
| Empyrean I | 10+0 | 0 | 24 | 0 | none |
| Classical | 60+0 | 20 | 18 | 4 | 100 to 104 |
| Empyrean I | 60+0 | 0 | 18 | 0 | none |
| Empyrean I | 10+0 | 10 | 24 | 14 | 96 to 109 |
| Empyrean I | 10+0 | 20 | 24 | 14 | 79 to 84 |
| Empyrean I | 60+0 | 10 | 18 | 6 | 111 to 126, and 200 |
| Empyrean I | 60+0 | 20 | 18 | 10 | 93 to 105 |

**Criterion 3 is not met.** It asks for no side out of time at 10+0 and 60+0 without lag, and one of 24 games at 10+0 has one. Its other half, the report with 10 and 20 ms of lag, is now complete. #603 is much better than the build the issue measured (develop `22735a51`, Classical), which lost 15 of 24 at 10+0 from move 75 on and 8 of 18 at 60+0 from move 92 on.

**The loss is steady and not one slow move.** The side that ran out used 5.9 to 11.0 ms for each of its last 14 moves, with 98 ms left before the first of them. No move after move 90 in those 24 games took more than 15 ms. This fits a fixed cost of a move that the limits do not count. That the replays above did not show it can come from their conditions (this run plays six games with two engines each at the same time), which was not examined.

**The passes without lag are narrow.** The smallest clock left by a side that played all 200 moves is 11 ms at 10+0 with Classical, 50 at 10+0 with Empyrean I, 247 at 60+0 with Classical and 4 at 60+0 with Empyrean I. So the settings with no side out are close to one, and a repeat could give another count.

**With lag** the clock is used up earlier, because #603 has no reserve for it: the limits do not know the lag. Every setting with lag has sides out of time.

Reading and git ran on the computer during the second session, as `wsl-busy.jsonl` shows (mean 0.10 busy threads of 16, two of 88 samples above 0.5). No build, test or engine ran beside the measurement.

Outputs are in [measurement-601/](2026-12-28-no-increment-clock-limits-data/measurement-601), one file per setting. `run-part1.log` and `run.log` are the logs of the two sessions. The first commit of this section listed `run.log` in `SHA256SUMS` without committing it, because the repository ignores log files. Both are committed now.

## A small fixed reserve (2026-12-29)

What would a bounded reserve cost in search time, and would it correct the steady loss? This is a projection from the recorded move times ([reserve.py](2026-12-28-no-increment-clock-limits-data/reserve.py), output in [reserve.txt](2026-12-28-no-increment-clock-limits-data/reserve.txt)). Nothing was implemented and no engine ran.

**The rule looked at.** Where a floor of develop acted and there is no increment, the limits are those that #603 gives a clock that is R ms lower. A soft limit that no floor raised stays, as the constraint of #601 asks, and all limits above the old floors stay as they are. The side stops allocating R ms earlier and pays its last moves out of R. The search gives up at most R ms in a whole game, whatever its length.

| Setting without lag | Sides | R = 0 (#603) | R = 100 | R = 150 | R = 200 | R = 300 |
|---|---|---|---|---|---|---|
| Classical 10+0 | 48 | 47 play 200 moves | 48 | 48 | 48 | 48 |
| Classical 60+0 | 36 | 36 | 36 | 36 | 36 | 36 |
| Empyrean I 10+0 | 48 | 48 | 48 | 48 | 48 | 48 |
| Empyrean I 60+0 | 36 | 36 | 36 | 36 | 36 | 36 |
| Median clock left, lowest to highest setting | | 111 to 206 ms | 209 to 298 | 256 to 344 | 303 to 389 | 394 to 480 |
| **The same if every move at the shortest limits cost 5 ms** | 168 | 63 | 152 | 168 | 168 | 168 |
| **The same at 8 ms** | 168 | 5 | 5 | 6 | 20 | 60 |
| Search time given up, mean of a side | | 0 | 87 to 96 ms | 131 to 143 | 174 to 190 | 257 to 284 |
| Share of the clock, 10+0 and 60+0 | | 0 | 1.0 and 0.2 percent | 1.4 and 0.2 | 1.9 and 0.3 | 2.8 and 0.5 |

The recorded cost of a move at the shortest limits is 3.0 to 3.6 ms in the mean of a setting without lag, and 4.9 in the mean of the most expensive side.

**Where the time comes from.** Nothing changes above a clock of 1,650 ms from move 35 on. In the model a side with 1,199 ms at move 60 still searches 735 ms with #603, 596 with R = 150 and 550 with R = 200 (19 and 25 percent less), over 38, 35 and 34 moves above the shortest limits. A move at 1,100 ms of clock gets 30 ms instead of 43, one at 800 ms 10 instead of 23. So the cost is small against the whole game and not small for the 30 or so moves that pay it. What that does to the moves played was not measured.

**It does not help with lag.** With 10 ms of lag and R up to 400 ms, at most 2 of 168 sides reach move 200. R = 200 moves the first side out of time from move 96 to 106 or 107 at 10+0, and from 111 or 116 to 123 or 126 at 60+0. Lag costs a fixed amount per move, so it needs a budget that grows with the moves left (about 1 s for 100 moves at 10 ms), which is a change of the formula and is not studied here.

**Reading.** Of the seven values tried, 150 ms is the smallest that keeps all 168 sides at a cost of 5 ms a move, about 1.5 times the recorded mean, and 200 ms leaves some room above it. Either is a bounded answer to the loss that was measured, and it would make the narrow passes wider. It guarantees nothing: at 8 ms a move most sides still run out. Before a decision to implement it, the owner has to accept the shorter moves at low clocks for time controls that no match of this project uses. The test would be this same measurement, repeated with the changed build. No strength claim can come from it.

Limits: the projection assumes that a side uses the same share of a shorter soft limit, charges a shortest move what it cost in the record, and continues shorter games with drawn costs. The recorded sides of the settings with lag end early, so their late moves are mostly drawn.

## Reproduce

```
cd docs/engineering/investigations/2026-12-28-no-increment-clock-limits-data
python3 -I frontier.py > tables.txt                      # about 25 seconds, standard library only
python3 -I screen_charges.py > screen_charges.txt        # reads the archived PGN files of #495
python3 -I overhead_driver.py --thresholds > thresholds.txt
sha256sum -c SHA256SUMS
```

`depth1-polls.tsv` is an input: the poll counts of depth 1 by position set. The tables of [The cost of a move](#the-cost-of-a-move) come from `screen_charges.txt`, `thresholds.txt` and the records it links. Every other table comes from `tables.txt`.

`overhead-positions.tsv` was made from `run-empyrean/match.pgn.gz` of the #495 record, with a UCI jar built from the branch and [Positions.java](2026-12-28-no-increment-clock-limits-data/Positions.java). The same program counts the moves without a score that were the only legal move:

```
gzip -dc ../2026-12-25-mate-verification-data/desktop/run-empyrean/match.pgn.gz > match.pgn
java -cp engine-uci.jar coeusyk.game.chess.core.tools.PgnReplayer match.pgn > plies.tsv
java -cp engine-uci.jar Positions.java plies.tsv 400 > overhead-positions.tsv
```
