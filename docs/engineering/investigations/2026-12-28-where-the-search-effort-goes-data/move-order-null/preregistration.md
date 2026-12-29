# Preregistration: blind spot of search candidate qualification (c2-blind-spot)

Written 2026-12-27, before any run of this study.

## Question

Does the qualification of search candidates have a systematic blind spot (cost of finding a known mate), and what is the smallest check that closes it?

## Seen before this file was written

Saved screen rows only (no new search): the node-type (#593) and late quiet (#588) screens under `qualification-20261226` and `overnight-20261226`, and the salted-layout screens of `integration-20261226/587`. Jointly found mates show no reported-node ratio of 10 or more for #593, and two builds that differ only in the table layout are almost identical at 1,000,000 entries (standard deviation of log2 ratio about 0.05). Reported nodes exclude quiescence, so they are a proxy.

## Hypothesis and rivals

- H: #593 slows mate discovery on a heavier tail of positions than a change without intent does, and a paired statistic on the screen's data separates it.
- R1: every change of the tree, a neutral one included, has a wide cost ratio distribution. The twelvefold case is a draw from it.
- R2: the set-level tail of #593 is ordinary, but the slowdown on the demonstrated position is systematic there (it persists under perturbation).

## Builds and null

Develop `63c497ad`, late quiet pruning (#588), node-type reduction (#593), and the unrestricted form as the #593 source with the node type condition removed by a lab property (close to #587 V2, not the #587 head). Null: develop with equal-ordered moves permuted by a hash of position and seed (`-Dlab.tie=K`), seeds 1 to 4. #593 is also run with tie seeds 1 and 2.

## Positions and measure

- Set A: the 1,050 known mates of the screen, both evaluators, Hash 64, one thread, cap 6,000,000 entries (6 times the screen budget). Measure: entries into alpha-beta and quiescence until the first positive mate score.
- Set B: the two positions of `goMateKeepsSearchingWhenOnlyALongerMateExists`, Classical, engine default options, tie seeds 0 (none) to 24, builds develop, #588, #593, unrestricted. Measures: entries to the first mate and to two depths past it.
- Instrumentation must give develop's lines with the property unset (checked on the 31 bench positions).

## Statistics on set A

r = entries(variant) / entries(develop). G: geometric mean of r on jointly found positions, bootstrap over positions. Uk: fraction of positions with r >= k (a mate develop finds and the variant misses counts when cap / entries(develop) >= k). Dk: the same for r <= 1/k. k = 4 and 8. Positions with both sides under 20,000 entries are left out of the tails.

Split by position index: even indices choose the statistic and threshold, odd indices report it.

## Falsification

- H is falsified if on the odd half neither U8 nor U8 minus D8 of #593 exceeds the largest value of the four null seeds, with both evaluators.
- R1 is falsified for set B if no develop seed exceeds 3 times the unperturbed develop cost to two depths past the first mate on the demonstrated position (about the margin of the 30 second CI limit).
- R2 is supported if the median over seeds of #593 on the demonstrated position is at least 3 times develop's.

## Budget

About 100 minutes in all. One main Actions round (4 shards for set A, 2 for set B), one small follow-up if needed.

## Limits fixed in advance

Known mates and entry counts say nothing about playing strength. No assertion is changed.

## Addendum 1, 2026-12-27, after round 1 (run 52161408315) and before round 2

Reason: round 1 falsified H at set level (the tie-order null gives more slowdowns of 8 times and more than #593 does), and showed that on the demonstrated position #593 is slower under nearly every move order while single develop orders also reach 12 times. A single search therefore cannot judge one position. The rule below was chosen on position p2 of round 1, so it is tested on other positions.

Rule R: for one position, search it under 9 move orders with develop and with the candidate. The candidate is systematically slower there when its median cost is at least 3 times develop's median. Cost is entries until the asserted result (here the first mate), cap counted as the cost when unreached.

Held-out positions:
- H1: odd-index screen positions where any single order comparison of round 1 (four develop seeds, #593, #588, unrestricted, each against unpermuted develop) was 4 or more times slower, both sides not under 20,000 entries. At most 40 per evaluator, taken evenly over the sorted indices. Fresh seeds 101 to 109 for develop (group A), #593, #588 and unrestricted, and 111 to 119 for a second develop group B.
- H2: the ply 109 position of `MateTtRepetitionRegressionTest` (Classical, contempt 50), mate in six, same seeds, cap 100,000,000. Its failure under the unrestricted rule was shown earlier, by table layout salts, to be one collision.

Predictions: group B against group A fires on at most 2 percent of H1 (false alarm rate). The unrestricted form does not fire on H2. If B against A fires on more than 5 percent of H1, rule R is rejected. If #593 fires on no H1 position, R has shown no detection beyond p2 and that is reported.

## Addendum 2, 2026-12-27, after round 2 (run 52163920531) and before round 3

Result of addendum 1, kept: rule R is rejected. Group B against group A fired on 4 of 36 held-out positions (11 percent, limit 5 percent). On the ply 109 position it did not fire for the unrestricted form, as predicted. Develop's own cost on the held-out positions varies by a median factor of 8.6 between move orders (90th percentile 95), so a median of 9 is not stable there.

Rule S, devised after seeing round 2, which is therefore design data for it: nine move orders per build, median cost at least 3 times develop's and a one-sided exact rank sum test with p at most 0.01. Under a change without intent the two groups of costs are draws from one distribution, so the test holds its level whatever the spread. On round 2 it fires for group B on 1 of 36.

Held-out for rule S:
- H3: the same selection as H1 on even-index positions, which round 2 did not use. Seeds 201 to 209 for develop (group A), #593, #588, unrestricted, and 211 to 219 for group B.
- H4: the two go mate positions, cost to two depths past the first mate (what the test waits for), same seeds, cap 600,000,000.

Predictions and falsification: S is rejected if group B against A fires on more than 5 percent of H3, or if it does not fire for #593 on the second go mate position. It should not fire for group B or #588 on H4.
