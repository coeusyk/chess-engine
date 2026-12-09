# First search-parameter tuning run and the next search and evaluation work

Written 2026-12-09 against develop `fee57b4`, after Phase 23 closed its qualification work. It is a proposal only. No tuning run, strength match or benchmark is authorized by this document, and nothing here changes engine code.

## Execution order (owner decision, 2026-12-09)

1. Release preparation for v0.8.0 from the qualified engine sources (`docs/releases/v0.8.0-readiness.md`). No later engine change enters that candidate.
2. The ply-2 `improving` defect (shortlist H2) is demonstrated with a failing test, fixed and prepared as a strength candidate before any production SPSA run. Its SPRT needs separate approval.
3. In parallel, the three tuner tool defects (E2) and the conservative endgame-scaling candidate (E1), each in its own worktree, with tests that fail before the change and one independent review each.
4. The four-parameter SPSA group of section 1 stays a candidate plan. It is launched only after H2 is resolved (merged after its SPRT) or disproven, and only with its own approval. The acceptance book of section 1.3 is ready.

No strength match, tuning run or production search or evaluation merge is authorized by this order. The only heavy measurement it authorizes is the release time to depth benchmark.

Sources used, all on develop: the Horizon fixed-depth ablation (`docs/engineering/investigations/2026-12-07-horizon-ablation-arms.md`, section 5.3, #412), the qualified SPSA loop (`docs/engineering/spsa-tuning-loop.md`, section 8, #410), the search parameter exposure (#452, 21 keys in `EvalParams.searchSpecs()`), the Equilibrium assessment as updated on 2026-12-09 (#432) and the Horizon tracker acceptance criteria (#401).

## 1. First real SPSA group: four pruning and reduction constants

### 1.1 Why these four

The depth 16 ablation ranked the features by how much the tree grows when each is switched off. Five arms reached tier C (cost relevant): `grp_rfp_nmp` (node ratio at least 20.2, partial), `lmr` (at least 10.8, partial), `rfp` 3.75, `nmp` 3.22 and `grp_razoring_futility` 1.70. Everything else was below 1.40. The group takes one tunable constant from each tier C feature that has a continuous constant:

| Parameter | Feature and tier C arm | Production | Radius | Range explored |
|---|---|---|---|---|
| `LMR_LOG_DIVISOR_X100` | late move reductions, `lmr` | 170 | 40 | 130 to 210 |
| `RFP_MARGIN` | reverse futility pruning, `rfp` | 80 | 20 | 60 to 100 |
| `FUTILITY_MARGIN_DEPTH_1` | futility pruning, `grp_razoring_futility` | 150 | 40 | 110 to 190 |
| `RAZOR_MARGIN_DEPTH_1` | razoring, `grp_razoring_futility` | 300 | 60 | 240 to 360 |

Each range sits inside the sanity bounds of `EvalParams.searchSpecs()`. The radii are 20 to 27 percent of the production value. That is wide enough that the smallest perturbation at the last iteration (c_k of about 0.31 times the radius) is still several whole values, and narrow enough that no arm of the run plays a search the ablation would call broken.

Left out, with the reason:
- `NULL_MOVE_DEPTH_THRESHOLD` is the only constant of null move pruning, and production (4) is the floor of its allowed range, so a symmetric perturbation is impossible. It is also a depth gate, and SPSA handles a coarse integer step badly.
- `RFP_MAX_DEPTH` and `LMP_MAX_DEPTH` are depth gates for the same reason.
- The depth 2 margins of futility and razoring move together with the depth 1 margins in practice, and keeping them out holds the group at four.
- The LMP counts, singular, aspiration, delta and check-extension constants come from arms below tier C (`lmp` 1.03, for example).

The qualification tuned two parameters. Four is the smallest group that covers every tier C feature with a continuous constant, and the step from two to four is the only qualified condition this run leaves (section 1.4).

### 1.2 Settings

| Setting | Value |
|---|---|
| Optimizer | `tools/spsa_tune.py` with the qualified settings unchanged: a 0.002, c 0.5, alpha 0.602, gamma 0.101, A = 0.1 x iterations, final vector the mean of the iterates after the first 80 percent |
| Start | production for all four (theta 0) |
| Measurement | 64 games per iteration (32 colour-reversed pairs), plus vector against minus vector |
| Budget | 6,400 games, 100 iterations. At the stage 3 rate (1,984 games in 83.8 min) about 4.5 h, with a hard stop at 6 h |
| Seed | 20261210, not used by any earlier run |
| Match conditions | 5+0.05, Threads=1, Hash 16, concurrency 6, `tools/noob_3moves.epd`, one engine jar (develop at launch, hash recorded) for both sides |
| Host | qualified WSL2 at threads 1, alone on the coordination lock, inside `tools/run_with_monitor.py` with the 4,096 MiB start floor and 30 s samples. Cute Chess closed on the host, and no native job at the same time |
| Evidence | every iteration archived, the loop log append-only with config, jar and book hashes, results only through `tools/match_validation.py`, one evidence folder with `MANIFEST.md` and `SHA256SUMS` |

Config file for the run:

```json
{
  "parameters": [
    {"name": "LMR_LOG_DIVISOR_X100", "production": 170, "radius": 40},
    {"name": "RFP_MARGIN", "production": 80, "radius": 20},
    {"name": "FUTILITY_MARGIN_DEPTH_1", "production": 150, "radius": 40},
    {"name": "RAZOR_MARGIN_DEPTH_1", "production": 300, "radius": 60}
  ],
  "seed": 20261210,
  "budget_games": 6400,
  "games_per_iteration": 64
}
```

The config was checked offline on 2026-12-09 with `load_config` and `plan_iteration` of `tools/spsa_tune.py`, with no game played. It loads as 100 iterations with A = 10. At iteration 1 the plus and minus values are 190/150, 70/90, 170/130 and 270/330 (the signs are drawn per iteration). At iteration 100 they are still 183/157, 86/74, 137/163 and 319/281, so even RFP is perturbed by 6 values at the end. The range preflight of `spsa_tune.py` has the engine accept all four lower bounds and all four upper bounds before the first game, and the echo check stops the run on any key the engine does not apply.

### 1.3 Independent acceptance (set before the run)

The tuned vector is a proposal. Promotion follows the Horizon acceptance criterion 2 of #401, unchanged:

1. A fresh native Windows SPRT of the end vector (as a `--param-overrides` file on the same jar) against production: bounds [0, 5], alpha = beta = 0.05, cap 10,000 games, 5+0.05, Threads=1, Hash 16, concurrency 6, paired openings, a seed not used in tuning. A fixed-count alternative of at least 3,000 games with a 95 percent pair interval above zero is equally acceptable.
2. No loss over at least 400 games at 60+0.6, native Windows.
3. The bench signature is unchanged apart from the node count, and the perft, mirror symmetry, search regression and mate suites pass on the promoted constants.
4. The paired native time to depth gate runs as a slowdown guard. Node counts will differ, so NPS stays diagnostic.

Nothing is promoted from the optimizer's own measurements or from a 400-game screen. If the SPRT accepts H0 or hits the cap, production stays and the run is recorded as a null result.

Acceptance book: `8moves_v3.epd` (kept locally as `tools/8moves_v3.epd`), 34,700 positions, used for the acceptance SPRT and the 60+0.6 games, while tuning keeps `tools/noob_3moves.epd`.

- Source: `8moves_v3.pgn` from `official-stockfish/books` (CC0), the balanced 8-move book long used by Stockfish testing, read at commit `37751b08db745aa02babfa74056dd1168b9da803`. Zip SHA-256 `7e1e9dd118b4bb97d8a8b5b8a790c86e21f8509d59a27d2883767d94477be02e`, PGN SHA-256 `5835239f88cc2c7511b177c32392a69f3ede21819cf0616f80a7f907cd21d17e` (CRLF as shipped). The repository's `books.json` lists 34,700 lines, all 16 plies, White to move, and its SHA-384 integrity value equals the PGN with LF line endings.
- The same `books.json` integrity value of `noob_3moves.epd` equals `tools/noob_3moves.epd` byte for byte, so both books come from one documented source.
- Conversion: the final position of each line as one full FEN per line (python-chess 2.0.0, `chess.pgn.read_game` then `game.end().board().fen()`), because both match launchers pass `format=epd` to Cute Chess. `tools/8moves_v3.epd` SHA-256 `1f055af431656f09ee6a09d2448e0b876125f78bb7b404fca2031c403a1541e5`, 34,700 distinct positions, all White to move.
- Overlap with the tuning book, comparing placement, side, castling and en passant: no acceptance start position is a tuning start position (0 of 34,700). 29,835 lines pass through a `noob_3moves.epd` position at ply 6 (1,388 of their 2,080 distinct 6-ply positions), which is expected since that book holds 150,932 three-move positions. The acceptance games start 10 plies later, so their start positions are not tuning start positions. Whether a tuning game ever reached one cannot be known without the tuning PGNs, and they will be checked after the run.
- Distribution: opening books are not committed (`.gitignore` excludes `tools/*.epd`, and `noob_3moves.epd` is a local download too), so the file is identified by its SHA-256 above. Reproduce it from the pinned zip with python-chess 2.0.0:
  ```python
  import chess.pgn
  with open("8moves_v3.pgn") as f, open("tools/8moves_v3.epd", "w", newline="\n") as out:
      while (game := chess.pgn.read_game(f)) is not None:
          out.write(game.end().board().fen() + "\n")
  ```
  A match run copies the file into its asset folder and checks the hash before the first game.
- Use: `--openings-file` pointing at that copy, on `tools/sprt.ps1` or `tools/sprt_linux.py`. No launcher change is needed.

### 1.4 What the qualification does and does not cover for this run

Covered: the optimizer and its settings, the measurement, the host and the match conditions. Not covered: four parameters instead of two, and small effects. The qualification recovered a 127 Elo defect. Around production the true differences are a few Elo, and one 64-game iteration has a standard error of about 36 Elo. With a = 0.002 the step per iteration is then small, so the likely outcome is an end vector a few values from production. The independent SPRT protects against promoting noise either way. What a weak gradient costs is compute, not a false promotion.

Reassessment of the settings for small effects, from existing evidence only (no new study). The settings come from the synthetic comparison of #443 (`2026-12-07-tuning-optimizer-comparison.md`). Its grid chose a = 0.002 and c = 0.5 for 3 of its 4 cells and a = 0.004 for the fourth (13 parameters, 24,000 games). Three limits bear on this run:
- The model put 30 Elo of headroom at an optimum within 0.6 of the radius. At that size SPSA gained +20 to +28 Elo within 4,800 to 24,000 games. Near hand-set pruning constants the headroom is probably a few Elo, and the comparison did not test that case. With the gradient proportionally smaller and the per-iteration noise unchanged, the expected movement shrinks in proportion.
- c = 0.5 was the edge of its grid in all four cells, so a wider perturbation may have done better. The settings are a grid optimum for 30 Elo, not for small effects.
- The model measured each side against production. The loop plays plus against minus, which doubles the signal of the difference.
Conclusion: the settings are kept as qualified. A change would need the comparison redone for small headroom, which this order does not commission. The radii (20 to 27 percent of production) were chosen wide so that a given Elo slope moves the values further. A null end vector is the expected outcome if the real headroom is small, and the 6,400 games are sized as a bounded attempt, not as a power calculation.

### 1.5 Compute and approval

About 4.5 h of tuning on qualified WSL2, then an SPRT of up to 10,000 games native (at the cumulative SPRT rate of about 25 games a minute, up to about 6.7 h, usually far less), then 400 games at 60+0.6 native (roughly 4 h at concurrency 6, estimated from the clock, not measured). Each of the three needs owner approval of its budget and window, and they run one at a time.

## 2. Implementation shortlist

Ranked by expected playing strength per unit of work and risk, among items that are ready now or whose blocker is named. Expected benefits are qualitative where no measurement exists. No item has an Elo estimate that the project has measured.

### Horizon (search)

| Rank | Item | Expected benefit | Dependencies | Validation |
|---|---|---|---|---|
| H1 | The SPSA group of section 1 | constants with no tuning record get one. Typical gains from tuning existing pruning constants are a few Elo, and a null result is likely and acceptable | approval of the run and of the acceptance matches | section 1.3 |
| H2 | `improving` at ply 2 compares against `staticEvalStack[0]`, which is never written (`Searcher.java:1432` and the comment at 1440). RFP already excludes ply 2, but LMR and LMP still read the flag there | a correct `improving` on every ply-2 node of every search. Size unknown | none. A focused unit test first shows which ply-2 nodes get the wrong flag | the test, then a [0, 5] SPRT (it changes the tree), mate and search regression suites, paired time to depth as a guard |
| H3 | Null move pruning in PV nodes and without a king-danger guard, futility pruning of the TT move (assessment section 4.2) | less tactical pruning error near the king. Size unknown | H1 result first, so the guards are measured against tuned margins | unit test of each guard, then one SPRT per guard, never combined |

### Equilibrium (evaluation)

| Rank | Item | Expected benefit | Dependencies | Validation |
|---|---|---|---|---|
| E1 | Conservative endgame scaling for drawish material (Track A 1 of the assessment) | directly targets the measured failure: 5 of the 6 false resignations in the #262 audit were drawn or drawish endings scored -4.0 to -7.6 pawns. Near-zero CPU cost | none in the engine. The tuner either mirrors the scaling or the exclusion is documented | position tests separating dead draws, tablebase draws and win traps, mirror symmetry, paired time to depth, then a [0, 5] SPRT at 5+0.05 and 400 games at 60+0.6 |
| E2 | The three Vertex tooling prerequisites (`GradientDescent` material ordering on `accum`, the dead `/* tempo */` target in `apply-tuned-params.ps1`, the `Math.abs` sign parity of `PIECE_ATTACKED_BY_PAWN_MG`) | no strength by itself. Every later Texel promotion depends on it | none | engine-tuner unit tests that fail on each defect. No match if the engine path does not change |
| E3 | `pieceAttackedByPawnRelative` omits queens (assessment section 4.1) | a queen attacked by a pawn gets the same penalty as a rook. Small, cheap | none | mirror symmetry, parity, [0, 5] SPRT |
| E4 | A small evaluation SPSA group after H1 (candidates: `ATK_WEIGHT_QUEEN`, held at 0, with `KING_SAFETY_SCALE`) | king-safety weights with a game-based record | H1 shows the four-parameter loop behaves, and the owner approves the budget | same acceptance as section 1.3 plus the king-safety positions of the assessment |
| E5 | Track B calibration and features (passed-pawn dynamics, king-safety structure, mobility) | the largest evaluation upside in the assessment | E2, the #409 evaluation group and the #354 corpus | per the assessment section 7 |

The order actually adopted is the one at the top of this document: H2 first, E1 and E2 in parallel, H1 deferred until H2 is resolved. E3 and the later items wait.
