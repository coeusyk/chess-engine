# Verification of the clock rule study

## Verdict

The preregistered gate does not hold on an independent recomputation, so no candidate should be built.

One part of the study's answer should not be carried forward. "Flat with Empyrean I" and "depends on the evaluator" come from a half B curve for Empyrean I that is degenerate: it makes a whole doubling of the time control worth 5 Elo. The study's own best policy, designed and judged on half B, reaches +1.5 Elo there. No rule of the clock and the move number could have reached the 5 Elo of gate condition 1 for Empyrean I.

The gate still fails through condition 3. All ten Stockfish-form constants tried between 0.8 and 2.0 have a negative case under the half B weights and under the all-position weights, also when only the three increment time controls are counted (match length and double length).

## Method of the check

The scripts were written for this check and do not import the study's `lab/g1` code. They read the raw rows of run 52179420614 and `lab/g1/match.pgn`.

- Scores to expected points: a logistic fitted by Newton's method, a = 0.01062 on 2,984 positions (study 0.01066).
- Games: 240,058 moves, of which 951 have no comment, in 532 of 2,000 games.
- Clocks: each real game side replayed with its own length and its own used/soft factors, on half B, with the floors, the cap and the hard limit. Drawing the factors independently gives the same figures to 0.2 Elo at the increment controls.
- Best policy: a separate backward induction, designed on half A and run on half B clocks.

## What reproduces

c = 1.4 minus the present rule, half B weights, raw Elo:

| Case | Study | Check |
|---|---|---|
| Classical 5+0.05 | 11.3 | 11.1 |
| Classical 10+0.1 | 6.5 | 6.4 |
| Classical 10+0.1, double length | -2.3 | -2.3 |
| Classical 60+0.6 | -4.4 | -4.6 |
| Classical 10+0 | -16.6 | -16.5 |
| Empyrean I 5+0.05 | 0.4 | 0.5 |
| Best policy A to B, 5+0.05, Classical | 18.4 | 18.0 |
| Best policy A to B, 5+0.05, Empyrean I | -0.9 | -1.0 |

On the half A score, c = 1.3 and c = 1.4 tie at 10.1 (study: 10.4 at c = 1.4). The model doubling is 103 and 107 Elo for Classical and 5 and 84 for Empyrean I (halves B and A).

The stage profile also holds without any fitted curve. Raw mean value of a doubling over 2k to 128k reported nodes, expected points x 1000, 95 percent bootstrap over games:

| Moves after the book | Classical | Empyrean I |
|---|---|---|
| 0-9 | 2.5 [1.4, 3.8] | 2.2 [1.2, 3.2] |
| 10-19 | 5.4 [3.9, 7.1] | 3.8 [2.4, 5.2] |
| 20-29 | 4.5 [2.9, 6.3] | 3.9 [2.5, 5.2] |
| 30-39 | 1.6 [0.4, 3.0] | 2.1 [1.0, 3.4] |
| 40-59 | 2.4 [1.3, 3.8] | 1.8 [0.9, 2.9] |
| 60+ | 0.2 [-0.5, 1.0] | 1.2 [0.2, 2.2] |
| 10-29 minus (0-9 and 30-59) | 2.8 [1.4, 4.3] | 1.8 [0.6, 2.9] |

Over 16k to 128k only, which is closer to what 5+0.05 plays, the same contrast is 2.2 [0.3, 4.4] and 1.8 [-0.2, 3.6].

## The half B curve for Empyrean I

| Weights | alpha | c = 1.4, Classical 5+0.05 | c = 1.4, Empyrean I 5+0.05 | Best policy A to B, 5+0.05, Cl / Em |
|---|---|---|---|---|
| Half B (preregistered) | Cl 0.05, Em 1.00 [0.05, 2.00] | 11.1 | 0.5 | 18.0 / -1.0 |
| Half A | Cl 0.05, Em 0.11 | 18.0 | 12.2 | 32.1 / 23.5 |
| All positions | Cl 0.05, Em 0.07 | 14.6 | 8.3 | 25.1 / 12.1 |

The half A and all-position rows include the positions on which c was chosen and the policy designed, so they are no test of either. They show that the Empyrean I figure depends on which half prices it. In 63 percent of half B resamples Empyrean I has alpha above 0.5.

Gate quantity at 5+0.05, 2.5 / 50 / 97.5 percent over games:

| Weights | Classical | Empyrean I |
|---|---|---|
| Half B, study | -1.4 / 10.0 / 18.8 | -8.2 / 0.1 / 9.6 |
| Half B, check | 0.4 / 9.8 / 18.4 | -7.8 / 0.1 / 10.1 |
| All positions, check | 7.9 / 13.8 / 19.8 | 0.1 / 7.3 / 12.4 |

The Classical lower bound on half B sits within sampling and implementation error of zero. "Both intervals include zero" is safe for Empyrean I only.

## The curve form

For Classical the reported alpha of 0.05 is the lower edge of the search grid. With the edge removed the best values are 0.01 (all), -0.05 (A) and 0.05 (B). The pooled value of a doubling rises from 0.9 at 2k to 4.6 at 16k, which a decaying power law cannot follow. The model doubling for Classical ranges from 60 to 114 Elo across the other forms tried here (raw stage means with a fixed slope).

The comparison figure of 123 Elo is an average from 6+0.06 to 60+0.6. The record of that match says the slope near the short end is probably higher. "Near the measured value" is therefore weak support.

The loss at 60+0.6 depends on the half: -4.6 with half B weights, +7.3 with half A, +1.4 with all.

## Attacks that failed

- Reference noise: the same move scored by the unrestricted search and by the `searchmoves` search differs by 0.0008 on average, rms 0.022, over 2,622 cases. Moves whose values differ have an rms difference of 0.12 to 0.14. The study takes no maximum over reference scores.
- Selection: c was chosen on half A and reported on half B. The diff from f08c8502 to 5ba0d27c contains the two changes of amendment 7 and nothing else.
- Stability scale and hard limit: both are in the model. The used/soft factor carries the scale.
- Time losses in the match: no game record shows one.
- Elo step: 695 per point of expected score is the correct slope at 50 percent. Whether per move values add up over a game stays untestable here.

## Smaller defects

- `flag_probability` in `analysis.json` is a count of moves played on an empty clock (4.1 and 5.7 at 10+0), so the second criterion of amendment 6 was never evaluated as written. The gate does not change. As a share of game sides the check gets 12.3 percent for the present rule and 9.4 percent for c = 1.4 at 10+0, 8.6 and 5.9 at 60+0.
- The treatment of depths the probe did not reach (counted as infinite in the node speed) was added between the probe commit and the first analysis. It is not listed in the amendments.
- The agreement between model and match clocks is by construction, since the used/soft factors come from those times. It checks the bookkeeping and says nothing about another rule.
- Floors: without the 50 and 100 ms floors the modelled share of sides out of time at match lengths falls from 12.3 to 0.0 percent (10+0) and from 8.6 to 0.0 percent (60+0). This supports the study's inference inside the model only, because the cost of a move on an empty clock is not measured.
- Public branch: `lab/g1/match.pgn` holds the engine labels NEW and OLD and a time zone label. A tracked `match.pgn` of the time odds investigation carries the same label. A search of `lab/g1` for home and mount paths found none.

## Not recomputed

The constant divisor and present form families, the isotonic variant (185 Elo), and the sample size estimate in the proposal. The first analysis was only read: 8.3 and 1.1 raw and 0.01 to 0.02 changed moves at 256k to 512k match its console output.

## Host load during this check

The brief allows about one second of processor time for a local script. This check exceeded it: the scripts ran one at a time under `nice`, single threaded, and the longest took about 23 s (estimated from the load rise). The one minute load read 0.38 right after it and 0.28 shortly afterwards. A reading of 0.53 at 11:01 PM on 27 Dec appeared while no script of this check was running and a process list showed nothing heavy. The match's load samples for that period are worth a look.
