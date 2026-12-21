# Dev Entries - Miscellaneous / Cross-Phase

### [2026-03-22] Repo Hygiene — Ignore IDE/Container Metadata in Both Repositories

**Built:**

- Updated ignore rules to keep local workspace metadata out of commits for both repositories.
- Added explicit `.devcontainer/` ignore coverage in backend and frontend repositories.
- Added explicit `.idea/` and `.devcontainer/` ignore section in frontend repository for clarity.
- Removed already tracked frontend `.idea/` and `.devcontainer/` files from Git index using cached removal.

**Decisions Made:**

- Keep local IDE/container configuration as developer-local artifacts, not versioned source.
- Prefer explicit ignore entries even when partial IDEA patterns already exist to avoid ambiguity.

**Broke / Fixed:**

- Problem: `.idea` and `.devcontainer` artifacts were still entering/staying in commits, especially in frontend repository.
- Fix: normalized `.gitignore` entries plus `git rm -r --cached --ignore-unmatch` on both target folders.

**Measurements:**

- Backend repo status: only `.gitignore` modified for ignore policy extension.
- Frontend repo status: staged index removals for tracked `.idea` and `.devcontainer` files and `.gitignore` update.
- Perft depth 5 (startpos): Not measured in this cycle.
- Nodes/sec: Not measured in this cycle.
- Elo vs. baseline: Not measured in this cycle.

**Next:**

- Commit the staged deletions in frontend repo so tracked IDE/container files are fully dropped from history going forward.

### [2026-03-22] UI Interaction Upgrade — King-In-Check Indicator and Drag/Drop Moves

**Built:**

- Implemented a visible king-in-check board indicator driven by backend check-state endpoint.
- Reworked board interaction flow in React state (selected square, target squares, check square) instead of imperative DOM mutation.
- Added drag-and-drop move support for pieces using HTML5 drag events (`dragstart`, `dragover`, `drop`).
- Preserved click-to-move behavior as fallback and for parity with existing interaction.
- Refactored `Piece` component into a render-only component with click/drag callbacks supplied by `Board`.

**Decisions Made:**

- Keep backend API contract unchanged; UI computes legal targets from `possibleMoves` already returned by backend.
- Treat drag/drop as alternate input path to the same validated move execution flow (`/make-move`) to avoid duplicated rules.

**Broke / Fixed:**

- Initial refactor introduced a React hooks rule violation (`useMemo` called after conditional return).
- Fixed by removing conditional hook usage and using a render-local `Set` for target-square lookup.

**Measurements:**

- Frontend production build: passed after fixes.
- Runtime validation: pending manual board interaction verification with backend running.
- Perft depth 5 (startpos): Not measured in this cycle.
- Nodes/sec: Not measured in this cycle.
- Elo vs. baseline: Not measured in this cycle.

**Next:**

- Manual QA: verify king check highlight appears/disappears correctly after move sequences.
- Manual QA: verify drag-drop legal moves execute and illegal drops are ignored.

### [2026-03-22] UI Drag Reliability Fix — Replaced Native HTML5 Drag with Custom Pointer Drag

**Built:**

- Replaced browser-native `draggable`/`dragstart`/`drop` interaction with a custom pointer-driven drag model.
- Added board-level drag tracking using window `mousemove`/`mouseup` listeners during active drag.
- Implemented square hit detection via `elementFromPoint(...).closest('.board-square')` for robust targeting.
- Added detached drag preview piece that follows cursor while hiding source piece during drag.

**Decisions Made:**

- Native HTML5 drag ghost image was rejected for chess UX because it keeps source piece in place and introduces inconsistent start behavior.
- Click-to-move remains as fallback and shares the same backend move execution path.

**Broke / Fixed:**

- User-reported bug: dragging only worked intermittently, often requiring prior click/select and sometimes dragging a different piece.
- Root cause: mixed click-selection state and native drag lifecycle conflict.
- Fix: single custom drag state source in React (`draggingPiece`) with deterministic move/drop handling.

**Measurements:**

- Frontend production build: passed after custom drag refactor.
- Runtime validation: pending final manual verification in local play session.
- Perft depth 5 (startpos): Not measured in this cycle.
- Nodes/sec: Not measured in this cycle.
- Elo vs. baseline: Not measured in this cycle.

**Next:**

- Manual QA: verify press-hold immediately starts drag on the same piece without pre-click.
- Manual QA: confirm dragged piece detaches visually and reattaches correctly on legal/illegal release.

### [2026-03-23] Cross-Repo Feature Slice — SAN Notation + Board Coordinate Labels

**Built:**

- Added SAN conversion utility in `engine-core`:
	- `SanConverter.toSan(Move, Board)` (pre-move board state),
	- `SanConverter.fromSan(String, Board)` (legal-move matching parser).
- Implemented SAN rules for:
	- pawn moves/captures,
	- piece moves,
	- disambiguation,
	- castling,
	- promotion suffix,
	- check/checkmate suffixes,
	- en passant SAN capture form.
- Added SAN unit tests (`SanConverterTest`) for generation/parsing scenarios.
- Updated REST payloads in `chess-engine-api` to return both formats per move:
	- `uci` (internal/interaction),
	- `san` (display),
	- with existing `startSquare/targetSquare/reaction` retained for compatibility.
- Added `MoveNotation` DTO and rewired setup/piece-moves/make-move responses to emit notation-enriched move arrays.
- Updated React UI board to render coordinate labels outside the square grid:
	- file labels below board,
	- rank labels to the left,
	- both derived solely from `orientation` prop.
- Replaced DOM class-toggle board flip with React orientation state in `App` and prop-driven board rendering.

**Decisions Made:**

- Kept UCI module protocol strictly unchanged (UCI long algebraic only).
- Treated SAN as display/REST concern and preserved move execution via existing square-index flow.
- Implemented coordinate layout with flex wrappers (no absolute overlay) to preserve alignment across responsive sizes.
- Deferred analysis SSE/PV SAN wiring because analysis SSE endpoint is a later-phase scope item (Phase 6 in plan).

**Broke / Fixed:**

- SAN promotion test initially used an illegal promotion position; corrected FEN to legal promotion setup.
- Updated expected SAN for promotion position to include check suffix (`e8=Q+`) after legality/evaluation verification.

**Measurements:**

- `engine-core` SAN test subset: SUCCESS (`5 tests`, `0 failures`).
- Full backend reactor run: SUCCESS (`54 tests`, `0 failures`, `1 skipped tactical`).
- `chess-engine-api` + `engine-core` compile run: SUCCESS.
- Frontend production build (`chess-engine-ui`): SUCCESS.

**Next:**

- Add REST-level API contract tests asserting `{ uci, san }` fields are present in move payloads.
- If/when Phase 6 work starts, wire SAN formatting for streamed PV lines on analysis SSE endpoint and analysis panel.

### [2026-03-24] Documentation — README Updated to Phase 2 Complete

**Built:**

- Updated backend `README.md` current-status section to mark Phase 2 complete.
- Added a concise summary of completed Phase 2 scope items (search, TT, time management, UCI).
- Updated roadmap section from "Phase 2 focus" to "Phase 3 focus (Strength Scaling)".
- Removed stale wording that described `engine-uci` as only a Phase 2 expansion target.

**Decisions Made:**

- Kept Phase 1 completion details in place while promoting Phase 2 completion to top-level status.

**Broke / Fixed:**

- Documentation-only update; no runtime or build behavior changes.

**Measurements:**

- N/A (docs update only).
- Perft depth 5 (startpos): Not measured in this cycle.
- Nodes/sec: Not measured in this cycle.
- Elo vs. baseline: Not measured in this cycle.

**Next:**

- Keep README phase status aligned as Phase 3 implementation work lands.

### [2026-12-15] Segmented SPRT supervisor (#403)

**Built:**

- `tools/segmented_sprt.py`, which plays an SPRT as 64-game segments, pauses between them and resumes from an append-only ledger. Guide: `docs/engineering/segmented-sprt.md`. Plan: `docs/superpowers/plans/2026-12-15-segmented-sprt-supervisor.md`.

**Decisions Made:**

- An invalid segment is quarantined and never counted. The run halts until a person records a replay, with a cause outside both engines, or an invalid run.
- A resume refuses while the launcher of an interrupted segment still holds its output file, because a launcher in preflight has no Cute Chess process to find.
- Engine jars are hashed again after every segment. Private copies of the jars were not added: a file replaced and restored during one segment stays undetected.

**Broke / Fixed:**

- The independent review found 15 issues, none of them a double count in normal operation. 13 were fixed. The guide lists the two that were accepted, with severity and reasons.

**Measurements:**

- Tools suite on Linux, with PyYAML as in CI: 845 tests, no failure. Supervisor tests on native Windows with `.exe` stand-ins: 66 pass and 1 is skipped.
- Native drill (`docs/engineering/investigations/2026-12-15-segmented-sprt-drill.md`): 384 games counted and 404 finished, 410 started. All three interruptions passed, and the LLR was reproduced to 7.3e-14. A pause took 107 s and a match stop 2 s.

**Next:**

- Nothing open. On 2026-12-15 the owner accepted the drill and approved the supervisor as an optional method in `CLAUDE.md` section 6, limited to native Windows, bounds [0, 5], 64-game segments and a cap of at most 10,000 games. Each campaign still needs its own approval.

### [2026-12-15] Discarded iterations are no longer reported as results (UCI reporting, follow-up to the #414 replay)

**Built:** `IterationInfo` has a new field `discarded`, set by `Searcher` for a cut-off first line whose move and score the search threw away. `UciApplication.infoLine` prints only `info nodes nps time hashfull` for such a line. Completed iterations, adopted exact partial root results, the fallback answer of a search that completed nothing and the later MultiPV lines are printed as before. Cute Chess behavior is recorded in `docs/engineering/investigations/2026-12-15-cute-chess-bound-scores.md`.

**Decisions Made:** Marking the score `upperbound` was rejected, because Cute Chess 1.5.1 records `score cp N upperbound` as an exact score and takes the depth and variation from any line. Dropping the line altogether was rejected, because it would lose the final node count and time. The classification is made in `Searcher`, since the UCI layer sees `completed=false` both for adopted and for discarded results. Later MultiPV lines are searched with the full window, so a cut-off one holds an exact score for its move and never decides the answer. They stay as they were. The REST analysis stream in `AnalysisService` forwards the same unfinished iterations and is not changed here.

**Broke / Fixed:** The printed score of a discarded iteration was often only an upper bound, and its variation could start with a different move from `bestmove`. PGN scores and depths recorded with Vex up to v0.8.1 can come from such iterations.

**Measurements:** 900 searches on the published v0.8.1 jar and on this build (30 positions of the #414 selection, node limits from 1,000 to 30,000): the last reported variation started with another move than `bestmove` in 54 searches before and in none after, and all 900 `bestmove` lines are identical. Production bench at depth 13: 4,360,731 nodes, unchanged. Tests: engine-core 912, engine-uci 163, chess-engine-api 44 and engine-tuner 209, 0 failures.

### [2026-12-15] The REST analysis stream skips discarded iterations (follow-up to #520)

**Built:** `AnalysisService.sendInfoEvent` sends no `info` event for an iteration with `IterationInfo.discarded()`. The event schema is unchanged. The method is package-private so that a test can call it without a running search.

**Decisions Made:** Every `info` event carries a depth, a score and a variation, so an event with totals only would have changed the schema. The UCI output needs such a line for the final node count, while the stream has no consumer in this repository that reads totals. Adopted partial results, the fallback result and cut-off later MultiPV lines are still sent. `evaluate()` is unchanged: its search stops early only through the cancel flag, and a cancelled call throws before it builds a response.

**Broke / Fixed:** With a `movetime` limit the last `info` event could show a move and score that the search had thrown away, next to a different `bestmove` event.

**Measurements:** `ApiCorrectnessTest.streamSkipsDiscardedIterationsAndKeepsOtherCutOffLines` sends one line of each kind through the method and expects only the discarded one to be missing.

### [2026-12-15] Endgame proficiency assessment: tool and pilot

**Built:** `tools/endgame_assessment.py`, 20 independently built positions in `tools/endgame-positions.csv` and their tests. The plan is in `docs/engineering/2026-12-15-endgame-proficiency-plan.md`.

**Decisions Made:**

- The Chess.com training positions are not used, because the site's terms restrict dataset creation and engine development.
- The Lichess tablebase alone decides an outcome. Stockfish scores are heuristic bands.
- Verified draws are played by Stockfish 19 among the drawing moves, because a tablebase rates all of them the same and the first one need not set a problem.
- Vex gets 2,000,000 nodes a move. Its limit includes quiescence nodes, so the first choice of 200,000 lasted only about 0.06 seconds.
- The positions are kept out of tuning and training.

**Broke / Fixed:** The review found that a failed request would have removed a position from the denominator. Fixed before the pilot, with a test.

**Measurements:** 8 of 9 verified wins converted, 6 of 9 verified draws held, 18 of 18 first moves correct, 456 requests, 22 minutes. The four failures disappear when the same position is searched from an empty table. Details: `docs/engineering/investigations/2026-12-15-endgame-pilot.md`.

### [2026-12-15] Why the full search misses Rfb8 after Be2 (#519)

**Built:** a trace of the node after Be2, kept as a patch beside the report. No engine change.

**Decisions Made:** No production change is proposed. The reduction that hides the move is right in more than 99 percent of the audited cases, and only row 28 of 53 positions loses 100 cp or more this way.

**Broke / Fixed:** Nothing. The earlier ablation could not name a cause because several features move the search across a margin of 1 cp.

**Measurements:** Rfb8 is searched and reduced by 5 to 7 plies at depths 10 to 13, because its quiet history is negative and it is ordered late. Without that reduction in the last iteration Be2 falls to -395 and -408 at depths 12 and 13. At depth 11 the reduction of Ra7 two plies later has to go as well, and Be2 falls to -381. Details: `docs/engineering/investigations/2026-12-15-hidden-refutation-trace.md`.

### [2026-12-15] The endgame pilot failures do not come from retained search state

**Built:** an offline driver that searches a position from four starting states, and an offline evaluator probe with exact king and pawn against king knowledge. No engine change.

**Decisions Made:** No clearing of the transposition table or the quiet history between moves, because neither reduces the errors. The proposal is a small exact table for king and pawn against king in the Classical evaluator, for correctness and without a strength claim. It waits for approval.

**Broke / Fixed:** The pilot report had concluded that the failures depend on the retained state. It looked only at positions where the game search had failed. The report has a correction.

**Measurements:** 443 pilot positions: 4 errors with both tables kept, 2 with both cleared. 200 new king and pawn lines: 14 and 15. With the knowledge: 0 in all states. Six recorded matches with 6,364 games reach the ending 177 times, with 5 moves that change the outcome. Details: `docs/engineering/investigations/2026-12-15-retained-state-endgames.md`.

### [2026-12-15] Exact king and pawn against king knowledge in the Classical evaluator

**Built:** `Kpk`, one win bit per position in an embedded 24 KB file. A draw scores 0 and a win adds 400 cp to the ordinary terms. The tuner mirrors the term.

**Decisions Made:** The file is embedded because solving at startup takes 0.3 to 0.4 s, about as long as the engine start. The bonus is 400 cp and not the 600 cp of the probe: with 600 a won pawn ending could score above the queen ending it leads to. The table holds win or draw only, so the fifty-move rule and repetition stay with the search. No strength claim is made.

**Broke / Fixed:** Nine pinned expectations changed (eight moves and one node count), and one mate test allows a warm search to stop at a mate in seven. The same test requires that the search still finds the mate in six when it goes on. Each new move was checked with Syzygy.

**Measurements:** The file equals one built from Syzygy and one from `kpk_solve.py`. Wrong first moves in 300 new random positions: 10 before, 0 now. In the 286 that do not repeat an earlier position: 7 before, 0 now. Won endings converted in games at 200,000 nodes: 158 of 166 before, 166 now. Median native time ratio at depth 13: 0.990. Start to `readyok`: 343 ms before, 345 ms now. Details: `docs/engineering/investigations/2026-12-15-kpk-bitbase.md`.

### [2026-12-15] Tenfold efficiency investigation accepted, time-odds match prepared

**Built:** the investigation report and the protocol of one match, the published v0.8.1 at 6+0.06 against itself at 60+0.6. The run folder is prepared with both argument manifests. No engine or repository tool change, and no game played.

**Decisions Made:**

- The report is accepted as a completed exploratory investigation. Ten times the single-thread throughput is closed as an active goal. The smaller optimization findings stay in the report, and no backlog is created from them.
- The match measures how Vex's own strength depends on its clock. It has no continuation or funding threshold. The earlier proposal to stop above a loss of 402 Elo is withdrawn, because chess22k's lead sets no ceiling on what an evaluation could gain.
- Games are played without adjudication, because the usual resign rule would trust the shallow scores of the short-clock side.

**Broke / Fixed:** Cute Chess applies `-each` after the engine groups, so `-each tc=` would replace both clocks. The driver sets `tc=` per engine and removes `-each`.

**Measurements:** None yet. Expected cost is about 2 hours (estimate). Details: `docs/engineering/investigations/2026-12-15-tenfold-efficiency-research.md` and `docs/superpowers/plans/2026-12-15-vex-time-odds-match.md`.

### [2026-12-17] Time-odds match played

**Built:** the report and a portable copy of the data. The match ran once, with the approved settings and validity rules.

**Decisions Made:**

- A desktop application stayed open during the match as an approved condition, and its CPU use was sampled once a minute. Another development session also ran work in WSL for 24 minutes without knowing about the match. Both are reported, and the result uses all 400 games.
- The owner accepted the match as valid and complete.
- The data folder holds the compressed logs and a script that rebuilds the reported statistics.
- The efficiency investigation is repriced with Vex's own slope. At 123.4 Elo per doubling, a transferred gain of 250 Elo is worth about 4.1x and no longer 10.9x. The report recommends stopping active work on the tenfold challenge and not running its second experiment. The owner accepted that reassessment. The learned-evaluation route is less plausible and has not been falsified.

**Broke / Fixed:** The analysis script assigned moves to a side by counting PGN comments. Cute Chess writes none for a move played without a search, so the sides swapped for the rest of the game and the smoke pair failed its time ratio check. The script now counts moves and has a regression check. The smoke games were analysed again without a replay. The score never depended on this code.

**Measurements:** 6 wins, 57 draws and 337 losses for the short clock: -410 Elo (-459 to -370), on average 123 Elo per doubling. Time per move ratio 10.12, reported node ratio 9.86, no time loss, 1 h 51 min. Details: `docs/engineering/investigations/2026-12-15-vex-time-odds.md`.

### [2026-12-17] External methods pass, tenfold research track closed

**Built:** an addendum on techniques from outside chess programming. Literature only.

**Decisions Made:**

- The owner had deferred permanent closure until this pass was done, and accepted the addendum afterwards.
- The tenfold research track is permanently closed. That covers Challenge A (the same tree in a tenth of the time) and Challenge B (the same strength on a tenth of the time). It is a decision to stop on the evidence and no proof that a tenfold improvement is impossible.
- Vectorized search on one core, learned control of alpha-beta and interval or dual bounds stay undetermined.
- No follow-up work, issue or experiment was created.

**Broke / Fixed:** The earlier study had dropped best-first search on the ground that published attempts lost to alpha-beta, and its report did not say so. In one published Othello comparison alpha-beta needed about 5 to 14 times more time to draw level with such a search. The addendum corrects the reason. The idea still does not fit an engine with a fast evaluation and strong pruning. A policy network without search had not been assessed. It is a different design from NNUE, and it would need a large trained network.

**Measurements:** No new ones. In the existing match logs, earlier iterations hold 43 percent of the reported nodes at both clocks. Details: `docs/engineering/investigations/2026-12-17-tenfold-external-methods.md`.

### [2026-12-17] King-pressure evaluation candidate rejected at its first gate

**Built:** a middlegame term for coordinated pressure on the king (extra attackers, hits beside the king, squares only the king defends) with fixed weights 12, 5 and 3, in core and tuner, as commit `a26b6223`. The code is not in develop and is kept under the tag `archive/king-pressure-rejected`. It was a strength candidate under #403. Plan, samples and thresholds were committed first (`dfefe7b4`).

**Decisions Made:**

- The queen king-attack weight stays at 0. The value comes from runs that the Phase 13 log declares invalid, but the only sizeable test of a higher value (#472) gave no gain.
- Because the counts were chosen on the 41,045 labelled positions, the offline gate was moved to 60,000 independent Lichess positions.
- No existing assertion was edited. Gate 1 failed on six of them, so the offline error and the native time to depth were not measured and nothing was retuned.
- The candidate is rejected and closed, for the failed qualification and for a forced mate that needs about 19 times the nodes. This does not show that the implementation is wrong or that it costs strength. The hypothesis and the offline screening method stay exploratory.
- Exact node counts are a fitting check for changes that should keep the tree, and no general requirement for evaluation changes. Severe tactical regressions are assessed on their own.
- Diagnostic searches get an enforced limit per position and per run, and positions that reach it are reported as capped.
- The plan replaced the rule of 50 percent over 400 games at 60+0.6 with a screen for a loss of 20 Elo or more. It would reject an equal candidate nearly half of the time, and it is not adopted for the project.

**Broke / Fixed:** Two mate tests in one bishop ending fail. One mate in 8 needs depth 16 instead of 13 from a warm table, and one search reports mate in 7 instead of 6. The second was not probed deeper and counts as a degradation by the plan's rule. Two exact node counts and two sweep guards also moved. The gate was close to impossible to pass, since it counted exact node counts as assertions, and its comparison of 3,000 mate positions had no node limit, was aborted by hand and is inconclusive. The original raw search outputs were not preserved.

**Measurements:** 0 of 41,045 positions differ from the study's counts. Existing terms explain 51 percent of the new term's variance. No Elo, no offline error and no speed figure exists for the candidate. Details: `docs/engineering/investigations/2026-12-17-king-pressure-evidence.md`.

### [2026-12-18] Empyrean I, the first network trained by Vex: +312 Elo against Classical (Synapse)

**Built:** Empyrean I (`vex-own-1` during the experiment), a (768 to 256) x 2 to 1 network trained once with bullet on 253,793,559 filtered Lichess evaluations, with the data, training, qualification and gate programs in `docs/engineering/investigations/2026-12-17-first-own-network-data/`. No production code changed, Classical stays the default, and the network is not in the repository.

**Decisions Made:**

- Synapse is the primary playing-strength direction. Discretionary work on classical terms and search heuristics was deferred for it, after a borrowed network beat Classical by 446 Elo in the unchanged engine.
- The data comes from Lichess's Hugging Face copy of 2026-10-07 and not from the server export of 2026-12-02, whose server sent about 95 KB a second. On 2,471,058 positions 99.7 percent of the labels are the same.
- The offline gate scores both evaluators with a build of `052004a7` and resamples whole games. The published v0.8.1 jar prints scores of discarded iterations, and Classical read that way passed the gate against itself.
- The output scale is fitted once on the holdout, and the last checkpoint is the candidate. Neither is chosen by the yardstick.
- The network family is named Empyrean and this network Empyrean I, file `empyrean-1.nnue`. The file was not changed for the name. The records of the experiment keep `vex-own-1`, and `docs/architecture/research/nnue/empyrean-1.md` maps one to the other.
- The desktop application allowed beside the feasibility match was refused during this match. That exception was given for that match only.

**Broke / Fixed:** The first data program read every search depth as missing, because it did not know the column's integer type. Its audit showed it, and unknown types now stop it. An independent review before the run found the display problem above, missing legality checks and silent input and output errors. All were fixed before the candidate existed.

**Measurements:** The one training run took under 8 minutes on an RTX 4060 (a 4-second probe of 1,500 batches on the same file had measured speed before it, and its weights were deleted), and the holdout loss is 0.007215. The error on 41,045 labelled positions is 19,050 against 32,279 without a search and 10,501 against 18,495 after 10,000 nodes. The match ended 326 wins, 34 draws and 40 losses in 400 games at 5+0.05, +312 Elo (270 to 362), without a fault. Details: `docs/engineering/investigations/2026-12-17-first-own-network.md`.

### [2026-12-18] Empyrean I production qualification: registered gates failed, Classical stays the default (Synapse)

**Built:** on the local branch `feat/empyrean-bundled-network` (not pushed, not merged): a checksum-verified bundled network. `EvalType=NNUE` with an empty `EvalFile`, or the literal `<empty>`, loads `nnue/empyrean-1.nnue` from the jar. The engine exits with status 2 when the bundle is missing or its SHA-256 differs, so it never plays Classical in its place. Every loaded network prints its SHA-256. The opt-in Maven profile `-Dvex.networkDir=DIR` injects the file at build time, and plain builds and CI have no network. Exact KPK is shared with the network through `Kpk.adjust`, win bonus included. Step 1 checks, drawn-game classification, a KPK scale check and packaging checks went to `docs/engineering/investigations/2026-12-18-empyrean-1-qualification-data/`.

**Decisions Made:**

- The plan of 2026-12-18 (revision 2) was the frozen record. Its rules were applied as written, including two that failed narrowly or on single positions.
- The three approved matches were not played, because their approval depended on the earlier gates and step 1 failed. By the plan's rule the recommendation is to keep Classical as the default, and the decision is the owner's.
- The branch keeps the approved KPK variant with the win bonus. A draws-only variant was tried after the scale check and reverted, because the registered checks favour the bonus (1 won position at or below 0 against 1,742). Both still fail the registered KPK compatibility check: one won position scores -36 for the strong side, and the promotion case scores 826 against a threshold above 900, with the right move. The bonus places 20,318 of 25,402 won pawn endings with the pawn on the seventh above the network's own score after promotion, against 6,275 without it. The variant, or no KPK for this network, is an owner decision.
- One independent review (Codex, gpt-6.2-sol, medium effort) covered the integration and the evidence. Its confirmed findings were fixed in `b0591ede` and in the harnesses, and the affected checks were run again. `setoption` during an active search is left as it is, because develop behaves the same and UCI forbids it.
- Step 4 (native speed and memory) was not run: the host preflight refused while a game ran on the host, and the run was deferred, not retried.
- A named `EvalFile` keeps the PRD US-2 fallback to Classical. Only the bundled path refuses to fall back.
- No mop-up for the network, no search change and no default switch, as the approval requires.

**Broke / Fixed:** The first simple-mates harness ended games when a draw could be claimed, which python-chess also reports one move before a third repetition. The games were replayed under the rules, with the same verdict. GUIs send the advertised default `<empty>` literally, and the first version took it for a missing file named `<empty>` and fell back to Classical; the command-line bench had the same gap until the review. A plain build after a bundled one in the same checkout packaged the network again from `target/classes`; the jar now excludes `nnue/**` without the profile and is recreated on every build. A named network's checksum came from a second read of its file; it now comes from the parsed bytes. Two tests that asserted the old fallback for an empty `EvalFile` were removed, because the approved behaviour replaces it. The first quiescence figure (28 nodes per main node) was computed from the node budget and was wrong in method; it was measured instead.

**Measurements:** Develop searches with the network as v0.8.1 did (3,776,737 bench nodes). Parity 2,000 of 2,000, no desync, four threads clean. Missed mates count as a regression by the registered rule (net 2.10 percent, sign test p = 0.0244), and four mates in 3 or less stay missed at 10,000,000 nodes. Measured with the engine's counters, two of them stall at depth 8 and 5 with about 25 quiescence nodes per main-search node, and one reaches depth 21 without the mate. In the rules run of the simple mates the network mates KQK 24 of 25, KRK 25, KBBK 13 and KBNK 0, against Classical's 25, 25, 25 and 17. In the endgame assessment it keeps 5 of 9 wins against Classical's 8 (all four losses became wins too slow for the fifty-move rule) and 8 of 9 draws like Classical. Of the 16 drawn games with a peak of +3.00 or more, 1 is a failed conversion of a tablebase win, 1 a drawn KNvKPP scored +3.32, and 14 cannot be decided by the tablebase (261 requests). The final head `b0591ede` passes `mvn -B clean verify` (952, 169, 45 and 210 tests) and the three CI groups. Details: `docs/engineering/investigations/2026-12-18-empyrean-1-qualification.md`.

### [2026-12-18] Empyrean I after the qualification: tracking, a production branch without KPK, and three bounded investigations (Synapse)

**Built:** the GitHub milestone `Empyrean: Ascension` with five issues under #405: #533 tactical and mate reliability (P1), #534 endgame conversion and exact KPK (P1), #535 bundled build, licensing and preservation (P2), #536 final competitive qualification (P2, blocked) and #537 the default-evaluator decision (P2). #405's body was rewritten to the current evidence, #353 was closed as not planned (partly executed, acceptance criteria unmet as written, superseded by the bullet-trained network), and #272 lost `deferred` and stays P2. A production branch, `feat/empyrean-bundled-packaging`, carries the bundling and the review fixes without the KPK change. Three investigation reports and their data folders, written under one bounded plan that allowed no change to any search or evaluation decision. The visual record under `docs/architecture/empyrean/`.

**Decisions Made:**

- The owner accepted the qualification result. Classical stays the default until every production gate passes, and Empyrean I stays the primary evaluation direction.
- Neither KPK variant goes to production. Both are kept as diffs in the qualification data folder, and the production branch scores the network exactly as develop does.
- The milestone name `Empyrean: Ascension` was set by the owner. No retrospective milestone and no milestone for future network research were created, and no label was added. P1 is limited to the two issues whose gates failed.
- Each registered rule is quoted unchanged in its issue with its result, and nothing was relaxed. The 900 threshold of the KPK promotion case is a constant on Classical's scale that no KPK treatment can reach. It is left to the owner as a criterion question.
- The investigations propose experiments and run none: for KPK, a fixed won score of 301 + 10 x (rank - 2) with draws at 0 in place of the network's score (301 is the smallest value above the registered 300 thresholds); for bare-king endings, Classical's score in won pawnless endings and, after an offline precondition, Classical's mop-up term under its own condition; for the short mates, razoring off for the network through the existing switch, and mate distance pruning.

**Broke / Fixed:** The investigations overturned two readings of the qualification. The 1.3 scale figure is the ratio of fitted logistic constants, while the network's static scores have a median ratio of 1.00 to Classical's. The quiescence ratio of about 25 measures frontier branching, not a quiescence explosion. The qualification report gained a dated corrections section, and its measurements stand. The plan's hypothesis that two of the four lost endgame wins are not mop-up positions was refuted as worded: all four meet Classical's mop-up condition, but only two are bare-king endings.

**Measurements:** The production branch passes `mvn -B clean verify` (944, 169, 45 and 210 tests, 8 fewer in engine-core because the KPK test left with the KPK change) and the three CI groups. Its bundled jar gives 4,393,349 bench nodes for Classical and 3,776,737 for the network, both the same as develop, and its plain jar refuses NNUE with status 2. KPK: the network scores 1,742 of 222,564 won positions at or below 0, the lowest at -436, and its score rises a median of only 165 at promotion. Bare-king endings: the network's score falls as the defending king nears the edge in KQK (-40.9 cp per step) and KBBK (-20.7), is flat in KRK and KBNK, and prefers the wrong corner in KBNK by about 105 cp in the corner itself. Short mates: on the mating lines of three positions the network's static evaluation at white's depth 1 and 2 nodes is at least 300 below alpha in 45 of 49 traced nodes, where Classical stays within 235, so razoring and late move pruning remove the mate until depth 6 to 9, and those deep iterations run out of budget. Details: `docs/engineering/investigations/2026-12-18-empyrean-1-kpk-conflict.md`, `2026-12-18-empyrean-1-mop-up-reuse.md` and `2026-12-18-empyrean-1-short-mates-and-pruning.md`.

### [2026-12-19] Empyrean I reliability fixes: endgame gates pass, tactical and memory gates fail (Synapse)

**Built:** on the local branch `fix/empyrean-reliability`, on top of the packaging fixes: the network path hands KPK and every pawnless position with a bare king to Classical's evaluation (a set closed under every move), and switches razoring off wherever the network scores the node. After the independent review and step 4: the bundled build checks the network's SHA-256, the golden generator writes the network's own score, the command line reads `--eval-type` as `setoption` does, and the test JVMs accept `vex.networkDir`. Evidence on `research/empyrean-1-qualification-record`: `docs/engineering/investigations/2026-12-19-empyrean-1-razoring-ablation.md` and `2026-12-19-empyrean-1-reliability-fixes.md` with their data, and revision 2 of the reliability plan with its execution record.

**Decisions Made:**

- One evaluator per position, with no blend. Neither failed KPK variant was used: Classical's whole evaluation scores the endings where its knowledge is exact, and the network scores everything else.
- Razoring follows the evaluator that scores the node. Switching it off everywhere on the network path cost the KBNK simple mates (13 against 17), because razoring's margins belong to Classical's scores, which the covered endings use.
- Reverse futility pruning was not changed, although switching it off finds each of the three remaining short mates at Classical's depth or below. A mate suite rewards less pruning by construction, its cost would fall on playing strength, and no remaining gate measures playing strength. A preregistered experiment with a strength measurement is left to the owner.
- The memory rule's failure was recorded as a failure, with the diagnostics reported separately. The rule was not changed.
- No match was started, because the tactical and memory gates fail. Classical stays the default.

**Broke / Fixed:** slice E's first form left the endings a capture leads to on the network, and quiescence reached them (KBNK 14 against 17). The closure fixed it. `0e2e2750` was committed before the closed candidate's endgame assessment had finished (it passed about 15 minutes later), which the plan's record states. The review found a wrong network file accepted by the build and a golden generator that would have written Classical's scores. Both were fixed. The first capture of the times without the vector module lost its time lines, and those benches were rerun.

**Measurements:** candidate C (`ee0b7d7b`) against develop: simple mates 25, 25, 25, 17 against 24, 25, 13, 0 (Classical 25, 25, 25, 17), and every network game the same as Classical's on two seeds. KPK 15 of 15, and every won KPK scored above 0. Endgame wins 8 of 9 against 5 (Classical 8). Tactics 771 known mates against 708 (Classical 730), with three mates in 3 or less still missed against four. Parity 2,000 of 2,000 exact, accumulators 100 of 100, four threads 50 of 50. Step 4 on native Windows: time to depth ratio 0.9945, network NPS 0.841 of Classical's, start-up 89.5 ms more, peak working set 110.2 MiB more against a limit of 32 (develop's network path: 116.5 more). The cause of the extra memory is a hypothesis: the vector code allocating before the JIT compiles it. In WSL the vector path's peak resident memory is 55.3 MiB above Classical's and the scalar path's 7.7 MiB, JFR puts an estimated 43.9 MB on vector frames in the first half second, and no collection follows 0.42 seconds. WSL reproduces only about half of the native difference. Bench nodes: Classical 4,393,349 on every build, the network 4,511,289 on C against 3,776,737 on develop.

### [2026-12-19] Empyrean I's two remaining blockers traced: no correction passes its own rule (Synapse)

**Built:** nothing in the engine. Revision 3 of the reliability plan (committed as `f2f6b09f` before any result) preregistered a trace of the reverse futility cuts behind the three remaining short mates and an investigation of the network path's peak memory. Evidence on the local branch `research/empyrean-1-rfp-and-memory`: `docs/engineering/investigations/2026-12-19-empyrean-1-rfp-trace.md` and `2026-12-19-empyrean-1-nnue-memory.md` with their data. The documentation PR #538 carries the earlier evidence at `48efd475`, and the issues of the milestone were brought up to date with figures pinned to that commit.

**Decisions Made:**

- No search correction. Under the preregistered rule only `mates-438` has causal cuts (three, all calibration: the network scores the mated side 16 to 27 pawns more mildly than Classical). The rule needs one mechanism in two positions, so slice R2 was not attempted.
- The classification rule could not judge `mates-60` and `src-3`, because the search without reverse futility stops at its mate before Classical's mate depth. The defect is recorded and the rule was left as written. Rewriting it after the traces would fit it to them.
- No memory change. The cause is established natively, but both allocation-free output layers tested search 1.50 and 2.15 times slower to the same depth, and the plan keeps a change only within 1.05. Launch options were measured as diagnostics and not adopted. The +32 MB rule and its start-up peak stay as registered.
- Both blockers stay failed, so no gate was rerun and no match started. Classical stays the default.

**Broke / Fixed:** Stockfish 19 cannot load `mates-438` (eight white bishops and three pawns), so the short-mates investigation's exact mate check replaced it there. The first run of the output-layer memory comparison stopped at its network run because the relative network path was one level short. With `StrictNnue` the engine refused to play rather than fall back, as intended. The first JFR summary embedded the recording's absolute path and was regenerated with relative names.

**Measurements:** `mates-438` cuts at ply 3, iteration 4, beta -2057, margin 80: network -1190, -1108, -1363 against Classical -2827, -3834, -3237. `src-3`: one cut after `d8b7` in iterations 3 to 7, network -32 to -64 against Classical -347. A escapes it at iteration 8, where the node's depth passes `RFP_MAX_DEPTH`, and C's budget ends first. `mates-60`: a zugzwang decided in iteration 4 by a 62 cp difference between two evaluations wrong in sign, then null move. Memory, native, peak working set at depth 13: Classical 171.6, network 272.6 MiB (registered script rerun: +108.2). Over 10 to 30 seconds the excess holds at about 79 MiB. With the heap pre-touched the gap is 18.0 MiB. Only the vector path collects (three young collections, young regions 6 to 13). JFR puts about 156 MiB of sampled allocation in `dotCrelu`. An `int` loop output layer: 195.6 MiB (+24.5), at 1.50 times the time to depth on WSL.

### [2026-12-19] Empyrean I blockers, second pass: neither the output-layer screen nor the reverse futility correction passes its rule (Synapse)

**Built:** revision 4 of the reliability plan (`a939b8b5`, variants added in `40c90123` and `830c7451`, each before it ran) with two independent workstreams. A: a microbenchmark screen of output-layer kernels (`docs/engineering/investigations/2026-12-19-empyrean-1-output-layer.md`). B: interventions on the reverse futility cuts behind the three short mates, and a correction validated once on held-out positions (`2026-12-19-empyrean-1-rfp-interventions.md`). The documentation PR #538 was merged (`51b7d11c`). The one engine change, the clearance correction `2407f24f`, stays on the local branch `fix/empyrean-rfp-clearance` as a rejected candidate.

**Decisions Made:**
- Workstream A stops at the screen by its own rule. Every plain-Java kernel stays allocation-free and costs 8.9 to 12.9 times the vector kernel per call, because JDK 21 leaves the dot product scalar. Every Vector API kernel is exact and as fast, but allocates 33 to 63 MiB before C2 compiles it. No kernel went to the engine, and no native run was made. Whether the best one (V8) meets step 4's memory rule in the full engine is untested. Testing it needs an amendment to the screen, which is the owner's decision.
- Workstream B's rule for a correction held for the low-clearance margin mechanism (`mates-60`, `src-3`). It holds because of a zero denominator in B3, read after the fact as unbounded, which is recorded as a deviation. The correction derived from B3 alone (63 cp of clearance where the network scores the node) was implemented and validated once under a rule frozen in `327a294d`. It found more held-out mates than C but lost one mate in 3 at 1,000,000 nodes, so it is rejected. No match proposal follows, and no review ran, since no engine change is kept.
- `mates-438` (eight white bishops) is outside every measured mechanism: its causal cuts clear the margin by 604 to 869 cp, B3 found no false cut above 62, and B2 shows no general scale change. No scale correction is proposed from one composed position.
- The rows 1,501 to 3,000 of `mates.tsv` are spent. A later correction needs a new independent set, which is the owner's decision.

**Broke / Fixed:** the first validation launch stopped at import (no `python-chess` in the named interpreter) before any search, and was rerun unchanged with the right one. The lock protocol between the workstreams did not keep them apart: B's searches ran through A's second screen session. The A report records it, with why the screen's outcome stands. Two merged reports called `mates-438` a position with nine white bishops; its FEN has eight, and both are corrected. The first version of the validation patch carried the author line and was replaced by one headed only by the commit hash.

**Measurements:** screen, steady ns per call against V0's 33.5: V1 431.5, V2 404.4, V3 423.8, V4 382.7, V6 297.2, V7 350.0, V5 29.6 (second session V5 28.6, V8 34.3, V0 35.4). MiB over the first 100,000 calls: V0 125 to 152, V5 48 to 63, V8 33 to 37, plain kernels 0. B3: network 7 of 1,534 false cuts, Classical 0 of 1,519, one-sided Fisher p 0.0080. Correction: network bench to depth 13 6,253,572 nodes (C 4,511,289), Classical 4,393,349 unchanged. Held-out at 1,000,000 nodes: 1,139 mates against C's 1,125 (31 gained, 17 lost, `mates-1506` among the lost; found at 10,000,000 nodes). Registered: 781 against Classical's 730, still missed `mates-438` only.

### [2026-12-20] Empyrean I qualification resolution: V8 halves the memory excess but fails, the shallow correction fails, the informational match is void by its check (Synapse)

**Built:** revision 5 of the reliability plan (`1573d56d`, before any run), with four slices.
- The evidence PR #539 was merged (`ceb03c8f`).
- M: V8 output layer, on the local branch `fix/empyrean-output-layer-v8` (`e178d26f`, review fix `e5db07c7`); report `docs/engineering/investigations/2026-12-19-empyrean-1-v8-full-engine.md`.
- S: shallow reverse futility correction, `e68ae600` on `fix/empyrean-rfp-shallow`, rejected and kept local; report `2026-12-19-empyrean-1-rfp-shallow.md`.
- P: a prospective tactical qualification policy, `2026-12-19-empyrean-1-tactical-policy.md`.
- G: one informational 200-game match at 20+0.2, `2026-12-19-empyrean-1-informational-match.md`.

**Decisions Made:**
- V8 is kept as the working implementation, though it fails the peak-memory rule: +53.3 MiB against 30.52, with C at +104.4 in the same session. It is exact, reaches depth 13 in 0.984 of C's time, and passes the other step 4 rules. The failure is outside the narrow band, so no further output-layer change was made. Whether the 32 MB budget fits any stated deployment requirement is put to the owner; the rule is unchanged.
- S2 was tested once on 1,499 new positions drawn by `pick9.py`'s own rule (entries 3,001 to 4,500, one dropped for overlap with the parity set). It finds 6 more mates than C but loses four mates in 3, so it is rejected and the margin line stops as fixed in advance. Its losses are all found at 10,000,000 nodes. Candidate A loses 58 mates net to C there, replicating the razoring result on unseen positions.
- The tactical policy is only a proposal. `mates-438` cannot arise in play (white needs nine pawn units), and it is the only registered position that fails the reachability conditions. Three evaluator-neutral categories are proposed. C would still fail the practical category on `mates-60` and `src-3`, and the recorded verdicts stand.
- V8 played the match by the rule fixed before M3. All 200 games were played (+308 Elo, +251 to +383), but the frozen evaluator check failed, so the match is void. A diagnostic replay at the match's own table size reproduces both evaluators in 100 of 100 searches. The verdict is left void for the owner to rule on, and the match is not repeated.

**Broke / Fixed:**
- The evaluator check copied from the earlier match replays at Hash 16, but this match ran at Hash 64. Only `screen.py` was adapted, and no dry run of the check was made before freezing. That voided the match.
- The review of V8 found that the half-width vector species was undefined on non-standard SVE lengths, and that three tests called the vector kernel where production would not. Both are fixed in `e5db07c7`.
- The first hard-stop time written into the match launcher pointed a year early; it was corrected before the freeze.
- A heavy desktop application held the host above its CPU gate from 11:12 PM to 1:45 AM IST, so the native work waited for the host rather than running beside it.
- Fourteen earlier documents and 60 run records named personal desktop applications. They now describe them neutrally (`76ae5c61`).

**Measurements:**
- V8 against Classical, native: gate 0.9955, network speed 0.863, start-up +91 ms, peak +53.3 MiB. 30-second sustained excess: V8 about 56 MiB, C about 79. Per call: V8 32.7 ns against V0's 33.6, 31.6 to 35.4 MiB over the first 100,000 calls against 117.4 to 139.8.
- S2: network bench 5,208,839 nodes. New set at 1,000,000 nodes: C 1,138, S2 1,144 (19 gained, 13 lost, sign test p 0.38), all-depth correction 1,148, A 1,080. Registered: S2 775 against Classical's 730.
- Match: 164-14-22, score 0.855 (0.809 to 0.901), 0 faults, mean depth 12.43 against 12.79 (`move_stats.py`), host mean CPU 45.5 percent.

### [2026-12-20] Empyrean I consolidation: the internal match accepted, both external matches played, option B recommended (Synapse)

**Built:** revision 6 of the reliability plan.
- The evidence PR #540 was merged (`aa7c99aa`).
- **Internal match:** the 200-game match was accepted through a documented protocol deviation (`2026-12-19-empyrean-1-informational-match.md`).
- **Harness:** a check that a match and its evaluator check use the same engine settings, on the local branch `infra/match-identity-preflight` (`b0873add`), with a regression test.
- **Candidate:** frozen at `e5db07c7`.
- **External matches:** chess22k and Carballo were played (`2026-12-20-empyrean-1-external-matches.md`).
- **Records:**
  - the prospective resource contract and tactical policy with their effect (`2026-12-20-empyrean-1-adoption-policies.md`);
  - distribution readiness (`2026-12-20-empyrean-1-distribution-readiness.md`);
  - the adoption recommendation (`2026-12-20-empyrean-1-adoption-recommendation.md`).
- **Production PR:** #541, opened and not merged.

**Decisions Made:**
- **The internal match is accepted** as an informational result through a documented protocol deviation. The records show Hash 64 on both sides of the match and Hash 16 only in the frozen check. Jar, network, games and positions were unchanged. A native replay with the match's own command, options and runtime reproduced both evaluators in 100 of 100 searches. The original void verdict and failed check stay in the record. The match was not repeated.
- **The evaluator check now replays from the match's own argument manifest** and changes only the evaluator. The launcher refuses a match before any game when a replay option it compares would differ. The independent review found gaps in what it compares (entry below). A Vex side is recognized by its `EvalType` option, because chess22k and Carballo are Java jars too. That case was found while preparing the run folder, before any game.
- **Both external matches ran under the registered step 5 rules**, from a frozen decision record. Both are valid, and the registered paired rule is met. The comparison is reported as the paired difference, not as a difference of Elo estimates.
- **The tactical policy's effect was computed only after its text was committed.** Under it, V8's search still fails, on `mates-60`, where its move turns a mate in 3 into a draw. Its aggregate and short-mate rules pass on the registered suite and on 1,499 further positions. Those positions had decided the shallow correction, so its independent validation (2d) is not established. That was corrected after the review (entry below). The policy was not changed after the result.
- **Option B is recommended:** Empyrean I as an optional evaluator, with Classical as the default. The default (A) stays blocked by `mates-60`, the memory budget, distribution and missing multi-thread evidence. Deferral (C) is not justified.

**Broke / Fixed:**
- **Policy effect:** a background job ran the effect script under an outer `flock` on the same lock that its steps take, so the steps waited forever. The waiting processes were stopped before any search, and the script was run alone.
- **Brief:** a subagent brief was written to a path where an older brief existed, and the write failed after the agent had started. The agent was stopped before it changed anything, and a new brief at a new path was used.
- **Node counts:** `go nodes N` counts every `alphaBeta` and `quiescence` entry, while the printed `nodes` counts only `nodesVisited`. From the start position, a 1,000,000 budget prints 229,249 nodes. Registered results are unaffected, since both evaluators used the same definition. The difference is recorded in the policy's part 3 and is not changed.
- **Categories:** 12 of the 17 category 3 positions are there only because their FEN gives castling rights the position does not allow. The sensitivity is reported, and no verdict depends on it.

**Measurements:**
- All three matches of step 5 played the same jar, `vex-v8-e5db07c7-bundled.jar`:
  - jar SHA-256 `aa49aa650b5d753ad3b372685d6fc31da8f99ffc885f5dec90ed0eab6eda0c71`;
  - built from commit `e5db07c7289506002ce59486c43006277ab71f1d`;
  - network SHA-256 `490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748`.
- Internal match, 200 games at 20+0.2: 164-14-22, +308 (+251 to +383). Its rule (interval above 0) is met, and it is accepted through the deviation above.
- chess22k 1.14: 48-23-29, 0.595 (0.5135 to 0.6765), +67 (+9 to +128). Baseline 3-12-85. Paired difference +0.505 (+0.419 to +0.591).
- Carballo 1.8: 83-8-9, 0.870 (0.8055 to 0.9345), +330 (+247 to +462). Baseline 42-22-36. Paired difference +0.340 (+0.227 to +0.453).
- Both opponents: +0.4225 points per game (+0.350 to +0.495) over 100 pairs.
- Both matches: evaluator checks 50 of 50, no faults.
- **Tactical policy on V8's search:**
  - Registered suite: 2a 765 against 723 of 1,043. 2b 3 against 3 after both re-searches. 2c fails on `mates-60`.
  - Further set, already used: 2a 1,134 against 1,101 of 1,489. 2b 0 against 4. 2d not established.
- **Packaging:** 13 cases on the frozen jars, all as intended. Recovery folder: 20 of 20 OK.

### [2026-12-20] Independent review of the Empyrean I consolidation: five findings, one production fix (Synapse)

**Built:**
- **The review:** one independent review by Codex, GPT-6.2 Sol at medium effort, fresh and read-only. The model and effort were confirmed from the session rollout, and its processes were stopped afterwards. It covered the match harness, the production integration with its packaging and selection, platform compatibility, and the claims of #541 and of the consolidation records.
- **`9b354335` on #541:** a bare `setoption name EvalFile value` clears the option to the bundled network. One regression test was added to `StrictNnueIntegrationTest`.
- **`15545d49` on the local branch `infra/match-identity-preflight`:** the evaluator check's preflight and replay were hardened, with 41 new tests.
- **Corrections:** to the policy record (part 3), the recommendation, the distribution record and the external-match record. `strict_recount.py` was added to the policy data folder. Slide 21 of the deck now names the qualification evidence a default would still need.

**Decisions Made:**
- **Finding 1, high: a cleared `EvalFile` stayed in force.**
  - The parser dropped `setoption name EvalFile value` when nothing followed `value`. A GUI that cleared the option kept the old file. If that file existed, the engine played a wrong network. If it did not, the engine ended with status 2, although the bundled network was there.
  - Fixed for `EvalFile` only, the option whose empty value this PR defines. SyzygyPath and BookFile drop a bare value the same way on develop. That older behaviour is left unchanged and noted.
  - The fix changes no search, so the three matches played on `e5db07c7` apply to `9b354335`. No match sent a bare `EvalFile`, and the measurements below are unchanged.
- **Finding 2, high: the policy's independent validation had no independent set.**
  - The 1,499 further positions were the validation set that rejected the shallow reverse futility correction. That rejection kept candidate C's search. Rule 2d asks for positions that played no part in choosing the candidate, so 2d is "not established", not "pass".
  - This log had already recorded the set as spent (entry of 2026-12-19).
  - The recommendation's statement that the research phase was complete went beyond the evidence, and is narrowed. No research result is needed to choose between A, B and C, but a later default needs new qualification evidence.
  - The first versions stay in `d8c02e3e`. Option B is unchanged.
- **Findings 3 and 4, high and medium: the harness's preflight and replay had gaps.**
  - The preflight compared options one way, ignored launch settings and `EvalFile`, depended on the spelling `EvalType`, and could pass a replay arm that cannot start.
  - The replay could read another move's score or a lower-ranked line.
  - Both are fixed on the local branch. The archived matches are unaffected: the reviewer's replay reproduced every count, every game has a `FEN` tag, no game set `MultiPV`, and no `EvalFile` was sent. The copies of the harness that ran stay in the data folders.
- **Finding 5, medium: 2b's "found" counted any forced mate.** That is the registered gate's definition, and it is now stated. The stricter readings were counted but not searched. The policy's verdict does not depend on them, since 2c fails, and choosing the reading belongs to the owner's decision on the policy.
- **The recommendation's own condition was met once.** The condition reads "B to C if the review finds a correctness defect in the integration". The defect was fixed before any merge, the record says so, and the condition stays as written.
- **Open after the harness fix:**
  - A Classical side on a jar without a network now fails preflight, because the check's NNUE arm cannot start, although such a side cannot play the network. A `--check-network` option or an explicit rule for that case is a decision for the next match that needs it.
  - `tools/sprt_linux.py` writes Vex engine blocks without `dir=`, which the hardened check refuses.
  - Cute Chess's mate notation in PGN comments is compared by sign and number, and has not been checked against its source.
  - A replay now needs the match's own launch settings, so it runs on the host where the match ran.
  - The branch is not pushed.

**Broke / Fixed:**
- **Recount mismatch:** the review's counts for finding 5 (11, 6, 5 and 7) and the recount here (12, 7, 6 and 8) differ by one in each group. Both are right. In each group, one labelled mate in 2 was reported as a mate in 3. That result passes a "mate in 3 or less" threshold and fails a "labelled distance" one.

**Measurements:**
- **`9b354335`, tests:** the new test failed before the parser change, naming the stale path, and passes after. engine-uci: 174 tests, 0 failures. With the network bundled, `StrictNnueIntegrationTest`: 24 run, 0 failures, 4 skipped (the tests for unbundled builds). CI build-and-test passed on #541 at `9b354335`.
- **Jars built from `9b354335`:**
  - bundled `22e3a03cd6ff6387b8b13aadbd66c59ddd8eb2a8e1d906c2d7308aa583c3ffb8`, plain `bb9d6699937142808e15a82f72325b24ff28ec06e51ecb5166c8e30871f3bc84`;
  - bench 4,511,289 nodes with the network (with and without `EvalFile <empty>`) and 4,393,349 with Classical;
  - the 13 packaging cases give output byte-identical to `e5db07c7`'s (SHA-256 `64f4389289a570b98864e8191924964a3ef3803968c11344b41e2af656d49652`);
  - the jar entries differ from `e5db07c7`'s only in `UciApplication` (the new check), its nested `GoLimits` (line numbers) and the build timestamps.
- **The clear sequence** (`EvalFile` set to a missing file, then a bare `value`): `e5db07c7`'s bundled jar exits with status 2, naming the stale file. `9b354335`'s loads `vex-own-1` (bundled) and plays.
- **Harness, `15545d49`:**
  - the tests were written first; on the unchanged code they gave 18 failures and 30 errors;
  - after the fix, 933 tests: 47 skipped, and 1 error from a missing PyYAML on this host, in a module the commit does not touch;
  - the two changed test modules pass, 82 of 82.
- **Strict recount** (`strict_recount.py`, from `records.zip`):
  - found mates longer than the label: 12 for Classical and 7 for the network on the registered suite, 6 and 8 on the further set;
  - longer than 3 moves: 11, 6, 5 and 7.

### [2026-12-20] Empyrean I becomes an optional evaluator; distribution prepared, nothing published (Synapse)

**Built:**
- **#541 merged into develop** as `ea4ea189`, with a merge commit pinned to the reviewed head `9b354335`. Post-merge CI on develop passed. The merged branches were deleted after the ancestry check: `fix/empyrean-output-layer-v8`, `feat/empyrean-bundled-packaging` and `fix/empyrean-reliability`.
- **Branch `infra/empyrean-distribution`:**
  - `NOTICE` and `licenses/`: SLF4J's MIT text and the proposed MIT licence of the weights. `NOTICE` names the corresponding source of each shaded library.
  - The licence material is in every UCI jar, and the network's licence is beside the network in a bundled jar.
  - The jars are reproducible.
  - The release workflow has an opt-in bundled route.
  - A CI step checks the bundling refusals and the licence entries.
  - The README describes the opt-in and its costs.
- **#543, the evaluator check:** `a4b8a3ad` pins the network of an NNUE side and lets a Classical side on a jar without a network be checked on its own evaluator. `7b463c68` limits that exception to an engine that ended on its own. `dfd797b1`, after the review, reads `EvalType` as Vex does and limits the exception to a non-zero exit.
- **Records:**
  - the owner's decisions in the policy and recommendation records;
  - section 10 of the distribution record;
  - the licence proposal and the manifest's anchor hash in `docs/architecture/research/nnue/empyrean-1.md`;
  - revision 7 of the reliability plan.

**Decisions Made:**
- **Owner, batch "Empyrean I: Optional adoption and distribution readiness":**
  - Option B: Empyrean I is optional and Classical stays the default.
  - The +53.3 MiB peak is accepted for optional desktop use, as a trade-off with the gate kept failed.
  - The three tactical categories are accepted and the replacement thresholds are not approved.
  - `mates-60` and `src-3` are known weaknesses, accepted for the opt-in only.
- **MIT proposed for the weights.**
  - No source conflicts: CC0 data, and Stockfish labels that GPL-3.0 section 2 leaves uncovered because they are not a covered work. The bullet trainer (MIT) contributes no part of its code to the weights, and Leorik was not used.
  - An MIT file may sit inside the GPL-3.0 jar, because GPL-3.0 section 7(b) allows keeping its notice.
  - The copyright line is drafted with the account that owns the repository, and the owner confirms it.
  - The alternatives were GPL-3.0 (copyleft for derived networks, with an unclear source duty for weights) and CC0 (no attribution).
- **Logback's copy distributed under the GPL-3.0.** Logback offers EPL v1.0 or LGPL 2.1. Section 3 of the LGPL 2.1 lets a copy be distributed under the ordinary GPL, provided its notices say so. `NOTICE` says so and names the corresponding source on Maven Central. The first draft shipped the LGPL text and kept the LGPL terms, which the review found incomplete: they would have required relinking material under section 6.
- **One release jar, opt-in network.**
  - A release keeps the asset name `engine-uci-<version>.jar`, and the manifest's `network_sha256` says whether it holds the network. The bundled jar behaves like the plain one until NNUE is requested, so a second jar would add no capability.
  - The runner fetches the file from a private HTTPS location named only by the secret `EMPYREAN_NETWORK_URL`. The URL is not trusted for content: the POM's pinned hash is the single source and refuses any other file.
  - Committing the file was not chosen: it would publish the network in the history for good, which needs the owner's decision.
- **The evaluator check.** A Classical side's network arm may be unavailable only when the engine ends on its own without `readyok` and with a non-zero status. A timeout, a failed start or a status-0 exit still refuses the run. Every NNUE side needs a pinned hash. A real run showed that a one-byte-corrupted `EvalFile` still loads, so only the pin catches it.
- **`StrictNnue` left in place.** Retiring it would also change the launchers that send it, so it belongs in its own change.
- **A bundled release run is itself distribution.** The build job's Actions artifact of a public repository can be downloaded for 7 days, before any draft is published. The artifact stays, because the publish job verifies exactly the bytes the build made, and the workflow input says the run needs the owner's authorization.
- **The README states MIT as the weights' licence.** It describes the state once the distribution PR merges, and merging it adopts MIT. The review asked for "proposed". That wording would be wrong after the merge.

**Broke / Fixed:**
- **Builds were not reproducible.** Two clean builds of one commit gave different jars (`eee6e81f...`, `19f808aa...`). The causes were the default `maven-jar-plugin` 2.4, which predates `project.build.outputTimestamp`, and shade 3.5.1, which `check-buildplan` flagged.
- **Three corrections to the distribution record (section 10.1):**
  - the jar's MIT file is SLF4J's, not logback-core's;
  - the shaded SLF4J is 2.0.16;
  - Logback 1.4.14's headers name EPL v1.0.
- **The first harness change** recorded any failure of a Classical side's network arm as unavailable, a 60-second timeout included. Fixed in `7b463c68`, with a red test for the timeout and for a failed start.
- **The first corrupted-network check** wrote a zero over byte 1,000, which was already zero, so the file was unchanged and the build accepted it. The check was rerun with `0x5a`, and the hash changed and was refused.
- **The first CI run of the distribution branch failed** in its own new step. `mvn -pl engine-uci -am validate` on a clean runner cannot resolve engine-core, because a validate-only reactor produces no engine-core jar, so the refusal never ran. The step now runs `compile`. The failure and the fix were both reproduced locally against a Maven repository without the project's own artifacts.
- **The independent review** (Codex, GPT-6.2 Sol, medium effort, confirmed from the session record) found ten defects, all confirmed. Fixed: the Logback notice; the draft identity (manifest uploaded first); a stale staged network in non-clean builds (`overwrite`); the URL in curl's arguments; the missing wiring tests; and in #543 the padded `EvalType` and the `quit`-driven exit. The rest were wording. Disposition in section 10.8 of the distribution record.

**Measurements:**
- **#541 before the merge:**
  - head `9b354335`, 16 commits and 25 files, no binary file;
  - none of the rejected `2407f24f`, `e68ae600`, `3e0e4daa`, `d2117c2a` or `b0591ede` in its ancestry;
  - `git merge-tree` clean, and CI green on the head;
  - a plain jar from the head defaults to Classical and plays, and `EvalType=NNUE` ends with status 2 and no move.
- **Repeatable jars** on this host (WSL OpenJDK 21.0.13, Maven 3.8.7, LF checkout): three clean builds each give plain `53ee332312a0793d...` and bundled `12c0589b31956b10...`. A plain build over a stale bundled `target/` gives the same plain hash. After the review fixes, two clean plain builds give `f04ec605950d2ea9...`. A clean bundled build and a non-clean bundled build over a planted, newer, altered copy give the same `a70c9ed7689a6e2f...`, with the network at `490f8216...`. Byte identity with another JDK or checkout was not tested.
- **Full reactor `mvn -B clean verify`**, plain and with `-Dvex.networkDir`: BUILD SUCCESS both. engine-core 970, engine-uci 174, chess-engine-api 45, engine-tuner 210, with no failure or error. With the network, `StrictNnueIntegrationTest` runs `theBundledNetworkLoadsWithItsChecksum` and skips its 4 plain-only tests. Without it, the reverse.
- **Release workflow tests:** 33 of 33 at first. The new ones gave 11 failures and 5 errors before the change. After the review there are 35, and the six new or changed assertions failed on the reviewed workflow. The workflow's jar-check and smoke-test scripts pass on the real jars of their own flavour and refuse the other flavour.
- **Harness:**
  - tools suite 985 tests after `dfd797b1`, OK, 37 skipped;
  - the two modules hold 110 tests;
  - a real-jar preflight of 9 cases, no games: Classical on a plain jar passes with the contrast recorded unavailable (exit status 2), and NNUE with the right pin passes;
  - a wrong pin, a wrong pin behind `EvalType=NNUE ` with a trailing space, no pin, no network, a corrupted `EvalFile` (`99445dff...`) and a missing `EvalFile` are refused.
- **Recovery folder,** 2026-12-20T06:15:02Z:
  - 20 of 20 OK;
  - anchor `3ce87bd9...` unchanged, network `490f8216...`;
  - 11,227,453 bytes;
  - the trainer bundle verifies, head `d8a6bee2`.

### [2026-12-20] Empyrean I licensed under GPL-3.0; the evaluator check and the distribution merged (Synapse)

**Built:**
- **#543 merged** into develop as `af49ef2b`, at the head `dfd797b1` that CI passed.
- **The distribution branch moves the network to GPL-3.0:**
  - `licenses/Empyrean-1-MIT.txt` and its copy into `nnue/` are removed.
  - `NOTICE` carries the copyright line "Copyright (c) 2026 Yash Karecha (coeusyk)", GPL-3.0, and the training programs, with the data revision and bullet commit they pin.
  - The release jar check accepts only the network under `nnue/`.
  - README and the network page state the licence.
- **Records:** section 10.9 (decision and corresponding source) and 10.10 (backup commands) of the distribution record, and revision 8 of the plan.

**Decisions Made:**
- **Owner: GPL-3.0 for the weights, the same designation as Vex** ("version 3", no "or later"). MIT is not approved, and no further comparison was requested. The network's bytes, stored name and SHA-256 are unchanged.
- **No separate licence file for the network.** The network is under the same licence as the jar, so `META-INF/LICENSE` and `META-INF/NOTICE` cover it. A file beside the network would only repeat them.
- **The release manifest unchanged.** It never named a licence, and its `source_commit`, `tag` and `network_sha256` already identify the corresponding source and the network.
- **The weights' preferred form, flagged and not settled.** The `.nnue` is bullet's quantised output, re-encoded unchanged. Further training would start from the float weights in `raw.bin`. If those are the preferred form for modification, redistributors of a bundled release jar would need them as Corresponding Source. Publishing `raw.bin` is the owner's decision before the first bundled release.

**Broke / Fixed:**
- Nothing broke. The jar check's tests failed first on the MIT requirement and on a jar carrying a leftover MIT file, then passed.

**Measurements:**
- Backup verification commands, run read-only on the recovery folder at 2026-12-20T07:06:54Z: 20 of 20 OK, `SHA256SUMS` `3ce87bd9...`, network `490f8216...`, 21 files and 11,227,453 bytes, bundle head `d8a6bee2`.
- Packaging and CI results of the GPL change are in PR #544.

### [2026-12-20] v0.9.0 held before publication; plans for a throughput phase and an Empyrean successor (Flux, Synapse)

**Built:**
- **Release preparation of v0.9.0, kept local.** A `release/0.9.0-prep` commit puts `empyrean-1.nnue` and `raw.bin` under `networks/empyrean-1/`, drops the network URL secret from the release workflow, attaches the shaded libraries' sources jars as a release asset, adds a bundled-jar check to CI, and sets version 0.9.0 with its changelog section. It is not pushed: pushing it publishes the network.
- **Two plans for later execution:** `docs/superpowers/plans/2026-12-20-throughput-after-empyrean.md` (Flux, #400) and `docs/superpowers/plans/2026-12-20-empyrean-successor.md` (Synapse, #405), each with an evidence inventory beside it. The successor plan also has a verified inventory of external endgame and mate data sources.

**Decisions Made:**
- **Publication waits for an independent backup.** The owner's condition for publishing is a verified backup of the recovery folder on a user-owned device that is not part of this machine. The host has two internal NVMe disks, a 22 KB virtual driver disk of a display, and three cloud-drive mounts. A cloud account is a third-party service, which the condition excludes, and the second internal disk is the same machine. The release stopped there.
- **The network is hosted in the repository.** At 394,828 bytes for the network and 789,508 for `raw.bin`, committing both is the simplest reproducible mechanism. The tag archive then carries the network's corresponding source, CI can build the bundled jar, and no secret or external host is needed. A GitHub release asset or a separate repository was rejected because it adds a second place to keep in step with the tag.
- **Dependency sources ship with each release** as a deterministic zip of the Maven sources jars of every library shaded into the jar, so the corresponding source does not depend on Maven Central staying available.
- **The throughput target is an aim, not a gate.** About 20 percent less time to the same tree. Keep rule: 0.97 or better per change on the evaluator it targets, the same tree, and no slowdown on the other evaluator. Tree-changing ideas go to Horizon (#401).
- **The successor experiment starts from the positions Empyrean I's filters dropped.** The source dataset is already on disk under the same CC0 terms, so a matched control is clean. The design has a fine-tune control with two seeds, a targeted fine-tune, a targeted retrain and its control, and one mixture fraction derived from an audit. The known failing positions are diagnostics only.

**Broke / Fixed:**
- Nothing broke. The "124 unique manually curated endgame positions" collection named for the successor was not found in the repository, its issues or the public Veyrath export. The plan does not depend on it.

**Measurements:**
- Recovery folder at 2026-12-20T08:15:54Z: 20 of 20 OK, anchor `3ce87bd9...`, network `490f8216...`, `raw.bin` `a9956036...`, trainer bundle head `d8a6bee2`.
- Release branch: full reactor `mvn -B clean verify` passes plain and bundled; release workflow tests 37 of 37; the bundled 0.9.0 jar (`edd825ba...` on this host) defaults to Classical and loads `490f8216...` as bundled under `EvalType=NNUE`.

### [2026-12-20] Vex v0.9.0 published with Empyrean I as an optional evaluator; plans revised (Synapse, Flux)

**Built:**
- **Backup on a second drive.** The owner revised the preservation condition, and the recovery folder was copied from `C:` (Samsung 990 PRO, physical disk 0) to `D:\vex-backup\empyrean-1` (Crucial P310, physical disk 1). The copy sits outside the WSL virtual disk and was verified (section 10.11 of the distribution record).
- **Release.** `release/0.9.0-prep` was rebased onto develop `4b6ec401`. It gained the release body, the backup record and the review fixes, then merged into master through #548 as `d6e7c94d`. The tag `v0.9.0` was created on that commit, the release workflow ran with `network: empyrean-1` (run 50606182791), and the draft was checked and published at https://github.com/coeusyk/chess-engine/releases/tag/v0.9.0. Master was then merged back into develop (#550).
- **Plans revision 2** merged in #549, with the shared host reservation contract `docs/engineering/host-reservation.md`.

**Decisions Made:**
- **Owner: a second physical NVMe drive of the same machine is sufficient preservation for this release.** It protects against one drive failing and not against losing the machine. An off-machine copy stays recommended and no longer blocks a release.
- **Owner: the network and `raw.bin` are distributed from the repository.** The network URL secret and its external host are gone.
- **The release workflow defaults to `network: empyrean-1`** from 0.9.0, because the release notes describe the bundled network. A Classical-only release must be chosen explicitly.
- **The sources inventory comes from the shade plugin's build log** and must equal the libraries the jar's metadata names. Two groups cannot collide because the sources jars are stored under their groupId.

**Broke / Fixed:**
- **The focused review** (gpt-6.2-sol, medium effort, read-only) found no critical gaps and two important ones. The sources zip could silently omit a library whose `pom.properties` was stripped, and the default dispatch could make a Classical-only draft under notes that promise the network. Both were fixed before the tag, with tests that fail on the reviewed workflow. Two minor findings were fixed as well: masked archive-read failures, and a CI default session that did not require a played move.
- **Publishing lost the tag binding.** Replacing the draft body through the API reset the draft's tag name, so the release published as `untagged-b723187f2a275ce3599b` and GitHub created a tag of that name on `d6e7c94d`. The release was re-bound to `v0.9.0` at once and the stray tag deleted. The `v0.9.0` tag objects (`a7ee5365`, peeling to `d6e7c94d`) never changed. Next time, send `tag_name` with any edit of a draft release.

**Measurements:**
- **Backup:** 21 files, 11,227,453 bytes, `sha256sum -c` 20 of 20, anchor `3ce87bd9...`, every file identical to the source, trainer bundle complete at `d8a6bee2`; the restored network loads as `vex-own-1` with `490f8216...`.
- **Release CI:** #548 head `37bc3c0f` passed, and master's push CI on `d6e7c94d` passed. The release workflow passed both its jobs.
- **Assets:**
  - `engine-uci-0.9.0.jar` `edd825ba7827470695da19cb1c471117a94dfaa6977ff4ba38546df26d565526`, identical to the jar built locally from the same source;
  - `engine-uci-0.9.0.jar.sha256` `d9adf8c2...`;
  - `release-manifest-0.9.0.json` `28fde3aa...`, naming source commit `d6e7c94d` and network `490f8216...`;
  - `engine-uci-0.9.0-third-party-sources.zip` `efac7582...`, holding logback-classic, logback-core and slf4j-api sources.
- **Downloaded-asset checks:**
  - Classical default plays;
  - `EvalType=NNUE` loads the bundled network and plays;
  - a corrupted and a missing `EvalFile` end with status 2 and no move;
  - native Windows Zulu 21.0.10 runs both modes;
  - two Cute Chess 1.5.1 games between the jar's evaluators at 10+0.1 ended in a mate and a threefold repetition, with no protocol fault. This is a compatibility check and not a strength measure.

### [2026-12-20] Empyrean successor Slice 2/3 — all isolated arms failed Slice 3; stopped per Section 7 (Synapse #405 / #546)

**Built:**
- Built `slice2_tools` (`prep_slice2`, `train_ft`, `le7_keys`, `run_ft.py`) under `docs/engineering/investigations/2026-12-20-empyrean-successor-data/slice2_tools/` without altering `vexnet` or `train.rs`.
- Built five exclusion-verified Slice 2 training files (`R = 253,793,432`, `excl_hits = 0` against `1,059,248` canonical keys): `base`, `c1b` (seed `20261221` permutation), `tm` (`fM = 11.24%` `mate_only`, cp `3200..4000`), `tu` (`fU = 29.51%` natural `HU`), and `te` (zero-overshoot fixed-point CC0 `<=7`-man lift, realized `fE = 3.1250%`, Syzygy rows deferred).
- Evaluated all six arms (`E1`, `C1`, `C1b`, `TM`, `TU`, `TE`) offline on `networkScore` via `eval_slice3.py`, `eval_h5_cut_nodes.py`, and `eval_slice3_paired.py`. Case study: `docs/engineering/investigations/2026-12-20-empyrean-successor-slice2-slice3-result.md`.

**Decisions Made:**
- **Section 7 stop triggered: retain Empyrean I (`490f8216...`) unchanged; do not advance any Slice 2 arm.** No `TC`, `S1`, `S0`, Slice 4 engine evaluations, Slice 5 matches, or further mixtures run under revision 2.
- `TM` failed `V-general` (`+9.15%` raw400) and collapsed `V-defence tb_draw` (`<=100 cp`: `0.4167 -> 0.0806`). `TU` failed `V-general` (`+8.38%` raw400) and dropped `V-endgame d>l` (`0.9370 -> 0.9184`). `TE` passed `V-general` (`+0.26%` raw400) and nudged `V-endgame` AUC (`w>d +0.0026`, `d>l +0.0030`), `KPK` (`+15`, `p = 7.286e-4`), and `V-mates def<0` (`+13`, `p = 9.766e-4`), but dropped `V-endgame acc_100cp` (`KRKN -36`, `p = 3.184e-6`), dropped `V-mates att>0` (`-8`, `p = 0.007812`), and regressed `V-defence` beyond the `C1` to `C1b` noise band (`tb_draw <=100`: `0.4167 -> 0.4000`, `p = 0.08843`, `mean|cp| +4.16 cp`, 95% CI `[+2.60, +5.71]` vs `C1b - C1 = -0.87 cp`; `tac_ref >0`: `0.1883 -> 0.1800`, `p = 0.1250`).
- Syzygy-labelled training rows remained deferred (flat target lacks gradient; HF mirror `jshriver/syzygy` carries `license: odbl` despite `syzygy1/tb` public-domain/no-copyright statement and `290/290` matching embedded checksums).

**Broke / Fixed:**
- Fixed `h5-cut-nodes.json` reference metadata fields (`src-3` raw `-32` vs search iters 4 to 6 `-64`; `mates-438` `e5c7` `-1190`, `g7g8q` `-3834/-1108`, `g7g8r` `-3237/-1363`) to match `2026-12-19-empyrean-1-rfp-trace.md` verbatim.

**Measurements:**
- Fine-tuning (`N = 8`, `ConstantLR(1e-5)`, `48,832` batches, `800,063,488` presentations): `C1` `200 s` (scale `445`), `C1b` `194 s` (`443`), `TM` `164 s` (`398`), `TU` `196 s` (`463`), `TE` `164 s` (`444`). Pure training: `918 s` (`15.30 min`).
- Total GPU reservation wall time (incl. pilot + Slice 3 eval): `1,070 s` (`17.83 min`, `0.30 GPU-hr`) of `3.0 GPU-hr` budget. Training runs: `5` of `10`.
- New disk usage under `../vex-nnue-work/successor/`: `46,924,627,582` bytes (`46.9 GB` decimal / `43.7 GiB` binary) of `150 GB` budget.
- Perft / Nodes/sec / Elo vs baseline: Not run (stopped at Slice 3 offline gate per Section 7).

**Next:**
- Keep draft PR #557 open with the complete Slice 0 to 3 record for owner review; any further training (lower `fM`, split `HU`, from-scratch `S1`/`S0`, or Syzygy/tablebase integration #524) requires a new plan revision and owner approval.

### [2026-12-20] Flux second phase closed: fused NNUE onMake retained at 4.7 percent less time with Empyrean I, four candidates rejected (Flux #545)

**Built:**
- Fused accumulator copy and feature delta in `NnueEvaluator.onMake` (`copySubAdd`, `copySubAddSub`, `copySubAddSubAdd`), merged through #558. Evaluations, node counts and the search tree are bit-identical to `af6c507f`.
- Records of the whole phase: baseline and ranking (`2026-12-20-flux-phase2-baseline.md`), the Slice 2 case study with every session (`2026-12-20-flux-phase2-slice2-candidates.md`), and the transposition-table assessment (`2026-12-20-flux-phase2-tt-probe-assessment.md`).
- The revision 2 successor record (#557) was delivered to develop in the same pass, with its negative verdict unchanged.

**Decisions Made:**
- **`cand1-fused` retained** under all four rules of the revision 2 retention rule. Session 1 and the independent Session 2 both have medians below 1.00, the pooled interval lies below 1.00, Classical is not slower by the gate, and the change is local with no shared state.
- **Session 2's independence rests on the Windows restart at 14:46Z**, which came after Session 1 (13:05Z). The UTC date had not changed. The restart was started from the Start menu under the owner's account, not by an agent.
- **Rejected and archived:** dot-product reduction (`archive/nnue-dot-reduce`), Classical evaluation cache (`archive/classical-eval-cache`), move-ordering fast path (`archive/order-moves-fastpath`) and Classical evaluation micro-changes (`archive/classical-eval-micro`). The trace-hash harness stays only in `archive/flux2-baseline-and-profiles`.
- **Transposition-table probe work deferred.** No bounded, tree-preserving Java change is justified without hardware counter data.
- **The 20 percent aim was not reached.** The phase ends under stopping condition 6 with one retained change. Plan section 7 does not count this as a failure.

**Broke / Fixed:**
- Nothing broke. The first Empyrean I Session 1 attempt stopped at preflight on low free memory (1,197 MiB) and was rerun later under the same lock rules.

**Measurements:**
- Empyrean I, depth 13, native Windows, 7 pairs per session: Session 1 median `0.9521` (CI `[0.9233, 0.9699]`), Session 2 median `0.9534` (CI `[0.9411, 0.9549]`), pooled 14 rounds `0.9527` (CI `[0.9349, 0.9592]`), `-4.73%` time and `+4.96%` equal-node throughput. Depth 16, 5 pairs: `0.9274` (CI `[0.9013, 0.9314]`).
- Classical non-target, depth 13, 7 pairs: `1.0281`, gate PASS.
- Rejected: `cand2-dot` `1.0064`, `cand3-evcache` `1.0296`, `cand4-order` `1.0710` (gate FAIL), `cand5-evmicro` `1.0152`.
- Budget: 4 of 12 native benchmark sessions and 1 profiling session, all on day 1 of 20.

### [2026-12-21] Four open search drafts closed: three candidates deferred, one investigation completed (Horizon #401)

**Built:** Nothing in the engine. The report, probe rows and test sources of #478 and the protocol and stage 1 records of #521 are now on develop as documents and evidence files. No match, rebase or new measurement was made for any of the four.

**Decisions Made:**

| PR | Subject | Class | Exact candidate | Reason it is not adopted |
|---|---|---|---|---|
| #476 | countermove heuristic | deferred, untested | `196293c7`, tag `archive/countermove-heuristic-476` | It never had an SPRT, a screen or a native time to depth. Nothing speaks against it and nothing shows a gain |
| #490 | quiet queen promotions ordered with the captures | deferred, qualified alone and blocked in combination | `e8a06d2a`, tag `archive/490-standalone-qualified`, and `3cccf012`, tag `archive/490-combined-on-489` | Rebased onto #489 it failed two pins of `MateTtRepetitionRegressionTest`, and the owner deferred it on 2026-12-11 |
| #521 | extra time while the root fails low | deferred, inconclusive | `8bcc728e`, tag `archive/fail-low-time-extension-521` | Stage 1 passed its registered rules, but host load fell into one of the two candidate runs. The undisturbed run has 2 better, 3 worse and 4 level moves. Stages 2 and 3 were never authorized |
| #478 | unsound 3...b5 root score | completed investigation | `25a3b63e`, tag `archive/root-score-soundness-478` | It is not a candidate. Its test fails by design and stays out of the production suite |

- **None of the three candidates is a rejection.** Rejected candidates are the ones a measurement spoke against, such as #493 and #474. A later attempt at any of these three starts from the tag, on a fresh rebase and with its own approval.
- **The contract behind the #490 deferral has changed since.** The warm-table repeat at ply 109 returned a mate in 7 where the test then required a mate in 6. The KPK work (#529) measured that this distance varies on develop too, in 8 of 51 warm searches, and the test now accepts 13 plies there while requiring the mate in 6 from the same warm state. The ply 123 pin on depth 13 is still in the test. #490 was not run against the current test, so whether it would pass is unknown.
- **#477 stays open.** The mechanism is real under the old test flag set. The shipped defaults showed no persistent move-choice error on 32 positions at depths 3 to 5, so no pruning change is justified by it.

**Broke / Fixed:** Nothing.

**Measurements:** None new. Recorded results of the four:
- #476: depth 13 bench 4,395,238 nodes with the heuristic and 4,439,253 without it (0.99 percent lower, all 31 positions differ).
- #490 alone against `aab23b8`: native median time ratio 0.976 over 7 rounds, bench 4,202,593 nodes against 4,439,253, and a 1,000-game screen passed at +22.3 Elo (+5.7 to +38.9). The screen was registered as a regression check and not as a test for a gain.
- #521: median time ratio 1.024 at equal nodes, 2.0 percent more time per move, 17 changed decisions judged (6 better, 4 worse, 7 level).

### [2026-12-21] Empyrean direction study consolidated: evidence kept, no candidate accepted (Synapse #405 / #546)

**Built:** Nothing in the engine. The report, plan, scripts, reserved sets and results of the direction study (`1d5f7746`) are on develop as evidence, with a verification that repeats the engine measurements on `960071cb`.

**Decisions Made:**
- **The diagnostic Java switch is excluded.** `vex.diag.rawNnue` turns off the Classical ownership and exists for measurements only. It stays on the local study branch.
- **Empyrean I is the baseline for every comparison.** The study compared its scratch networks with `s0a`, its best arm on the mate suite. Its arm `e1` is the released network, byte for byte except for the name.
- **Moves are judged, not scores.** The KPK rule of the study failed drawn positions by the size of the score. On 2,431 drawn endgame positions the same rule rejects 582 to 775 correct moves per network.
- **`s512_base` goes first and `s0a` second** if a match is approved. `s0a` is the Empyrean I recipe with another seed, so its expected gain is about zero. Neither has playing-strength evidence.
- **Bench position 23 stays in the bench.** The H=512 jump there is a re-search that occurs at Hash 16 and at no other table size tried.
- **Not to be repeated without new evidence:** uncurated `mate_only` mixes, soft mate targets, BCE on this architecture, and short low-rate fine-tuning for a distribution shift.

**Broke / Fixed:** The study's files named absolute local paths. The import replaces them, and `import_evidence.py --check` compares the result with the study commit. Two result logs that git had ignored were recovered from the study's worktree against their recorded checksums.

**Measurements (WSL diagnostics):**
- Same 31 node counts before and after #558 for Empyrean I, `s0a` and `s512_base`. Time on develop against the older engine: 0.907, 0.921, 0.905.
- Width alone, on an identical tree: H=384 1.066, H=512 1.111, H=1,024 1.358 of the time of H=256.
- Mates, solution move played at 200,000 nodes: Empyrean I 976, `s0a` 975, `s512_base` 976 of 1,000. At 20,000,000 nodes all three play 1,000.
- Endgame moves that keep the tablebase result, 6,321 positions at 50,000 nodes: Empyrean I 6,302, `s0a` 6,307, `s512_base` 6,304.

### [2026-12-21] Candidate qualification and output head research approved, with a rule for wrong adjudications (Synapse #405 / #562 / #563)

**Built:** Nothing in the engine. Two plans under `docs/superpowers/plans/`, `2026-12-21-empyrean-candidate-qualification.md` and `2026-12-21-vnue-v2-output-head.md`, the source notes for the second one, and the scripts behind the match rule in `docs/engineering/investigations/2026-12-21-empyrean-candidate-qualification-data/`.

**Decisions Made:**
- **Approved by the owner:** Tasks 1 to 4 and the match preparation of the qualification plan, and stage A of the output head plan within 1.5 GPU hours. Each match and stage B need their own authorization.
- **A verdict has to survive its wrong adjudications.** Every adjudicated game of a finished match is judged by its final position, with Syzygy up to 5 men and Stockfish 18 above. Demonstrably wrong results are corrected and the LLR is computed again. If it falls short of the bound for twice the registered alpha (2.944 at alpha 0.025), the verdict becomes "undecided". A correction never creates or reverses a verdict.
- **The bound for the corrected LLR is lower than the registered one on purpose.** A match stops right after it crosses its bound, so the same bound would withhold 40 percent of justified acceptances because of small errors that favor neither side. The chosen bound withholds 0.2 percent and still catches an error of 1 percent of the games in one direction.
- **The sampled adjudication audit was dropped from the plan.** It answers how many decisions look doubtful in each stratum. It cannot say whether a verdict depends on them, and checking every game takes only minutes.
- **The SPRT simulations are approximations.** They draw independent games, and the matches play colour-reversed pairs. Pairing makes false acceptances a little rarer and costs a few points of power.
- **The two tracks run side by side.** Only training runs, native timing and matches take the host alone. Searches with fixed nodes, builds and offline evaluation share it.
- **Two proposals of 2026-12-18 were deleted, never committed.** The one for the Empyrean visuals is contained in its approved plan (`2026-12-18-empyrean-visuals.md`). The one for the Synapse issues was carried out as #533 to #537, #353 and #272. Three of its remarks were recorded nowhere else: #403 is neither marked as deferred nor annotated, although discretionary work on the Classical evaluation was put behind Synapse. The body of #414 still describes v0.7.0 and says that no calibration game was played, while its comments have the current state. The mate-range scores of #495 may overlap with the missed mates of #533, which nobody has checked.

**Broke / Fixed:** Nothing.

**Measurements:**
- Seven finished 5+0.05 matches, 35,634 games: draw rate 0.37 to 0.43, variance of the pair mean 0.90 to 0.98 of the value for independent games.
- Estimated share of wrong results in them: 0.56 percent of the adjudicated wins where both engines stood at 400 cp or more, 1.26 percent where only the loser did, 0.59 percent of the adjudicated draws.
- `adjudication_check.py` on the finished 3,177-game match of #475: the same totals and LLR as the Cute Chess log (1051-902-1224, 2.96), 31 wins and 1 draw judged wrong, corrected LLR 2.72. The acceptance of that match would have stood under the new rule.
