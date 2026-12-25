# Correction history: saturation, repair candidates and the pawn index

Run on the night of 2026-12-25 to 26 on develop `722c336a`, with Classical and Empyrean I. Plans, scripts, position lists and result tables are in [2026-12-26-correction-history-saturation-data](2026-12-26-correction-history-saturation-data/), and `python3 check.py` in that folder recomputes the main numbers.

## Findings

- About half of all reads return an entry at the cap of 32 cp.
- No repair is chosen. No change of indexing, decay, signal filter or score range met the rule fixed beforehand, and the present table predicts a deeper search better than no correction.
- Whether the pawn index carries information is undecided. The present table did not beat either control on the registered measure, and a benefit of 0.5 cp over reading a random key could not be excluded.
- Nothing in the engine changes. Direction 2 of [search development](../search-development.md) stays as written, and no match is proposed.

None of this measures playing strength.

## The table

`[2][4096]`, indexed by side to move and a hash of the pawn squares without their colour. An update adds `(score - raw value) * min(256, depth * 16)` in units of 1/256 cp and clamps at 32 cp. It never decays, and it runs for any bound, best move and score, outside check and singular verification. Each `go` starts with an empty table. The corrected value feeds `improving`, reverse futility pruning (which also returns it as a score), razoring, the null move gate and futility pruning. Quiescence uses the raw value.

## Method

Each position was searched for 200,000 nodes by a jar with a measurement patch that logged every read and every score that could update the table. A replay rebuilt the table offline, reproduced every logged correction of the present rule, and computed the variants from the same log. Two trees were logged per evaluator, one with the table and one with `-Dvex.off=corr_hist`.

The target is an independent judge. Up to 30 reads per position were searched again from their FEN for 30,000 nodes with correction history off. The main measure, M1, is the absolute difference between the judge score and the raw value plus the variant's correction, averaged per position and then over positions. Intervals are 95 percent bootstrap intervals over positions.

Both plans were written before their results existed. SHA-256 of `plan.md`: `23c991390bed1a024896cdd651938d284ba2ee356389e98c1e9b840ef99ea98e`. SHA-256 of `followup/plan2.md`: `4196ae540a0831881106abcbbee1aef46f00d52262a2cd94d6a5f97d48610945`. The first plan has one amendment, made before any result: `data/wdl-selfplay.epd` has a [known defect in rank 1](2026-12-03-wdl-selfplay-epd-malformed-fen.md), and its documented repair is applied when positions are sampled.

## Saturation

First study, 128 positions, tree with the table, 9.4 million reads with Classical and 10.3 million with Empyrean I.

| | Classical | Empyrean I |
|---|---|---|
| Reads at the cap | 53.3 % | 48.8 % |
| Reads at the cap of an entry that was at the opposite cap earlier in the search | 23.9 % | 27.9 % |
| Reads of a key never written | 12.6 % | 12.7 % |
| Entries reaching the cap that do so with their first update | 34.3 % | 26.2 % |
| Updates from a bound that says nothing about the direction of the error | 47.9 % | 52.2 % |
| Updates with a capture or promotion as best move (exact or lower bound) | 30.2 % | 26.3 % |
| Updates from a mate-range score | 0.3 % | 0.3 % |
| Reads of an entry last written for other pawn squares | 3.8 % | 3.8 % |
| Reads of an entry last written for the same squares with other colours | 1.6 % | 1.8 % |

## Repair candidates

74 held out positions (of 80, the other six have no sampled read with a usable judge score), tree with the table. M1 of the variant minus M1 of the present table in cp, negative is better.

| Variant | Classical | Empyrean I |
|---|---|---|
| no correction | +8.24 [+6.47, +10.03] | +6.21 [+4.40, +7.95] |
| colour in the pawn key | -0.07 [-0.32, +0.18] | +0.05 [-0.23, +0.32] |
| no updates from mate scores | +0.04 [-0.12, +0.23] | +0.07 [-0.08, +0.25] |
| decay, N = 1024, chosen on 48 fit positions | -0.00 [-0.08, +0.07] | -0.02 [-0.12, +0.08] |
| only bounds that give a direction | +0.48 [-1.43, +2.70] | -1.39 [-3.36, +0.66] |
| only quiet best moves | +4.78 [+3.49, +6.05] | +3.51 [+2.30, +4.68] |
| bounds, quiet moves and no mates together | +7.01 [+4.59, +9.53] | +6.10 [+3.86, +8.24] |
| the same with decay | +6.84 [+4.46, +9.27] | +5.96 [+3.75, +8.12] |
| constant +32 cp (control) | -0.67 [-2.89, +1.76] | -2.58 [-4.99, -0.08] |

No candidate qualifies, and the verdict of the rule is that the saturation is benign. Two variants were declared explanatory beforehand and are not candidates: a cap of 16 cp predicts worse (+3.56 and +2.63) and a cap of 64 cp better (-3.85 and -3.14).

The constant was fitted on the fit positions as the median residual and hit the limit of 32 cp. The rule had no constant check in its "benign" branch and was not changed after the results.

In the search, the correction adds 51 reverse futility cuts per 1,000 reads outside check and singular verification with Classical and 33 with Empyrean I, and the judge agrees with 96 and 92 percent of them. It removes 7 and 9 per 1,000, and by the judge 95 and 97 percent of the removed cuts were right.

## Does the pawn index carry information?

The constant control does not answer this, because the constant was fitted to a judge that sits well above the raw value: by 218 cp on average with Classical and 178 cp with Empyrean I in the follow-up. The follow-up used 640 fresh positions and two controls with the present update rule. "One entry per side" drops the index. "Random other key" reads the present table at another written key of the same side.

The registered measure is M1 on the reads whose judge score is within 200 cp of the raw value, because a static correction cannot repair a hanging piece. This subset is selected with the judge, so it cannot be formed in play, and it removes most of the reads on which any positive offset gains.

M1 in cp on the tree with the table, lower is better:

| | Classical, within 200 | Empyrean I, within 200 | Classical, all reads | Empyrean I, all reads |
|---|---|---|---|---|
| no correction | 71.26 | 77.92 | 323.40 | 340.10 |
| present table | 69.35 | 76.53 | 315.32 | 333.97 |
| one entry per side | 68.72 | 76.72 | 313.87 | 333.47 |
| random other key | 69.51 | 76.98 | 316.92 | 335.48 |
| constant +32 cp | 70.79 | 77.95 | 313.52 | 332.48 |

Present table minus control, within 200 cp:

| Control | Classical | Empyrean I |
|---|---|---|
| one entry per side | +0.63 [+0.24, +1.01] | -0.19 [-0.67, +0.30] |
| random other key | -0.16 [-0.77, +0.43] | -0.45 [-1.09, +0.20] |

The rule counted the index as information if the present table beat both controls by 0.5 cp with both evaluators, and as none if all four intervals excluded such a benefit. Neither holds, so the result is undecided.

Over all reads, which does not enter the rule, the right key is better than a random key by 1.60 and 1.51 cp, and a single entry per side is better than the pawn index by 1.44 and 0.50 cp. One reading fits both and was not tested: the table mostly carries what the search found recently, and the newest updates of the whole tree serve that at least as well as the updates for the same pawn squares.

The capped entries are mostly positive:

| Reads, follow-up | Classical: at the cap, of those at +32 | Empyrean I: at the cap, of those at +32 |
|---|---|---|
| all | 52.8 %, 89.0 % | 49.2 %, 78.6 % |
| White to move | 54.7 %, 90.3 % | 50.3 %, 81.3 % |
| Black to move | 51.1 %, 87.8 % | 48.2 %, 76.0 % |
| opening positions | 39.2 %, 93.7 % | 28.4 %, 73.9 % |
| middlegame positions | 62.0 %, 95.4 % | 55.8 %, 91.1 % |
| endgame positions | 55.6 %, 82.1 % | 58.6 %, 72.6 % |
| tactical positions | 64.9 %, 58.4 % | 67.7 %, 42.0 % |

## Limits

- No games were played. A smaller prediction error against a 30,000 node search of this same engine does not establish Elo, and the judge shares the engine's blind spots.
- A replay cannot show the tree that a variant would search.
- One thread, fixed node budgets, WSL2, no timing.
- The tactical positions of the follow-up are all mate problems. Mate scores are dropped from the judge.
- The follow-up script was changed after its plan to map the logs into memory and to export the first study's tables. No measure or rule changed.

## What follows

No engine change. Direction 2 stays as written: the on against off question comes first, and a repair needs new evidence. The follow-up plan attached a proposed match only to the verdict "no information", so none is written here.

## Data

| File | Content |
|---|---|
| `plan.md`, `followup/plan2.md` | the two plans with their rules, as written |
| `positions.tsv`, `followup/positions.tsv` | the 128 and the 640 positions |
| `probe.patch` | the measurement patch against `722c336a`, not to be merged |
| `run.sh` | log and judge runs, the same script for both studies |
| `replay.py`, `followup/controls.py` | replay, variants and controls |
| `study1-positions.tsv`, `study1-table.tsv`, `study1-decisions.tsv` | per position error sums, table counts and judged decisions of the first study |
| `study2-positions.tsv`, `study2-table.tsv` | the same for the follow-up |
| `check.py` | recomputes the numbers from the tables and applies both rules |
| `SHA256SUMS` | checksums of the above |

The raw logs, about 4 GB, are not committed. The plans name the folder outside the repository where the runs happened. To run again, apply `probe.patch` to `722c336a`, build the UCI jar, and start `run.sh` from the repository root with `run.sh` and the position list together in a scratch folder.
