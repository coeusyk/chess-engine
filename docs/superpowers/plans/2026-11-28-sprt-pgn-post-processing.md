# #181 Cross-Platform PGN Post-Processing and Diagnostic Pipeline Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the unexecuted Windows-only `#181` PowerShell prototype with a deterministic, cross-platform Java+Python pipeline supporting both Cute Chess SPRT archives and `#336`-style manual games for validation, quarantine/provenance, opening/phase coverage, history-preserving repetition/mate/eval diagnostics, outcome-based Classical Texel extraction, and optional Stockfish reference labeling.

**Architecture:** Harden `engine-core/.../PgnReplayer.java` as the single legal-move PGN replay engine emitting buffered per-game TSV records with full `Board` repetition/terminal flags, UCI move strings, and multi-dialect comment annotations. Extract the pure-stdlib UCI engine driver from `trainer/scripts/stockfish_label.py` into `tools/uci_driver.py` preserving trainer compatibility, and build a modular Python 3 stdlib orchestrator (`tools/sprt_pgn_pipeline.py` + `tools/pgn_pipeline/` helpers) reusing `tools/match_validation.py`, preserving complete `startFen + moves` game history, separating reference-search caching from corpus deduplication, keeping game outcomes (`c9`/`[...]`) strictly separate from optional Stockfish teacher evals (`sf_cp` CSV), and isolating invalid/time-forfeit/adjudicated evidence cleanly.

**Tech Stack:** Java 21 (`engine-core` JUnit 5), Python 3 stdlib (`tools/sprt_pgn_pipeline.py`, `unittest`, no third-party packages required by `Backend CI`), optional external Stockfish UCI binary.

## Global Constraints

- Do not introduce `python-chess`, `numpy`, or other non-CI dependencies into `tools/` or `.github/workflows/ci.yml` (`tools/tests` runs Python stdlib + `PyYAML==6.0.2`).
- Preserve full game history (`startFen` plus ordered UCI `moves` list) for history-sensitive diagnostics and extracted pre-blunder records.
- External Stockfish analysis (`--stockfish`) must remain strictly optional; `validate`, `stats`, `diagnostics` (PGN/Board tier), and outcome-based `quiet-corpus` must succeed without Stockfish.
- **Amendment 1 (Cache vs Dedup separation):** Never cache history-sensitive evaluations by `FEN4` alone. Reference-search caching keys on `(history_mode, fen6_or_start_fen, moves_tuple, engine_binary_sha256, engine_uci_id, sorted_options, search_budget)` and stays strictly separate from corpus deduplication.
- **Amendment 2 (Layered dedup & conflicting outcomes):** Separate (a) duplicate source files/games, (b) within-game repeated positions, and (c) identical `FEN4` positions across independent games. Preserve conflicting outcome distributions (`outcome_distributions.jsonl` and weighted `[mean_outcome]` or per-game `c9` under explicit `--conflict-policy`) rather than arbitrarily dropping conflicts to the first seen label.
- **Amendment 3 (Identities, terminations, quarantine):** Record engine identities (`White`, `Black`), provenance hashes, and termination categories (`natural`, `adjudication`, `time_forfeit`, `rules_infraction`, `abandoned`, `unterminated`, `unknown`). Separate evaluation-adjudicated outcomes from natural outcomes, exclude invalid/`time_forfeit`/`abandoned`/`unterminated` games from tuning datasets, and quarantine invalid match evidence (`quarantine_report.json`) rather than mixing it into corpora.
- **Amendment 4 (Observed vs confirmed & verified perspectives):** Distinguish observed PGN/reference anomalies (`observed_*`) from confirmed engine defects (`confirmed_defect`). Fast moves (`time_s <= 0.01`) alone are informational timing telemetry, not defects. Verify annotation score perspectives against real dialect fixtures (`cutechess` and `manual_chesscom`) before enabling score-based diagnostics; mark missing or `ambiguous_perspective` annotations explicitly and exclude ambiguous scores from eval-swing diagnostics.
- **Amendment 5 (Consumer inventory & compatibility):** Inventory and migrate existing `PgnReplayer` callers (`tools/sprt_pgn_pipeline.ps1` only in repo), preserve `trainer` import and test compatibility across `uci_driver.py` extraction, and add an automated Java-to-Python integration test after JAR packaging alongside isolated unit tests.
- Never mix game-outcome labels (`PositionLoader.loadEpd`: `c9`/`c0`/`[...]`) with Stockfish teacher labels (`PositionLoader.loadCsv`: `fen,sf_cp,game_result`), and never auto-append to `tools/quiet-labeled.epd`, `data/*`, or `trainer/outputs/*`.
- Preserve `--sampling-mode draw-only` alongside default `all-outcomes` and record selection-bias / outcome distribution metrics in `manifest.json`.
- While `#337` SPRT is active, restrict work to non-intensive edits and lightweight pure-Python unit tests; defer Maven suites, JAR packaging, Java-to-Python integration runs, Stockfish probes, and pipeline archive demos until `#337` completes.

## Execution Record

- **Approved revision and approval reference:** Plan revision 1 reviewed, amended, and accepted for final verification on 2026-11-28 on topic branch `feat/sprt-pgn-post-processing` (worktree `/home/coeusyk/projects/chess-engine-181-plan`, branched from `a09303d`).
- **Slice progress and verification evidence:**
  - `Slice 1` (`PgnReplayer.java`, `Board.java`, `SanConverter.java`, `PgnReplayerTest.java`): authored; `mvn -B -pl engine-core test` deferred until active `#337` SPRT finishes.
  - `Slice 2` (`tools/uci_driver.py`, `trainer/scripts/stockfish_label.py`, `.github/workflows/trainer-ci.yml`, `tools/tests/test_uci_driver.py`): authored; `test_uci_driver.py` passed (`2` tests) and `scripts.stockfish_label` import verified cleanly; full `pytest` trainer suite deferred until `#337` finishes.
  - `Slices 3–5` (`tools/pgn_pipeline/{__init__.py,archive.py,analysis.py,extraction.py}`, `tools/sprt_pgn_pipeline.py`, `tools/sprt_pgn_pipeline.ps1`, `.github/workflows/ci.yml`, `tools/tests/test_sprt_pgn_pipeline.py`, `tools/tests/test_pgn_pipeline_integration.py`): authored with all five acceptance refinements (independent identical-move games across files/rounds preserved, documented outcome weighting semantics, sibling manifest engine revision recovery, `--advantage-cp 100`, post-JAR `REQUIRE_JAVA_INTEGRATION=1` step in `ci.yml`); pure-Python `unittest` run passed (`61` tests in `0.125s`, `3` expected skips).
- **CI repair and follow-up:** `b09defe` fixed Python 3.14 validator loading and the trainer's missing `time` import. It also fixed default quarantine filtering, kept repetition history on both sides of a move, and restarted the reference engine on timeout. The independent review found that a restart could change the executable without changing cache provenance. `7bf702f` now checks SHA-256 and UCI ID before evaluating with the new process. The follow-up review passed.
- **Integrated verification and final review status:** [Backend CI](https://github.com/coeusyk/chess-engine/actions/runs/46164888896) passed on `b09defe` on GitHub-hosted Ubuntu, including packaging the engine-uci JAR and running `REQUIRE_JAVA_INTEGRATION=1 python3 -m unittest tools/tests/test_pgn_pipeline_integration.py -v`. [Trainer CI](https://github.com/coeusyk/chess-engine/actions/runs/46165133763) passed on `7bf702f`. The local stdlib and stub command `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest tools/tests/test_sprt_pgn_pipeline.py tools/tests/test_uci_driver.py -v` passed all seven tests in 0.106s after the provenance fix. Check the current PR head for the re-verification runs.
- **Outstanding work and next action:** PR #341 remains a draft targeting `develop`. After #337 releases the host, demonstrate diagnostics on the eight archived manual games and process a representative completed SPRT archive with `--dry-run` and an isolated scratch output directory. The optional real Stockfish run and local Maven, JVM integration, and trainer runs remain deferred.

---

## Verified Existing Consumer Inventory (Amendment 5)

1. **`PgnReplayer` callers (`git grep PgnReplayer` across `a09303d`):**
   - Active code caller: `tools/sprt_pgn_pipeline.ps1:193` (`java -cp $EngineJar coeusyk.game.chess.core.tools.PgnReplayer $PgnPath 2>&1`).
   - Docs / checksum records only: `docs/architecture/diagnostics/move-engagement-inventory.md:56`, `docs/architecture/research/release-comparison-v0.5.7-v0.6.0/identity/classes-*.sha256`.
   - Strategy: Migrate `PgnReplayer` cleanly to versioned TSV v2 (`SCHEMA\tpgn-replayer/2` or clean `GAME`/`PLY` columns documented in Javadoc) and update `tools/pgn_pipeline/archive.py` + migrate `tools/sprt_pgn_pipeline.ps1` to delegate to `tools/sprt_pgn_pipeline.py`.
2. **`stockfish_label.py` consumers:**
   - `trainer/tests/scripts/test_stockfish_label.py` imports `EngineProtocolError`, `EngineTimeoutError`, `StockfishLabelConfig`, `UciEngine`, `_resolve_engine_path`, `label_positions` from `scripts.stockfish_label`.
   - Strategy: Extract pure-stdlib driver core into `tools/uci_driver.py` and re-export all symbols cleanly inside `trainer/scripts/stockfish_label.py` so zero trainer callers or tests break.

---

## File Structure and Module Responsibilities

- **Modify:** `engine-core/src/main/java/coeusyk/game/chess/core/tools/PgnReplayer.java`
- **Create:** `engine-core/src/test/java/coeusyk/game/chess/core/tools/PgnReplayerTest.java`
- **Create:** `tools/uci_driver.py`
- **Modify:** `trainer/scripts/stockfish_label.py`, `.github/workflows/trainer-ci.yml`
- **Create:** `tools/tests/test_uci_driver.py`
- **Create:** `tools/pgn_pipeline/__init__.py`
- **Create:** `tools/pgn_pipeline/archive.py` (PGN discovery, game fingerprinting, `match_validation.py` quarantine, dialect classification, `PgnReplayer` subprocess orchestration)
- **Create:** `tools/pgn_pipeline/analysis.py` (opening/phase/termination coverage stats, verified score-perspective diagnostics, timing telemetry, `observed_*` classification)
- **Create:** `tools/pgn_pipeline/extraction.py` (`ReferenceEvalCache` with history/engine/options/budget identity, 3-layer dedup, conflict-preserving `PositionLoader` EPD `[mean]` / `c9` + distribution sidecar, optional `quiet-sf-sprt.csv`, `pre_blunders.jsonl`/`.epd` with full history)
- **Create:** `tools/sprt_pgn_pipeline.py` (CLI entry point)
- **Modify:** `tools/sprt_pgn_pipeline.ps1` (thin delegating wrapper to `python tools/sprt_pgn_pipeline.py`)
- **Create:** `tools/tests/test_sprt_pgn_pipeline.py`, `tools/tests/test_pgn_pipeline_integration.py`, `tools/tests/fixtures/pgn_pipeline/`

---

### Task 1 (Slice 1): Harden `PgnReplayer.java` with Dialect Support, Buffered Skip, UCI Moves, and Board State

**Files:**
- Modify: `engine-core/src/main/java/coeusyk/game/chess/core/tools/PgnReplayer.java`
- Create: `engine-core/src/test/java/coeusyk/game/chess/core/tools/PgnReplayerTest.java`

**Interfaces:**
- Consumes: `Board(String)`, `Board.makeMove(Move)`, `Board.toFen()`, `Board.isActiveColorInCheck()`, `Board.isCheckmate()`, `Board.isStalemate()`, `Board.isFiftyMoveRuleDraw()`, `Board.isInsufficientMaterial()`, `Board.isThreefoldRepetition()`, `Board.isRepetitionDraw()`, `Board.getHalfmoveClock()`, `Board.getAllOccupancy()`, `Board.getPiece(int)`, `Board.getZobristHash()`, `SanConverter.fromSan(String, Board)`, `Move` (`startSquare`, `targetSquare`, `reaction`).
- Produces stdout (buffered per game, written only on complete replay):
  - `GAME\t<idx>\t<white>\t<black>\t<result>\t<termination>\t<startFen>\t<metaJson>`
  - `PLY\t<idx>\t<ply>\t<san>\t<uci>\t<fenBefore>\t<fenAfter>\t<isCapture>\t<isCheck>\t<pieceCount>\t<halfmoveClock>\t<repCount>\t<flagsCsv>\t<scoreKind>\t<scoreVal>\t<depth>\t<timeS>\t<commentNote>`
  - Produces stderr on invalid game: `SKIP\t<idx>\t<reason>` (zero stdout lines emitted for skipped games).

- [ ] **Step 1: Write `PgnReplayerTest.java` covering Cute Chess SPRT, Chess.com manual dialect, nested variations, NAGs, glued move numbers, repetition count/flags, mate/bare-time/termination comments, and zero-leak malformed-game `SKIP`.**
- [ ] **Step 2: Implement hardened `PgnReplayer.java` (`run(Path, PrintStream, PrintStream)` + character-level tokenizer + `Board`-truth `isCapture`/`isCheck`/Zobrist `repCount` over reversible history + normalized `uci` formatting + escaped TSV + buffered game flush).**
- [ ] **Step 3 (post-SPRT):** Run `mvn -B -pl engine-core test -Dtest=PgnReplayerTest && mvn -B -pl engine-core test`.
- [ ] **Step 4:** Commit Slice 1 cleanly.

---

### Task 2 (Slice 2): Extract Pure-Stdlib `tools/uci_driver.py` Shared with `trainer/scripts/stockfish_label.py`

**Files:**
- Create: `tools/uci_driver.py`
- Modify: `trainer/scripts/stockfish_label.py`
- Modify: `.github/workflows/trainer-ci.yml`
- Create: `tools/tests/test_uci_driver.py`

**Interfaces:**
- Produces in `tools/uci_driver.py`:
  - `StockfishLabelConfig(engine_path: Path, nodes: Optional[int] = None, depth: Optional[int] = None, timeout_seconds: float = 30.0, options: Tuple[Tuple[str, str], ...] = ())`
  - `LabelResult(eval_cp: Optional[int], eval_mate: Optional[int], search_depth: Optional[int], search_nodes: Optional[int], bestmove: Optional[str] = None, pv: Tuple[str, ...] = ())`
  - `UciEngine.start(startup_timeout_seconds=...)`, `UciEngine.evaluate(fen, config, moves=(), new_game=True)`, `UciEngine.effective_options()`, `UciEngine.close()`.
- Preserves identical imports and behavior in `trainer/scripts/stockfish_label.py`.

- [ ] **Step 1: Write `tools/tests/test_uci_driver.py` testing bound filtering, `go depth`/`go nodes`, optional `moves` history, `Threads=1` + canonical options recording, and timeout respawn.**
- [ ] **Step 2: Implement `tools/uci_driver.py` (pure stdlib, no `from __future__ import annotations`).**
- [ ] **Step 3: Wire `trainer/scripts/stockfish_label.py` via `importlib.util.spec_from_file_location` to re-export exact symbols without importing `numpy` into `tools/`, and add `'tools/uci_driver.py'` to `.github/workflows/trainer-ci.yml`.**
- [ ] **Step 4:** Run `python3 -m unittest discover -s tools/tests -p "test_uci_driver.py" -v` (lightweight) and `/home/coeusyk/projects/chess-engine/trainer/.venv/bin/python -m pytest trainer/tests/scripts/test_stockfish_label.py` (or check after `#337`).
- [ ] **Step 5:** Commit Slice 2 cleanly.

---

### Task 3 (Slice 3): Cross-Platform Archive Discovery, Match Quarantine, Engine Provenance, Opening/Phase/Termination Stats (`archive.py`, `analysis.py`, `sprt_pgn_pipeline.py`)

**Files:**
- Create: `tools/pgn_pipeline/__init__.py`
- Create: `tools/pgn_pipeline/archive.py`
- Create: `tools/pgn_pipeline/analysis.py`
- Create: `tools/sprt_pgn_pipeline.py`
- Create: `tools/tests/fixtures/pgn_pipeline/` (fixture PGNs, logs, and pre-recorded `PgnReplayer` TSVs)
- Create: `tools/tests/test_sprt_pgn_pipeline.py`

**Interfaces:**
- Consumes: `PgnReplayer` TSV protocol (or injected TSV parser/replay runner for fast isolated CI tests before `mvn package`), `tools/match_validation.py::classify_files`.
- Implements:
  - Duplicate source-file SHA-256 detection and cross-file duplicate-game fingerprint deduplication.
  - Quarantine classification (`quarantine_report.json`) separating `INVALID_EVIDENCE` / `INTERRUPTED` / `OVERRUN` matches and `SKIP` games from valid corpus candidates.
  - Canonical `termination_category` parser (`natural`, `adjudication`, `time_forfeit`, `rules_infraction`, `abandoned`, `unterminated`, `unknown`).
  - Dialect detection (`cutechess`, `manual_chesscom`, `unknown`) paired with fixture-verified score perspective status (`verified_mover_at_ply`, `time_only`, `missing`, `ambiguous_perspective`).
  - Deterministic opening stats (`sprt_opening_stats.csv`), phase coverage (`phase_coverage.csv` including `natural_vs_adjudicated` breakdown), `--dry-run`, and `manifest.json`.

- [ ] **Step 1: Write failing tests for archive discovery, quarantine isolation, termination categorization, dialect perspective classification, opening/phase stats, determinism, and `--dry-run`.**
- [ ] **Step 2: Implement `tools/pgn_pipeline/archive.py`, coverage portion of `analysis.py`, and initial `validate` + `stats` CLI in `tools/sprt_pgn_pipeline.py`.**
- [ ] **Step 3:** Run lightweight `python3 -m unittest discover -s tools/tests -p "test_sprt_pgn_pipeline.py" -v`.

---

### Task 4 (Slice 4): History-Sensitive Repetition, Mate-Conversion, Timing Telemetry, and Perspective-Gated Diagnostics

**Files:**
- Modify: `tools/pgn_pipeline/analysis.py`
- Modify: `tools/sprt_pgn_pipeline.py`
- Modify: `tools/tests/test_sprt_pgn_pipeline.py`

**Interfaces:**
- Produces `pgn_diagnostics.jsonl` and `pgn_diagnostics_summary.json`:
  - `observed_mate_conversion_failure`: Engine reported `+M*` then failed to win (`1/2-1/2` or lost) or mate distance stalled/rebounded.
  - `observed_repetition_after_advantage`: Game ended `1/2-1/2` after verified prior advantage or reached `repCount >= 2` while holding advantage; carries `startFen` + `movesUci` prefix up to `ply`.
  - `observed_eval_outcome_divergence`: Verified non-mate eval `>= +200 cp` in a game not won by that side.
  - `observed_eval_disagreement`: *(optional, only when `--stockfish` provided and annotation perspective is `verified_mover_at_ply`)* `|vex_white_cp - sf_white_cp| >= eval_gap_threshold_cp`.
  - **Timing telemetry (`timing_telemetry` summary + explicit `annotation_status`):** Fast moves (`timeS <= 0.01`) are counted as timing telemetry and never emitted as defect flags on their own; ambiguous or unavailable annotations are counted explicitly (`ambiguous_perspective_skipped`, `time_only_plies`, `missing_annotation_plies`) and excluded from score-based rules.
  - Every emitted record sets `"classification_tier": "observed_anomaly"` (never `"confirmed_defect"`).

- [ ] **Step 1: Write failing diagnostic tests covering mate-conversion failure, repetition-after-advantage, perspective gating (`ambiguous_perspective` skips eval diagnostics), fast-moves-not-a-defect invariant, and optional SF disagreement.**
- [ ] **Step 2: Implement `collect_diagnostics` in `analysis.py` and wire `--mode diagnostics` in `sprt_pgn_pipeline.py`.**
- [ ] **Step 3:** Run `python3 -m unittest discover -s tools/tests -p "test_sprt_pgn_pipeline.py" -v`.

---

### Task 5 (Slice 5): Reference Cache, 3-Layer Dedup & Conflict-Preserving Corpus Extraction, Integration Test, and PS1 Wrapper

**Files:**
- Create: `tools/pgn_pipeline/extraction.py`
- Modify: `tools/sprt_pgn_pipeline.py`
- Modify: `tools/sprt_pgn_pipeline.ps1`
- Create: `tools/tests/test_pgn_pipeline_integration.py`
- Modify: `tools/tests/test_sprt_pgn_pipeline.py`

**Interfaces:**
- **`ReferenceEvalCache`** (`extraction.py`): key `(history_mode, fen_or_start_fen, tuple(moves_uci), engine_binary_sha256, engine_uci_id, tuple(sorted(options.items())), search_budget)` — strictly separate from corpus dedup; never caches history-sensitive queries by `fen4`.
- **Three-layer deduplication & conflict preservation:**
  - Excludes quarantined matches and `time_forfeit` / `rules_infraction` / `abandoned` / `unterminated` / `*` games from tuning corpora; `--exclude-adjudicated` filters adjudicated games separately from natural outcomes.
  - Collapses duplicate games and within-game repeated `fen4`s while aggregating independent-game `fen4` outcomes into `outcome_distributions.jsonl` (`wins`, `draws`, `losses`, `games`, `mean_outcome`, `natural_wins`, `adjudicated_wins`).
  - Emits `quiet-outcomes-sprt.epd` cleanly compatible with `PositionLoader.loadEpd` (`--conflict-policy aggregate-mean` gives equal `1/M` weight per unique `fen4` with bracketed `[mean_outcome]` preserving empirical `(W + 0.5*D)/N`; `keep-per-game` gives equal weight per independent contributing game with intra-game repeats collapsed; `drop-conflicts` omits mixed `fen4`s; exact rule recorded in `manifest.json["quiet_corpus"]["aggregation_weighting_semantics"]`).
  - Independent identical-move games across different source files or distinct rounds are preserved (never discarded as duplicate evidence); only identical byte files and intra-file/same-round identical replays are deduplicated.
  - Recovers sibling engine commits and JAR SHA-256s from `provenance.json`, `identity.json`, `05-environment.json`, or `01-git-state.txt` where present.
  - Preserves `--sampling-mode draw-only` alongside default `all-outcomes` and writes `selection_bias_metrics` into `manifest.json`.
  - When `--stockfish` is provided, writes separate `quiet-sf-sprt.csv` (`fen,sf_cp,game_result` with White-relative `sf_cp`) and `pre_blunders.jsonl` / `pre_blunders.epd` (carrying `startFen`, `movesUci`, `fenBefore`, `gameResult`, `terminationCategory`, `"classification_tier": "observed_poor_move"`).
- **Automated Java-to-Python integration test (`test_pgn_pipeline_integration.py`):** Locates built `engine-uci/target/engine-uci-*.jar` (fails if `REQUIRE_JAVA_INTEGRATION=1` and JAR is missing; skips cleanly before Maven build during `ci.yml` step 1), and `.github/workflows/ci.yml` runs `mvn -B -pl engine-core,engine-uci -am package -DskipTests` followed by `REQUIRE_JAVA_INTEGRATION=1 python3 -m unittest tools/tests/test_pgn_pipeline_integration.py -v`.

- [ ] **Step 1: Write failing extraction & integration tests (`test_sprt_pgn_pipeline.py` & `test_pgn_pipeline_integration.py`).**
- [ ] **Step 2: Implement `extraction.py`, wire `quiet-corpus`, `blunder-corpus`, `all` in `sprt_pgn_pipeline.py`, and convert `sprt_pgn_pipeline.ps1` to a delegating wrapper.**
- [ ] **Step 3:** Run lightweight `python3 -m unittest discover -s tools/tests -v`.
- [ ] **Step 4 (deferred until active `#337` SPRT finishes):**
  - Build & run Java suites: `mvn -B -pl engine-core,engine-tuner -am test && mvn -B -pl engine-core,engine-uci -am package -DskipTests`
  - Run automated Java-to-Python integration test: `REQUIRE_JAVA_INTEGRATION=1 python3 -m unittest discover -s tools/tests -v`
  - Run trainer regression suite: `cd trainer && /home/coeusyk/projects/chess-engine/trainer/.venv/bin/python -m pytest tests/scripts/test_stockfish_label.py -v`
  - Run pipeline demonstrations (with `--dry-run` AND isolated scratch `--out-dir`) on (a) all 8 archived manual games in `docs/engineering/investigations/2026-11-27-manual-games/games/` and (b) a completed archived SPRT (`tools/results/p17-4/20260920-103500/` and/or `tools/results/phase21-stage6/20261011T061318503Z-b5a507c6/`).
- [ ] **Step 5:** Obtain one focused independent review, address any findings, verify clean diff + dev-entry/docs, and open focused PR for `#181`.

---

## Acceptance Criteria

- [ ] **AC-1 Cross-platform & CI clean:** Runs on Linux/WSL2, Windows, and macOS via Python 3 stdlib + Java `PgnReplayer` without `python-chess`; all `tools/tests` and `mvn -pl engine-core,engine-tuner -am test` pass, plus post-JAR `REQUIRE_JAVA_INTEGRATION=1` integration tests and `test_stockfish_label.py`.
- [ ] **AC-2 Archive validation & quarantine:** Validates SPRT log+PGN pairs via `match_validation.py`, quarantines `INVALID_EVIDENCE`/`INTERRUPTED`/`OVERRUN`/malformed games in `quarantine_report.json` instead of polluting tuning outputs, and never crashes on bad SAN.
- [ ] **AC-3 Provenance, dialect verification, & coverage:** Records engine identities, input/output SHA-256s, and termination categories; separates `natural` vs `adjudication`; verifies dialect score perspectives (`cutechess`, `manual_chesscom`) from fixtures and marks missing/ambiguous scores explicitly.
- [ ] **AC-4 History-preserving diagnostics & tier boundaries:** Emits `observed_*` repetition, mate-conversion, and eval-divergence diagnostics with `startFen` + UCI `moves` prefixes without requiring Stockfish; treats fast moves alone as timing telemetry, not defects.
- [ ] **AC-5 Reference-cache vs corpus-dedup & label separation:** Caches Stockfish evals only by full `(history_mode, fen6/history, engine_sha256, id, options, budget)` (never `fen4`); applies 3-layer corpus dedup while preserving conflicting cross-game outcomes; separates game-outcome EPD (`PositionLoader.loadEpd`) from optional White-relative Stockfish CSV (`PositionLoader.loadCsv`) and pre-blunder JSONL.
- [ ] **AC-6 Determinism, `--sampling-mode`, `--dry-run`, & safety:** Identical inputs yield byte-identical deterministic outputs; preserves `--sampling-mode draw-only` alongside `all-outcomes` with bias metrics in `manifest.json`; `--dry-run` writes zero files; production corpora and `#337` artifacts untouched; `sprt_pgn_pipeline.ps1` delegates without duplicate logic.
