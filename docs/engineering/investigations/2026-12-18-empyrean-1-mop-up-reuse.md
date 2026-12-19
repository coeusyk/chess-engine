# Empyrean I: can Classical's mop-up knowledge be reused with the network?

Date: 2026-12-18. Investigation 2 of `docs/superpowers/plans/2026-12-18-empyrean-1-reliability-investigations.md`, which fixed its hypotheses, allowed work, budget and stop condition before any result existed. Nothing here changes engine behaviour: every measurement is a static evaluation through the unchanged develop jar (`bfc08c9b`, jar SHA-256 `42a1291a7db93d5fa483fb8bf7c2b0ef936bd9f5a0bc1c41713a31023f893eb2`) with Empyrean I (SHA-256 `490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748`), or a reading of the games recorded by the qualification (`2026-12-18-empyrean-1-qualification-data/`). No experiment was run. No tablebase request was made: the answers cached by the endgame assessment covered every position needed. CPU used: a few minutes.

## Summary

The network's own score does not lead the attacker towards the edge in bare-king endings. With king and queen or two bishops against a king, it falls as the defending king is driven to the edge or a corner. With rook, or bishop and knight, it is flat. With bishop and knight it prefers the wrong corner. That matches how the simple mates failed: every failed game ended by the fifty-move rule, with the defending king mostly in the middle of the board. Classical's mop-up term, added to the network's score unchanged, is too small to reverse that gradient in the queen and two-bishop endings, and it knows nothing about the bishop's corner. Reusing the term unchanged is therefore not a fix, and this is shown offline without running it. Classical's whole evaluation does lead the attacker in these endings. The smallest justified experiment is to use Classical's score in place of the network's in won, pawnless bare-king endings (E1 below). That change cannot, on its own, recover enough wins to pass the registered endgame rule, because two of the four lost wins are not bare-king endings.

## Classical's mop-up term

`MopUp.evaluate` (`engine-core/.../eval/MopUp.java`) is added to Classical's endgame score before the phase interpolation (`Evaluator.java:263`).

- **When it applies:** phase at most 8 (out of 24), the side ahead leads by at least 400 in endgame material, and the side ahead has a piece other than pawns. It is not limited to a bare king. It applies with king and queen against king and pawn, and with king and queen against king and rook. With king and pawn against king and rook it applies for the side with the rook, because the side is chosen by material, not by the outcome.
- **What it adds:** 10 cp for each step of the losing king's Manhattan distance from the centre (0 in the centre, 6 in a corner), plus 4 cp for each step that the kings are closer than 14 Manhattan steps. The raw term is at most 112 cp. It enters Classical's score with the endgame weight (24 - phase) / 24, which is 20/24 with a queen and 22/24 with a rook, two bishops, or bishop and knight. In the samples below the weighted term averaged 53 to 59 cp and never exceeded 99 cp.
- **What it does not know:** which corner a bishop and knight can mate in. It pushes the losing king to any edge or corner.
- **The network path bypasses it.** On develop, `NnueEvaluator.evaluate` returns only the network's output.

## Measurements

### Static scores against the defending king's position

Each ending has 2,000 legal positions drawn with seed 20261219 under the rules of the qualification's simple mates (`positions.py`): White, the attacker, to move, two bishops on opposite colours, and no piece that Black could capture at once. Scores are from White's point of view. "Centre distance" is the term's own table (0 in the centre, 6 in a corner). Classical without mop-up is Classical's score minus the weighted term. Net plus mop-up is the network's score with the weighted term added unchanged, an offline candidate and not a change to the engine.

| Ending | Score | Mean | Spearman rho with centre distance | Slope, cp per step | Centre distance 0 | Centre distance 6 |
|---|---|---|---|---|---|---|
| KQK | network | 886 | -0.317 | -40.9 | 983 | 711 |
| KQK | network plus mop-up | 940 | -0.270 | -34.3 | 1015 | 784 |
| KQK | Classical | 1230 | +0.572 | +21.1 | 1178 | 1312 |
| KQK | Classical without mop-up | 1176 | +0.440 | +14.5 | 1146 | 1239 |
| KRK | network | 590 | -0.059 | -4.1 | 582 | 524 |
| KRK | network plus mop-up | 649 | +0.063 | +3.3 | 617 | 604 |
| KRK | Classical | 682 | +0.705 | +22.8 | 621 | 762 |
| KBBK | network | 706 | -0.273 | -20.7 | 714 | 566 |
| KBBK | network plus mop-up | 765 | -0.170 | -13.1 | 748 | 645 |
| KBBK | Classical | 815 | +0.705 | +24.4 | 751 | 893 |
| KBNK | network | 371 | -0.046 | -3.0 | 354 | 347 |
| KBNK | network plus mop-up | 430 | +0.064 | +4.3 | 389 | 425 |
| KBNK | Classical | 730 | +0.664 | +26.1 | 655 | 819 |

In every ending the network's lowest mean is with the defending king in a corner (centre distance 6). Classical's score rises towards the edge even without the mop-up term, through its other endgame terms.

Bishop and knight, by the king's distance in king steps to the nearest corner of the bishop's colour (the corner where mate is possible) and to the nearest other corner:

| Defending king | n | Network | Network plus mop-up | Classical |
|---|---|---|---|---|
| In the right corner | 68 | 286 | 364 | 817 |
| In the wrong corner | 93 | 391 | 470 | 821 |
| On the edge, at most 2 steps from the right corner | 234 | 321 | 394 | 789 |
| On the edge, at most 2 steps from the wrong corner | 211 | 392 | 467 | 794 |

The network scores the wrong corner about 105 cp higher than the right one with the king in the corner itself, and about 70 cp higher near the corners. Classical scores both corners alike, because its term has no notion of the bishop's colour.

The distance between the kings matters little to any of the scores: Spearman rho between -0.064 and -0.129 for the network (a weak preference for close kings, 4.8 to 6.7 cp per Manhattan step), and between -0.092 and +0.071 for Classical with or without the term.

The network also scores these won endings lower than Classical does, on average by 344 cp in KQK, 92 in KRK, 109 in KBBK and 359 in KBNK. Its spread is wider (standard deviation 97 to 207 cp, against 52 to 62 for Classical), and its lowest KQK score in the sample is +136. The full tables, by every value of each distance, are in `gradient.json` and `analyse.out`.

### The simple-mates games

Read from `simple-develop-rules.jsonl` (the rules run of the qualification: 25 positions per ending, attacker at 200,000 nodes a move, Classical defending), with `games.py`.

| Ending | Attacker | Mates | Other results | Defending king on the edge, share of plies | Median attacker moves to mate |
|---|---|---|---|---|---|
| KQK | Classical | 25 | | 0.325 | 6 |
| KQK | Empyrean I | 24 | 1 fifty-move rule | 0.185 | 10 |
| KRK | Classical | 25 | | 0.312 | 10 |
| KRK | Empyrean I | 25 | | 0.115 | 20 |
| KBBK | Classical | 25 | | 0.335 | 15 |
| KBBK | Empyrean I | 13 | 12 fifty-move rule | 0.103 | 23 |
| KBNK | Classical | 17 | 8 fifty-move rule | 0.450 | 22 |
| KBNK | Empyrean I | 0 | 25 fifty-move rule | 0.068 | |

"On the edge" means a centre distance of 5 or 6. Every failed game, for either evaluator, ended by the fifty-move rule, and none reached a third repetition: the attacker avoided repeating positions but made no progress. In bishop and knight, the defending king spent 0.6 percent of the network's plies within one step of the right corner and 10.2 percent within one step of the wrong one. Classical's failures share part of this: 6 of its 8 failed bishop-and-knight games ended within one step of the wrong corner, and none near the right one.

### The four wins the network did not keep

Read from the endgame assessment's records and its cached tablebase answers (`lost_wins.py`). The mop-up column is Classical's activation condition applied to each position of the game, whichever evaluator played it. Distance to zeroing (DTZ) is from the attacker's side, at the plies where the cache holds an answer.

| Position | Material | Evaluator | Plies | Result | Mop-up condition met | DTZ first, last, lowest |
|---|---|---|---|---|---|---|
| `mate-knbk` | KBN vs K | Classical | 57 | cursed win | every ply | 57, 46, 38 |
| `mate-knbk` | KBN vs K | Empyrean I | 63 | cursed win | every ply | 57, 40, 38 |
| `mate-kbbk` | KBB vs K | Classical | 45 | win | every ply | 33, 2, 2 |
| `mate-kbbk` | KBB vs K | Empyrean I | 79 | cursed win | every ply | 33, 22, 22 |
| `queen-knight-pawn` | KQ vs KP | Classical | 43 | win | every ply | 23, 2, 2 |
| `queen-knight-pawn` | KQ vs KP | Empyrean I | 85 | cursed win | every ply | 23, 27, 13 |
| `imbalance-saavedra` | KP vs KR, then KQ vs KR from ply 7 | Classical | 63 | win (won the rook at ply 51) | every ply | 1, 2, 1 |
| `imbalance-saavedra` | KP vs KR, then KQ vs KR from ply 7 | Empyrean I | 73 | cursed win | every ply | 1, 36, 1 |

In `mate-knbk` the network's game ended with the defending king one step from the wrong corner and six from the right one. Classical also lost this position, which starts 57 plies from mate, the same way. In `mate-kbbk` the defending king never reached the edge in the network's game. In `queen-knight-pawn` the network came within 13 plies of zeroing at one point and then drifted back to 27.

## Verdicts on the hypotheses

- **M1, no gradient towards the mating corner or edge: confirmed, and the gradient is worse than absent.** The network's score falls as the defending king approaches the edge in KQK (-40.9 cp per step) and KBBK (-20.7), is flat in KRK and KBNK, and prefers the wrong corner in KBNK by about 70 cp. The recorded games show the consequence: the defending king stayed off the edge and the fifty-move rule ended every failure.
- **M2, enough guidance in KQK and KRK: refuted as an explanation.** The network's static score gives no guidance there either (falling in KQK, flat in KRK). The mates were found anyway, which is consistent with mates short enough for a 200,000-node search to see, and the network needed about twice as many moves as Classical (median 10 against 6 in KQK, 20 against 10 in KRK).
- **M3, two of the four lost wins are not mop-up positions: refuted as worded.** All four games meet Classical's mop-up condition at every ply. Only `mate-knbk` and `mate-kbbk` are bare-king endings. `queen-knight-pawn` (KQ vs KP) and `imbalance-saavedra` (KQ vs KR after the promotion) are inside Classical's condition but outside any reuse restricted to a bare king. Whether the mop-up term is what let Classical win them is not established by these records, since Classical's whole evaluation differs from the network's. `mate-knbk` was lost by both evaluators.
- **M4, compatibility of adding the term on the network path, from the code:**
  - *Accumulator contract:* the term reads only the board's bitboards and king squares. It needs no accumulator and leaves `reset`, `onMake` and `onUnmake` untouched.
  - *Network checks:* on develop `NnueOracle` compares `NnueEvaluator.evaluate` with the float32 network. A term added inside `evaluate` would need the split between the network's raw score and the final score that the integration branch introduced for KPK (`networkScore`), so that parity and the oracle keep testing the network alone.
  - *Mirror symmetry:* the centre table is symmetric under both mirrors, the king distance is symmetric, and the sign follows the side ahead. The term keeps colour-flip and left-right symmetry.
  - *Mate range:* the term is bounded by 112 cp, far from the mate and tablebase ranges (`TB_WIN_SCORE` is `MATE_SCORE - 2 * MAX_PLY`).
  - *Transposition table and caches:* the table stores search scores and moves, not static evaluations, and the term is a function of the position alone, so stored scores stay consistent. The correction history keys static evaluations by pawn structure, so every pawnless ending shares one entry per side. That holds today for both evaluators, and the term does not change it.
  - *KPK:* the term needs a piece other than a pawn on the side ahead, so it never applies in king and pawn against king. It does change the scores of the queen endings after a promotion, which the KPK investigation uses as its upper bound. Any change here moves that bound.
  - *Scale:* this is not a unit problem. In bare-king endings the network's scores are lower than Classical's, not higher, and the term's own slope (about 7 cp per step of centre distance in these samples) is smaller than the network's opposite slope in KQK (-41) and KBBK (-21). Added unchanged, the term leaves the slope negative in both, makes it barely positive in KRK (+3.3) and KBNK (+4.3), and keeps the wrong-corner preference in KBNK.

## What is explained, and what stays open

Supported by the measurements: the network's static score in bare-king endings gives the search no reason to drive the defending king to the edge, and in KQK and KBBK it gives a reason not to. The failures in the simple mates and in `mate-kbbk` follow from that. Classical's unchanged mop-up term is too weak to reverse it.

Open, not tested here:
- Why the network scores a cornered king lower. One possibility is that the training positions near a mate were filtered out or carried mate scores, so cornered kings are rare or unusual in the data. Another is a learned association with stalemate. Neither was examined.
- The network's gradient in KQ vs KR and KQ vs KP, where two of the lost wins were played. Only the four bare-king endings were sampled.
- Static means over random placements are not search trajectories. The binned means are robust (100 or more positions per bin), but how a search weighs a mean difference of 40 to 70 cp against the noise of single positions is measured only by playing.

## Proposed experiments (not run)

Both need the owner's approval. Neither changes Classical, the network, the registered rules, or any search setting.

**E1. Classical's score in won, pawnless bare-king endings.**
- *Hypothesis:* the simple-mate and `mate-kbbk` failures come from the network's edge gradient (M1), so Classical's evaluation, which guides the same search to 25 of 25 in KQK, KRK and KBBK, recovers them.
- *Single change:* in `NnueEvaluator.evaluate`, after the split into a raw network score, return Classical's score when there are no pawns, one side has only its king, and the other side has a queen, a rook, two bishops on opposite colours, or a bishop and a knight. All other positions keep the network's score. The parity, oracle and accumulator checks test the raw network score.
- *Known costs, to be reported, not tuned:* scores jump where a game enters such an ending. Classical's averages are higher than the network's by 92 to 359 cp, so the side ahead would prefer to simplify into them. Inside these endings the network path would play exactly as Classical does, so the simple mates would measure Classical's knowledge almost by construction, and that result says little on its own. The endgame assessment is the informative check.
- *Checks, unchanged from the qualification plan:* the simple-mates rule, the endgame assessment rule (no verified win or draw lost on the first move, no more than one win and one draw fewer than Classical), and the step 1 tactical and four-thread checks to confirm nothing else moved, plus parity and the accumulator run on the raw network score.
- *Expected from this investigation:* the simple mates pass. The endgame assessment probably still fails, because only `mate-kbbk` is inside the change, giving at most 6 wins against Classical's 8 with 7 required. It passes only if the higher bare-king scores also help the KQ vs KR or KQ vs KP conversions, through searches that reach a bare king.
- *Budget:* one build, one simple-mates run (about 20 minutes), one endgame assessment run (about 27 minutes, at most 600 tablebase requests), and the step 1 tactical run within its 90-minute limit.
- *Stop:* one run of each. The condition is fixed above and is not adjusted after a result.
- *Support or refutation:* support if the simple mates pass and `mate-kbbk` is won. Refutation if bare-king mates still fail with Classical's score in place, which would point at the search rather than the evaluation.

**E2. Classical's mop-up term, unchanged, under Classical's own condition, outside bare-king endings.**
- *Hypothesis:* in KQ vs KR and KQ vs KP, where `queen-knight-pawn` and `imbalance-saavedra` were lost, Classical's term adds the guidance the network lacks.
- *Precondition, offline:* this investigation shows the unchanged term cannot fix bare-king endings, so E2 is worth running only if an offline sample of 2,000 positions each of KQ vs KR and KQ vs KP, like the one above, shows that the term turns the network's edge gradient positive there. If it does not, E2 is dropped without a run.
- *Single change:* in `NnueEvaluator.evaluate`, after the same split, add `MopUp.evaluate` with Classical's weight wherever its condition holds and E1 does not apply. Tested alone first, not together with E1.
- *Checks and budget:* the endgame assessment rule and the step 1 tactical and four-thread checks as above. One build and one run of each.
- *Stop:* one run. The term is not scaled after a result: scaling it would be tuning and needs its own decision.
- *Support or refutation:* support if `queen-knight-pawn` or `imbalance-saavedra` is won. Refutation if both are still lost.

**Order with the KPK work.** Both experiments change the scores of the queen endings that follow a promotion, which the KPK investigation uses as its bound. Whichever is approved first fixes the baseline for the other, and neither is judged on the other's baseline.

## Records

`2026-12-18-empyrean-1-mop-up-reuse-data/`:

| File | Contents |
|---|---|
| `positions.py` | draws the 8,000 positions (seed 20261219) |
| `EndingScores.java` | static scores through the jar: network, Classical, mop-up raw and weighted, from White's point of view |
| `analyse.py`, `gradient.json`, `analyse.out` | the gradient tables, including the offline network-plus-mop-up candidate |
| `games.py`, `games.json` | the simple-mates games and the four lost wins, defending king's position |
| `lost_wins.py`, `lost-wins.json` | the lost wins ply by ply: mop-up condition, scores, cached tablebase answers |
| `scores.zip` | `positions.tsv`, `scores.tsv`, `lost-wins-plies.tsv`, `lost-wins-scores.tsv` |
| `SHA256SUMS` | checksums of the above |

Reproduction, from a folder holding these files, `simple-develop-rules.jsonl` from `step1-results.zip` and the `endgame/` folder from `endgame-results.zip` (both in `2026-12-18-empyrean-1-qualification-data/`):

```
python positions.py
java --add-modules jdk.incubator.vector -cp DEVELOP.jar EndingScores.java empyrean-1.nnue positions.tsv > scores.tsv
python analyse.py
python games.py
python lost_wins.py fens
java --add-modules jdk.incubator.vector -cp DEVELOP.jar EndingScores.java empyrean-1.nnue lost-wins-plies.tsv > lost-wins-scores.tsv
python lost_wins.py report
```

Python is 3.12 with python-chess. `DEVELOP.jar` is the develop jar named above.
