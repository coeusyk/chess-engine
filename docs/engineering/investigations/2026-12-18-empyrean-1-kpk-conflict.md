# Empyrean I: why exact KPK knowledge conflicts with the network's scores

Date: 2026-12-18. Investigation 1 of `docs/superpowers/plans/2026-12-18-empyrean-1-reliability-investigations.md`, run under that plan's rules: offline only, no engine source change, no search with a changed evaluator, no tablebase request, no match. The failures it explains are recorded in `docs/engineering/investigations/2026-12-18-empyrean-1-qualification.md` (section on KPK compatibility).

Inputs: the develop jar at `bfc08c9b` (SHA-256 `42a1291a7db93d5fa483fb8bf7c2b0ef936bd9f5a0bc1c41713a31023f893eb2`), whose NNUE evaluator returns the network's own score with no KPK correction, and Empyrean I (`empyrean-1.nnue`, SHA-256 `490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748`). Programs and records are in `2026-12-18-empyrean-1-kpk-conflict-data/`.

## Result

| Hypothesis | Verdict | Key figure |
|---|---|---|
| K1. The won position at -36 with the bonus is the network at -436 plus 400, and an additive bonus cannot keep every won position above 0 | Confirmed | The network scores `4k3/4P3/8/5K2/8/8/8/8 w` at -436. 1,742 of 222,564 won positions score at or below 0 without the bonus, 1 with it |
| K2. The promotion case is decided by the network's queen-ending score after `e7e8q`, not by the KPK table | Confirmed | The depth-4 score 816 equals the network's static score of the principal variation's last position, a queen ending, and no position after `e7e8q` on that line is a pawn ending. Classical scores the same position +1242 |
| K3. The inversions come from adding a fixed bonus to network scores whose level in pawn endings is close to their level in the queen endings that follow | Confirmed | The network's score rises by a median of only 165 from the pawn on the seventh to the queen ending after promotion, and falls in 6,275 of 25,402 cases. A bonus of 400 is more than the rise in 20,318 cases |
| K4. A bounded replacement score for exact wins (draws at 0) meets every static part of the check | Partly confirmed | It meets "won above 0", stays far from the mate and tablebase ranges, and makes every step of the pawn raise the score. No positive won score can be below every queen ending, because the network scores some queen endings below 0, so the comparison with the scores after promotion can be reduced but never cleared |

The simplest treatment the measurements support is to stop using the network's score inside exact KPK: 0 for a draw, and for a win a fixed score that rises with the pawn's rank, 301 + 10 x (rank - 2) for the side with the pawn. It is proposed as one experiment below and was not run. The score part of the promotion case (above 900) cannot be reached by any KPK treatment. That is a question about the network's queen endings and about a threshold set on Classical's scale, and it goes to the owner.

## What the registered check asks

Step 3 of `docs/superpowers/plans/2026-12-18-empyrean-1-qualification.md` registered the KPK compatibility check as follows: every won KPK position stays above 0 for the strong side after the adjustment; the network's score of a won KPK plus 400 is compared with its score after promotion; `promotionOutOfAWonPawnEndingIsPreferredToKeepingIt` and the other `KpkSearchTest` cases hold with Empyrean I; no adjusted score comes near the mate or tablebase ranges; the accumulators are only read by `evaluate`, and a desync run repeats `accumulators.sh` on the branch.

The static parts, which this investigation can measure offline, are the first two and the range check (the tablebase and mate ranges start at 99,744). The `KpkSearchTest` cases need a search with the candidate evaluator, which is an experiment.

Classical's own design states what the bonus is bounded for. `Kpk.WIN_BONUS` is documented as "bounded from both sides: a won ending must stay above 0, and below every queen ending, otherwise the search would prefer to keep the pawn", and `KpkTest` checks two further properties for Classical: every won ending below every queen ending (`wonEndingsLieBetweenADrawAndEveryQueenEnding`) and every step of the pawn to the sixth or seventh rank raising the score (`advancingThePawnRaisesTheWonScore`). They are not registered for the network. They are reported here as the reference for what a KPK score has to do.

## Measured facts

### The network in KPK

Every legal king, white pawn and king position with either side to move was scored, 331,352 positions. Black pawns are the colour mirror, and the evaluator is colour symmetric (`NnueColorFlipSymmetryTest`). Scores are from White's view, so a positive score favours the side with the pawn.

| Positions | Count | Lowest | 1st pct | 5th pct | Median | 95th pct | Highest | At or below 0 |
|---|---|---|---|---|---|---|---|---|
| Won, pawn on rank 2 | 30,054 | -163 | 79 | 165 | 375 | 605 | 838 | 59 |
| Won, rank 3 | 28,936 | -243 | 39 | 126 | 360 | 586 | 824 | 130 |
| Won, rank 4 | 32,846 | -171 | 60 | 154 | 420 | 692 | 999 | 104 |
| Won, rank 5 | 37,728 | -51 | 114 | 208 | 505 | 804 | 1,095 | 15 |
| Won, rank 6 | 43,792 | -109 | 81 | 181 | 520 | 845 | 1,248 | 74 |
| Won, rank 7 | 49,208 | -436 | -81 | 62 | 515 | 851 | 1,298 | 1,360 |
| Won, all | 222,564 | -436 | 19 | 147 | 447 | 789 | 1,298 | 1,742 |
| Drawn, all | 108,788 | -566 | -268 | -108 | 156 | 361 | 632 | 15,036 |

- The won counts reproduce the qualification figures: 1,742 won positions at or below 0, the lowest at -436.
- Only one won position scores at or below -400: `4k3/4P3/8/5K2/8/8/8/8 w`, at -436. With the bonus it becomes the one failure at -36.
- 1,360 of the 1,742 failures have the pawn on the seventh rank.
- The network's median for won endings barely changes from rank 2 (375) to rank 7 (515), and its spread within a rank is several hundred.
- In 29,363 of 79,280 comparisons, a step of the pawn to the sixth or seventh rank does not raise the network's score.
- Drawn endings score above 0 in 93,752 of 108,788 positions, with a median of +156. Without a table the network calls most drawn pawn endings good for the pawn side.

### The network in queen endings

Every legal king, white queen and king position was scored in which the queen cannot simply be taken and the side to move has a legal move: 345,040 positions. Left out were 22,176 positions with the queen simply taken and 1,236 with mate or stalemate.

| Positions | Count | Lowest | 1st pct | 5th pct | Median | 95th pct | Highest | At or below 0 |
|---|---|---|---|---|---|---|---|---|
| All | 345,040 | -70 | 278 | 447 | 823 | 1,133 | 1,591 | 22 |
| White to move | 144,508 | 17 | 342 | 516 | 900 | 1,192 | 1,591 | 0 |
| Black to move | 200,532 | -70 | 248 | 414 | 772 | 1,055 | 1,462 | 22 |

The lowest is `k5K1/8/8/8/8/8/8/Q7 b` at -70. With Black to move, the queen endings have a median of 772 and a 5th percentile of 414.

### Promotions

These are the promotions that `KpkScale` checks: pawn on the seventh, White to move, queening square free, the new queen not simply taken, and no mate or stalemate at once. There are 25,402 of them, with 98 more left out because the promotion mates or stalemates at once.

| | Lowest | 1st pct | 5th pct | Median | 95th pct | Highest | At or below 0 |
|---|---|---|---|---|---|---|---|
| Network before (pawn on the seventh) | -296 | -109 | 18 | 562 | 896 | 1,298 | 1,055 |
| Network after (queen, Black to move) | -28 | 298 | 428 | 705 | 944 | 1,161 | 3 |
| After minus before | -782 | -348 | -218 | 165 | 613 | 979 | 6,305 |

The score after promotion is strictly lower than before it in 6,275 cases, which reproduces the qualification's inversion count for the network alone.

Queen endings after a checked promotion that score below a given value:

| Below | 0 | 100 | 200 | 300 | 350 | 400 | 500 |
|---|---|---|---|---|---|---|---|
| Count of 25,402 | 3 | 23 | 85 | 259 | 484 | 889 | 2,732 |

The three below 0 have the new queen on a8, the black king on h1 and the white king on the eighth or seventh rank: `Q4K2/8/8/8/8/8/8/7k b` at -28, `Q5K1/8/8/8/8/8/8/7k b` at -9 and `Q7/6K1/8/8/8/8/8/7k b` at -6. Each is a trivial win.

### The promotion case

`8/4P3/8/8/8/8/5k2/K7 w`, searched through UCI on the develop jar, `ucinewgame` before each search:

| Evaluator | Depth | Best move | Score | Principal variation | Static score of the last position, White's view |
|---|---|---|---|---|---|
| Classical | 1 | e7e8q | 1090 | e7e8q | Classical +1090 |
| Classical | 4 | e7e8q | 1182 | e7e8q f2g3 e8e5 g3f3 a1b2 | Classical +1182, network +1007 |
| Network | 1 | e7e8q | 677 | e7e8q | network +677 |
| Network | 2 | a1a2 | 846 | a1a2 f2g1 | (quiescence then promotes: depth 3 shows a1a2 f2g1 e7e8q, network +846) |
| Network | 4 | e7e8q | 816 | e7e8q f2g2 e8e4 g2g1 a1b2 | network +816, Classical +1242 |
| Network + 400 (bonus jar) | 1 | a1a2 | 692 | a1a2 | network +292, plus 400 from the table |
| Network + 400 (bonus jar) | 4 | e7e8q | 826 | e7e8q f2g2 e8e4 g2h2 a1b2 | network +826, Classical +1234 |

The network's score at depth 4 is the static score of a queen ending, on both jars. The qualification records give the same scores: 816 on develop and with draws only, and 826 with the bonus (`kpk-develop.jsonl`, `kpk-drawsonly.jsonl` and `kpk-bonus.jsonl` in `step1-results.zip`). The 10-point difference is a different leaf of the same queen line (`g2h2` instead of `g2g1`), not a KPK score. At depth 1 the bonus jar keeps the pawn: the king move scores 292 + 400 = 692 against 677 for the queen, which is one inversion acting on the search. The bonus jar is the final bundled jar of the integration branch (`b0591ede`, SHA-256 `a11f08269fbb22f5b8733899bc809a33d2f5f53ef1afe5e3c28cbd8d7ad6813c`), run here unchanged with the same network named in `EvalFile`.

### Candidate scores for exact wins

Draws are 0 in every candidate, as in both failed variants. All seven cases of `KpkSearchTest` that require a score of 0 pass with draws at 0 and fail on develop, where the search with the network scores them between -316 and +378. "Inversions" counts promotions after which the network's queen ending scores strictly below the candidate's score before the promotion. "Advance" counts pairs, kings fixed and both positions won, in which a step of the pawn does not raise the score. The largest absolute score of every candidate is at most 1,698, far from the tablebase and mate ranges at 99,744.

| Candidate for a won KPK (strong side's view) | Won at or below 0 | Lowest | Highest | Inversions (of 25,402) | Advance to 6th or 7th not raising (of 79,280) | Advance, all ranks (of 162,966) |
|---|---|---|---|---|---|---|
| Network alone (develop, and the draws-only variant) | 1,742 | -436 | 1,298 | 6,275 | 29,363 | 53,899 |
| Network + 400 (approved variant) | 1 | -36 | 1,698 | 20,318 | 29,363 | 53,899 |
| Network with a floor of 301 | 0 | 301 | 1,298 | 6,313 | 32,627 | 65,063 |
| Network clamped to 301 to 350 | 0 | 301 | 350 | 390 | 69,601 | 136,340 |
| Network clamped to 301 to 400 | 0 | 301 | 400 | 577 | 65,102 | 124,348 |
| Network clamped to 301 to 500 | 0 | 301 | 500 | 1,318 | 55,524 | 101,366 |
| 1 + 10 x (rank - 2), network not used | 0 | 1 | 51 | 11 | 0 | 0 |
| 1 + 50 x (rank - 2) | 0 | 1 | 251 | 144 | 0 | 0 |
| 301, flat | 0 | 301 | 301 | 263 | 79,280 | 162,966 |
| **301 + 10 x (rank - 2)** | 0 | 301 | 351 | 492 | 0 | 0 |
| 301 + 20 x (rank - 2) | 0 | 301 | 401 | 900 | 0 | 0 |
| 301 + 50 x (rank - 2) | 0 | 301 | 551 | 4,357 | 0 | 0 |

## Explanations the measurements support

**K1.** An additive correction keeps the network's error. A won position stays above 0 under a bonus B only if the network's score there is above -B. The network's lowest won score is -436, so 400 misses by 36. Any bonus large enough to cover the worst case pushes more pawn endings above the queen endings that follow (K3). The draws-only variant has no bonus at all and keeps all 1,742 failures.

**K2.** After `e7e8q` every node of the line is a queen ending, so the root score is the network's queen-ending score at the leaf. A KPK treatment changes only the alternatives at the root, such as a king move that keeps the pawn. If those were scored above the queen line, the search would keep the pawn and fail the move part of the test. If they stay below, the score is the queen line's. Either way the score part (above 900) is fixed by the network's queen endings: 816 at the depth-4 leaf, against Classical's 1,242 for the same position. The threshold was written for Classical, whose queen endings in this test score 1,090 to 1,182.

**K3.** The network does not place won pawn endings clearly below the queen endings they lead to. Its median rise at promotion is 165, its score falls at promotion in a quarter of the cases, and a fixed 400 exceeds the rise in 80 percent of them (20,318 of 25,402). The depth-1 search of the promotion case on the bonus jar shows one such inversion choosing the move.

**Why the network's levels look like this.** This is a hypothesis that the records support but this investigation did not test, because testing it needs training. `2026-12-17-first-own-network.md` records that the training data excluded mates, scores beyond 10,000 and positions whose best move promotes, and that the target was `sigmoid(score / 400)` with squared error. Won pawn endings near promotion and queen-against-king endings mostly carry mate or very large scores in such data, so they were largely absent. Where certain wins did appear, the target saturates near 1, which leaves little to separate a pawn about to queen from a queen. The blind spots above (a queen in the corner with the kings far apart scored near 0) fit that picture.

## What a function of the KPK table alone can and cannot do

| Static property | Can a score computed from the table (and the position) meet it? |
|---|---|
| Every won position above 0 | Yes. Every candidate that does not use the raw network score meets it |
| Every step of the pawn raises the won score (Classical's `KpkTest`, not registered for the network) | Yes, with a score that rises with the rank. The network alone fails 29,363 of 79,280 |
| No score near the mate or tablebase ranges | Yes, all candidates stay below 1,700 |
| No inversion against the network's own score after promotion | No. Three queen endings after promotion score at or below 0, so any positive won score inverts at least 3 of 25,402. The count can be made small (11 for 1 + 10 x (rank - 2)) |
| Every won ending below every queen ending (Classical's `KpkTest`, not registered for the network) | No. The network scores a legal queen ending at -70, and a won KPK has to be above 0 |
| Promotion case above 900 | No. It is decided by the network's queen ending after the promotion |
| Search thresholds above 300 for won endings in `KpkSearchTest` | Plausibly yes, with won scores of at least 301, but only a search can show it |

## Proposed solution

For exact KPK on the network path: 0 for a draw, and for a win the fixed score 301 + 10 x (rank - 2) for the side with the pawn (301 to 351), with the network not used in those positions.

- 301 is the smallest value above the registered "score > 300" thresholds of `KpkSearchTest`, which are not relaxed. Lower bases reduce inversions further (11 at base 1), but they would put every won pawn ending below those thresholds.
- 10 per rank is a small round step. It gives every pawn step a strict preference and keeps the top of the band low. Inversions grow with the top of the band: 263 flat at 301, 492 at a step of 10, 900 at 20 and 4,357 at 50.
- The 492 remaining inversions are queen endings that the network scores below 352. They are errors of the network in queen endings, not in KPK.
- The cost is the network's king-placement gradient inside exact wins. With a fixed score, all king moves that keep the win score the same, and progress has to come from the search seeing the next pawn push. Repetition scores 0, which is below every won score. Whether this converts in play is open and is part of the experiment.

## Proposed experiment (not run)

**E1. Bounded exact-KPK score on the network path.**

- Hypothesis: with draws at 0 and wins at 301 + 10 x (rank - 2), every part of the registered KPK compatibility check passes except the score part of the promotion case, which stays at the network's queen-ending leaf.
- Single change: in `NnueEvaluator.evaluate`, for a position that the KPK table covers, return the table's score as above instead of the network's. Classical's `Kpk.adjust` and evaluation do not change. The constants 301 and 10 are fixed here and are not adjusted after any result.
- Judged by the registered checks, unchanged:
  - the static part of the KPK compatibility check, recomputed with `KpkConflict.java` against the changed evaluator;
  - the 15 `KpkSearchTest` cases through UCI with Empyrean I (`step1.py kpk`);
  - the range check;
  - `accumulators.sh` on the changed jar, with no desync;
  - Classical's bench node count unchanged, and the mirror and colour-flip symmetry tests green.
- Expected from this investigation, as a prediction rather than a result: 0 won positions at or below 0, 492 inversions, 0 advance failures, 14 of the 15 search cases passing on move and score, and the promotion case playing `e7e8` at about 816.
- Reported, not a gate: 25 won KPK positions drawn with seed 20261218, played out as in the simple-mates check (Empyrean I at 200,000 nodes against Classical), counting wins within the rules. This answers the conversion question that the fixed score raises.
- Budget: one build and about one hour of WSL CPU. No tablebase request, no match, no native timing.
- Stop: after one run of the checks above.
- Supports the hypothesis if every registered KPK check passes except the promotion score.
- Refutes it if any of these happens: a won search case scores 300 or less or plays a wrong move, a draw case does not score 0, a desync appears, or the play-outs show that won pawn endings are not converted.
- If the play-outs fail, the next idea is the network as a bounded tie-breaker inside each rank's band. That is untested and is not proposed as an experiment.

**Owner question, not an experiment.** The score part of `promotionOutOfAWonPawnEndingIsPreferredToKeepingIt` (above 900) is a constant set on Classical's scale and is decided by the network's queen endings, not by KPK. It can pass only if the network's queen endings score higher at that leaf, which belongs to the investigation of bare-king endings, or if the owner changes the criterion. That is a strategic change of the acceptance criteria that the owner reserved, and nothing here proposes it.

## Open

- Whether a fixed won score converts won pawn endings in play is not known (E1).
- The network's weak queen endings (median 772 with Black to move, some near or below 0 with the queen in a corner and the kings far apart) are outside KPK. They limit the promotion case and the inversion count, and belong to the bare-king investigation.
- The cause of the network's levels (training filter and target saturation) is a hypothesis. Testing it needs training, which is out of scope.

## Reproduction

From the data folder, with the develop jar and the network named above:

```
java -cp develop.jar KpkConflict.java empyrean-1.nnue > kpk-conflict-develop.txt
python promotion_case.py develop.jar empyrean-1.nnue promotion-case.json
python promotion_case.py bonus.jar empyrean-1.nnue promotion-case-bonus.json   # the bonus jar named above
java -cp develop.jar LeafScores.java empyrean-1.nnue "8/8/8/8/4Q3/8/1K6/6k1 b - - 4 3" "8/8/8/4Q3/8/5k2/1K6/8 b - - 4 3"
```

`KpkConflict.java` runs in about 6 seconds and about 1 GB of memory. `promotion_case.py` needs python-chess and Java 21 with the vector module. The files' checksums are in `SHA256SUMS`.
