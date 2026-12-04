# NNUE zero-game evaluation scoreboard and the A/B/C data ablation (2026-12-02)

Issue #353 (NNUE corrected-label ladder). Follows `2026-12-02-nnue-ladder-failure-mechanism.md` and its errata. No game was played for anything here. The scoreboard scores an evaluator on fixed positions, and the three ablation nets were trained and scored the same way and never put in a match.

## The scoreboard

`trainer/scripts/eval_scoreboard.py` scores every evaluator on the same positions. Float NNUE checkpoints go through the trainer model. Classical goes through the engine's own `eval` command (`EvalType=Classical`, develop `c829941`, jar `df0007ce`), so the Classical numbers are what the engine computes and not a re-implementation. Castling rights and en passant are cleared first and the engine is given six-field FENs, because it rejects four-field ones. The engine's stderr is read too, so a rejected position stops the run instead of passing as a stale value. A first run fed the engine four-field FENs and reported Classical as zero everywhere. I kept that output out of the data and the script now refuses to run on it.

Two position sets:
- Holdout: the common clean holdout of the ladder (`636c5cde...`, 49,976 rows). The removal probe uses the first 4,000 rows with a non-mate label within 150 cp and at least 24 pieces. The spread probe uses the 7,875 rows with equal material and a label within 30 cp.
- Games: 3,130 positions with at least 24 pieces taken from the stored Stage 1 games (`extract_stage1_game_positions.py`, 3,294 extracted, positions with the NNUE side to move on moves 3 to 15, skipping each run's first six games, duplicates removed, sha256 `9a3431d8...`). This is what the engine actually plays. On this set the scoreboard also gives the correlation with Classical.

Measures: the mean drop in evaluation when the mover loses one of its own pieces (pawn, knight, bishop, rook, queen), the share of positions where losing a pawn raises the evaluation, the SD of the output across the equal-material rows by phase (24 or more pieces, 24 to 27, 28 or more, with 6,666, 824 and 5,842 rows), the knight drop over that SD at 24 or more pieces, and the side-to-move term (the sum of an evaluation and its colour-flipped evaluation). The unit tests are in `trainer/tests/scripts/test_eval_scoreboard.py`.

### Reference results

Holdout removal probe, mean drop in cp (pawn / knight / bishop / rook / queen), pawn error share, order pawn < knight <= bishop < rook < queen, SD at 24 or more pieces, knight over SD:

| evaluator | drops | pawn error | order | SD | knight/SD |
|---|---|---|---|---|---|
| Classical | 91 / 417 / 446 / 541 / 1196 | 0.9% | yes | 56.5 | 7.38 |
| control (repaired E-3) | 23 / 69 / 82 / 107 / 201 | 2.3% | yes | 30.9 | 2.22 |
| 100k k62 | 14 / 22 / 34 / 34 / 75 | 12.8% | no | 26.3 | 0.85 |
| 100k k400 (A) | 31 / 58 / 82 / 86 / 181 | 1.2% | yes | 50.1 | 1.15 |
| 1M k62 | 23 / 41 / 63 / 50 / 125 | 26.2% | no | 28.9 | 1.43 |
| 1M k400 | 17 / 64 / 92 / 54 / 202 | 37.6% | no | 48.2 | 1.32 |

On the game positions the same drops, for Classical 95 / 413 / 442 / 539 / 1180, for the control 27 / 78 / 90 / 119 / 217, for 100k k400 35 / 69 / 86 / 94 / 194, and the pawn error share is 0.8%, 0.4% and 1.3%. The two 1M nets and 100k k62 fail the order on the holdout, and 1M k62 and 1M k400 also fail it on game positions with pawn error shares of 16% and 28%. So the earlier claim that every arm has disordered piece values is wrong: 100k k400 is ordered, as is the control, and the failures are specific nets. Correlation with Classical on the game positions is 0.75 for the control and 0.23, 0.24, 0.30 and 0.28 for the four arms. The side-to-move term sums to 34 for Classical and 34 for the control, 64 for 100k k400 and 56 for 1M k400, which for Classical is exactly twice its tempo constant (17) and so a constant, not a measurement. For the nets the sum also contains position-dependent content, so a larger value for 100k k400 and 1M k400 is not shown to be a larger tempo.

What the reference shows about the provisional gates. They were set before any Classical number existed: order holds, pawn error under 5%, knight over SD at least 1.5. Classical passes all three, and with knight over SD of 7.4 it is far above the 1.5 line. The control passes all three at 2.22 with piece drops about a fifth of Classical's. No net is near Classical on the ratio. The 1.5 limit is therefore a low bar and not a measure of Classical-like value structure, and the gates remain provisional. The equal-material SD for Classical (56.5) is not noise. It is the engine's positional terms across positions that Lichess calls equal, which is a reason to read the ratio as relative between nets and not as an absolute.

## The ablation

Question: does the data composition (mate labels and non-quiet rows) explain the disordered values, by itself?

All three arms use the ladder recipe: 768 to 256 x 2 to 1, QA 127, QB 64, Adam, batch 256, lr 0.01 with a 200 step warmup and cosine decay, seed 42, 8 passes over the rows, K = 1/ln(10) (`k400`), CPU, scored on the identical holdout (`636c5cde...` in all three arm records).

- A: the existing 100k k400 arm (first 100,000 unique Lichess rows after the holdout block). Not retrained.
- B: 100,000 rows from the same stream and the same start, filtered (`ablation_quiet_filter.py`): no mate label, mover not in check, no winning capture or promotion (a proxy, not a full SEE). It scans 219,946 rows after the holdout block and keeps 130,000, 59%. The 150,000 rows before that are copied byte for byte. A and B differ only by the filter and by how far into the stream they reach. 3,125 steps, 31 s.
- C: the original mixed corpus, the same 20,000 Lichess and 20,000 Stockfish quiet positions the repaired control trained on, deduplicated and split with the control's seed, 35,995 training rows. 1,125 steps, 13 s. This is `train-mixed` in `ladder_corrected_labels.py`.

Scoreboard, holdout, same columns as above:

| arm | drops | pawn error | order | SD | knight/SD | corr with Classical (games) |
|---|---|---|---|---|---|---|
| A, 100k Lichess | 31 / 58 / 82 / 86 / 181 | 1.2% | yes | 50.1 | 1.15 | 0.24 |
| B, 100k quiet | 44 / 49 / 75 / 15 / 69 | 0.2% | no | 39.9 | 1.22 | 0.23 |
| C, mixed original | 50 / 41 / 75 / 57 / 134 | 0.4% | no | 66.6 | 0.62 | 0.21 |
| control, repaired E-3 | 23 / 69 / 82 / 107 / 201 | 2.3% | yes | 30.9 | 2.22 | 0.75 |

Headline holdout correlation: A 0.650, B 0.520 (B never saw a mate row, and the holdout is 18% mate-labelled), C 0.549.

### Reading

B against A is the controlled comparison. Removing the mate and non-quiet rows lowered the spread over equal positions (50.1 to 39.9), cut the pawn error from 1.2% to 0.2%, and did not move knight over SD (1.15 to 1.22). It also broke the rook: a rook removal now costs 15 cp, less than a pawn (44) and a bishop (75), so B fails the order, where A passes it. The same shows on game positions (rook 20 cp). So on this one seed, filtering the data trades one defect for another and does not produce the value structure the control has. It does not support "mate and non-quiet rows are the cause" as a sufficient explanation. It also does not rule out that they contribute, because one seed cannot separate that from the rook result being seed variance.

C is not read as a data effect, as agreed. It differs from A in source, label engine, row count (35,995 against 100,000), steps and label mix at once, and it fails the order (rook 57 below bishop 75, knight 41 below pawn 50) and has the lowest knight over SD (0.62). Its failure alone falsifies nothing.

One observation that C does allow, with the same caveat of one seed: C and the repaired control use the same rows (35,995 after deduplication, from 36,000 before it) and differ in recipe (K of 0.434 against 2.773, cosine against constant lr, 1,125 against 2,000 steps). The control passes every scoreboard gate and correlates 0.75 with Classical on game positions, and C passes only the pawn error check and correlates 0.21. With the rows held about fixed, the recipe difference moved the scoreboard more than the A to B data change did (knight over SD 2.22 against 0.62, correlation 0.75 against 0.21, where A to B went from 1.15 to 1.22 and from 0.24 to 0.23). The 100k k62 arm, which has the control's K and Lichess rows, is also at 0.23, so neither factor alone looks sufficient.

What is not shown. One seed per net, and sampling error on these probes is not estimated (the drops use 4,000 rows and the spread rows are fixed, so row-level noise is small, training-seed noise is unknown). The scoreboard is not a strength measure. On five nets its order agrees with Stage 1 (the control scores 0.125 over 300 games, the arms 0.017 to 0.067 on the shared openings), which is too few nets and too few games to say it predicts play. No match was run for A, B or C and none is proposed here.

## Recipe factors, one at a time

Follow-up to the C observation. The reference is the repaired E-3 control: the mixed corpus (35,995 training rows), K = 2.773456, a constant learning rate of 0.01, 2,000 steps (14.22 passes), batch 256, seed 42. I retrained it with `train-mixed --scale k62 --lr-schedule constant --steps 2000` and its checkpoint is bit for bit identical to the existing control (every tensor equal, held-out correlation 0.627), so the existing checkpoint is the reference and nothing else was retrained for it. Three arms then change one factor to its ladder value and keep the rest as in the reference, with the same holdout (`636c5cde...`):

- F1, K: K = 1/ln(10) (`k400`).
- F2, schedule: 200 step warmup then cosine decay, 2,000 steps.
- F3, passes: 8 passes (1,125 steps), constant rate.

C is all three changed at once, so the five nets are the reference, each factor alone, and all three.

| net | drops (p / n / b / r / q) | pawn error | order | SD | knight/SD | corr with Classical (games) | holdout corr |
|---|---|---|---|---|---|---|---|
| reference | 23 / 69 / 82 / 107 / 201 | 2.3% | yes | 30.9 | 2.22 | 0.75 | 0.627 |
| F1, K 400 | 44 / 160 / 196 / 248 / 483 | 0.6% | yes | 61.3 | 2.60 | 0.73 | 0.640 |
| F2, cosine | 20 / 46 / 58 / 76 / 126 | 0.5% | yes | 25.2 | 1.81 | 0.69 | 0.617 |
| F3, 8 passes | 20 / 48 / 60 / 80 / 133 | 0.7% | yes | 26.0 | 1.83 | 0.69 | 0.619 |
| C, all three | 50 / 41 / 75 / 57 / 134 | 0.4% | no | 66.6 | 0.62 | 0.21 | 0.549 |

Each factor alone keeps the piece order and passes all three provisional gates. F1 moves the evaluation scale the most: the piece drops are about 2.3 times the reference's and the spread across equal positions doubles, which leaves knight over SD slightly higher (2.60) and the side-to-move term at 70 against 34. F2 and F3 shrink the knight drop by about a third (the pawn drop by about a tenth) and cost 0.05 to 0.06 in correlation with Classical. None of the three alone reproduces what C does. C, which combines all three, loses the order and drops to 0.21 correlation with Classical.

So on this one seed the C failure is not explained by K, the schedule or the number of passes alone, and the order was lost only when they were combined. That points to an interaction, which this design cannot locate: the two-factor combinations (K with cosine, K with 8 passes, cosine with 8 passes) were not run and I am not adding them. One reading that the numbers fit but do not test is that a low K (a flatter loss) combined with a decaying rate and only 1,125 steps under-trains the net, and the held-out correlation is consistent with that (0.549 for C against 0.617 to 0.640 for the single-factor nets). It is a hypothesis for the owner to decide on, not a finding. The ladder arms used all three ladder values together, as C does, which fits the ladder's mixed picture but does not explain why 100k k400 stayed ordered.

## Review notes and limits

A read-only review of the scoreboard and ablation code found no value in this document that disagrees with the committed JSON, and the Classical pipelining holds (each `position` plus `eval` pair prints one `final` line, and an engine exception is caught through the merged stderr). It did find the following, which change how the numbers should be read. I have not changed the code or re-run anything for them.

- Only the pawn wrong-sign share is gated or printed. The JSON has it per piece, and it matters for C: losing a knight raises C's evaluation in 25% of holdout positions (and 17% of game positions), against at most 5% for every other net (100k k62 is 4.8%, 1M k400 loses a rook upward in 2.1%). So "C passes the pawn error check" is true and hides its worst defect.
- The knight over spread ratio is not phase matched. The numerator is the knight drop over all probe rows (24 or more pieces) and the denominator is the equal-material spread in one phase. The gate uses the 24 or more phase, where both cover the same pieces. The 24 to 27 and 28 or more ratios in the JSON mix a pooled numerator with a phase denominator and should not be quoted.
- The removed piece is the first of its type in a8 to h1 scan order, so White loses its most advanced pawn or knight and Black its least advanced. Both evaluators see the same position, so comparisons between nets stay fair, but the absolute drops, the order gate and the pawn error share mix piece value with advancement and square terms. A colour-symmetric choice would change the absolute numbers.
- Removing a piece can leave the opponent in check with the mover to move, and the engine accepts it. The count is not known and probably small.
- The side-to-move term is flipped by changing the side only, which is illegal when the mover was in check.
- The game positions come from five runs of unequal size (300 games for the control, 60 for each arm), so the control supplies a majority of them and its correlation with Classical is partly on its own distribution.
- The `trainer_commit` in the R, F1, F2 and F3 arm records is `74e8ce0`, because the `--lr-schedule` and `--steps` options were added in the working tree and committed afterwards in `1fb9d75`. The B and C records name `c2ca95c` for the same reason. Reproduce from the commit that carries this document, not from the recorded one.
- Tests cover the pure functions and `config()`. `select_holdout`, `flip_side`, the engine wrapper, `_train_and_record` and the mixed-corpus overlap guard have none.

## Files

Scripts: `trainer/scripts/eval_scoreboard.py`, `trainer/scripts/extract_stage1_game_positions.py`, `trainer/scripts/ablation_quiet_filter.py`, and `train-mixed` in `trainer/scripts/ladder_corrected_labels.py`. Data in `2026-12-02-nnue-eval-scoreboard-and-data-ablation-data/`: `scoreboard-existing.json` (Classical, control and the four arms), `scoreboard-ablation.json` (Classical, control, A, B and C), `arm-record-B.json`, `arm-record-C.json`, `scoreboard-recipe-factors.json` (Classical, the reference, F1, F2, F3 and C), `arm-record-R.json`, `arm-record-F1.json`, `arm-record-F2.json`, `arm-record-F3.json` and `game-positions.txt`. `train-mixed` takes `--lr-schedule` and `--steps` for the factor arms. The checkpoints stay under `trainer/outputs/` (gitignored). Reproduce from `trainer/`, for example `nice -n 19 uv run --extra train python scripts/eval_scoreboard.py --out OUT.json --classical-jar JAR --games-fens game-positions.txt --net control=CHECKPOINT`.
