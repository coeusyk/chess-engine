# F1 against the E-3 control: two more seeds, and a 60 game screen (#353)

Date: 2026-12-03. Branch: research/nnue-corrected-label-ladder. Phase 22, NNUE and tuner integrity.

## Question

The ladder run on 2026-12-02 found that F1 (K400 on the original E-3 recipe) pulls the piece values of the net much closer to the Classical evaluator than the E-3 control does. That was one seed. I wanted to know whether it holds on two more seeds with everything else fixed, whether the scale is compatible with the search margins, and whether a small match screen against Classical points in the same direction.

## Setup

Same corpus, same optimizer, same schedule, same 2000 step budget for every arm. The only change between runs of one arm is the seed (42 from the ladder run, 43 and 44 new). The common clean holdout is the one the scoreboard pins (sha256 starting 636c5cde). `ladder_corrected_labels.py` got a `--seed` option for this; with the default it behaves as before.

## Results across seeds

Held-out fit (final step):

| arm | seed | correlation | RMSE cp | bias cp |
|---|---|---|---|---|
| control | 42 | 0.6271 | 1631 | -116.1 |
| control | 43 | 0.6249 | 1633 | -113.4 |
| control | 44 | 0.6289 | 1632 | -117.8 |
| F1 | 42 | 0.6398 | 1482 | -86.8 |
| F1 | 43 | 0.6382 | 1484 | -87.5 |
| F1 | 44 | 0.6411 | 1481 | -88.2 |

Piece removal on the 3130 game positions (mean drop in cp when the piece is removed; Classical is 95 pawn, 413 knight, 442 bishop, 538 rook, 1180 queen):

| arm | seed | pawn | knight | bishop | rook | queen | knight over SD, 24+ bucket | corr with Classical | mean abs diff cp |
|---|---|---|---|---|---|---|---|---|---|
| control | 42 | 27 | 78 | 90 | 118 | 217 | 2.22 | 0.748 | 216 |
| control | 43 | 26 | 76 | 88 | 117 | 216 | 2.25 | 0.749 | 217 |
| control | 44 | 26 | 75 | 89 | 115 | 211 | 2.27 | 0.742 | 211 |
| F1 | 42 | 55 | 184 | 219 | 280 | 530 | 2.60 | 0.733 | 198 |
| F1 | 43 | 55 | 185 | 220 | 283 | 534 | 2.71 | 0.740 | 192 |
| F1 | 44 | 53 | 179 | 210 | 269 | 509 | 2.61 | 0.721 | 193 |

The knight over spread values are the 24+ phase bucket ratios from the scoreboard output; the F1 seeds are 2.60, 2.71 and 2.61 against 2.22, 2.25 and 2.27 for the control. The difference between arms is the same size in all three seeds and the seeds inside an arm sit within about 0.1 of each other. The pawn wrong sign share stays under 0.012 on game positions for every net.

So the effect reproduces: F1 piece values are about 2.4 times the control's on every seed. Neither arm is near Classical. F1 reaches about 44 percent of the Classical knight value and the control about 18 percent. Correlation with Classical on game positions is not better for F1 (0.72 to 0.74 against 0.74 to 0.75), only the absolute scale is. The holdout fit gain is small but consistent (RMSE about 1480 against 1632).

## Scale against the search margins

The search margins (reverse futility, futility, razoring, aspiration windows) are fixed centipawn constants tuned on the Classical scale, where a pawn is about 95 cp. A net whose pawn drop is 26 cp (control) or 54 cp (F1) compresses every difference, so a margin that is a clean "this much material" threshold for Classical covers several pieces for the control and about two for F1. I did not measure the effect of that on search directly. It is the reason both nets are expected to play worse than Classical in a search tuned for Classical, and F1 is less far off than the control. Any net promoted from this line would need its margins rescaled or retuned, which I have not done.

## Quantization

3000 game positions per net. No accumulator reached the QA clip (max 35 to 43 against QA 127, none at or above QA, zero dead neurons). Quantized against float: control MAE 4.9 to 5.3 cp, F1 MAE 6.7 to 7.8 cp, max abs 21 to 24 cp (control) and 31 to 38 cp (F1), Pearson 0.995 to 0.997 and 0.998 for the two arms. The integer arithmetic accounts for under 1 cp of that, the rest is weight rounding. F1 has the larger error because its activations are larger (mean activation about 7.3 to 7.9 against about 4.8 to 5.1); the error is small next to the 1480 cp holdout RMSE. The seed 43 nets also load in the engine under StrictNnue and the Java eval matches the Python quantized evaluation exactly on 300 game positions for both (mean abs diff 0.00 cp, exact match share 1.000).

## 60 game screen

Pre-registered before launch: the seed 43 pair (the first seed beyond the ladder run, not chosen after looking at any result), each net against the Classical evaluator of the same jar (develop at f74a264), 60 games per arm, same openings in both arms (noob_3moves.epd, opening seed 353), 5+0.05, one thread each, Hash 16, native Windows, concurrency 6. Net identities pinned in the argument manifests: F1 seed 43 uuid 089c1e72, sha256 95b158af; control seed 43 uuid adbac3a9, sha256 3029c63a. Host preflight passed on the tenth attempt (the first nine were above the 15 percent mean CPU gate, 16 to 21 percent, because of unrelated background work including a graphify index update; I waited for the host to quiet down instead of relaxing the gate); host CPU during the run averaged 50.7 percent, minimum free host RAM 3094 MiB (dip during the run, above 3 GiB).

| arm | W | L | D | score | Elo vs Classical (95 percent) |
|---|---|---|---|---|---|
| F1 seed 43 | 6 | 53 | 1 | 0.108 | -366 +/- 169 |
| control seed 43 | 3 | 52 | 5 | 0.092 | -398 +/- 159 |

No time losses, no crashes, 56 of 60 games per arm ended by adjudication. This is directional only. The two intervals overlap almost entirely and 6 wins against 3 is not a difference I can read anything into. What the screen does say is that both nets are far below Classical in play, as the scale argument predicts, and that F1 does not look worse than the control. It gives no support to promoting either net, and I did not extend it (no larger corpus, no second stage, no sweep).

## Not done, and limits

- One run of 60 games per arm; the Elo figures have intervals of about 160 to 170 and are not a measurement of strength.
- The ratio of search margin to net scale is argued, not measured. A rescaled or retuned search is the natural next question if this line continues.
- Quantization and parity checks cover the seed 43 export only for Java versus Python; seeds 42 and 44 were checked for quantization error against float only.
- The scoreboard gates are provisional and unvalidated, as stated in its module docstring.
