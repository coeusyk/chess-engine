# Why better held-out correlation did not become playing strength in the corrected-label ladder (2026-12-02)

Issues #353, #358, #359. Read-only investigation on branch `research/nnue-corrected-label-ladder` at `66b4845`. Nothing was trained, exported, benched or played, and no production code changed. The RFP SPRT was running on the same host, so every computation here ran on one thread at the lowest priority and took seconds. New files are this document and the scripts and outputs in `2026-12-02-nnue-ladder-failure-mechanism-data/`.

Claims are tagged **Confirmed** (measured here or read in the code or in a stored artifact), **Supported** (a mechanism that the measurements fit, with no intervention yet that isolates it) or **Hypothesis** (not tested).

## 1. Answer

The four ladder arms did get better at the thing the holdout measures. That thing is not what decides games against Classical, and on the property that does decide them the arms are worse than the control.

1. The headline metric is a Pearson correlation on raw centipawns with mate rows pinned at 3000. A material count with no network scores 0.555 on it. The nets score 0.627 to 0.677. On a rank metric over non-mate rows the order of the nets changes, and the 1M k400 arm is no longer the best. (Confirmed, section 3.)
2. The arms do not know what material is worth. In near-equal middlegame positions every arm values a rook at or below a bishop, and removing one of the mover's own pawns raises the evaluation in 13 to 38 percent of positions for three of the four arms. The control has the pieces in the right order and a 2 percent pawn error. (Confirmed, section 4.)
3. The games show the same thing. Leaving out each run's first six games, the arms are a pawn down by their fifth or sixth move out of book and 300 cp of material down by move 10 to 12, and at that moment their own search score is still about zero. The control takes until move 12 and move 25, and its score does go negative. (Confirmed, section 5.)
4. The likely cause is the label source as sampled. The Lichess rows are 18 percent mate labels, 8 percent in check and 22 percent with a winning capture available, and material explains their labels far less than it explains the Stockfish labels on the quiet Stage 2 set (r 0.27 to 0.52 against 0.85). The control trained on half Stage 2 rows and the arms on none. (Supported, section 6. The ladder changed data source, schedule and passes together, so this is not isolated.)
5. Throughput is a real but smaller part. At equal time the NNUE side searches 0.8 to 1.4 plies less than Classical. That cannot produce a 340 to 540 Elo gap by itself. (Supported, section 7. A fixed-node match is the test.)
6. Quantization, loading, orientation and incremental updates are not the problem. Float against integer evaluation differs by 4 to 9 cp RMSE. (Confirmed, section 8.)

I found no evidence of an architectural limit. The control reaches ordered piece values with the same (768 to 256) x 2 to 1 network and 36k rows. I also found no evidence that more rows of the same distribution fix the material problem: from 100k to 1M the pawn error rate went up at both scales and the rook stayed at or below the bishop.

## 2. What the Stage 1 result can and cannot carry

All five nets are `COMPLETE_CAP` at 5+0.05 against Classical from the same jar (`tools/output/nnue-ladder-stage1-2026-12-02/`).

| net | games | W-D-L | score |
|---|---|---|---|
| control | 300 | 28-19-253 | 0.125 |
| control on the 30 shared openings | 60 | 4-4-52 | 0.100 |
| 100k k62 | 60 | 1-0-59 | 0.017 |
| 100k k400 | 60 | 2-0-58 | 0.033 |
| 1M k62 | 60 | 3-2-55 | 0.067 |
| 1M k400 | 60 | 3-0-57 | 0.050 |

Three limits on reading this, before any mechanism.

- No single arm is separable from the control at 60 games, and the arms are not separable from each other. Pooled, the arms are 9-2-229 (0.042, about -545 Elo) against the control's 0.125 (about -338). The pooled gap is large next to its sampling error, but the four arms replay the same 30 openings, so they are not 240 independent games. I treat "the arms as a class are weaker than the control" as supported and any ordering among the arms as unknown.
- Every net is near the floor. Between scores of 0.02 and 0.10 one extra win in 60 games moves the estimate by about 100 Elo. The screen can say "none of these is close" and little else.
- The control and the arms differ in more than their held-out correlation. The control has a different data source, a constant learning rate where the arms use warmup and cosine decay, about 14 passes where the arms use 8, and a different holdout split (section 6). The comparison "higher correlation, lower score" is therefore confounded by design, which the ladder script's own docstring partly says for data size.

There is also a measurement artifact in the screen itself. Cute Chess keeps each engine process alive between games, so only the first game per process is cold, and the cold NNUE side is far slower than the cold Classical side (section 7). With concurrency 6 that is 6 cold games in each 60-game arm run (10 percent) and 6 in the 300-game control run (2 percent). At these scores the bias is small, at most about 0.01 of score, because a cold game costs an arm a point only when it would otherwise have scored. It becomes material once a net is near 0.5.

## 3. What the held-out correlation measures

`evaluate_held_out` (`trainer/trainer/validation/validator.py:88-106`) computes Pearson's r between the predicted centipawns and `target_cp`, where a mate label is a flat 3000 cp (`trainer/trainer/model/train.py:50`, `:193-215`) and a centipawn label is used as it is, unbounded. In the holdout the labels above 1500 cp have a mean near 8700. Pearson on that distribution is mostly a statement about the tail.

Recomputed on the holdout block from the stored checkpoints (`probe_nets.py`, `probe-nets.json`):

| predictor | headline r (all rows, mate 3000) | Spearman, non-mate, abs label 1000 or less | r with material | cp per cp of material |
|---|---|---|---|---|
| material count only | 0.555 | 0.253 | 1 | 1 |
| control | 0.627 | 0.493 | 0.670 | 0.244 |
| 100k k62 | 0.632 | 0.529 | 0.447 | 0.124 |
| 100k k400 | 0.649 | 0.469 | 0.469 | 0.479 |
| 1M k62 | 0.652 | 0.626 | 0.435 | 0.163 |
| 1M k400 | 0.677 | 0.559 | 0.478 | 0.575 |

**Confirmed.** A 100/320/330/500/900 material count gets 0.555 of the 0.627 to 0.677. The spread between the nets that the ladder was read on is 0.05. On the rank metric the k62 arms beat their k400 partners, so most of the k400 headline advantage comes from mate rows and very large labels, which agrees with the mate-row figures in `2026-12-02-nnue-ladder-calibration.md`.

**Confirmed.** The control's output follows material much more closely than any arm's (r 0.67 against 0.44 to 0.48) while its headline correlation is the lowest. The headline metric and material tracking move in opposite directions across these five nets.

One more bias in the comparison: the holdout is drawn from the arms' own distribution (the same Lichess file, the next block of rows). Half of the control's training data is from another distribution. A holdout of quiet positions, or of positions from Vex's own games, was never scored.

## 4. The nets' own piece values

The probe takes 4,000 holdout rows that are not mate-labelled, have a label within 150 cp and have 24 or more pieces, removes one piece of the mover's from each, and records how far the evaluation drops. It needs no labels. The control is the check that the probe is sane, and it passes.

Mean drop in cp when the mover loses the piece (`probe-nets.json`, `piece_removal_and_tempo`):

| net | pawn | knight | bishop | rook | queen | pawn removal raises the eval |
|---|---|---|---|---|---|---|
| control | 22 | 68 | 82 | 107 | 201 | 2.3% |
| 100k k62 | 14 | 22 | 34 | 34 | 75 | 12.8% |
| 100k k400 | 31 | 58 | 82 | 86 | 181 | 1.2% |
| 1M k62 | 23 | 41 | 63 | 50 | 125 | 26.2% |
| 1M k400 | 17 | 64 | 92 | 54 | 202 | 37.6% |

The same nets on the same kind of position when nothing is wrong. Standard deviation of the output over holdout rows with equal material and a label within 30 cp, by piece count, and the sum `eval(position) + eval(same position, other side to move)`, which is twice the net's side-to-move term:

| net | SD, 28+ pieces | SD, 20 to 27 | SD, 12 to 19 | side-to-move sum | knight over SD (20 to 27) | rook over SD (20 to 27) |
|---|---|---|---|---|---|---|
| control | 29 | 41 | 38 | 34 | 1.7 | 2.6 |
| 100k k62 | 25 | 36 | 34 | 31 | 0.6 | 0.9 |
| 100k k400 | 41 | 109 | 140 | 64 | 0.5 | 0.8 |
| 1M k62 | 27 | 47 | 49 | 38 | 0.9 | 1.1 |
| 1M k400 | 40 | 107 | 164 | 56 | 0.6 | 0.5 |

**Confirmed.** The control's values are in the usual order with ratios close to 1 : 3 : 3.6 : 4.8 : 9, compressed about 4.5 times. Every arm has the rook at or below the bishop. The 1M k400 arm, the one with the best correlation, has the rook below the knight and raises its evaluation on losing a rook in 2 percent of positions. From the start position with White to move it scores 31, and with White's a1 rook removed it scores 6.

**Confirmed.** For every arm the swing between positions that the labels call equal is as large as the value of a knight or a rook. For the control a knight is 1.7 SDs and a rook 2.6. For Classical a knight is 320 cp, which is why I expect its ratio to be several times higher, but I did not measure Classical on this probe (experiment 1).

**Confirmed.** The side-to-move term is 15 to 32 cp in every net, about the same as its own pawn. In Classical `TEMPO` is 17 against a 100 cp pawn. Material is compressed and the side-to-move term is not.

**Confirmed.** More rows did not fix this. From 100k to 1M the knight, bishop and queen values rose at k62 (22, 34, 75 to 41, 63, 125), but the pawn error rate went from 13 to 26 percent at k62 and from 1 to 38 percent at k400, and the rook fell from 86 to 54 at k400.

Limits. The probe positions are artificial, since a piece simply disappears, and the values are for 24 or more pieces only. Over the whole holdout the k400 arms' slope against material is steeper (0.48 to 0.58), so their endgame outputs are larger than this table suggests. The search does visit positions like the probe's, which is where a piece has just been lost for nothing.

## 5. What happens in the games

From the stored PGNs, leaving out the first six games of each run (`probe_chess.py`, `probe-chess.json`, `pgn_depth_scores.py`, `pgn-depth-scores.json`). Moves are the NNUE side's own moves after the book. A deficit counts when it holds for six plies, so a piece that is about to be recaptured does not count.

| net | losses | pawn down by (median move) | 300 cp down by (median move) | 300 cp down by move 10 | NNUE score when 300 cp down (median) | still above -0.50 at that point |
|---|---|---|---|---|---|---|
| control | 248 of 294 | 12 | 25.5 | 6% | -1.02 | 28% |
| 100k k62 | 54 of 54 | 5 | 11 | 48% | +0.02 | 83% |
| 100k k400 | 52 of 54 | 6 | 11.5 | 48% | -0.17 | 64% |
| 1M k62 | 49 of 54 | 5 | 10 | 55% | +0.01 | 90% |
| 1M k400 | 51 of 54 | 6 | 12 | 41% | +0.42 | 82% |

Every loss by every net has a lasting material deficit. Classical's own score reaches +1.5 and stays there by the NNUE side's move 5 to 7 for the arms and move 13 for the control.

Pairing each NNUE score with Classical's score on the same move: while Classical says the NNUE side is 3 to 6 pawns down, the arms' mean score is between -0.09 and 0.00, and the control's is -0.65. While Classical says the game is level (within half a pawn), the nets say +0.10 to +0.56. The correlation between the two engines' scores is 0.91 for the control and 0.64 to 0.81 for the arms.

**Confirmed.** The arms lose material early and their evaluation does not register it. The control holds material about twice as long and does register the loss.

**Supported.** The positive scores in level and lost positions look like a search maximizing over a noisy evaluation: the principal variation ends where the error is largest in the mover's favour. The offset is biggest for the net with the most noise in equal positions (1M k400, +0.56 at level). I have five nets and one screen, so this is a fit, not a test.

This is also where the two possible readings of "loses material" part. If the arms were only out-searched, their score would drop one or two moves after Classical's rose. It stays at zero for a deficit of three to six pawns, which is what section 4 predicts from the piece values.

## 6. Recipe differences between the control and the arms

Read from `trainer/scripts/train_candidate_net.py`, `trainer/scripts/ladder_corrected_labels.py`, `trainer/trainer/model/train.py` and the stored manifests.

| | repaired E-3 control | ladder arms |
|---|---|---|
| rows | about 36k: 50.06% Lichess (`stage1-lichess-mover-relative-v2`, 20k rows) and 49.94% Stage 2 (`stage2-quiet-sf-v1`, quiet positions labelled by Stockfish 18 at 25,000 nodes) | 100k or 1M rows of `stage1-lichess-ladder-1p3m`, Lichess only |
| holdout | 10% of the shuffled union (`train_candidate_net.py:55`, `:111-162`) | fixed block, rows 100,000 to 150,000 (`ladder_corrected_labels.py:60-61`) |
| steps | 2,000 at batch 256, about 14 passes (`:251`) | 3,125 or 31,250, 8 passes (`:59`, `:161-162`) |
| learning rate | 0.01 constant, no warmup | 0.01 with a 200-step warmup and cosine decay (`:58`, `:155-158`) |
| K | 2.773456 | 2.773456 and 1/ln(10) |
| optimizer, loss | Adam, no weight decay (`train.py:429`). MSE between `texel_sigmoid` of the prediction and of the target (`:176-190`, `:491`) | same |
| mate rows | flat 3000 cp target, weight 1.0 (`:50`, `:193-215`). About 11.5% of rows | same handling. 17 to 19% of rows |
| outcome term | none (`wdl_lambda` 1.0) | none |
| position filter | none in code. Stage 2 was chosen as quiet upstream | none (`acquire_stage1_lichess.py:83-110` takes every record that has an evaluation) |
| initial weights | seed 42 | seed 42, the same initial weights |

What the rows look like (`probe-nets.json` `datasets`, `probe-chess.json` `quietness`). The quiet test is a proxy: the side to move is in check, or has a promotion, or has a capture whose victim is worth more than the attacker or is undefended.

| | Lichess ladder rows | Stage 2 quiet rows |
|---|---|---|
| mate label | 17 to 19% | 3.4% |
| side to move in check | 7.7% | 3.1% |
| winning capture or promotion available | 22.0% | 9.0% |
| either of the last two | 28.0% | 11.8% |
| 28 or more pieces | 36% | 12% |
| 11 or fewer pieces | 21 to 25% | 35% |
| median absolute label, non-mate | 50 to 58 cp | 292 cp |
| material imbalance of 300 cp or more | 23 to 25% | 32% |
| r of material with the label, quiet rows | 0.52 | 0.85 |
| r of material with the label, non-quiet rows | 0.27 | 0.79 |
| label sign agrees with material when 200 cp or more apart, quiet rows | 73% | 97% |
| the same, non-quiet rows | 53% | 94% |

**Confirmed.** In the Lichess rows a material imbalance tells little about the label, and in the non-quiet ones its sign is a coin flip. In the Stage 2 rows material and label agree 97 percent of the time and the labels are spread over a few hundred centipawns. A 768-feature network sees material only through static piece placement, so on the Lichess rows it is being told, in effect, that material matters little.

**Supported.** This is the best available explanation for section 4, because it is the one recipe difference that points at material. It is not isolated. The schedule and the pass count differ too, and nobody has trained the control's data with the ladder's schedule or the ladder's data with a quiet filter (experiment 2).

**Confirmed, from outside Vex** (`external-nnue-practice.md`, read 2026-12-02 by a research agent from the linked sources. I did not re-read every citation myself). Both reference trainers drop these positions by default. nnue-pytorch skips an entry when the stored move is a capture or the side to move is in check (`data_loader/cpp/training_data_loader.cpp`, `filtered = True`) and subsamples scores of 1000 and above. bullet's `examples/simple.rs` keeps a position only from ply 16 on, not in check, with a score of 10000 or less and a best move that is not a capture. Neither feeds a flat mate target into a sigmoid loss. Our loss scale of 62.6 cp has no counterpart in either, and their plain-sigmoid scale is about 400.

**Hypothesis.** The first N records of the Lichess file are not a random sample of it. The exporter does an unsorted collection scan and the Lichess client's upload rule outside studies admits only non-mate evaluations under 99 cp, yet this slice is 18 percent mates. I did not check the rest of the file.

**Hypothesis.** The flat 3000 cp mate target is harmful beyond its share of rows. A mate row with level material is, to this network, a target of 0 or 1 that nothing in the input explains. I did not measure its share of the gradient.

## 7. Inference cost and search interaction

Depth from the PGN move comments, both sides on the same clock (`pgn-depth-scores.json`, games after the first six):

| net | NNUE depth, moves 1 to 3 | Classical depth, moves 1 to 3 | NNUE depth, later moves | Classical depth, later moves |
|---|---|---|---|---|
| control | 9.7 | 10.4 | 8.7 | 9.5 |
| 100k k62 | 8.9 | 10.4 | 8.2 | 8.9 |
| 100k k400 | 9.1 | 10.2 | 8.3 | 9.3 |
| 1M k62 | 9.2 | 10.4 | 8.3 | 9.2 |
| 1M k400 | 8.9 | 10.3 | 8.5 | 9.5 |

**Confirmed.** Median move time is the same for both sides (0.15 to 0.16 s) and the NNUE side is 0.8 to 1.4 plies shallower. No game ended on time or on an illegal move.

**Confirmed.** In the first six games of each run, the first three moves reach depth 2.1 to 3.0 for NNUE and 5.7 to 7.4 for Classical. The first game of the control run opens with the NNUE side at depth 1, 2, 3, 3 and a pawn dropped on its second move. The bench warms the JIT before it measures (`engine-uci/src/main/java/coeusyk/game/chess/uci/BenchMain.java:82-88`), so the recorded NPS ratio does not show this. Why the cold NNUE path is so much slower was not investigated. The Vector API running before C2 compiles it is the obvious suspect and is a hypothesis.

**Hypothesis.** The control's 0.5 to 0.7 ply advantage over the arms in the opening, at the same inference cost, means the evaluation itself changes the tree. The PGNs have no node counts, so I cannot separate NPS from nodes per ply.

The constants below are in centipawns in `Searcher.java` (`engine-core/src/main/java/coeusyk/game/chess/core/search/`, with the evaluators under `core/eval/` and `UciApplication.java` under `engine-uci/src/main/java/coeusyk/game/chess/uci/`). The last column is what they are worth in a net's own pawns, using the pawn values of 14 to 31 cp from section 4.

| constant | value | in net pawns |
|---|---|---|
| futility margins (`:50-51`) | 150, 300 | 5 to 21 |
| razoring margins (`:52-53`) | 300, 600 | 10 to 43 |
| quiescence delta: captured piece value plus `DELTA_MARGIN` (`:88-89`, `:2014`) | 100 to 900 plus 200 | 10 to 79 |
| aspiration window (`:47`) | 25 | 0.8 to 1.8 |
| correction history cap (`:75-77`, `:1188`) | +/- 32 | 1.0 to 2.3 |

**Supported, by arithmetic only.** Against an evaluation in which a queen is 75 to 200 cp, the futility, razoring and delta tests almost never fire, so the NNUE side loses the pruning that Classical gets from them. That is safe and slow, and it is a candidate for part of the depth gap. The correction history term can move the static evaluation by more than a pawn of the net's own scale, and the roadmap already calls it close to a sign bit (section 3.6 there). Null move needs only `staticEval >= beta` (`:1547-1560`), which a side-to-move term as large as a pawn makes easier to satisfy on both sides. None of this was run.

**Confirmed.** The NNUE evaluator returns the raw network output (`NnueEvaluator.java:216-227`). It has no mop-up term, no draw scaling and no separate tempo. Classical has all three (`Evaluator.java:270`, `:281`).

## 8. Quantization, range and export

| net | float against integer, RMSE cp | r | knight-removal delta, float | integer | delta RMSE | accumulators at or above QA | FT weights rounding to zero |
|---|---|---|---|---|---|---|---|
| control | 5.3 | 0.994 | 68.5 | 66.2 | 3.3 | 0% | 21% |
| 100k k62 | 4.4 | 0.992 | 22.5 | 22.4 | 1.8 | 0% | 23% |
| 100k k400 | 5.2 | 0.997 | 57.6 | 57.5 | 2.3 | 0% | 16% |
| 1M k62 | 9.4 | 0.978 | 41.9 | 41.0 | 4.4 | 0% | 18% |
| 1M k400 | 9.3 | 0.992 | 64.4 | 63.9 | 5.4 | 0% | 15% |

**Confirmed.** Stage 0 parity (417 of 417) says the Java integer evaluation equals the Python integer evaluation. It says nothing about how good the evaluation is, and it does not compare integer with float. That comparison is the table above: the integer net loses 4 to 9 cp RMSE and keeps the piece values. Quantization is not what scrambled them. The float checkpoints already have the rook below the bishop.

**Confirmed.** Nothing saturates. The largest accumulator value is 33 to 55 against a clip at 127, so the clipped ReLU acts as a plain ReLU, and the feature-transformer weights sit at an RMS of 1.7 to 3.2 integer units. This is the same under-use of range that #265 looked at. An error of 2 to 5 cp on a difference is 7 to 32 percent of these nets' pawn, so it will matter once the evaluation is good enough for pawn-level precision to decide games. It is not the present problem.

**Confirmed.** The feature-transformer weights are still correlated with their initial values at 0.32 to 0.59 (`distance_from_initialisation`). They start as N(0, 1) in integer units (`network.py:110`, the `EmbeddingBag` default), and the trained RMS is only 1.7 to 3.2. **Hypothesis:** rarely active features keep their initial noise, with no weight decay to remove it, and that adds to the evaluation noise in section 4. I did not count feature activations.

**Confirmed.** The exported nets map to the right checkpoints (sha256 of each `checkpoint.pt` against `source_checkpoint_sha256` in the sidecars), so the matches played the nets they were meant to play. The arms' manifests have an empty `dataset_composition`, which is a provenance gap and has no effect on the result. Incremental accumulator updates are covered by `NnueIncrementalVsRebuildFuzzTest` and the debug-mode tests. I did not rerun them.

## 9. Summary by status

Confirmed defects or facts:

1. The selection metric (headline Pearson) is dominated by mates and large labels, a material count reaches 0.555 on it, and it ranks the nets differently from a rank metric on non-mate rows.
2. The ladder arms have disordered piece values and evaluation noise as large as a minor piece. The control does not.
3. The arms lose material by move 5 to 12 without their score registering it.
4. The training rows are unfiltered: 18 percent mates at a flat 3000 cp, 8 percent in check, 22 percent with a winning capture.
5. The NNUE side is 0.8 to 1.4 plies shallower at equal time, and the first game of each engine process is played at depth 2 to 3.
6. The control and the arms differ in data source, schedule, passes and holdout, so the ladder could not isolate any one of them.
7. `texel_sigmoid` overflow at K 2.773456 (#359, fixed in `5e5d5fd`).

Supported mechanisms:

1. Material-to-noise ratio decides these games, and it is worse in the arms than in the control.
2. The Lichess rows as sampled teach a weak link between material and evaluation. The Stage 2 quiet rows teach a strong one.
3. The search adds optimism on top of a noisy evaluation.
4. Centipawn search margins are inert against a compressed evaluation, which costs depth.

Hypotheses not tested:

1. A quiet filter and mate exclusion at the same row count restore ordered piece values.
2. 5M or 50M rows of the same distribution fix it. The 100k to 1M step is evidence against relying on this.
3. The head of the Lichess file is a biased slice.
4. Initial weight noise, the flat mate target and the pawn-sized side-to-move term each add measurable harm.
5. The cold-start slowdown comes from the Vector API path before compilation.

Not supported by anything here: an architecture limit, a quantization or export defect, an orientation or parity defect.

## 10. The three diagnostic experiments, ranked

### 1. A zero-game evaluation scoreboard with Classical as the reference

Cost: minutes of one thread. No training and no games.

Most of it exists now as `probe_nets.py` and `probe_chess.py`. Two things are missing. The first is Classical on the same probe positions, through the engine's `eval` command (`UciApplication.java:313`), which `trainer/scripts/screen_stage0.py:116-121` already drives for NNUE. The second is the same probe on positions taken from the stored Stage 1 PGNs, so that the numbers are also on the distribution the engine plays.

Procedure:

1. `cd trainer`, then `nice -n 19 .venv/bin/python ../docs/engineering/investigations/2026-12-02-nnue-ladder-failure-mechanism-data/probe_nets.py OUT.json`. It must reproduce `probe-nets.json`.
2. Add a Classical column: send the probe FENs and their piece-removed twins to the jar with `EvalType=Classical` and read `eval`.
3. Repeat on about 4,000 positions sampled from `tools/output/nnue-ladder-stage1-2026-12-02/*/match.pgn` between the NNUE side's moves 3 and 15.

What it decides: whether Classical's ratios are in fact several times the nets', and what a net must show before a match is worth running. A net that fails it cannot be expected to hold material, so this replaces the 60-game screen as the first gate.

Acceptance, as a gate for any future net: mean piece values ordered pawn < knight <= bishop < rook < queen, pawn removal raises the evaluation in under 5 percent of positions, and knight over the equal-position SD (20 to 27 pieces) is at least 1.5. The control passes all three today (2.3 percent, 1.7) and every arm fails. Raise the 1.5 once Classical's value is known. If Classical itself scored under 1.5 on step 2, the ratio would be the wrong measure and I would drop it.

### 2. A data ablation at fixed size, judged by the scoreboard

Cost: three training runs of 20 to 30 seconds each, plus one pass of the quiet proxy over about 150k rows. No games unless a net passes experiment 1.

Arms, all at seed 42, 8 passes, warmup and cosine, K = 1/ln(10):

- A. The existing 100k k400 arm, as the baseline.
- B. 100k Lichess rows that pass the proxy filter in `probe_chess.py` (not in check, no winning capture or promotion) and are not mate-labelled.
- C. The control's own 36k rows with the ladder's schedule.

Reading it. If C keeps ordered piece values, the control's advantage is its data and not its constant learning rate or extra passes. If B's piece values are ordered and its pawn error falls under 5 percent, the filter is the fix and the next set should be acquired with it (the Lichess records carry a PV, so the stored best move can replace the proxy). If B stays disordered, the filter is not enough and the labels themselves or the 768-feature representation come next. A B that passes goes to a match at the settings of experiment 3.

Acceptance: B passes the three gates of experiment 1. Falsifier for the data-distribution mechanism: C fails the gates, or B is no better than A on all three.

This is a three-arm test of one question. It is not a training matrix and it should not grow into one before it is read.

### 3. A fixed-node match, to bound what throughput is worth

Cost: about 400 games with no training. The games are node-limited, so they are short and time-independent, but they still must not run beside another match.

Design: the same jar on both sides, `EvalType=NNUE` against `EvalType=Classical`, `Threads=1`, `Hash=16`, `noob_3moves.epd`, seed 353, the Stage 1 adjudication settings, and a node limit per move for both sides in place of the clock. Use 50,000 nodes, which is about what Classical searches per move at 5+0.05 by the roadmap's estimate. Two nets, 200 games each: the control and the 1M k62 arm. Record depth per move as well as the result.

The engine already takes `go nodes` (`UciApplication.java:1437`, `Searcher.java:421`). `tools/fixed_count_match.py` and `tools/sprt_linux.py:118` only pass `tc=`, so the launcher needs a nodes option (`tc=inf nodes=50000` for Cute Chess). That is a tools change, not an engine change.

Why it discriminates. At equal nodes the NNUE side's slower inference and its cold start cost nothing, so the score isolates evaluation quality together with tree shape. The depth per move at equal nodes then separates those two: if NNUE reaches the same depth as Classical on the same nodes, the timed depth gap is all NPS, and if it is still shallower, the evaluation is inflating the tree.

Reading it, with thresholds fixed before the run. The timed control score is 0.125.

- Score at fixed nodes of 0.25 or less for both nets: evaluation weakness dominates, and speed work on NNUE inference cannot rescue these nets. This is what sections 4 and 5 predict.
- Score of 0.40 or more: throughput dominates, and sections 4 and 5 are wrong about what decides the games.
- Between: both contribute, and the gap to the timed score is the measured cost of throughput.

At 200 games the standard error is about 0.025 at these scores, enough to separate 0.125 from 0.25.

It ranks third because sections 4 and 5 already make the first outcome likely, so it has the lowest expected surprise of the three and it is the only one that costs match time. It is still worth running once, because it turns the throughput question from an argument into a number and tells whether later screens should be node-limited.

## 11. What I would not do yet

- Acquire 5M or 50M rows of the same unfiltered distribution. The 100k to 1M step made the pawn error worse at both scales.
- Change the feature set or the architecture. The control shows the present one can hold ordered material.
- Retune search margins for NNUE. The evaluation has to pass experiment 1 first, or the margins would be fitted to noise.
- Screen any net by a 60-game timed match before it passes the zero-game gate.

## 12. Reproduction

All in `2026-12-02-nnue-ladder-failure-mechanism-data/`. Inputs are the checkpoints under `trainer/outputs/ladder-2026-12-02/`, the datasets under `trainer/outputs/datasets/` and the PGNs under `tools/output/nnue-ladder-stage1-2026-12-02/`. None of these are in git.

| file | what it does | how to run |
|---|---|---|
| `probe_nets.py`, `probe-nets.json` | dataset shape, holdout fit against a material count, piece-removal and side-to-move probes, float against integer, distance from the initial weights | from `trainer/`, with `.venv/bin/python` |
| `dump_stage2.py` | writes the Stage 2 rows as CSV for the next script | from `trainer/`, with `.venv/bin/python` |
| `probe_chess.py`, `probe-chess.json` | quiet proxy and material against label for both row sources, material timeline of the Stage 1 games | from the repository root, `uv run --no-project --with chess --with numpy python ...` |
| `pgn_depth_scores.py`, `pgn-depth-scores.json` | depth, move time and score per side from the PGNs | from the repository root, `python3 ...` |
| `external-nnue-practice.md` | what nnue-pytorch, bullet, Stockfish and the Lichess sources do, with links, and a list of what could not be verified | reference only |

`probe_nets.py` uses rows 100,000 to 150,000 of the ladder CSV without the 24 rows that `common_holdout` drops, so its headline correlations match the arm records to three decimals and not four.

## 13. Sources

- Internal: `docs/architecture/research/2026-12-02-playing-strength-roadmap.md` (added to develop from commit `f712a85` on the branch `phase/22-classical-screen`), `docs/engineering/investigations/2026-12-02-nnue-ladder-calibration.md`, `docs/engineering/investigations/2026-11-27-nnue-strength-assessment.md`, `dev-entries/phase-22.md` (entries of 2026-12-02), issues #353, #358, #359, #265.
- nnue-pytorch: https://github.com/official-stockfish/nnue-pytorch/blob/master/data_loader/cpp/training_data_loader.cpp and https://github.com/official-stockfish/nnue-pytorch/blob/master/docs/nnue.md
- bullet: https://github.com/jw1912/bullet/blob/main/examples/simple.rs and https://github.com/jw1912/bullet/blob/main/docs/3-data.md
- Lichess evaluation database: https://database.lichess.org/#evals, the exporter at https://github.com/lichess-org/database/blob/master/src/main/scala/Evals.scala and the client upload rule at https://github.com/lichess-org/lila/blob/master/ui/analyse/src/evalCache.ts
- Stockfish: https://github.com/official-stockfish/Stockfish/blob/master/src/evaluate.cpp

The full list with quoted code and the unverified items is in `external-nnue-practice.md`.

## 14. Errata and validation (2026-12-02, added by the owner's session, sections 1 to 13 above are unchanged)

Reproduction. `probe_nets.py` was rerun from the stored checkpoints and datasets on one thread at low priority (20 seconds). Its output equals `probe-nets.json` leaf for leaf, with one exception that is not a difference: a `nan` compared with a `nan` in `pearson_material_balanced_rows` for the material-only predictor.

Correction 1, piece order. Sections 1 (point 2), 4 and 9 say every arm has the rook at or below the bishop. That is wrong for the 100k k400 arm. Its mean drops are pawn 31, knight 58, bishop 82, rook 86 and queen 181, with a pawn-removal error rate of 1.2 percent (`probe-nets.json`, `piece_removal_and_tempo`, `100k-k400`). Its bishop and rook are within noise of each other (SDs near 30 cp), but the order is not inverted. The other three arms are disordered as stated: 100k k62 has rook 34 against bishop 34, 1M k62 has rook 50 against bishop 63, and 1M k400 has rook 54 against bishop 92. So the right statement is that three of the four arms have the rook at or below the bishop, and the 100k k400 arm is ordered on piece values but fails the noise gate below.

Correction 2, the phase of the equal-position SD. The knight-over-SD and rook-over-SD columns in section 4 divide the removal drops, which were measured on rows with 24 or more pieces, by an SD taken on rows with 20 to 27 pieces. Those are different phases, and the SD falls a lot with piece count for the k400 arms (control 41, 100k k400 109, 1M k400 107 at 20 to 27 pieces, against 29, 41 and 40 at 28 or more). `validate_phase_sd.py` recomputes the SD on the same equal-material rows (non-mate, label within 30 cp, 7,877 rows) split by phase. Of those rows 5,844 have 28 or more pieces, 824 have 24 to 27 and 1,169 have 20 to 27, so the 20 to 27 bucket in section 4 rests on few rows and the 24 to 27 bucket on fewer.

Prediction SD and knight-removal drop over that SD, by phase:

| net | SD, 20 to 27 (as in section 4) | SD, 24 or more (matches the probe) | SD, 28 or more | knight over SD, 20 to 27 | knight over SD, 24 or more | knight over SD, 28 or more |
|---|---|---|---|---|---|---|
| control | 41.3 | 30.9 | 29.2 | 1.66 | 2.22 | 2.34 |
| 100k k62 | 35.7 | 26.3 | 25.2 | 0.62 | 0.85 | 0.88 |
| 100k k400 | 109.1 | 50.1 | 41.0 | 0.53 | 1.16 | 1.41 |
| 1M k62 | 47.4 | 28.9 | 26.7 | 0.87 | 1.43 | 1.55 |
| 1M k400 | 106.6 | 48.2 | 39.6 | 0.60 | 1.32 | 1.61 |

What this changes. The ratios in section 4 were computed against the wrong phase and understate every net's ratio, by up to a factor of 2.2 (100k k400 and 1M k400). On the phase that matches the removal probe, the control is at 2.22, 100k k62 at 0.85, 100k k400 at 1.16, 1M k62 at 1.43 and 1M k400 at 1.32. The ordering that section 4 implied (k62 arms above their k400 partners) reverses at 100k and does not hold at 1M. The statement that every arm fails the 1.5 gate holds at 24 or more pieces, but only barely for 1M k62 (1.43), and it does not hold at 28 or more pieces, where 1M k62 (1.55) and 1M k400 (1.61) pass it. Nothing here shows the arms are fine: at 24 or more pieces all four sit below the control, and the swing between positions that the labels call equal is still about as large as a knight (ratio 0.85 to 1.43). It does mean the 1.5 threshold in section 10 is not meaningful until it is stated per phase and checked against Classical, which section 10 already asks for. I treat all three thresholds in section 10 as provisional.

Third-party copies. Two untracked third-party files, `cb.py` and `df.rs`, were found in the repository root, were never committed, and have been moved out of the repository. `external-nnue-practice.md` keeps the upstream links and commits.
