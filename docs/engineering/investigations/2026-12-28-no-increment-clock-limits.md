# Clock limits without an increment: what #601 asks and what a rule can give

Date: 2026-12-28. Baseline: develop `a417664c`. Studied: the clock rule of PR #603 at `a75d0587`. Related issue: #601. No engine code is changed by this work, no game was played and nothing was timed. Data and script: [2026-12-28-no-increment-clock-limits-data](2026-12-28-no-increment-clock-limits-data/).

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

## Model and assumptions

* **Game length.** A game has at most 200 full moves, 200 for each side, as in the measurement of #601 and in criterion 2. Without an increment no rule can hold for a game without end, because each move takes at least 1 ms from a finite clock.
* **A move** costs its limit (hard or soft, as each table says), plus `c`, a cost the limit does not charge, plus `lag`. `c` was not measured.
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

Whether another rule could pass depends on what a real move costs beyond its limit, which was not measured. In the model, with every move at its hard limit and no lag:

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
* **The floors of #603.** Without an increment they are 1 ms (soft) and 5 ms (hard), so between about 450 and 1,650 ms its limits are values of the formula. A reserve changes those. Read this way the statement is true.

So a reserve is compatible with the constraint of the issue, which the statement can be read to deny. The entry now says which floors it means. It also said "A floor cannot change that" about the late losses, which is dropped.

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

* No game was played and nothing was timed. The cost `c` of a move was not measured, and the lag is a constant.
* The pull request's game counts and answer counts were not repeated. Their driver is not in the repository.
* The bench node counts of criterion 4 were not repeated.
* The reserves exist only in the model. Neither their strength nor their behaviour in the engine is known. The stability scale, which changes soft limits during a search, is not modelled.
* The poll rates are assumptions. The poll counts are from a cold table and the Classical evaluator only. The harness that counted them is not committed; it was run a second time with identical output.
* A review of this document recomputed the bounds of sections E, F and O by a backward calculation over every clock, written separately, with the same results, and compared the models of develop and #603 with the compiled rule on a second grid of 4,342,536 limits each, with no difference. Neither program is committed.
* No independent external review was done.

## Reproduce

```
cd docs/engineering/investigations/2026-12-28-no-increment-clock-limits-data
python3 -I frontier.py > tables.txt   # about 25 seconds, standard library only
sha256sum -c SHA256SUMS
```

`depth1-polls.tsv` is an input: the poll counts of depth 1 by position set. Every table above comes from `tables.txt`.
