# Primary-Source Capability Assessment and Design Analysis for Issue #181 (SPRT PGN Post-Processing)

**Date:** 2026-11-28  
**Issue:** `#181` (`feat: SPRT PGN post-processing pipeline (corpus extension + blunder analysis)`)  
**Phase:** 22 (Validation Infrastructure)  
**Baseline Inspected:** `develop` at `a09303d1b1b42301ddf897006f314245c97ea81f` (clean read-only inspection; active `#337` SPRT untouched)

---

## 1. Objective and Clarification Alignment

Issue `#181` was opened during Phase 14 to repurpose discarded SPRT PGN archives into quiet Texel positions, pre-blunder positions, and opening coverage CSVs via a PowerShell script (`tools/sprt_pgn_pipeline.ps1`). On 2026-07-07, an owner note recorded independence from `docs/NNUE_PRD.md`, and on 2026-07-18 commit `fc846d3` landed `engine-core/.../PgnReplayer.java`, a `SanConverter.normalizeSan()` case-folding fix, and an unexecuted `tools/sprt_pgn_pipeline.ps1` (`Refs #181`). Issue `#181` remained open.

Revisiting `#181` in Phase 22 reflects three substantive changes since July 2026:

1. **Vex optimizes for independent playing strength, not Stockfish imitation.** The pipeline must anchor on actual game outcomes, position and phase coverage, search behavior, conversion failures, and reproducible diagnostic evidence. External Stockfish analysis is an optional reference layer, never a prerequisite for running PGN validation/coverage/outcome pipelines and never the universal definition of correctness.
2. **Evidence now spans both Cute Chess SPRT archives and manual games (`#336`).** Manual Chess.com games (`docs/engineering/investigations/2026-11-27-manual-chesscom-games.md`) revealed conversion failures (`#287`), ponderhit timing anomalies (`#335`), and static evaluation blind spots requiring full game-history preservation (`startFen` plus played moves) and strict separation between **observed poor moves** and **confirmed engine defects**.
3. **Training data contracts and WSL2/Linux workflows now exist.** `tools/` already has cross-platform Python validators (`match_validation.py`, `sprt_linux.py`, `adjudication_audit.py`), `trainer/scripts/stockfish_label.py` already standardizes deterministic single-threaded UCI labeling, and `engine-tuner` already separates outcome-based EPD (`c9`/`c0`) from teacher-eval CSV (`fen,sf_cp,game_result`).

---

## 2. Primary-Source Inventory of Existing Capabilities

### 2.1 Java PGN and Chess-Rules Components

| Component | Source & Lines | Current Capabilities | Observed Gaps / Bugs Relative to `#181` | Reuse Verdict |
| --- | --- | --- | --- | --- |
| `PgnReplayer` | `engine-core/src/main/java/coeusyk/game/chess/core/tools/PgnReplayer.java:1-146` | Replays `.pgn` via tested `Board` + `SanConverter`; emits `GAME` + `PLY` TSV (`fenBefore`, `fenAfter`, `isCapture`, `isCheck`, `scoreCp`, `depth`, `timeS`); logs `SKIP\t<idx>\t<reason>` on stderr (`fc846d3`). | Splits solely on `(?=\\[Event )` (chokes on BOM or missing `[Event`); `[...]` in comments moves `movetextStart`; fails on glued move numbers (`1.e4`, `1...c5`), variations `(...)`, NAGs `$N`, `;` comments; misses mate scores (`+M27/16`), bare times (`{ 25s }`), and termination text (`{ 5.8s, Draw by 3-fold repetition }`); prints `GAME` + prefix `PLY` lines to stdout before mid-game `SKIP`; uses SAN glyphs for `isCapture`/`isCheck`; never queries `Board` repetition/50-move/terminal flags or emits UCI moves. | **Enhance and reuse** as the single authoritative legal-move SAN replayer so `tools/` needs no third-party Python chess library in CI. |
| `PgnExtractor` | `engine-tuner/src/main/java/coeusyk/game/chess/tuner/PgnExtractor.java:1-259` | Has working `stripVariants` (parenthesis-depth stripping), `$N` NAG stripping, and blank-line fallback header parsing (`extractHeader`). | Strips `{...}` comments completely; silently truncates malformed games on `move == null`; emits only shuffled summary EPDs (`<fen> c0 "<result>";`). | **Reuse tokenization patterns** (do not duplicate in Python); leave `PgnExtractor` untouched for tuner backwards compatibility. |
| `SanConverter` | `engine-core/.../notation/SanConverter.java:13-209` | Bidirectional legal SAN conversion (`fromSan`, `toSan`) with `#181` case-folding fix (`bxc5` vs `Bxc5`). | Already verified by `engine-core` unit tests. | **Reuse indirectly via `PgnReplayer`.** |
| `Board` | `engine-core/.../models/Board.java:65, 156-180, 193-329, 791-911, 1152-1208` | Tracks reversible `zobristStack`, `halfmoveClock`, `isThreefoldRepetition()`, `isRepetitionDraw()`, `isFiftyMoveRuleDraw()`, `isInsufficientMaterial()`, `isCheckmate()`, `isStalemate()`, `isActiveColorInCheck()`. Cap `UNMAKE_POOL_SIZE = 768`. | Currently not exposed in `PgnReplayer` output. | **Reuse directly inside `PgnReplayer`.** |
| `UciApplication` | `engine-uci/.../uci/UciApplication.java:396-490, 784-833, 1281-1352` | Accepts `position startpos\|fen ... moves ...`, preserving full `zobristStack` history across moves; exposes `go` and `eval`. | Requires move list in UCI notation (`position ... moves e2e4 e7e5`). | **Reuse downstream** via optional confirmation probes using UCI move prefixes emitted by `PgnReplayer`. |

### 2.2 Python Match Validation, Audit, and Labeling Components

| Component | Source & Lines | Current Capabilities | Observed Gaps / Dependencies | Reuse Verdict |
| --- | --- | --- | --- | --- |
| `match_validation.py` | `tools/match_validation.py:1-365` | Classifies Cute Chess `match.log` + `match.pgn` pairs (`COMPLETE_CAP`, `COMPLETE_BOUNDARY`, `INTERRUPTED`, `OVERRUN`, `INVALID_EVIDENCE`), validates `Score of ...` parity, SPRT LLR near bounds, opening pairs, and duplicate PGN blocks by SHA-256. Pure stdlib. | Assumes Cute Chess 1.5.1 dialect (`[Event `, `White`, `Black`, `Result`, restricted `[Termination]` set, last token equals `Result`). Does not inspect movetext or manual games. | **Reuse directly** (`classify_files` / `classify_run`) whenever a PGN is paired with a Cute Chess `.log`. |
| `adjudication_audit.py` | `tools/adjudication_audit.py:1-135` | Stratifies resignations (`wins by adjudication`) by color and both-engines agreement; evaluates terminal positions with Stockfish (`depth=24`); reports Wilson 95% CIs. | Depends on external `python-chess` (`chess.pgn`) which is **not installed** in `.github/workflows/ci.yml` (`tools/tests` runs Python stdlib + `PyYAML==6.0.2`), system Python `3.15.0`, or `trainer/.venv`; regex `(\w+) vs (\w+)` fails on multi-word names; assumes `NEW`/`OLD`. | **Do not pull `python-chess` into CI tools**; adopt its stratification idea and mate-token regex while keeping `tools/` pure stdlib + `PgnReplayer`. |
| `release-sprt-analyze.py` & `release-sprt-audit.py` | `tools/release-sprt-analyze.py:1-201`, `tools/release-sprt-audit.py:1-491` | Computes Elo, BayesElo LLR reconciliation, 4-field opening prefix audits, and SHA-256 provenance verification (`arguments.json`, `identity.json`). | `read_pgn` silently drops incomplete headers and never parses moves/comments; hardcoded to the 20-game v0.5.7-vs-v0.6.0 protocol. | **Reuse 4-field `position_key` and SHA-256 provenance pattern.** |
| `stockfish_label.py` (`UciEngine`) | `trainer/scripts/stockfish_label.py:54-282` | Persistent deterministic Stockfish UCI driver (`Threads=1`, binary SHA-256 capture, `ucinewgame` + `isready` per eval, `go depth` or `go nodes`, skips `lowerbound`/`upperbound` info lines, timeout respawn via queue reader, `EngineTimeoutError` / `EngineProtocolError`). | Top-level imports pull `trainer.dataset.mmap_shard` (`numpy`), which is absent from `Backend CI` (`ci.yml`), while `.github/workflows/trainer-ci.yml` triggers only on `trainer/**` paths. | **Extract pure-stdlib `UciEngine` core** into a shared module (`tools/uci_driver.py`) imported by both `stockfish_label.py` and the `#181` pipeline (add path trigger to `trainer-ci.yml`). |
| `#336` manual-game scripts | `docs/engineering/investigations/2026-11-27-manual-games/{uci_probe.py,convert.py,trace_mate_tt.py,probe_eval.py}` | Demonstrates full-history replay (`position fen <root> moves ...` vs `--fen-only` control), claimable threefold detection, cold-vs-persistent-TT controls (`conv93_persistent` vs `cleared`/`fresh`), and static `eval` comparison against Stockfish depth 18. | Ad-hoc scripts tied to `python-chess` and manual fixture paths. | **Reuse exact experimental methodology** to distinguish PGN-observed anomalies from confirmed defects. |

### 2.3 PowerShell Scripts (`tools/*.ps1`)

- **`tools/sprt_pgn_pipeline.ps1` (`1-374`):** Windows/PowerShell-only (`java.exe`); uses `Get-ChildItem -File` without `-Recurse` so subdirectories under `tools/results/*/*.pgn` are missed; reads `PgnReplayer` with `2>&1` and retains partial malformed games before `SKIP`; discards Vex score/depth/time columns (`8-10`); hardcodes draw-only filtering (`Result == '1/2-1/2'`) when emitting `c9`; invokes Stockfish up to four redundant times per ply (`EvalBefore` and `EvalAfter` separately inside `QuietCorpus` and again inside `BlunderCorpus` with no position cache); makes Stockfish mandatory even for `OpeningStats` / structural validation; writes no provenance or deduplication.
- **`tools/explain_white_losses.ps1` (`1-624`):** Contains an active regex bug at line 352 (`$moveText -replace '\d+\.+', ' '` strips digits before dots inside `{+1.23/15 15.2s}` comments), uses pseudo-legal `Convert-SanToLan` without pin/check legality, never resets `HalfMove`, requires `[FEN]`, hardcodes `0-1` where `White == 'NEW'`, and spawns a fresh JVM per eval.
- **`tools/extract_draw_failures.ps1` (`1-336`):** Scans `1/2-1/2` games for late `|eval_cp| > ThresholdCp` comments, misses mate annotations `+M*`, ignores side-to-move sign convention, and writes only the opening starting FEN rather than the ply where advantage was lost.
- **`tools/annotate_corpus.ps1` (`1-199`) & `tools/generate_texel_corpus.ps1` (`1-222`):** `annotate_corpus.ps1` references a nonexistent `engine-tuner --label-mode eval` CLI flag; `generate_texel_corpus.ps1` maps Stockfish `cp` via `±228 cp` hard thresholding (`K * 0.4`) into `c9` strings (losing continuous information) and omits `ucinewgame` / `Threads=1`.

---

## 3. Existing `engine-tuner` and `trainer` Corpus Contracts

Primary-source inspection of `engine-tuner/src/main/java/coeusyk/game/chess/tuner/PositionLoader.java`, `TunerMain.java`, `TunerEvaluator.java`, `GradientDescent.java`, `KFinder.java`, `trainer/trainer/contracts/dataset.py`, and `trainer/trainer/dataset/mmap_shard.py` establishes a strict split between **game-outcome labels** and **teacher-eval labels**:

| Consumer | Input Path / Format | Label Semantics & Formula | Perspective | Separation Status |
| --- | --- | --- | --- | --- |
| `engine-tuner` EPD (`PositionLoader.loadEpd` / `load`, `--corpus-format epd`) | `<fen> c9 "<result>";`, `<fen> c0 "<result>";`, `<fen> [<float>]` (`1-0`/`0-1`/`1/2-1/2`). Skips in-check (`board.isActiveColorInCheck()`) and `> 32` pieces. Any trailing EPD opcodes after `c9`/`c0` cause `parseOutcome` to fail and skip the line! | True game outcome (`1.0`, `0.5`, `0.0`). `KFinder` calibrates `K in [0.5, 3.0]` and optimizers minimize `mean((outcome - sigmoid(eval, k))^2)` where `sigmoid(eval, k) = 1 / (1 + 10^(-k * eval / 400))`. | **White-relative** (`TunerEvaluator.evaluateStatic` is White-relative; `loadBalanced` pairs `colorFlipFen` with `1.0 - outcome`). | Pure game-outcome Texel tuning (`KFinder` + outcome MSE). Does **not** read `sf_cp`, `ce`, or `--label-mode eval`. |
| `engine-tuner` CSV (`PositionLoader.loadCsv`, `--corpus-format csv` / `--corpus`) | `fen,sf_cp,game_result` (optional quotes around FEN, header starting with `fen`). | Reads `sf_cp` only and transforms to `pseudoWdl = 1.0 / (1.0 + exp(-sf_cp / 340.0))` (`K_SF = 340.0`). **`game_result` is parsed/present but completely ignored.** | **White-relative** `sf_cp`. | Teacher-eval distillation only. No blending between `game_result` and `sf_cp` exists in `engine-tuner`. |
| `trainer` binary shard (`VEXSHRD` v2 in `mmap_shard.py`, `selfplay_ingest.py`) | `PositionRecord` with `PositionLabel(eval_cp, eval_mate, wdl)` and explicit `has_eval_cp`, `has_eval_mate`, `has_wdl` flags. | Separate unblended storage; `train.py` computes `wdl_lambda * texel_sigmoid(target_cp, k) + (1 - wdl_lambda) * wdl` only at training time. | **Mover-relative** (all of `eval_cp`, `eval_mate`, `wdl`). | Cleanly separated by contract (`DR-E9`). Not touched by `#181` (optional Phase D consumer only). |

---

## 4. Sampling Policy & Selection Bias Analysis

Issue `#181` originally required `QuietCorpus` to filter strictly to draw games (`Result == '1/2-1/2'`) and write `<fen4> c9 "1/2-1/2";` to extend `tools/quiet-labeled.epd`. Primary-source review of `PositionLoader` and `TunerEvaluator` shows why **draw-only `c9` extraction is unsuitable as the default corpus inclusion policy** when Vex aims for outcome-based Texel tuning and independent strength:

1. **Zero-variance outcome collapse (`outcome = 0.5` everywhere):** Under outcome-based Texel tuning (`MSE = mean((0.5 - sigmoid(eval, k))^2)`), every position in a draw-only `c9` extension pulls static evaluation toward `0` regardless of true structural advantage (`+150 cp` compensation or `-150 cp` fortress). If blended with an existing corpus (`quiet-labeled.epd`), it systematically compresses non-draw evaluations (`sigmoid(eval, k) -> 0.5`), weakening score calibration (`K`) and evaluation gradients for decisive imbalance terms (passers, king safety, piece activity).
2. **Positional and opening selection bias:** Filtering exclusively to `1/2-1/2` games over-represents symmetrical structures, opposite-colored-bishop / rook drawish endgames, early threefold repetitions (`noob_3moves` balanced lines where engines trade down immediately), and under-represents imbalanced positions where one engine successfully converts an advantage (`B1` king safety, passed pawn races). Notice `tools/coverage-audit-analysis.md` (`docs/coverage-audit-analysis.md`) already identified `PASSED_MG/EG`, `ROOK7TH`, `ROOKBEHINDPASSER`, and `KINGSAFETY` as Tier B / Tier A starved parameters.
3. **Why decisive (`1-0` / `0-1`) Texel outcome sampling still needs hygiene:** Conversely, naively including all plies from `1-0` / `0-1` SPRT games introduces **late-game tactical label noise** (e.g., a dead-drawn middlegame lost later by a search blunder or time forfeit still tags early middlegame plies as `1-0` or `0-1`) and **temporal correlation** (50 adjacent plies from one game inflate effective sample weight).
4. **Consequence for `#181` corpus policy:**
   - **Strict label separation:**
     - **Outcome-based EPD (`quiet-outcomes-sprt.epd`)** writes `<fen4> c9 "<result>";` using genuine PGN game outcomes (`1-0`, `0-1`, `1/2-1/2`) strictly compatible with `PositionLoader.loadEpd`. It excludes unfinished (`*`), `time forfeit`, `rules infraction`, and `abandoned` terminations for outcome labeling, excludes check positions and early opening plies (`ply <= skip_open_plies`), requires quiet-ply streak (`no capture/check/promotion`), applies configurable **per-game cap / min-ply spacing** (reducing within-game correlation) and **4-field FEN + result conflict resolution** (if the same `fen4` occurs with conflicting outcomes or optional high SF disagreement, either keep first deterministic or record provenance statistics rather than silent duplicate biasing).
     - **Teacher-eval CSV (`quiet-sf-sprt.csv`)** is produced **only** when optional `--stockfish` is supplied, writing `"<fen4>",<white_sf_cp>,<white_game_result>` strictly compatible with `PositionLoader.loadCsv` while explicitly documenting in the accompanying manifest that `PositionLoader.loadCsv` fits `sf_cp` (Stockfish scale `K_SF = 340.0`) and ignores `game_result`.
   - **Preserve `--sampling-mode draw-only` alongside default `all-outcomes` (and `adjudication-aware` filtering):** Retaining `draw-only` satisfies backwards parity with the original `#181` request while allowing controlled ablation against `all-outcomes`, and emitting a deterministic **bias/coverage sidecar report** (`outcome_distribution`, `piece_count_histogram`, `termination_breakdown`, `games_contributed`) so the owner can inspect corpus balance before deciding whether a separate tuning run should consume it.
   - **Never modify production datasets automatically:** All outputs write to an explicit run directory (`--out-dir`) with SHA-256 source manifests. Production files (`tools/quiet-labeled.epd`, `data/*`, `trainer/outputs/*`) are never modified or appended to.

---

## 5. Observed Poor Moves vs Confirmed Engine Defects

The `#336` investigation (`docs/engineering/investigations/2026-11-27-manual-chesscom-games.md`) showed why PGN anomalies must not be conflated with confirmed engine defects:

- In the 2500 Black game, Vex reported mate and played fast moves before drawing by threefold repetition (`63.Kh2`). Confirming the TT repetition defect (`#287`) required deterministic fixed-history vs cleared-table and `--fen-only` vs full-history traces (`trace_mate_tt.py`), not just reading the PGN.
- Similarly, in the 2500 White game (`48.Kf1`), an observed drop against Stockfish depth 18 showed evaluation scale/feature gaps (`f3` pawn restriction, endgame king safety), not an isolated bug fixable by fitting a single term to Stockfish's score.
- Anomalously fast moves (`timeS <= 0.01s`) in manual PGNs were *consistent* with `#335` ponderhit timing loss, yet `#336` explicitly marked individual manual ponderhit timings unverified until reproduced on a deterministic packaged harness.

Accordingly, `#181` Phase 22 defines a two-tier taxonomy in its diagnostic outputs:

1. **PGN / Reference Observations (`classification_tier: "observed_*"`):**
   - `observed_mate_conversion_failure`: Engine PGN comment reported `+M*` for the winning side in a game ending `1/2-1/2` or lost by that side, or mate distance stalled/rebounded across consecutive turns.
   - `observed_repetition_after_advantage`: Game ended `1/2-1/2` (by threefold tag/comment or board `isThreefoldRepetition()`) after one side held strong prior PGN/reference advantage, or entered 2-fold/3-fold repetition (`repCount >= 2`) during a winning phase.
   - `observed_sub10ms_move_anomaly`: Engine move played with `timeS <= 0.01` paired with mate annotation or immediate eval loss (`<= 10 ms` cutoff/ponderhit symptom candidate).
   - `observed_eval_outcome_divergence`: High positive PGN Vex eval (`>= +200 cp`) without mate that subsequently failed to win or lost.
   - `observed_poor_move` / `observed_eval_disagreement` *(only when optional `--stockfish` is supplied)*: Single-move Stockfish mover-relative swing `<= -blunder_threshold_cp`, or large Vex-comment vs Stockfish signed gap `|vex_white_cp - sf_white_cp| >= eval_gap_threshold_cp`. Every `pre_blunders.jsonl` record stores `startFen` plus the full UCI `moves` sequence from the root so any `#336`-style probe can replay with complete repetition/clock history.
2. **Confirmed Engine Defects (`classification_tier: "confirmed_defect"`, outside default PGN-only pass):** Only assigned by a controlled verification harness (such as `convert.py` persistent-vs-cleared conversion, `trace_mate_tt.py` full-history vs FEN-only trace, or an `engine-core` unit test), **never** inferred solely from PGN or Stockfish eval deltas.

---

## 6. Recommended Architecture Summary

1. **Harden `PgnReplayer.java` (`engine-core`):** One canonical, legal-move-checked PGN replayer supporting both Cute Chess SPRT and Chess.com manual PGN dialects, buffered zero-leak error skipping, full move/UCI output (`uciMove`), parsed score kind (`cp` / `mate` / bare time / note), and exact `Board` state flags (`isCapture`, `isCheck`, `pieceCount`, `halfmoveClock`, `repCount`, `threefold`, `repDraw`, `fiftyMove`, `insufficient`, `checkmate`, `stalemate`).
2. **Extract `tools/uci_driver.py`:** Move/share the pure-stdlib deterministic `UciEngine` + `StockfishLabelConfig` + `LabelResult` core out of `trainer/scripts/stockfish_label.py` so both `trainer` and `tools` share one tested UCI driver (`Threads=1`, `ucinewgame` + `isready`, bound-line filtering, binary SHA-256, timeout respawn) with zero `numpy`/`python-chess` dependencies in `Backend CI`. Add `moves` support so controlled full-history probing uses the same driver.
3. **Implement cross-platform Python pipeline (`tools/sprt_pgn_pipeline.py` + `tools/pgn_pipeline/`):** Pure Python 3 stdlib CLI (Linux/WSL2/Windows/macOS) reusing `match_validation.py`, `PgnReplayer`, and optional `uci_driver.py` across `--mode validate | stats | diagnostics | quiet-corpus | blunder-corpus | all`, with `--dry-run`, `--deduplicate`, `--sampling-mode all-outcomes|draw-only`, deterministic ordering, per-position Stockfish caching (1x per unique `fen4`/position instead of 4x), and immutable JSON provenance manifests (`manifest.json`). Retire/deprecate `tools/sprt_pgn_pipeline.ps1`.
4. **Keep NNUE and tuning untouched:** No NNUE trainer/shard changes, no automatic tuning execution, no evaluation parameter recommendations based on Stockfish disagreement, and no auto-mutation of `tools/quiet-labeled.epd` or active match directories.
