# Aspiration fail-high carry-forward: measured, dropped

After an aspiration pass failed high, the next pass still searched the previous iteration's best move first, although another move had just reached beta. The change tried here searches that move first. It was left out of #489 as a separate search change. It was dropped on 2026-12-25 because calls to a fixed depth did not fall far enough: the declared measure came out at 0.9823 against a bar of 0.97. Neither a match nor the known-mate screen was run, and the suites were not run in full. Playing strength is unknown.

## The rule

```java
if (aspirationCarryEnabled) {
    preferredMove = iteration.bestMove;   // fail high only, in searchRootWithAspiration
}
```

A fail low leaves the preferred move alone. A move carried from an earlier fail high stays first in the later passes of the same iteration. `-Dvex.off=asp_carry` restores develop. The first window is 25 cp to each side of the previous score (`ASPIRATION_INITIAL_DELTA_CP`), the first failure widens the failing side to 50 cp and the second searches the full window. None of that changed.

Candidate: commit `d6da07b6` on `feat/aspiration-carry-forward`, from develop `722c336a`.

## Declared before the first result

The plan (SHA-256 `aa53a16c28792137ece50192f1fe0a5e21b53bb30367d7aeab5dcf0705464f72`) was written before any build. A call is one entry into alpha-beta or quiescence. For each of four sets the geometric mean of the per position ratios, candidate over develop, is taken, and **G** is the geometric mean of those four values. The candidate is dropped if G is not below 0.97, if known mates are lost on balance with p below 0.05, or if a line, move or mate is wrong.

It predicted that positions without a fail high by another move would not change at all, that G would lie between 0.95 and 1.00, and that the 0.97 bar might well be missed. The calls inside failed passes (16 to 36 percent) are not the reachable share, because the failed pass itself is unchanged and only the passes after a fail high can get cheaper.

## Parity

The 31 bench positions at depth 13 and 40 middlegame positions at depth 12, each with Classical and with Empyrean I, Hash 16, one thread. With the key off the candidate gave the same lines and best move as develop on all 142 searches, and so did the probe build with the key off. The probe's develop totals (23.88, 24.47, 18.86 and 33.94 million calls) agree with those of the separately written probe of the search selectivity measurement on the same base.

## Calls to a fixed depth

| Set | Develop | Candidate | Total ratio | Geometric mean | Fewer / same / more | Best moves changed |
|---|---|---|---|---|---|---|
| Bench, Classical | 23,881,444 | 23,715,676 | 0.9931 | 0.9946 | 4 / 22 / 5 | 2 |
| Middlegame, Classical | 18,862,084 | 18,574,341 | 0.9847 | 0.9975 | 9 / 25 / 6 | 3 |
| Bench, Empyrean I | 24,465,881 | 24,816,284 | 1.0143 | 1.0079 | 4 / 20 / 7 | 2 |
| Middlegame, Empyrean I | 33,934,259 | 34,978,467 | 1.0308 | 0.9313 | 11 / 20 / 9 | 2 |

**G = 0.9823.** Over the four sets together the calls rose from 101,143,668 to 102,084,768 (ratio 1.0093).

## Where the change acted

| Set | Positions with a fail high by another move | Fail highs on develop (by another move) | Calls in passes after a fail high, million | Calls inside failed passes, percent |
|---|---|---|---|---|
| Bench, Classical | 9 of 31 | 79 (18) | 5.07 to 4.00 | 16.0 to 17.3 |
| Middlegame, Classical | 15 of 40 | 87 (23) | 2.41 to 2.37 | 25.3 to 24.7 |
| Bench, Empyrean I | 11 of 31 | 157 (23) | 7.13 to 6.60 | 35.5 to 34.3 |
| Middlegame, Empyrean I | 20 of 40 | 134 (31) | 11.77 to 5.29 | 22.2 to 20.3 |

The 87 positions without such a fail high are identical in lines and calls, as predicted. The passes that follow a fail high got cheaper in all four sets. The totals did not follow. In the middlegame set with Empyrean I those passes lost 6.5 million calls while the whole set gained 1.04 million, so the later search of the changed tree spent more than the re-searches saved.

The 55 positions where the change acted split almost evenly, 28 with fewer calls and 27 with more, with a geometric mean of 0.949. The declared measure counts all positions and was not changed after the result.

## Spread

The per position ratios in the middlegame set with Empyrean I run from 0.06 to 21.60. Position 16 (`5N2/1bqp2k1/pp2p2p/7P/P1p1P1P1/4Q3/2P1N1K1/bR6 b - - 0 1`) has the same line through depth 5 and position 35 (`rn2r1k1/ppq2pB1/2pnb1p1/8/3P4/PPNBRN2/2Q2PPP/4R1K1 w - - 0 1`) has the same line and score through depth 9, with equal node counts through depth 6, and after that the two trees have little to do with each other.

A bootstrap over the positions within each set, added after the result and not part of the rule, puts G between 0.922 and 1.048 (95 percent), with 34 percent of the resamples below 0.97. These 142 searches cannot separate a saving of 3 percent from none. The candidate was dropped because it did not show the saving it had to show. The measurement does not show that the change is harmful.

## Shape pin

Position 2 of the node count tests goes from 9,579 to 7,808 nodes at depth 8, the figure #489 recorded. The pin was not recaptured.

## Other information a failed pass throws away

Neither was built.

1. **The move itself when the clock cuts the next pass.** If the stop arrives before the first move of the next pass is done, the pass returns no move and the previous depth's move is played, although another move has just beaten the window at the new depth. Using it is a few lines. It adopts a lower bound, which #383 excluded on purpose, and no fixed depth measure can see it.
2. **The failed pass's score.** The next bounds come from the previous iteration's score alone, so a fail high far above the widened beta costs a further failed pass. Using the score changes the widening, which was outside this task.

One property of the tried rule also matters for any later attempt: the previous best has no reserved second place behind the carried move. The root orderer places it by capture, killer and history score.

## Not measured

The warm-table sequence of #489, where this change should act most, was not run, because the drop rule ended the work first. All of the above is from cold searches. Also not run: the known-mate screen, the engine-core and engine-uci suites beyond the four focused test classes, any timing, more than one thread and any match. Jar SHA-256: develop `4d7e7a8d...`, candidate `1a6ada88...`, probe `e0c3a78c...`. The raw output, the probe class and the scripts are kept outside the repository.
