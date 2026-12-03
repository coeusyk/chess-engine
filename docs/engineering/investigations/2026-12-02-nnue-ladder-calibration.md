# Calibration by score range of the corrected-label ladder nets (2026-12-02)

Issue #353. This is a read-only analysis of nets that already exist. No training, no match and no export happened for it.

## Question

All five Stage 1 nets lost badly to Classical even though the four ladder arms fit the clean holdout better than the repaired control (held-out correlation 0.632 to 0.677 against 0.627). A single correlation hides where the error is, so I wanted the error split by how large the label is, and the mate-labelled rows kept apart from the rest.

## What I used, and one gap

The arms did not save per-position predictions. I re-derived the common holdout with the same code the arms used (`common_holdout`, 49,976 rows) and checked its sha256 against the arm records (`636c5cde9888...`, equal). Then I ran each stored `checkpoint.pt` over it once, on one CPU thread at low priority, because the RFP SPRT was running at the time. So these are fresh predictions from the exact trained weights, not predictions read back from an earlier run. The overall numbers match the arm records: for the 1M k62 arm, the all-rows RMSE implied by the split below is 1,626 cp, the same as the recorded value.

Of the 49,976 rows, 9,075 (18.2 percent) are mate-labelled. They are reported separately because their target is a fixed placeholder (`MATE_EQUIVALENT_CP`) and not a measured score. Everything else is called non-mate. Errors are prediction minus label in centipawns, from the side to move.

## Overall

| net | non-mate RMSE | non-mate MAE | non-mate bias | sign agreement | mate RMSE | mate bias |
|---|---|---|---|---|---|---|
| repaired control | 1238 | 261 | -17 | 0.685 | 2784 | -563 |
| 100k, k62 | 1244 | 262 | -14 | 0.701 | 2842 | -575 |
| 100k, k400 | 1205 | 260 | -4 | 0.670 | 2344 | -411 |
| 1M, k62 | 1237 | 253 | -14 | 0.744 | 2769 | -561 |
| 1M, k400 | 1180 | 246 | -5 | 0.713 | 1994 | -313 |

Sign agreement is the share of non-mate rows where the prediction and the label have the same sign. It includes the near-zero rows, where the label's sign is close to noise.

## By label range (non-mate rows)

Mean predicted cp per net, with the mean label for the bin. A calibrated net would match the label column.

| label range | rows | mean label | control | 100k k62 | 100k k400 | 1M k62 | 1M k400 |
|---|---|---|---|---|---|---|---|
| <= -1500 | 271 | -8189 | -150 | -98 | -431 | -146 | -676 |
| -1500 to -600 | 1,369 | -830 | -123 | -78 | -318 | -122 | -438 |
| -600 to -300 | 2,267 | -441 | -58 | -40 | -143 | -68 | -191 |
| -300 to -100 | 2,774 | -181 | -26 | -22 | -62 | -42 | -86 |
| -100 to 100 | 26,500 | 3 | 3 | 6 | 13 | 5 | 10 |
| 100 to 300 | 3,171 | 181 | 30 | 31 | 81 | 49 | 109 |
| 300 to 600 | 2,609 | 444 | 49 | 46 | 157 | 70 | 205 |
| 600 to 1500 | 1,657 | 823 | 107 | 79 | 328 | 119 | 437 |
| > 1500 | 283 | 8724 | 146 | 109 | 494 | 146 | 675 |

RMSE inside the central bin (-100 to 100, 65 percent of the non-mate rows): control 57, 100k k62 48, 100k k400 139, 1M k62 50, 1M k400 155.

Mean predicted over mean label for the 300 to 600 bin: control 0.11, 100k k62 0.10, 100k k400 0.35, 1M k62 0.16, 1M k400 0.46.

## What the numbers show

1. Every net is strongly compressed toward zero. For labels of 100 cp and above, the mean prediction is a fraction of the label, from about a tenth for the control and the k62 arms to about a half for the 1M k400 arm. The nets rank positions in the right direction on average (the means rise monotonically with the label) but they put most of the advantage the labels describe at a few tens of centipawns.
2. The loss scale moves the compression and the central noise in opposite directions. The k400 arms are less compressed (0.35 and 0.46 against 0.10 and 0.16) and also noisier near zero (central RMSE 139 and 155 against 48 and 50). That is the expected cost of a flatter sigmoid: large labels still carry gradient, small differences carry less. Which trade matters for playing strength is not settled by this analysis. Search spends most of its nodes near equality, where the k62 arms are more precise, but it also needs a usable gap when one side is really ahead.
3. More data helps both scales, mostly through less compression and a better sign. 1M against 100k raises the 300 to 600 ratio from 0.10 to 0.16 (k62) and 0.35 to 0.46 (k400), and sign agreement from 0.701 to 0.744 and 0.670 to 0.713. Central noise did not improve with data at k400 (139 to 155).
4. The mate rows carry a large share of the squared error. They are 18 percent of the holdout and account for 53 percent of the all-rows squared error for the control, 54 percent for 100k k62, 46 percent for 100k k400, 53 percent for 1M k62 and 39 percent for 1M k400, with a bias of -313 to -575 cp (the nets do not predict mate-sized scores, and at these sizes they hardly could). The 1M k400 arm handles them best.
5. The repaired control sits next to the 100k k62 arm on every measure above. That fits the correlation table (0.627 against 0.632) and the Stage 1 results, where the arms did not beat the control.

## What this does not show

This is label-space fit on a Lichess evaluation holdout, not playing strength. The compression is not a defect by itself, since search can still use a compressed eval, and a net trained to a 62 cp scale is built to saturate early. The Stage 1 result is that none of these nets plays well enough against Classical, and this analysis says the nets are under-fitted at large evaluations and imprecise or compressed elsewhere. It does not say which change would fix play. It also does not separate under-training from capacity or from the label source. I did not test any of that, and nothing here was used to select a net for further matches.

## Files

`2026-12-02-nnue-ladder-calibration-data/calibration_by_range.py` (run from `trainer/` with `uv run --extra train python <script> <output.json>`; it asserts the holdout sha256) and `calibration-by-range.json` with every figure above, plus the per-bin win-probability columns.
