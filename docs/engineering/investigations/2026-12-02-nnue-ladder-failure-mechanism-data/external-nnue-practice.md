# External NNUE training practice: primary-source facts for comparison with our recipe

All sources were read on 2026-12-02. Code was read at these revisions, so line numbers refer to them:

- official-stockfish/nnue-pytorch, branch master at commit 4582ecc6542b10e603db24b5c930abc2018e6271 (2026-11-30). One historical revision is also quoted: bf1e43a69aecd60af7e5fa9e7ccad90a763ea1d3 (last change to train.py before June 2024).
- jw1912/bullet, branch main at commit d8a6bee2654fa47c2ac826a5562d72287d703016 (2026-11-27).
- official-stockfish/Stockfish, branch master at commit 96b1f64ec4b4bf725e6e5443fe99d14bac003f81 (2026-11-30), plus the `tools` branch for the data generator.
- cosmobobak/viriformat (branch main), lichess-org/lila (branch master), lichess-org/database (branch master): branch heads on the read date, commit not pinned.
- https://database.lichess.org/#evals as served on the read date.

Labels used below. FACT means I read it in the cited code or first-party doc. INFERENCE means my own reasoning or arithmetic on top of cited facts. LORE means community knowledge that I could not confirm from a primary source.

Our recipe, for reference: (768 -> 256) x 2 -> 1, clipped activation, QA=127, QB=64, Adam-style optimizer, batch 256, lr 0.01 with warmup and cosine decay, 8 passes over 100k or 1M positions (3k to 31k steps), MSE between sigmoid(prediction / K) and sigmoid(label / K) with K about 62.6 cp or 400 cp, labels are the first N records of the Lichess evaluation database, no game result, mates mapped to a large cp value, quiet filtering unknown.

## 1. Position filtering

### nnue-pytorch

FACT. The skip predicate is `make_skip_predicate` in `data_loader/cpp/training_data_loader.cpp` (lines 914 to about 1150). The core of it, in order of evaluation:

```cpp
if (e.score == VALUE_NONE)            // VALUE_NONE = 32002
    return true;
if (skip_placeholder_zero)            // score 0 used as a placeholder in a decisive game after a large score
    return true;
// Hard Early Ply Filter
if (e.ply <= config.early_fen_skipping)
    return true;
if (config.random_fen_skipping && (prng() < random_skip_threshold))
    return true;
if (config.filtered && (e.isCapturingMove() || e.isInCheck()))
    return true;
if (config.wld_filtered)
{
    uint64_t wld_skip_threshold =
      static_cast<uint64_t>((1.0 - e.score_result_prob()) * static_cast<double>(~0ULL));
    if (prng() < wld_skip_threshold)
        return true;
}
if (config.decided_score > 0 && std::abs(e.score) >= config.decided_score
    && prng() < decided_skip_threshold)
    return true;
if (config.simple_eval_skipping > 0
    && std::abs(e.pos.simple_eval()) < config.simple_eval_skipping)
    return true;
// Soft Early Ply Filter (probabilistic, below soft_early_fen_skipping plies)
```

After that there is a piece-count rebalancing step that rejects positions so the piece-count histogram approaches a target spline (`pc_y0` to `pc_y4`), with `max_pc_skip_rate = 0.975`.
Source: https://github.com/official-stockfish/nnue-pytorch/blob/master/data_loader/cpp/training_data_loader.cpp

FACT. "Smart fen skipping" is exactly the `filtered` flag: the position is dropped when the move stored with it (the best move played from it) is a capture, or the side to move is in check. `isCapturingMove` and `isInCheck` are defined in `data_loader/cpp/lib/training_data_entry.h`:

```cpp
[[nodiscard]] bool isCapturingMove() const
{
    return pos.pieceAt(move.to) != chess::Piece::none() &&
           pos.pieceAt(move.to).color() != pos.pieceAt(move.from).color(); // Exclude castling
}
```

Source: https://github.com/official-stockfish/nnue-pytorch/blob/master/data_loader/cpp/lib/training_data_entry.h

FACT. Defaults, from `DataloaderSkipConfig` in `data_loader/config.py`, all enabled by default:

| Field | Default | Docstring |
|---|---|---|
| `filtered` | `True` | "If disabled, no smart fen skipping will be done." |
| `wld_filtered` | `True` | "If disabled, no WLD-based fen skipping will be done." |
| `random_fen_skipping` | `3` | "Skip a random fraction of positions. 0 = disabled." (skip probability is N / (N + 1), so 3 keeps one position in four) |
| `early_fen_skipping` | `18` | "Skip positions from the start of the game. -1 = disabled." |
| `soft_early_fen_skipping` | `32` | soft probabilistic filter up to this ply, controlled by `ply_x1..ply_y4` |
| `simple_eval_skipping` | `-1` | "Skip positions based on simple eval. -1 = disabled." |
| `decided_score` | `1000` | "Positions whose \|score\| is at least this are kept with probability `decided_accept`. 0 = disabled." |
| `decided_accept` | `0.3` | acceptance probability for those positions |
| `tree_sample_accept` | `0.12` | acceptance probability for search-tree samples (ply 9999) |

Source: https://github.com/official-stockfish/nnue-pytorch/blob/master/data_loader/config.py

FACT. The WLD filter is a down-weighting by eval versus result agreement. `score_result_prob()` returns the probability, under a win rate model, of the game result that actually happened given the stored score, and the position is kept with that probability. So a position scored as winning in a game that was lost is mostly dropped. The model in `training_data_entry.h` uses `double x = std::clamp(double(100 * score) / 208, -2000.0, 2000.0);` and has the comment "tweak wdl model, deviating from fishtest results, but yielding improved training results" on `b *= 1.5`.
Source: https://github.com/official-stockfish/nnue-pytorch/blob/master/data_loader/cpp/lib/training_data_entry.h (lines 66 to 103)

FACT. In the historical CLI (commit bf1e43a) the same things were flags: `--no-smart-fen-skipping` ("If used then no smart fen skipping will be done. By default smart fen skipping is done."), `--no-wld-fen-skipping`, `--random-fen-skipping` default 3, `--early-fen-skipping` default -1. The deprecated `--smart-fen-skipping` help text reads "If enabled positions that are bad training targets will be skipped during loading."
Source: https://github.com/official-stockfish/nnue-pytorch/blob/bf1e43a69aecd60af7e5fa9e7ccad90a763ea1d3/train.py (lines 53 to 63)

### Stockfish data generator (tools branch)

FACT. `generate_training_data` does self-play with fixed depth or node searches. Its documented filters are at generation time: `write_min_ply` ("minimum ply for which the training data entry will be emitted. Default: 16."), `write_max_ply` (default 400), and `eval_limit` ("evaluations with higher absolute value than this will not be written and will terminate a self-play game. Should not exceed 10000 which is VALUE_KNOWN_WIN, but is only hardcapped at mate in 2 (~30000). Default: 3000"). The generator code comments the early-ply cut: "Discard stuff before write_minply is reached because it can harm training due to overfitting. Initial positions would be too common."
Sources: https://github.com/official-stockfish/Stockfish/blob/tools/docs/generate_training_data.md and https://github.com/official-stockfish/Stockfish/blob/tools/src/tools/training_data_generator.cpp (lines 334 to 366)

INFERENCE. The generator itself does not drop captures or checks. That filtering is left to the trainer's loader, which is possible because the binpack stores the move played and the game result with every position.

### bullet

FACT. bullet's docs say filtering is required for binpack data: "Binpacks stores entire games contiguously to achieve great compression and hence need a filter function to be passed to remove e.g. noisy positions."
Source: https://github.com/jw1912/bullet/blob/main/docs/3-data.md (section "Binpacks")

FACT. The filter shown in `examples/simple.rs` for Stockfish binpacks keeps a position only when all of these hold:

```rust
fn filter(entry: &TrainingDataEntry) -> bool {
    entry.ply >= 16
        && !entry.pos.is_checked(entry.pos.side_to_move())
        && entry.score.unsigned_abs() <= 10000
        && entry.mv.mtype() == MoveType::Normal
        && entry.pos.piece_at(entry.mv.to()).piece_type() == PieceType::None
}
```

That is: ply at least 16, side to move not in check, absolute score at most 10000, best move is a normal move (no promotion, castling or en passant), and best move is not a capture.
Source: https://github.com/jw1912/bullet/blob/main/examples/simple.rs (lines 96 to 102)

FACT. For Viriformat data, `simple.rs` uses `ViriFilter::Builtin(Filter::default())`. The viriformat crate's `Filter::default()` is `min_ply: 16, min_pieces: 4, max_eval: 31339, filter_tactical: true, filter_check: true, filter_castling: false, max_eval_incorrectness: u32::MAX, random_fen_skipping: false`. The field docs: "Filter out positions where a tactical move was made", "Filter out positions that are in check", "Filter out positions where eval diverges from WDL by more than this value". A position is filtered when `eval.unsigned_abs() >= self.max_eval`.
Source: https://github.com/cosmobobak/viriformat/blob/main/src/dataformat.rs (lines 50 to 131 and 178 to 235)

FACT. bullet's "advanced" (SOTA) example tightens this: `min_ply: 16, min_pieces: 4, filter_tactical: true, filter_check: true, filter_castling: true, max_eval: 10000, max_eval_incorrectness: 2500, random_fen_skipping: true, random_fen_skip_probability: 0.15`, plus a piece-count acceptance step that pushes the piece-count histogram toward a target distribution.
Source: https://github.com/jw1912/bullet/blob/main/examples/advanced/filter.rs (lines 46 to 77)

FACT. The plain `DirectSequentialDataLoader` ("bulletformat") path in `simple.rs` applies no filter at load time. Any filtering has to have happened when the file was produced.
Source: https://github.com/jw1912/bullet/blob/main/examples/simple.rs (line 108), https://github.com/jw1912/bullet/blob/main/docs/3-data.md (section "ChessBoard aka bulletformat")

### What the docs say about why

FACT. Neither nnue-pytorch's docs nor bullet's docs spell out the quiescence-search argument. nnue-pytorch's `docs/nnue.md` explicitly scopes itself out: it "DOES NOT contain ... datasets, optimizers, hyperparameters". The closest first-party statements I found are:

- nnue-pytorch `docs/nnue.md`, section "Deduplicating features": "Since evaluation is not called in check, attacks to a king are also redundant".
- Stockfish `src/evaluate.cpp`, `Eval::evaluate`: `assert(!pos.checkers());` as the first statement. The static eval is never invoked for a position in check.
- Stockfish `src/search.cpp`: in `search` the comment "Skip early pruning when in check" guards the branch that skips static eval (line 836). In `qsearch`, when in check `bestValue = futilityBase = -VALUE_INFINITE` (no stand pat), otherwise the static eval is the stand-pat score: "Stand pat. Return immediately if static value is at least beta" (line 1780).
- bullet `docs/3-data.md`: filters exist "to remove e.g. noisy positions".
- nnue-pytorch old CLI help: skipped positions are those "that are bad training targets".

Sources: https://github.com/official-stockfish/nnue-pytorch/blob/master/docs/nnue.md , https://github.com/official-stockfish/Stockfish/blob/master/src/evaluate.cpp (lines 40 to 48), https://github.com/official-stockfish/Stockfish/blob/master/src/search.cpp

INFERENCE. The usual explanation (the search only trusts the static eval at quiet nodes because quiescence search resolves captures first, so a net should be trained on positions where the best move is quiet and the side to move is not in check) is consistent with all of the above, and both trainers implement exactly that filter by default, but I could not find it written as a rationale in either trainer's documentation. Chessprogramming wiki pages on quiescence search and NNUE are pointers only.

### Relevance to our recipe

INFERENCE. The Lichess evaluation records carry a principal variation (`line`), so the nnue-pytorch and bullet filter (drop positions where the first PV move is a capture or promotion, drop positions in check) can be reproduced on that data. The early-ply filter (ply at least 16 or 18) cannot be reproduced exactly, because the Lichess FEN "only contains pieces, active color, castling rights, and en passant square" and has no move counters (see section 5). The WLD filter cannot be reproduced at all, because there is no game result.

## 2. Label and loss

### nnue-pytorch

FACT. The loss is `calculate_sf_loss` in `model/nnue.py` (lines 50 to 84):

```python
def calculate_sf_loss(scorenet, score, outcome, loss_params, actual_lambda):
    score = remap_tablebase_score(score, base=loss_params.tb_remap_base, scale=loss_params.tb_remap_scale, decay=loss_params.tb_remap_decay)

    # convert the network and search scores to an estimate match result
    # based on the win_rate_model, with scalings and offsets optimized
    q = (scorenet - loss_params.in_offset) / loss_params.in_scaling
    qm = (-scorenet - loss_params.in_offset) / loss_params.in_scaling
    qf = 0.5 * (1.0 + q.sigmoid() - qm.sigmoid())

    s = (score - loss_params.out_offset) / loss_params.out_scaling
    sm = (-score - loss_params.out_offset) / loss_params.out_scaling
    pf = 0.5 * (1.0 + s.sigmoid() - sm.sigmoid())

    # blend that eval based score with the actual game outcome
    # (search-tree samples, outcome > 1, have none and use the score alone)
    t = torch.where(outcome > 1.0, pf, outcome)

    pt = pf * actual_lambda + t * (1.0 - actual_lambda)

    # use a MSE-like loss function
    loss = torch.pow(torch.abs(pt - qf), loss_params.pow_exp)
    if loss_params.qp_asymmetry != 0.0:
        loss = loss * ((qf > pt) * loss_params.qp_asymmetry + 1)

    weights = 1 + (2.0**loss_params.w1 - 1) * torch.pow((pf - 0.5) ** 2 * pf * (1 - pf), loss_params.w2)
    loss = (loss * weights).sum() / weights.sum()
    return loss
```

Before the loss, the raw network output is scaled: `scorenet = scorenet * self.model.quantization.nnue2score` (line 435), with `nnue2score: float = 600.0` in `QuantizationConfig`.
Sources: https://github.com/official-stockfish/nnue-pytorch/blob/master/model/nnue.py , https://github.com/official-stockfish/nnue-pytorch/blob/master/model/quantize.py (line 71)

FACT. Default constants, from `LossParams` in `model/config.py` (lines 96 to 120):

| Parameter | Default | Meaning per docstring |
|---|---|---|
| `in_offset` | 285.2706341467852 | offset for conversion to win on input (network side) |
| `in_scaling` | 295.6539508488627 | scaling for conversion to win on input |
| `out_offset` | 289.1258344152218 | offset for conversion to win on output (label side) |
| `out_scaling` | 379.98724077106635 | scaling for conversion to win on output |
| `pow_exp` | 2.4340402395048404 | "exponent of the power law used for the mean error" |
| `qp_asymmetry` | 0.22866886710086187 | "Adjust loss if q (prediction) > p (reference)" |
| `w1`, `w2` | 0.0, 0.5 | weight boost (w1 = 0 means all weights are 1) |
| `tb_remap_base`, `tb_remap_scale`, `tb_remap_decay` | 4000.0, 4000.0, 0.85 | tablebase and mate score remap |
| `lambda` | 1.0 | "1.0=train on evaluations, 0.0=train on game results, interpolates between (default=1.0)." |

Source: https://github.com/official-stockfish/nnue-pytorch/blob/master/model/config.py

FACT. So the nnue-pytorch target is not `sigmoid(cp / K)`. Both prediction and label go through a win-draw-loss shaped transform, `0.5 * (1 + sigmoid((x - offset) / scaling) - sigmoid((-x - offset) / scaling))`, which is an expected score built from a win probability and a loss probability that are each a shifted logistic. The scale for the prediction (about 296) differs from the scale for the label (about 380). The units of `score` are Stockfish internal units as stored in the binpack, not normalized UCI centipawns (the loader's own win rate model converts with `100 * score / 208`).

FACT. Historical values (commit bf1e43a, `model.py` lines 297 to 315): `in_scaling = 340`, `out_scaling = 380`, `offset = 270`, `nnue2score = 600.0`, `loss = torch.pow(torch.abs(pt - qf), 2.5).mean()`. The docs say "in practice, the exponent can be >2. Higher exponents give more weight towards precision at a cost of accuracy. Stockfish networks had good training results with an exponent of 2.6 for example."
Sources: https://github.com/official-stockfish/nnue-pytorch/blob/bf1e43a69aecd60af7e5fa9e7ccad90a763ea1d3/model.py , https://github.com/official-stockfish/nnue-pytorch/blob/master/docs/nnue.md (section "Mean Squared Error (MSE)")

FACT. The doc-level description of the simple version matches our loss shape, with a scale near 400: "`scaling_factor = 410 # this depends on the engine, and maybe even on the data`" and "`scaling = ... # depends on the engine and data. Determines the shape of the sigmoid that transforms the evaluation to WDL space. Stockfish uses values around 400`", then `wdl_eval_model = sigmoid(model(...) / scaling)`, `wdl_eval_target = sigmoid(target / scaling)`, `wdl_value_target = lambda_ * wdl_eval_target + (1 - lambda_) * game_result`, `loss = (wdl_eval_model - wdl_value_target)**2`. On why WDL space: "It's of course possible to apply the loss function directly on the evaluation value (in CP-space), but this can lead to large gradients (or a lot of hyperparameter tuning), restricts the set of loss functions available, and doesn't allow using results for loss." and "This transformation also has the nice effect that large evaluations become 'closer' together, which aligns well with the real play, where large evaluations don't need to be that precise."
Source: https://github.com/official-stockfish/nnue-pytorch/blob/master/docs/nnue.md (sections "Converting the evaluation from CP-space to WDL-space", "Using results along the evaluation", "Mean Squared Error (MSE)")

FACT. Lambda. `LambdaController` docstring: "lambda_ = 0.0 - purely based on game results; 0.0 < lambda_ < 1.0 - interpolated score and result; lambda_ = 1.0 - purely based on search scores". The default is 1.0 (eval only). The Stockfish recipe linked from the README (vondele/nettest `threats.yaml`) sets `start-lambda: 1.0`, `end-lambda: 1.0` with `lambda-cycle-delta: -0.3` and `lambda-cycle-warmup-pct: 0.25`, so lambda dips by up to 0.3 during a cosine cycle and returns to 1.0. The same recipe uses `out-scaling: 228`, `out-offset: 366`, `in-scaling: 295.65...`, `in-offset: 285.27...`, `pow-exp: 2.434...`.
Sources: https://github.com/official-stockfish/nnue-pytorch/blob/master/model/lambda_utils.py , https://github.com/vondele/nettest/blob/master/threats.yaml (lines 106 to 121)

FACT. Large evals and mates in nnue-pytorch:

- `VALUE_NONE` (32002) entries are skipped outright (loader).
- Positions with `abs(score) >= decided_score` (default 1000 internal units) are kept with probability 0.3 (loader).
- Mate and tablebase scores are remapped before the loss by `remap_tablebase_score`: for `abs(score) >= 32000 - 245`, `plies = 32000 - abs(score)` and the label becomes `sign * (base + decay**plies * scale)`, which with defaults is between 4000 and 8000 internal units. Because the label then passes through the sigmoid transform, it saturates near 0 or 1 anyway.
- At data generation, `eval_limit` (default 3000) stops the game and does not write the position.

Sources: `model/nnue.py` lines 33 to 47, `data_loader/cpp/training_data_loader.cpp`, Stockfish tools `docs/generate_training_data.md`, as cited above.

### bullet

FACT. The loss in `examples/simple.rs` is `.loss_fn(|output, target| output.sigmoid().squared_error(target))` with the comment "`target` == wdl * game_result + (1 - wdl) * sigmoid(search score in centipawns / SCALE) where `wdl` is determined by `wdl_scheduler`". `const SCALE: i32 = 400;` and `eval_scale: SCALE as f32`. The schedule uses `wdl_scheduler: wdl::ConstantWDL { value: 0.75 }`.
Source: https://github.com/jw1912/bullet/blob/main/examples/simple.rs (lines 19 to 22, 40 to 44, 58 to 70)

FACT. The target is built in `crates/bullet_lib/src/value.rs` (lines 96 to 115):

```rust
let score = f32::from(pos.score());
let score = if use_win_rate_model {
    let p = (score - 270.0) / 380.0;
    let pm = (-score - 270.0) / 380.0;
    0.5 * (1.0 + sigmoid(p) - sigmoid(pm))
} else {
    sigmoid(rscale * score)
};
let result = f32::from(pos.result() as u8) / 2.0;
let blend = blend_getter(pos, wdl.blend(step.batch(), step.superbatch(), step.final_superbatch()));
assert!((0.0..=1.0).contains(&blend), "WDL proportion must be in [0, 1]");
targets[0] = blend * result + (1. - blend) * score;
```

with `rscale = 1.0 / scale`. So in the simple example the target is 0.75 x game result + 0.25 x sigmoid(score / 400). Note that the network output is not divided by the scale before the sigmoid in the loss: the raw float output is in units where 1.0 equals `SCALE` centipawns, and the inference code multiplies by `SCALE` at the end (see section 6).
Source: https://github.com/jw1912/bullet/blob/main/crates/bullet_lib/src/value.rs

FACT. bullet's direction of the blend is the opposite of nnue-pytorch's lambda: in bullet `wdl` is the weight on the game result, in nnue-pytorch `lambda` is the weight on the eval. `examples/progression/1_simple.rs` also uses `wdl_proportion = 0.75` with `eval_scale: 400.0`. The header comment of `simple.rs` says "There's potentially a lot of elo available by adjusting the wdl and lr schedulers, depending on your dataset."
Sources: https://github.com/jw1912/bullet/blob/main/examples/progression/1_simple.rs , https://github.com/jw1912/bullet/blob/main/examples/simple.rs (lines 1 to 7)

FACT. Large evals and mates in bullet: there is no clipping of the score in the target code above (it is an `i16` passed through the sigmoid, which saturates). Exclusion is done by the filters: `entry.score.unsigned_abs() <= 10000` for Stockfish binpacks, `max_eval: 31339` in viriformat's default filter, `max_eval: 10000` in the advanced example. bullet's text input format requires a result on every line: "each line is of the form `<FEN> | <score> | <result>`", "`score` is white relative and in centipawns", "`result` is white relative and of the form `1.0` for win, `0.5` for draw, `0.0` for loss".
Source: https://github.com/jw1912/bullet/blob/main/docs/3-data.md

### Eval-only training with no game result

FACT. It is supported in both trainers. nnue-pytorch's default `lambda` is 1.0 (eval only), and the current Stockfish recipe starts and ends at 1.0. In bullet, `ConstantWDL { value: 0.0 }` gives a pure eval target; the scheduler only asserts the blend is in [0, 1].

FACT. I found no first-party text that advises against eval-only targets. What the two projects ship as defaults differs: nnue-pytorch defaults to eval only (but still uses the game result in its default WLD position filter), bullet's beginner example defaults to 75 percent game result.

INFERENCE. Our recipe (eval only, no result) matches nnue-pytorch's default target but not bullet's beginner default, and it lacks the result-based filter that nnue-pytorch applies even when lambda is 1.0.

## 3. Optimization defaults

### nnue-pytorch (current master)

FACT. From `config.py` (`TrainingConfig`), `model/optimizers/config.py`, `model/optimizers/lr_scheduler.py`, `model/optimizers/adamw_wrapper.py` and `train.py`:

| Setting | Default |
|---|---|
| `batch_size` | 131072 |
| `epoch_size` | 1_073_741_824 positions ("Number of positions per epoch.") |
| `max_epochs` | 800 |
| `optimizer_name` | "adamw" (alternatives: schedulefree, ranger21, rangerlite) |
| `lr` | 4.0e-4 |
| AdamW betas, eps | 0.9, 0.999, 1.0e-8 |
| `ft_weight_decay` | 0.02 (feature transformer), `dense_weight_decay` 0.0 |
| LR schedule | `StepLR(step_size=1, gamma=0.992)` per epoch, unless `one_cycle_steps > 0` |
| gradient clipping | `gradient_clip_val=2.0` in `train.py` |
| fake quantization of weights and activations during training | on by default (`use_fake_act_quantization`, `use_fake_weight_quantization`) |

Sources: https://github.com/official-stockfish/nnue-pytorch/blob/master/config.py (lines 49 to 101), https://github.com/official-stockfish/nnue-pytorch/blob/master/model/optimizers/config.py , https://github.com/official-stockfish/nnue-pytorch/blob/master/model/optimizers/lr_scheduler.py , https://github.com/official-stockfish/nnue-pytorch/blob/master/train.py (line 427)

INFERENCE (arithmetic). Batches per epoch = 1,073,741,824 / 131,072 = 8,192. Over 800 epochs that is 6,553,600 optimizer steps and 858,993,459,200 position samples (after filtering, with repetition across epochs). The per-epoch decay 0.992 over 800 epochs brings the learning rate down to about 0.0016 of its initial value. The Stockfish recipe in `threats.yaml` uses `batch-size: 131072`, `epoch-size: 1073741824`, `lr: "0.4e-3"`, `optimizer-name: adamw`, and stages with `max_epochs: 560` and `max_epochs: 600`.

### nnue-pytorch (historical, commit bf1e43a, before June 2024)

FACT. `--lr` default 8.75e-4, `--gamma` default 0.992, `--epoch-size` default 100000000, `max_epoch = args.max_epochs or 800`, batch size default 16384 on GPU (`batch_size = 16384` in code; the help string says 8192), optimizer `ranger.Ranger(train_params, betas=(.9, 0.999), eps=1.0e-7, gc_loc=False, use_gc=False)` with `StepLR(step_size=1, gamma=self.gamma)`.
Source: https://github.com/official-stockfish/nnue-pytorch/blob/bf1e43a69aecd60af7e5fa9e7ccad90a763ea1d3/train.py and `model.py` at the same commit

INFERENCE (arithmetic). 100M positions per epoch x 800 epochs = 80 billion position samples, 6,103 steps per epoch, about 4.9 million steps.

### bullet `examples/simple.rs`

FACT.

| Setting | Value |
|---|---|
| Architecture | (768 -> 128) x 2 -> 1, SCReLU activation (`HIDDEN_SIZE = 128`, `.screlu()`) |
| Optimiser | `AdamW`, comment: "standard optimiser used in NNUE; the default AdamW params include clipping to range [-1.98, 1.98]" |
| AdamW defaults | `decay: 0.01, beta1: 0.9, beta2: 0.999, min_weight: -1.98, max_weight: 1.98` |
| `batch_size` | 16_384 |
| `batches_per_superbatch` | 6104 |
| `start_superbatch`, `end_superbatch` | 1, 40 |
| `lr_scheduler` | `lr::StepLR { start: 0.001, gamma: 0.1, step: 18 }` |
| `wdl_scheduler` | `wdl::ConstantWDL { value: 0.75 }` |
| `eval_scale` | 400 |

`examples/progression/1_simple.rs` is the same except the LR schedule is `lr::CosineDecayLR { initial_lr: 0.001, final_lr: 0.001 * 0.3^5, final_superbatch: 40 }`.
Sources: https://github.com/jw1912/bullet/blob/main/examples/simple.rs , https://github.com/jw1912/bullet/blob/main/crates/trainer/src/optimiser/adam.rs (line 29), https://github.com/jw1912/bullet/blob/main/examples/progression/1_simple.rs

FACT. bullet's getting-started doc recommends this as the starting point: "if you've never trained an NNUE before it is recommended to start with an architecture and training schedule similar to it."
Source: https://github.com/jw1912/bullet/blob/main/docs/2-getting-started.md

INFERENCE (arithmetic). One superbatch = 16,384 x 6,104 = 100,007,936 position samples. 40 superbatches = 244,160 steps and 4,000,317,440 position samples.

### Comparison with our recipe

INFERENCE (arithmetic).

| | Ours | bullet simple | nnue-pytorch default |
|---|---|---|---|
| Batch size | 256 | 16,384 | 131,072 |
| Peak LR | 0.01 | 0.001 | 0.0004 |
| Steps | 3k to 31k | 244,160 | 6,553,600 |
| Position samples seen | about 0.8M to 8M | about 4.0 billion | about 859 billion |
| Passes over data | 8 | not stated (depends on dataset size) | not stated |

Our peak learning rate is 10x bullet's and 25x nnue-pytorch's while our batch is 64x and 512x smaller, so the per-step noise at a given learning rate is much higher in our setup. Our total sample count is roughly 500x to 5000x below bullet's beginner schedule.

## 4. Data volume

FACT. No first-party document I read gives a minimum number of positions for a small (768 -> N) x 2 -> 1 net to be useful or to beat a hand-crafted eval. This number is not in bullet's docs, not in nnue-pytorch's docs or wiki, and not in Stockfish's docs.

FACT. Quantitative statements that do exist in first-party sources:

- bullet `examples/simple.rs`: the beginner schedule consumes about 100M position samples per superbatch for 40 superbatches (arithmetic above). The dataset size itself is not stated.
- bullet `docs/1-basics.md`, "Beginner Traps": "Just start with basic 768 inputs" and "You won't have enough data for things like HalfKA/HalfKP at first (or perhaps ever, custom bucket schemes will generally serve better with less data)". Also "Many aspects of the SF architectures require **significant** effort, amounts of data, and/or training time/complexity to actually gain elo" and "Usually more beneficial to just increase the size of the first hidden layer (up to at least 1024)".
- nnue-pytorch wiki, "Training datasets": the Stockfish self-play dataset "consists of 16B positions" (depth 9, `count 18000000000` in the script). The generator's default `count` is "8000000000 (8B)".
- nnue-pytorch README and `docs/training.md`: "The complete dataset set in the threats training recipe requires 800+ GB of storage" and "Training can also use a single small binpack, which requires much less storage but produces weaker networks."
- nnue-pytorch wiki, "Basic training procedure (train.py)": the small example (`--batch-size 16384 --epoch-size 1000000 --max-epochs 2`) is described as "a development example, not a recipe for a competitive network."
- nnue-pytorch wiki, same page: "Validation loss helps compare runs with the same data and loss settings; engine matches are needed to assess playing strength." and "Dataset filtering and loss settings affect both learning and validation loss; compare engine results when assessing network strength."

Sources: https://github.com/jw1912/bullet/blob/main/docs/1-basics.md , https://github.com/official-stockfish/nnue-pytorch/wiki/Training-datasets , https://github.com/official-stockfish/nnue-pytorch/blob/master/docs/training.md , https://github.com/official-stockfish/nnue-pytorch/wiki/Basic-training-procedure-(train.py) , https://github.com/official-stockfish/Stockfish/blob/tools/docs/generate_training_data.md

LORE (unverified, no primary source). Engine-development communities commonly quote figures on the order of tens to hundreds of millions of filtered positions for a first 768-input net that beats a tuned hand-crafted eval. I did not find this in any of the allowed primary sources and it should not be treated as a documented fact.

INFERENCE. The last wiki quote is directly relevant to our symptom: first-party guidance is that held-out loss or correlation only compares runs with identical data and loss settings, and does not establish playing strength.

## 5. Data source

### What the Lichess evaluation database page says

FACT. Complete content of the "Evaluations" section of https://database.lichess.org/#evals on the read date:

- "418,731,891 chess positions evaluated with Stockfish."
- "Produced by, and for, the Lichess analysis board, running various flavours of Stockfish within user browsers."
- File: `lichess_db_eval.jsonl.zst`, "last updated on 2026-12-02".
- "Evaluations are formatted as JSON; one position per line."
- Schema comments: `"fen"`: "the position FEN only contains pieces, active color, castling rights, and en passant square." `"evals"`: "a list of evaluations, ordered by number of PVs." `"knodes"`: "number of kilo-nodes searched by the engine". `"depth"`: "depth reached by the engine". `"pvs"`: "list of principal variations". `"cp"`: "centipawn evaluation. Omitted if mate is certain." `"mate"`: "mate evaluation. Omitted if mate is not certain." `"line"`: "principal variation, in UCI_Chess960 format."
- "Each position can have multiple evaluations, each with a different number of PVs."
- Notes: "Evaluations have various depths and node count. If you only want one PV, we recommend selecting the evaluation with the highest depth, and use its first PV."

FACT. The page does not state: whose point of view the `cp` and `mate` values are from, the ordering of the file, a minimum depth or node count, which Stockfish versions were used, or which positions are admitted.

### What Lichess's own source code adds (first-party code, not the database page)

FACT. Point of view. The Lichess client converts every engine score to White's point of view before it is used or uploaded. In `ui/lib/src/ceval/protocol.ts`: `const pivot = this.work.threatMode ? 0 : 1; const ev = this.work.ply % 2 === pivot ? -povEv : povEv;` and then `cp: isMate ? undefined : ev, mate: isMate ? ev : undefined`. So `cp` and `mate` are White-relative, positive meaning good for White.
Source: https://github.com/lichess-org/lila/blob/master/ui/lib/src/ceval/protocol.ts (lines 128 to 143)

FACT. Admission rules. In `ui/analyse/src/evalCache.ts`:

```ts
const evalPutMinDepth = 20;
const evalPutMinNodes = 3e6;
const evalPutMaxMoves = 10;

function qualityCheck(ev: ClientEval): boolean {
  // quick mates may never reach the minimum nodes or depth
  if (Math.abs(ev.mate ?? 99) < 15) return true;
  // below 500k nodes, the eval might come from an imminent threefold repetition
  // and should therefore be ignored
  return ev.nodes > 500000 && (ev.depth >= evalPutMinDepth || ev.nodes > evalPutMinNodes);
}
```

and in `ui/analyse/src/ctrl.ts` the upload gate is:

```ts
canPut: () =>
  !!(
    this.ceval?.isCacheable &&
    this.canEvalGet() &&
    // if not in study, only put decent opening moves
    (this.opts.study || (!this.node.ceval!.mate && Math.abs(this.node.ceval!.cp!) < 99))
  ),
```

So an eval is uploaded only if it has more than 500k nodes and either depth at least 20 or more than 3M nodes (or is a mate shorter than 15). Outside of studies, only positions with no mate and `abs(cp) < 99` are uploaded, and the comment describes them as "decent opening moves". PVs are truncated to 10 moves.
Sources: https://github.com/lichess-org/lila/blob/master/ui/analyse/src/evalCache.ts (lines 19 to 48), https://github.com/lichess-org/lila/blob/master/ui/analyse/src/ctrl.ts (lines 995 to 1009)

FACT. Export order. The exporter in lichess-org/database reads the `eval_cache2` MongoDB collection with `.find($doc())` and no sort, filters to the standard variant, and writes one JSON line per document. The document id is a binary-encoded FEN (`case class Id(position: BinaryFen)`). The FEN is written with `Fen.write(...).simple`. Mates are written as `{"mate": m}` and centipawn scores as `{"cp": c}`.
Source: https://github.com/lichess-org/database/blob/master/src/main/scala/Evals.scala (lines 23 to 33 and 87 to 130)

INFERENCE. Consequences for "first N records of lichess_db_eval.jsonl":

- The file order is whatever order the database returns an unsorted collection scan in. It is not documented, and it is certainly not a random sample. The first N records should be assumed to be a biased slice (for example by insertion age or by id) until measured. A random or stratified sample of the whole file is the safer choice.
- The admission rule strongly shapes the eval distribution. Positions analysed outside studies only enter with `abs(cp) < 99` and no mate, so the bulk of the database is near-balanced positions biased toward openings. Decisive and materially unbalanced positions come mostly from studies. A net trained on this sees few examples of "a piece up" or "a queen up", which is exactly where a hand-crafted eval is strong.
- The evals are deep searches (at least depth 20 or more than 3M nodes), from mixed Stockfish versions running in browsers, in UCI centipawns. Stockfish's UCI centipawn has been a normalized unit since late 2022 (section 7), and older entries predate that, so the cp scale is not homogeneous across the file.
- There is no game result, no ply counter and no move number, so result blending, WLD filtering and early-ply filtering are all unavailable.
- Each record's first PV move is available, so capture and promotion filtering is possible. In-check filtering is possible from the FEN.

### What the trainers' docs say about external versus self-generated data

FACT. nnue-pytorch wiki, "Training datasets":

- "What makes a good dataset: We don't really know. Datasets with more 'positional' evaluations might be better, as we find datasets derived from Lc0 training data to be good. Better evaluations don't always give better results, as it's a tradeoff between quality and learnability. Good datasets are chosen empirically."
- On Stockfish self-play data: "depth 9 still seems to be the sweet spot." and a fixed-node dataset at 5000 nodes per move is "at least on par with the depth 9 dataset".
- On Lc0-derived data: "Datasets produced in this way are of higher quality than the ones generated with Stockfish, and generally end up producing better networks."
- "Usually it is not enough to train a network on one dataset only. Moreover, the order of the datasets trained with matters. It is usually best to first train a network with datasets generated with Stockfish (depth 9, nodes 5000), and then retrain an already good network using various Lc0-derived datasets. Training solely on the Lc0-derived datasets doesn't produce as good results, presumably either to position coverage or the concepts are too hard to learn from scratch."

Source: https://github.com/official-stockfish/nnue-pytorch/wiki/Training-datasets

FACT. The Stockfish generator doc describes the intended data as "generation of training data from self-play in a manner that suits training better than traditional games. It introduces random moves to diversify openings, and fixed depth evaluation."
Source: https://github.com/official-stockfish/Stockfish/blob/tools/docs/generate_training_data.md

FACT. bullet's docs assume self-generated game data: "I would recommend using Viriformat binpacks as they are the most commonly used amongst people who generate their own data". All binpack formats it loads store whole games with a result. bullet's README sends "questions about how you should train your network" to Discord rather than documenting them.
Sources: https://github.com/jw1912/bullet/blob/main/docs/3-data.md , https://github.com/jw1912/bullet/blob/main/README.md

FACT. Neither trainer's documentation mentions the Lichess evaluation database, and neither says anything specific about training from deep third-party analysis of arbitrary positions.

INFERENCE. The two first-party warnings that apply to our data are (a) "Better evaluations don't always give better results, as it's a tradeoff between quality and learnability", with shallow depth 9 or 5000-node labels described as the sweet spot, against our depth 20 plus labels, and (b) training only on a high-quality external dataset "doesn't produce as good results, presumably either to position coverage or the concepts are too hard to learn from scratch".

## 6. Quantization and output scaling

### bullet simple example

FACT. Constants: `const SCALE: i32 = 400; const QA: i16 = 255; const QB: i16 = 64;`. Save format:

```rust
SavedFormat::id("l0w").round().quantise::<i16>(QA),
SavedFormat::id("l0b").round().quantise::<i16>(QA),
SavedFormat::id("l1w").round().quantise::<i16>(QB),
SavedFormat::id("l1b").round().quantise::<i16>(QA * QB),
```

Inference with SCReLU (`y = clamp(x, 0, QA); y * y`):

```rust
// Reduce quantization from QA * QA * QB to QA * QB.
output /= i32::from(QA);
// Add bias.
output += i32::from(self.output_bias);
// Apply eval scale.
output *= SCALE;
// Remove quantisation altogether.
output /= i32::from(QA) * i32::from(QB);
```

So the centipawn output is `(sum(screlu(acc) * w) / QA + bias) * SCALE / (QA * QB)`. With a plain clipped ReLU instead of SCReLU there is one factor of QA fewer, and the same final step `* SCALE / (QA * QB)` applies.
Source: https://github.com/jw1912/bullet/blob/main/examples/simple.rs (lines 19 to 39 and 122 to 180)

FACT. `.quantise::<T>(Q)` truncates by default; `.round()` switches to rounding: "The default behaviour of `.quantise::<T>(Q)` is `quantised_value = truncate(float_value * Q)`. This is often not desirable". And on overflow: "If quantisation fails (due to integer overflow), then it will not save the quantised network, but training will be otherwise unaffected."
Source: https://github.com/jw1912/bullet/blob/main/docs/4-saved-networks.md

FACT. Weight clipping in bullet: `AdamWParams::default()` is `{ decay: 0.01, beta1: 0.9, beta2: 0.999, min_weight: -1.98, max_weight: 1.98 }` and the update ends with `let weight = (weight - rate * step).max(self.min_weight).min(self.max_weight);`. The standalone `WeightClippingParams` default is also `min: -1.98, max: 1.98`. The clip applies to all weights the optimiser owns, on every step.
Sources: https://github.com/jw1912/bullet/blob/main/crates/trainer/src/optimiser/adam.rs (lines 27 to 61), https://github.com/jw1912/bullet/blob/main/crates/trainer/src/optimiser/clip.rs (line 40)

### nnue-pytorch and Stockfish

FACT. Where 1.98 comes from, `docs/nnue.md`, "The math of quantization and how to make it fit", "Linear layer": "if we took the scaling factor to be 64 (used in Stockfish), then the maximum weight in the floating point space is `127/64=1.984375`. This is enough to have good nets, but care needs to be taken to clamp the weights during training so that they don't go outside that range." For the feature transformer: "it's enough that we multiply the weights and biases by 127. Both weights and biases are stored as int16." For the activation: "Instead of clamping to 0..1 we clamp to 0..127."
Source: https://github.com/official-stockfish/nnue-pytorch/blob/master/docs/nnue.md (lines 935 to 990)

FACT. Why the clamp is needed, `docs/nnue.md`, "Accounting for quantization in the trainer", "Range": "The problematic cases are the int8 weights of the linear layer, which for example in Stockfish can only go to about 2 (activation range in 0..1). This is potentially a big problem, as the training can diverge from the quantized representation by more than just rounding. To prevent this from happening, it is necessary to somehow limit the range for these parameters inside the trainer. So far the easiest way of doing it is to modify the optimizer to clamp the values to the available range after each optimization step." The example clamps hidden layers to `-127/64 .. 127/64` and the output layer to `-127*127/9600 .. 127*127/9600`. It also says the feature transformer and biases can be ignored for range purposes "as they use large integer types and we don't ever expect to hit the limit."
Source: https://github.com/official-stockfish/nnue-pytorch/blob/master/docs/nnue.md (lines 2141 to 2200)

FACT. Accumulator overflow, `docs/nnue.md`, "Accumulator": "now there is a possibility of overflowing the accumulator (regardless of whether incremental updates are used or not). The quantization scheme must be chosen such that no combination of possible active features can exceed the maximum value."
Source: https://github.com/official-stockfish/nnue-pytorch/blob/master/docs/nnue.md (line 289)

FACT. Current nnue-pytorch constants (`QuantizationConfig` in `model/quantize.py`): `nnue2score = 600.0`, `weight_scale_l1 = 128.0`, `weight_scale_l2 = 64.0`, `weight_scale_l_out = 128`, `weight_scale_out = 16.0`, `ft_quantized_one = 256.0`, `ft_quantized_max = 255.0` ("limited to 255 for safe squaring within i16"), `hidden_quantized_one = 128.0`, `hidden_quantized_max = 127.0`. Hidden weights are clipped to `i8_max / scale` per layer (`max_hidden_weight`), via `WeightClipper` after steps and at epoch end. Conversion refuses out-of-range values rather than saturating silently: `_safe_convert` raises `RuntimeError("Found N out of bounds values when converting to target dtype ...")`. Fake quantization of both activations and weights with a straight-through estimator is applied during training by default.
Sources: https://github.com/official-stockfish/nnue-pytorch/blob/master/model/quantize.py (lines 22 to 124 and 177 to 200), https://github.com/official-stockfish/nnue-pytorch/blob/master/trainer/callbacks.py (lines 79 to 102)

FACT. Stockfish side: `constexpr int OutputScale = 16; constexpr int WeightScaleBits = 6; constexpr int FtMaxVal = 255; constexpr int HiddenOneVal = 128;` in `src/nnue/nnue_common.h`, and the network returns `static_cast<Value>(positional / OutputScale)` in `src/nnue/network.cpp`. The result is in Stockfish internal units. In the trainer, a float output of 1.0 corresponds to `nnue2score = 600` internal units.
Sources: https://github.com/official-stockfish/Stockfish/blob/master/src/nnue/nnue_common.h (lines 68 to 71), https://github.com/official-stockfish/Stockfish/blob/master/src/nnue/network.cpp (lines 174 to 175)

FACT. On the purpose of the clipped activation, `docs/nnue.md`, "Clipped ReLU layer": "ClippedReLU would ideally be replaced with ReLU, but aggressive quantization requires reducing the dynamic range of hidden layer inputs, so capping the values at 1 becomes important for performance." And on depth and error: "Quantization inevitably introduces error that accumulates more the deeper the network is, however in the case of NNUE networks, which are relatively shallow, this error is negligible."

### Exact float-to-int parity with saturated activations

FACT. I found no first-party text about a net whose quantized inference matches float inference exactly but whose trained hidden activations sit at the clip limits (saturated or dead neurons). The documentation only covers (a) weight range and the need to clamp so that training does not "diverge from the quantized representation by more than just rounding", (b) accumulator overflow, and (c) refusal to save or convert on integer overflow.

INFERENCE. Parity only shows that the integer code computes the same function as the float model. It says nothing about whether that function is good. Saturation at the clip is a training-dynamics symptom (for example from a learning rate that is too high for the batch size, see section 3), and none of the cited docs treat it as a quantization issue. Note also that our QA=127 with a clipped ReLU matches the classic Stockfish scheme in `docs/nnue.md`, while bullet's example uses QA=255 with SCReLU. Both QB values are 64, and the 1.98 clip matches 127/64 only if the output weights are stored in int8. bullet stores them as i16, so its clip is a regularizer and a convention there, not a hard requirement of its file format.

## 7. Search interaction

FACT. Stockfish never calls the static eval in check: `assert(!pos.checkers());` in `Eval::evaluate` (`src/evaluate.cpp` line 45), and `search` skips the eval and all early pruning when in check ("Skip early pruning when in check").

FACT. Stockfish post-processes the raw network output before search uses it (`src/evaluate.cpp`, `scale_evaluation`):

```cpp
int v = nnue;
// Scale the evaluation by total material
int material = 521 * pos.count<PAWN>() + pos.non_pawn_material();
v += i64(material) * v / 90649;
// Damp down the evaluation linearly when shuffling
v -= v * pos.rule50_count() / 189;
// Guarantee that the evaluation does not hit the tablebase range
v = std::clamp(v, VALUE_TB_LOSS_IN_MAX_PLY + 1, VALUE_TB_WIN_IN_MAX_PLY - 1);
```

Source: https://github.com/official-stockfish/Stockfish/blob/master/src/evaluate.cpp (lines 50 to 65)

FACT. Search margins are plain constants in internal units, applied to that value. Examples at the read revision: `futilityBase = ss->staticEval + 316;` in qsearch, `Value futilityValue = ss->staticEval + 234 + 238 * lmrDepth` in move-loop futility pruning, and a depth-scaled `futilityMargin` for reverse futility. `PawnValue = 208` in `src/types.h`.
Sources: https://github.com/official-stockfish/Stockfish/blob/master/src/search.cpp (lines 1013 to 1020, 1209, 1795), https://github.com/official-stockfish/Stockfish/blob/master/src/types.h (line 198)

FACT. Normalization is applied only at output. `UCIEngine::to_cp` in `src/uci.cpp`:

```cpp
// In general, the score can be defined via the WDL as
// (log(1/L - 1) - log(1/W - 1)) / (log(1/L - 1) + log(1/W - 1)).
// Based on our win_rate_model, this simply yields v / a.
auto [a, b] = win_rate_params(pos);
return int(std::round(100 * int(v) / a));
```

with `win_rate_params` computing `a` and `b` as cubic polynomials of material: "The fitted model only uses data for material counts in [17, 78], and is anchored at count 58." `as[] = {-142.72052667, 372.35176398, -340.71073572, 415.23490212}`, `bs[] = {5.93832785, 15.61267078, -30.57816876, 69.63866711}`, and "The win rate model is 1 / (1 + exp((a - eval) / b)) ... It fits the LTC fishtest statistics rather accurately." The same model produces the `UCI_ShowWDL` output (`UCIEngine::wdl`).
Source: https://github.com/official-stockfish/Stockfish/blob/master/src/uci.cpp (lines 527 to 598)

INFERENCE (arithmetic). At the anchor material count 58, a = 304.155 and b = 60.611. So at that material, 100 displayed centipawns = about 304 internal units, and the constant formerly called NormalizeToPawnValue is this `a`. In displayed centipawns the win-probability logistic has scale b / a x 100 = about 19.9 cp around a 100 cp offset. This is a shifted logistic for the win probability, not a zero-centred `sigmoid(cp / K)` for the expected score.

FACT. Why normalization was introduced, from the Stockfish commit "Normalize evaluation" (ad2aa8c06f438de8b8bb7b7c8726430e3f2a5685, 2022-10-31): "Normalizes the internal value as reported by evaluate or search to the UCI centipawn result used in output. This value is derived from the win_rate_model() such that Stockfish outputs an advantage of '100 centipawns' for a position if the engine has a 50% probability to win from this position in selfplay at fishtest LTC time control. The reason to introduce this normalization is that our evaluation is, since NNUE, no longer related to the classical parameter PawnValueEg (=208). This leads to the current evaluation changing quite a bit from release to release, for example, the eval needed to have 50% win probability at fishtest LTC (in cp and internal Value): June 2020: 113cp (237), June 2021: 115cp (240), April 2022: 134cp (279), July 2022: 167cp (348)." It ends "No functional change".
Source: https://github.com/official-stockfish/Stockfish/commit/ad2aa8c06f438de8b8bb7b7c8726430e3f2a5685

FACT. The follow-up "Base WDL model on material count and normalize evals dynamically" (9b92ada935ddf920491156be22f609afaca4d840, 2024-03-17) says "it ensures that an evaluation of 100 centipawns always corresponds to a 50% win probability at fishtest LTC" and "The patch only affects the displayed cp and wdl values."
Source: https://github.com/official-stockfish/Stockfish/commit/9b92ada935ddf920491156be22f609afaca4d840

FACT. Stockfish FAQ: "with engines being so strong, and the NNUE evaluation being much less tied to material value, a new scheme was needed. The new normalized evaluation is now linked to the probability of winning, with a 1.0 pawn advantage being a 0.5 (that is 50%) win probability."
Source: https://github.com/official-stockfish/Stockfish/wiki/Stockfish-FAQ (section "Interpretation of the Stockfish evaluation")

FACT. In the trainer, the output scale is pinned by construction: the loss compares `scorenet * nnue2score` (600) with the stored search score in internal units, through sigmoids with fixed scalings (section 2). So a net trained with nnue-pytorch reproduces the scale of its training labels, and the labels come from the same engine family whose search consumes the net.

FACT. I did not find a first-party sentence stating that futility, razoring, reverse futility, null move or aspiration margins must be re-tuned when the eval's scale or distribution changes. Neither bullet's docs nor nnue-pytorch's docs discuss search at all.

INFERENCE. The cited facts support the claim indirectly. Stockfish's margins are fixed constants in internal units. Stockfish's internal eval scale drifted with each net generation (237 to 348 internal units for a 50 percent win between 2020 and 2022) and the project chose to keep internal units as they were ("No functional change") and normalize only the displayed value, with search constants being re-tuned continuously on fishtest against whichever net is current. For our engine this means: an NNUE whose output distribution differs from the hand-crafted eval (different centipawn scale, different spread, different behaviour in non-quiet positions) is being consumed by margins tuned for the hand-crafted eval. A scale mismatch would act like globally mis-set pruning margins. This is a hypothesis to test (for example by fitting a single scalar that maps NNUE output onto the hand-crafted eval's scale on quiet positions and re-running the match), not a documented requirement.

LORE (unverified). "Re-tune search after switching to NNUE" and "normalize the net's output so 100 cp matches the old eval before tuning" are common advice in engine-development communities. I could not source either to the allowed primary documents.

## Not found or unverified

1. A first-party written rationale that position filtering exists because static eval is only called on quiet positions after quiescence search. The filters are verified in code for both trainers and Stockfish asserts it is never called in check, but the explanatory sentence is my inference. nnue-pytorch's old help text only says the skipped positions are "bad training targets", bullet says "noisy positions".
2. Any first-party number for how many positions a small (768 -> N) x 2 -> 1 net needs in order to be useful or to beat a hand-crafted eval. Not in bullet's docs, nnue-pytorch's docs or wiki, or Stockfish's docs. Community figures are lore.
3. The dataset size behind bullet's `simple.rs` schedule. Only the schedule (about 4.0 billion position samples) is in the source.
4. Any first-party statement advising for or against eval-only training. Both trainers support it. Defaults differ (nnue-pytorch lambda 1.0, bullet beginner example 0.75 weight on the game result).
5. On the Lichess database page itself: the point of view of `cp` and `mate`, the file ordering, the admission criteria and the engine versions are not stated. Point of view (White) and admission criteria come from the lila client source. The file ordering is inferred from an unsorted collection scan in the exporter and was not verified against the actual file. Whether the server applies further trust or acceptance rules beyond the client-side gate was not checked (`modules/evalCache/src/main/EvalCacheApi.scala` was not read).
6. Whether old Lichess entries predate Stockfish's 2022 centipawn normalization, and what share of the file they are. Inferred from dates only, not measured.
7. Any first-party statement that search margins must be re-tuned when the eval scale or distribution changes. Only indirect support was found (fixed internal-unit margins, documented scale drift, output-only normalization).
8. Any first-party discussion of a net with exact float-to-int parity but saturated clipped activations. Not found.
9. Any trainer documentation about training from deep externally analysed positions such as the Lichess evaluation database. Not found. The nearest statements are the nnue-pytorch wiki's "tradeoff between quality and learnability" and its remark that training only on Lc0-derived data from scratch gives worse results.
10. Our own logistic scale of about 62.6 cp has no counterpart in any source read. The documented scales are 400 (bullet), "around 400" or 410 (nnue-pytorch docs for a plain sigmoid), and the offset-plus-scaling pairs of the nnue-pytorch WDL-shaped transform.
11. Units caveat: I did not verify in the binpack format documentation that stored scores are Stockfish internal units. This is inferred from the loader's own conversion `100 * score / 208` and from `nnue2score`.
12. viriformat, lila and lichess-org/database were read at branch head without recording commit hashes, and the nnue-pytorch wiki is unversioned. Re-check quotes if exact wording matters later.

## Local reference copies that were removed from the repository (2026-12-02)

Two untracked third-party files were found in the repository root during the investigation and were moved outside the repository, to a research-references folder in the owner's home directory, so that no third-party trainer code is vendored into Vex. They were never committed.

- `df.rs`, about 700 lines of Rust. It declares the `marlinformat` module and a `Filter` struct and uses `crate::chess::{board::Board, ...}`, which matches the viriformat `src/dataformat.rs` that this note cites for the bullet default filter (https://github.com/cosmobobak/viriformat/blob/main/src/dataformat.rs, read at branch head, commit not recorded).
- `cb.py`, about 950 lines of Python, "Plain-Python training callbacks for SimpleTrainer", with `Callback`, `WeightClipper` and `ExplicitSWA` classes. Its exact upstream file and commit were not recorded when it was copied, so I am not asserting one. The trainers this note studied are nnue-pytorch at commit `4582ecc6542b10e603db24b5c930abc2018e6271` and bullet at commit `d8a6bee2654fa47c2ac826a5562d72287d703016`, listed at the top.

Use the links and commits in this note to fetch any of these sources again. Do not copy them back into the tree.
