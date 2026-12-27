# Correction history: saturation, repair candidates and the pawn index

Run on the night of 2026-12-25 to 26 on develop `722c336a`, with Classical and Empyrean I. Plans, scripts, position lists and result tables are in [2026-12-26-correction-history-saturation-data](2026-12-26-correction-history-saturation-data/), and `python3 check.py` in that folder recomputes the main numbers.

## Findings

- About half of all reads return an entry at the cap of 32 cp.
- No repair is chosen. No change of pawn-key colouring, decay or signal filter met the rule fixed beforehand, and the present table predicts a 30,000 node search by the same engine, with correction history off, better than no correction.
- Whether the pawn index carries information is undecided. The present table did not beat either control on the registered measure, and a benefit of 0.5 cp over reading a random key could not be excluded. The controls serve corrections of different size, so this comparison is partly one of magnitude.
- Nothing in the engine changes. Direction 2 of [search development](../search-development.md) stays as written, and no match is proposed.

None of this measures playing strength.

## The table

`[2][4096]`, indexed by side to move and a hash of the pawn squares without their colour. An update adds `(score - raw value) * min(256, depth * 16)` in units of 1/256 cp and clamps at 32 cp. It never decays, and it runs for any bound, best move and score, outside check and singular verification. Each `go` starts with an empty table. The corrected value feeds `improving`, reverse futility pruning (which also returns it as a score), razoring, the null move gate and futility pruning. Quiescence uses the raw value.

## Method

Each position was searched for 200,000 nodes with a 16 MB transposition table by a jar with a measurement patch that logged every read and every score that could update the correction table. A replay rebuilt that table offline, reproduced every logged correction of the present rule, and computed the variants from the same log. Two trees were logged per evaluator, one with the correction history and one with `-Dvex.off=corr_hist`.

The target is a judge. Up to 30 reads per position were searched again from their FEN for 30,000 nodes with correction history off and a 1 MB transposition table. It is the same engine, so it is independent of the correction but not of the engine. The main measure, M1, is the absolute difference between the judge score and the raw value plus the variant's correction, averaged per position and then over positions. Intervals are 95 percent bootstrap intervals over positions.

Both plans were written before their results existed. SHA-256 of `plan.md`: `23c991390bed1a024896cdd651938d284ba2ee356389e98c1e9b840ef99ea98e`. SHA-256 of `followup/plan2.md`: `4196ae540a0831881106abcbbee1aef46f00d52262a2cd94d6a5f97d48610945`. The first plan has one amendment, made before any result: `data/wdl-selfplay.epd` has a [known defect in rank 1](2026-12-03-wdl-selfplay-epd-malformed-fen.md), and its documented repair is applied when positions are sampled.

## Saturation

First study, 128 positions, tree with the correction history, 9.4 million reads with Classical and 10.3 million with Empyrean I.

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

74 held out positions, tree with the correction history. There are 80 held out positions, and the six without a sampled read with a usable judge score are all tactical. M1 of the variant minus M1 of the present table in cp, negative is better.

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

### Changed search decisions

The correction adds 51 reverse futility cuts per 1,000 reads outside check and singular verification with Classical and 33 with Empyrean I, and removes 7 and 9. The judge is at or above beta in 96 and 92 percent of the added cuts and in 95 and 97 percent of the removed ones (weighted by how often each position changed).

These rates do not show that the correction cuts better. At the judged nodes the raw value is already a median 67 cp (added cuts) and 94 cp (removed cuts) above beta, and the judge a median 15 to 85 cp above the raw value. A judge score at or above beta is therefore the expected outcome whichever way the correction moved the decision, and the share is about the same for added and removed cuts. The share at unchanged reads near the margin, which would be the baseline, is missing: sampled reads were logged without their window.

## Does the pawn index carry information?

The constant control does not answer this, because the constant was fitted to a judge that sits well above the raw value: by 218 cp on average with Classical and 178 cp with Empyrean I over all reads of the follow-up. The follow-up used 640 fresh positions and two controls with the present update rule. "One entry per side" drops the index. "Random other key" reads the present table at another written key of the same side. The plan also has a descriptive variant of the latter that returns 0 where the read key was never written.

The registered measure is M1 on the reads whose judge score is within 200 cp of the raw value, because a static correction cannot repair a hanging piece. It was registered after the first study's values on that subset had been seen for the present table, the constant and no correction. It is selected with the judge, so it cannot be formed in play.

What the filter keeps, tree with the correction history:

| Positions | Reads kept, Classical | Reads kept, Empyrean I | Mean judge - raw inside, Classical | Mean judge - raw inside, Empyrean I |
|---|---|---|---|---|
| all | 58.2 % | 53.6 % | +18.6 | +17.2 |
| opening | 77.6 % | 80.4 % | +21.5 | +16.5 |
| middlegame | 52.6 % | 46.6 % | +34.7 | +33.2 |
| endgame | 56.1 % | 51.0 % | +20.7 | +11.2 |
| tactical | 42.4 % | 30.0 % | -3.8 | +6.2 |

M1 in cp, with the mean size of the applied correction in brackets, tree with the correction history. Lower M1 is better. The rows are ordered by size.

| | Classical, within 200 | Empyrean I, within 200 | Classical, all reads | Empyrean I, all reads |
|---|---|---|---|---|
| no correction | 71.26 (0.0) | 77.92 (0.0) | 323.40 (0.0) | 340.10 (0.0) |
| random key, 0 where never written | 69.76 (18.1) | 77.02 (17.7) | 317.61 (18.2) | 335.95 (17.5) |
| random other key | 69.51 (20.1) | 76.98 (19.5) | 316.92 (20.3) | 335.48 (19.5) |
| present table | 69.35 (23.1) | 76.53 (22.2) | 315.32 (23.5) | 333.97 (22.5) |
| one entry per side | 68.72 (27.3) | 76.72 (26.3) | 313.87 (27.5) | 333.47 (26.3) |
| constant +32 cp | 70.79 (32.0) | 77.95 (32.0) | 313.52 (32.0) | 332.48 (32.0) |

Present table minus control, within 200 cp:

| Control | Classical | Empyrean I |
|---|---|---|
| one entry per side | +0.63 [+0.24, +1.01] | -0.19 [-0.67, +0.30] |
| random other key | -0.16 [-0.77, +0.43] | -0.45 [-1.09, +0.20] |

The rule counted the index as information if the present table beat both controls by 0.5 cp with both evaluators, and as none if all four intervals excluded such a benefit. Neither holds, so the result is undecided.

The controls do not serve corrections of the same size. One entry per side serves about 4 cp more than the present table and a random other key about 3 cp less, six to eight times the 0.5 cp margin. `plan2.md` says that the bias of the subset mostly cancels between these three. That is wrong. Each comparison between them is partly a comparison of magnitude, including the +0.63 against one entry per side with Classical.

Over all reads, which does not enter the rule, M1 falls as the mean size of the correction rises, through all six rows and with both evaluators. The present table being 1.60 and 1.51 cp better than a random key, and 1.44 and 0.50 cp worse than one entry per side, can therefore come from size alone. A control matched in size was not run.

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
- The tactical positions of the follow-up are all mate problems, and mate scores are dropped from the judge. Of the 160, 152 (Classical) and 151 (Empyrean I) have a usable read, and 151 and 140 have one within 200 cp.
- The log clamps raw and corrected values to +/-32,000, and the replay compares them only inside +/-31,000. The comparison of the search with the patch off and on does not include the promotion piece of the best move. The futility gate is evaluated as a node condition without checking that the node has a quiet move that gives no check, so changed futility decisions are counted too often.
- The follow-up script was changed after its plan to map the logs into memory and to export the first study's tables. `check.py` was extended after the review. No measure or rule changed.

## What follows

No engine change and no further repair work. The registered rule calls the saturation benign on its measures, which concern prediction and not playing strength, and the owner confirmed the stop on 2026-12-26. Direction 2 stays as written: the on against off question comes first, and a repair needs new evidence. The follow-up plan attached a proposed match only to the verdict "no information", so none is written here.

## Independent review

One read-only review of commit `20a8a99e` ran with Gemini Helium at high effort. It confirmed the patch against the search code, the replay, the hashes and both verdicts. It could not rerun the replays, because the raw logs are not committed. Its findings on this record and their disposition:

1. The bias of the within-200 subset does not cancel between the present table and the controls, whose corrections differ in size by 3 to 4 cp: correct. The sizes are now beside M1, the comparisons are described as partly comparisons of magnitude, and a reading that the table carries recent search results more than pawn structure was removed. `plan2.md` stays as written.
2. The judge agreement of the changed reverse futility cuts was given without the judge's offset: correct. The offset and the distance to beta are added, and the rates are no longer presented as correctness of the correction. The baseline rate cannot be computed from the saved data and is stated as missing.
3. The within-200 filter drops about half of the reads and more in tactical positions: correct. The kept shares and the offset inside are added.
4. The ledger sentence did not name the target and spoke of indexing in general: correct. It now names the pawn-key colouring and the judge.
5. The judge used a 1 MB transposition table and the logged search 16 MB: correct, stated under Method.
6. Three edges of the measurement patch: correct, listed under Limits. Nothing was rerun.
7. `check.py` skipped one branch of the first rule and did not verify the judged decisions: fixed. It now follows the order of the branches and recomputes `study1-decisions.tsv` from the judged positions.
8. The lost positions are mostly tactical and the text did not say so: correct, counts added.

## Data

| File | Content |
|---|---|
| `plan.md`, `followup/plan2.md` | the two plans with their rules, as written |
| `positions.tsv`, `followup/positions.tsv` | the 128 and the 640 positions |
| `probe.patch` | the measurement patch against `722c336a`, not to be merged |
| `run.sh` | log and judge runs, the same script for both studies |
| `replay.py`, `followup/controls.py` | replay, variants and controls |
| `study1-positions.tsv`, `study1-table.tsv`, `study1-decisions.tsv` | per position error sums, table counts and the decision table of the first study |
| `study1-flips.tsv`, `study1-runs.tsv` | the judged changed decisions without their FENs, and the counts that weight them |
| `study2-positions.tsv`, `study2-table.tsv` | per position error sums and table counts of the follow-up |
| `check.py` | recomputes the numbers from the tables and applies both rules |
| `SHA256SUMS` | checksums of the above |

The raw logs, about 4 GB, were not committed and were deleted after the review. Fixed node budgets, one thread and fixed seeds should reproduce them, which was not checked by a second run. The plans name the folder outside the repository where the runs happened. To run again, apply `probe.patch` to `722c336a`, build the UCI jar, and start `run.sh` from the repository root with `run.sh` and the position list together in a scratch folder.
