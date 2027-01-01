# Dev Entries - Miscellaneous / Cross-Phase

The Empyrean and NNUE entries of 2026-12-18 to 2026-12-21 moved to `dev-entries/phase-25.md` on 2026-12-21. Older documents that cite this file for them mean that one, and their line numbers refer to this file as it was at the time.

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

### [2026-12-22] Agent instructions reconciled with the current policies

**Built:** Text changes only, in `CLAUDE.md`, the two agent definitions with their Codex copies, and the `trainer-workflow` and `nnue-debug` skills. No engine, tool, test or experiment file changed.

**Decisions Made:**

- **The phase text points to the phase log.** Phase 25 stays active with its scope and exit criteria unchanged. `CLAUDE.md` names the phase, its objective and the current default evaluator, and the Plan section of `phase-25.md` holds the rest. An instruction review had read a checkout 129 commits behind develop and concluded that no phase was active, so `CLAUDE.md` now says to compare with `origin/develop` on an old branch.
- **Rejected branches.** The archive tag must be on origin and peel to the exact branch tip, and the owner approves each deletion. The standing cleanup of merged branches does not cover unmerged work.
- **Stashing.** The ban on `git stash` in this repository was only in private notes. It is now in `CLAUDE.md`.
- **Pull requests** get a concise, reviewer-oriented description with links to the detail. Issues, commit messages and these entries keep the full record. This replaces the rule that every PR body carries everything in full.
- **Performance wording.** The agent definitions still spoke of NPS gates and rejected every WSL figure. They now match `CLAUDE.md`: time to a fixed depth on native Windows is the gate, NPS is diagnostic, and relative comparisons on qualified WSL2 are allowed.
- **NNUE architecture.** The `nnue-architect` agent advises. The primary session owns the decision, the interface contracts and the integration.
- **Commit footer.** The template uses a plain hyphen, and `Phase: none` where no phase applies, which is what recent commits already do.
- **Releases.** `CLAUDE.md` has a section for them now. The release workflow enforces one part: it needs the card JSON and builds the release name from its title. Rendering the SVG and putting the pinned card image at the top of the body are preparation steps that nothing checks.
- **Section numbers stay.** Tools and tests cite sections of `CLAUDE.md` by number, so the new section is added at the end. The edited files refer to sections by name.

**Broke / Fixed:** The two skills cited sections of `CLAUDE.md` that had since been renumbered. All 26 links in `dev-entries/README.md` pointed one folder too deep and now resolve.

**Review:** One independent review by Codex (GPT-6.2 Sol, medium effort, confirmed from the session record) returned "do not merge" with seven findings, all confirmed. Its blocking finding was in the owner's private configuration, where the archive deletion rule contradicted the ban on deleting unmerged branches. That and the other findings are corrected. No second review was run.

**Measurements:** None.

### [2026-12-23] Search development becomes the primary research direction, with a standing protocol

**Built:** `docs/engineering/search-development.md`, one page with the protocol for routine search candidates, the order of directions and the ledger of earlier candidates. The testing policy, the performance gate page and `CLAUDE.md` point to it. One assertion of `MateTtRepetitionRegressionTest` is corrected. No engine code changed.

**Decisions Made:**

- **Continuous work and not a phase** (owner decision). Vex is a competitive engine and a research project, so measured improvement needs no outside demand. The earlier recommendation of the same day, to finish the v0.9.0 documentation and stop, is withdrawn. The documentation corrections stay approved as a separate small task.
- **Search first.** A family of standard techniques was never tried here, its gains carry over to every network, and it needs only the match host. A stronger network already exists and is held back by its production qualification, partly through its interaction with search.
- **Bounds [0, 10] and 8,000 games for new search features.** They decide sooner than [0, 5] and accept nearly the same changes. The gain is tested with Empyrean I, because no search change was ever tested with a network, and Classical gets a non-regression test because it is the default. That test tolerates a small loss, and the protocol says how much.
- **Time to a fixed depth is advisory for changes meant to alter the tree.** Persistent quiet history needed 18.7 percent more nodes and gained 21 Elo, so the 5 percent limit would probably have stopped it. The limit stays binding for tree-preserving changes and in production qualification.
- **The depth pinned at ply 109 was incidental.** The test was written for #287, where a cached mate stopped the search at depth 2 or 4 on `e6f6`. Its depth of 10 is only the iteration at which that build proved the mate. It had since held back history-based reductions (depth 11) and #472 (depth 12), both with the correct mate in six. The new bound is 12, which the cold search of the same test has had since #352, so it was not chosen for a candidate. The move, the mate distance, the line played out to checkmate and the repetition cases are unchanged.
- **Another exact depth in the same class stays.** The forced line at ply 123 still expects depth 13. #490 showed that it is ordering-dependent as well. It is outside this correction.

**Broke / Fixed:** Nothing broke. With only the mate-range guard of #287 removed, the whole class passes, in the old and in the corrected form, because the later rule against table cuts inside the principal variation (#267) also covers these cases. `SearcherTest.ttBoundRejectsMateRangeScoresOfBothSignsAcrossAllBounds` is the test that catches that removal.

**Measurements:** With the guard and the #267 rule both removed, all five tests of the corrected class fail, and ply 109 fails on the mate distance (99,985 where the line gives 99,996), not on the depth. The pass rates in the protocol come from 2,500 simulated runs per point with the drift and variance of the policy's formula and the maximum of 8,000 games. At [0, 10] a true gain of 3, 5, 8 and 10 Elo is accepted in 17, 34, 67 and 84 percent of the runs, and at [-10, 0] a true loss of 3 and 5 Elo in 57 and 34 percent. A true effect of 0 is accepted in 5 percent of the gain tests.

### [2026-12-23] Continuation history built as the first search candidate, order of quiet moves only

**Built:** `feat/continuation-history` (`e6047930`), on top of the protocol branch. `QuietHistory` holds one bounded entry per pair of an earlier and a current move, and a quiet is ordered by its old history plus the entries for the opponent's last move and for the mover's own last move. `-Dvex.off=cont_hist` gives the search without it. No match was played.

**Decisions Made:**

- **One table for both offsets.** The opponent's move and the own move have different colours, so they never share an entry. Stockfish and Serendipity use the same idea. No code was taken from either.
- **It lives inside `QuietHistory`.** The lifetime is the same (one game, cleared with it, one per search thread), so the UCI layer did not change. The first search that uses the table creates it. A history object that is replaced before a search costs nothing.
- **A move after a null move, or near the root, has fewer earlier moves.** Those entries are neither read nor written. The root itself keeps its old order.
- **The scoring path was rewritten once for speed.** The first version read the moving piece twice per quiet and computed keys with branches. The tree is identical and the cost with Empyrean I fell from 5.9 to 3.0 percent on an equal tree. What remains is two table reads per scored quiet.
- **One best move besides the node counts was recaptured.** King and queen against king plays `f1b5` again at depth 8. Syzygy has both moves winning, and the pin has moved between the same moves many times. The candidate also emptied one of the two cases that the cut sweep of `UciInfoLineTest` needs. That test got a second position on the protocol branch, where it passes with develop's engine.

**Broke / Fixed:** The registered bare-king endings looked worse at first: 12 against 17 bishop and knight mates of 25, and two-bishop mates four moves longer. Fresh positions with a rule fixed beforehand did not confirm it.

**Measurements:**

- Feature off: every info line of the 31 bench positions at depth 13 equals develop, with both evaluators. Context: both earlier moves were right at all 17,488,764 nodes checked against an independent record.
- Nodes to depth 13 against develop: 0.931 with Classical and 0.996 with Empyrean I (geometric means 1.015 and 0.995).
- Native Windows, 5 rounds: time to depth 13 is 1.012 with Classical and 1.018 with Empyrean I. On an equal tree the added work costs 4.2 and 3.0 percent.
- Memory: 1,179,648 bytes per search thread, about 2 MB of heap with padding. Allocation per node is unchanged within the difference of the trees (11.5 and 11.9 bytes).
- Known mates at 1,000,000 nodes, of 1,050: 730 and 731 with Classical, 771 and 769 with Empyrean I. No illegal move and no engine error. Three short mates are newly missed at that budget and four newly found. At 10,000,000 nodes the three are found at the same depth as on develop.
- Fresh bare-king endings: two bishops 314 of 315 mates against 315 on develop, bishop and knight 46 of 75 against 50 (p = 0.56).
- Diagnostic counts for later directions: at depth 4 and above, 35 percent of the nodes have no table move, but only 3 to 4 percent of those in the principal variation. Quiets that are neither the table move nor a killer make 5 to 6 percent of the cutoffs there, and they now stand about 13 percent earlier in the order.

### [2026-12-28] The first gain test of continuation history is void

**Built:** nothing. The registered match (SPRT [0, 10], Empyrean I, 5+0.05, seed 2026122401, candidate jar `c73f8967`, baseline jar `4d7e7a8d` of develop `0c9d0f7a`) was started at 3:44 AM IST and reached a boundary after 391 games.

**Decisions Made:**

- **The run is void.** The host check of the project (`quiet_host.py judge`) allows 5 percent disturbed samples and found 6 of 29. All six lie between 3:46 and 3:49 AM.
- **The ruling was written down before the score was read:** no result is taken from the run whatever the score is, and it is not replayed without the owner. Void matches of this project were left to the owner before, the registered script refuses a second run, and a new run needs a seed that was never used.
- **Recommended, independent of the score:** one full new run with the same two jars and settings, a new seed and no other work in WSL.

**Broke / Fixed:** the disturbance came from the work beside the match and from neither engine. A search of the whole repository history and of the match folders for an unused seed ran in the first minutes and held the load of the WSL machine above the limit for about three minutes. A match that ends early has few samples, so a short burst is enough to void it. Searches of that kind belong before the start of a match.

**Measurements:** the archive is complete (391 games, 194 complete pairs, no loss on time, no abandoned game). For the record only, and not as evidence: 122 wins, 68 losses, 201 draws, log likelihood ratio 2.95. A run that stops this early overstates any effect by a wide margin.

### [2026-12-25] Two external research runs reviewed: a defect confirmed inside the tree, two hypotheses recorded

**Built:** `docs/engineering/investigations/2026-12-25-external-research-review.md` with a data folder. It keeps both reports, compact raw data for the principal numbers, and scripts that recompute them. No engine was run and no engine code changed.

**Decisions Made (owner):**

- **The deferral of #495 is lifted for the investigation.** Nodes inside the search return false mated scores. A false mate at a root or a wrong move was not shown. The next engine task is reproduction and regression tests, and no correction is approved.
- **Returning alpha is not a sufficient correction.** In 13 false log rows, four positions, alpha was itself a mated score. The proposed form adds a mate-window test to losing-capture pruning and is neither built nor verified. No mate assertion may be loosened for it.
- **Correction history stays direction 2, without a redesign.** The saturation rates reported for Empyrean I have no raw data and are measured again first. The frequencies argue against unproven mates as the direct main cause and do not exclude an effect further on.
- **Skipping late quiets on the static value is an experimental candidate with its own ledger row.** It is not accepted. It can also be the control for history pruning, and it does not disappear when that is built.
- **An independent prover for short mates is a research hypothesis under #533,** separate from the qualification of a network. The verdict on `h512_s8_a` and the production requirements stand. Exact endings stay under #524.
- **Computation aimed at disagreements between Vex and a neural search gets its own issue,** #581, a bounded feasibility study with stops. It authorizes no engine integration.
- **Fixed positions stay a diagnostic for search changes.** The largest measured gain of the ledger came out last of 15 changes in such a panel.

**Broke / Fixed:** nothing in the engine.

**Measurements:** recomputed from saved outputs on develop `96e180d`.

- 298 searches of 200,000 nodes with Classical logged 89 nodes that skipped a move and returned a mated score. They are 70 different claims, and 49 are false. A second solver agrees on the 58 claims at distances 1 and 2.
- 65.7 percent of 11,856,004 reads of the correction history were at the cap, with Classical on the 31 bench positions at depth 13.
- On 962 development positions the exploratory upper bound for choosing between the moves of Vex and of the neural search is about 0.003 in win probability per move over the neural search alone. Three simple selectors lost 0.001 to 0.005.

### [2026-12-25] Unproven mate scores (#495) reproduced up to the root, regression tests added, no correction

**Built:** `UnprovenMateScoreTest` with 265 recorded nodes, nine tests that fail on the engine as it is and seven controls. The nine are disabled with their reasons. The record is `docs/engineering/investigations/2026-12-25-unproven-mated-scores.md`, with raw data, the diagnostic as text and a script that recomputes the counts. Nothing under `src/main` changed.

**Decisions Made:**

- **Nodes are tested at their recorded depth, ply and window through the real `alphaBeta`.** A search of the same position from a root does not show the defect, because the rules are off at principal variation nodes. Three further tests run whole searches from a root.
- **Legal moves decide whether a mate exists.** The solver in the test uses move generation only. No engine score is taken as proof.
- **The diagnostic stays outside the repository tree as code.** It ran in separate folders and is kept as text.
- **Proposed for the correction, not approved:** search the skipped moves when a node would otherwise claim to be mated. The conservative guard is the comparison. Returning alpha is ruled out as a repair on its own, since six of the 16 tests fail with it.

**Broke / Fixed:** no engine change. The statement of the same day that no false mate at a root was shown is replaced. Classical announces mate in 4 in `1r2k3/5pQp/8/p3q3/4Pp2/6NP/b5P1/3R3K w - - 0 34`, and the shortest mate is mate in 5. The move is right. No wrong move was found.

**Measurements:** develop `80446563`, one thread, WSL2, no timing.

- The first log came back byte for byte, 89 of 89 rows and 298 search results.
- 298 searches of 200,000 nodes have 89 sources with Classical and 222 with Empyrean I. Legal moves refute 65 and 172 at the claimed distance.
- 30,596 searches gave 187 root moves scored by an unproven mate, 32 of them refuted, and five unproven root scores, one of them refuted.
- All 78,729 distinct mate claims up to 6 plies without a skipped move below them are true.
- Bench nodes with the conservative guard: +6.3 percent with Classical, +7.9 percent with Empyrean I. With alpha returned: -2.0 and +15.7 percent.
- The engine-core suite has 1,053 tests, 0 failures and 15 skipped, nine of them new.

### [2026-12-28] The native time to depth gate passes on the final fail high answer, and the screen did not start (#356, #591)

**Built:** nothing. The gate was run on the registered jars.

**Decisions Made:**

- The 2,000 game screen was authorized on the condition that both registered experiments were at a valid stopping point. It was not started, because the continuation history match was void by its host check.
- Open for the owner: resignation judged by one side, as registered, or by both, as in the match of #588. The change prints bounds that the adjudication reads.

**Broke / Fixed:** nothing.

**Measurements:** native Windows, 4:02 to 4:14 AM IST, exclusive host lock, 31 positions at depth 13, 7 rounds with rotating order, five variants in one session. Candidate `6032e96f` (jar `a38f97f2fb878bc0`, byte identical to the registered one) against develop `22735a51` (jar `bb64287f2a15d57c`).

- Median time ratio: Classical 0.999 (rounds 0.983 to 1.005), Empyrean I 0.996 (0.969 to 1.015). Node counts 4,387,839 and 4,660,948 on both sides.
- Develop a second time in the same session: 1.004 (0.997 to 1.014) and 0.994 (0.966 to 1.014).
- Verdict PASS with both evaluators.

### [2026-12-27] The registered fail high screen commands could not have started, and four untested points are covered (#356, #591)

**Built:** the four network pin flags and the network UUID in the registration, a stop on more than 5 games lost on time by one side, a verdict recorded against the registered -9.2, and four tests (`e0150f79`, `cc6aee3e`). No engine change.

**Decisions Made:**

- The fixed threshold of -9.2 stays. It differs on purpose from the testing policy, which takes the threshold from the standard error of the run.
- A `stop` or node limit that coincides with an expired clock stays without a test until the owner has decided how to read it.
- `configurePonder` stays unsynchronized, because UCI calls it and `configurePonderHit` on the command thread.

**Broke / Fixed:** a review by Gemini Helium (high effort) of `c7098db7` found that the registered commands would be refused by `nnue_preflight` before the first game. The commands had not been run since they were written.

**Measurements:** run `52173707519`.

- The commands as written, with a stub Cute Chess and a stand-in book, pass the preflight on both sides. Without the pins the launcher exits with 1.
- Each of the four new tests fails on a fault put against it.
- UCI behaviour on the current jar: 520 searches at 1 thread and 520 at 4, no fault.
- The jar hashes are unchanged, so the registration keeps them.

### [2026-12-27] The clock condition of the fail high answer is pinned, and both screen jars rebuilt on develop 22735a51 (#356, #591)

**Built:** four tests in `FailHighAnswerTest` (`ceb8af9b`), develop `22735a51` merged into the branch (`dfca1177`), both jars rebuilt and the replay and fixed depth comparison repeated. No engine change on the branch.

**Decisions Made:**

- The tests run the timed search with limits that they set, or with a move time of an hour that a `ponderhit` dated in the past spends at once. Nothing depends on the wall clock.
- The replay now compares the moves of the line. Its table had named the line while it compared the line's length and validity.
- Two readings of "the clock" stay open for the owner: a `go ponder` search is a clock search from `ponderhit` on, and a `stop` or node limit that arrives after the hard limit has expired counts as the clock.

**Broke / Fixed:** a review of the clock condition found that no test failed when it was fed by the wrong signal. The stop flag and the soft limit were not covered. A node budget before the soft limit already was.

**Measurements:** candidate `dfca1177` against develop `22735a51`, run `52168035827`.

- Each of four faults put into the clock condition fails the test class (runs `52169909804`, `52170302483`, `52170669038`, `52171086941`).
- Replay of the 1,858 cuts: 0 differences in every row, 651 marked bounds, 48 with MultiPV 3, 79 with `searchmoves`.
- Fixed depth 13, 31 positions, both evaluators: identical lines, 4,387,839 and 4,660,948 nodes.
- Jars, SHA-256: candidate `a38f97f2fb878bc0f409e050879e112c94600b99eb0cef2ac1d8de65492abfaf`, develop `bb64287f2a15d57c600b44ddfabd75a3cb8b7b4f941abd796005a628bfe37390`.

### [2026-12-27] The clock only fail high answer qualified again and its screen registered (#356, #591)

**Built:** no engine change. The final form (`436f0410`) was put through the replay, the fixed depth comparison and the UCI behaviour check on GitHub Actions runners (branch `lab/e-591`), and the record's screen proposal was turned into a registration with a fixed number as its pass rule. The screen needs the owner's approval and has not been started.

**Decisions Made:**

- A node budget stands in for the clock in the replay, with `Searcher.clockExpired` set by reflection, so the result does not depend on the runner's speed.
- The pass rule is FAIL below an estimate of -9.2 Elo. The earlier text took the standard error from the run, which left the number open until the games were played.
- A `stop` command or a node limit that cuts after the hard limit has also expired counts as the clock. That is what the code does and what the record now says. No test pins it.

**Broke / Fixed:** nothing in the engine. The record still named a test that the clock only commit had renamed. The first form of the timed fixed depth arm sent `go depth 13 movetime`, where the depth is ignored because a clock is given, and was cancelled and rerun with a node limit that is never reached.

**Measurements:** candidate `436f0410` against develop `63c497ad`.

- Replay of the 1,858 cuts: develop equals the recorded columns, key off and key on without the clock equal develop on all, key on with the clock equals the recorded columns of the earlier form on all, 651 marked bounds. MultiPV 3 and `searchmoves` gave no fault.
- Fixed depth 13, 31 positions, both evaluators: identical lines for develop, candidate, key off and a clock that cannot expire. 4,387,839 and 4,660,948 nodes.
- UCI behaviour: 520 searches at 1 thread and 520 at 4, no fault.
- Jars, SHA-256: candidate `7ede07f742b11ae8ad8c0edd6f12c5bebcbbe194c9b9d9c01f629b77ebfb4999`, develop `cfd8e2ffca73b512847179a8b403b2c970fc1689c03c34400ac68b70844e9838`.

### [2026-12-26] #356 is amended: a finished fail high may select the move when the clock expires (#356, #591)

**Built:** the amendment below, the branch brought onto develop `ae50e6bc` and then `63c497ad`, one narrowing of the rule, a mark for the bound in `SearchResult` and in the SMP diagnostics, and the tests for its semantics. The record is `docs/engineering/investigations/2026-12-26-answer-after-a-fail-high.md`. No match was played.

**Decisions Made:**

- **The old rule.** #356 says: "Accept an aborted iteration's move only when its score is exact", its criterion is "A test pins that a bound result from an aborted iteration is never played", and its comment of 2026-12-03 reads "only an exact score, never a fail-high lower bound or a null-window result".
- **The decision of the owner on 2026-12-26.** The ban on a fail high bound deciding the move is lifted, narrowly. A completed root pass that establishes a valid fail high lower bound may select the move when the clock expires, subject to verified root search semantics. Incomplete results and bounded scores are still never represented as exact evaluations, and arbitrary selection from interrupted searches is still not allowed.
- **The new rule.** When an iteration of the first line is cut, a root move is played if it failed high in a finished pass of that depth and has not been searched to the end again. Its score is shown as a lower bound (`lowerbound` in UCI, `"bound": "lower"` in the REST stream).
- **Its limits.** Not when the score of the fail high is a mate or tablebase score. Not when a move of the cut pass has already scored above the bound. Not when the move is the last depth's, which is played anyway. Nothing else of a cut pass is played unless its score is exact (#383). `-Dvex.failhighanswer=off` restores the old rule.
- **The second limit is new with this entry.** The build played the failed move also when the cut pass had scored the last depth's move exactly above the bound. That choice does not follow from anything the search had established. It was so in 2 of the 658 cuts of the study (575 against 571 and 121 against 117), and in both the completed depth later chose the failed move, so the narrowing gives up two cases where the old choice held.
- **A bound is marked wherever its score is carried.** The first form left `SearchResult.scoreCp` and the SMP diagnostic line unmarked. Both now say that the score is a lower bound (`SearchResult.lowerBound`, `main_score_lowerbound`). No reader took the bound for an exact score in a way that changed anything: the `go mate` hold asks only for a mate, and every other reader searches to a depth, which is never cut. `tools/uci_driver.py` drops bound lines, and no caller of it can cut a Vex search, so it is unchanged.
- **#240** has the criterion "Aborted retries do not replace the last completed iteration". It is read the same way: nothing an aborted retry has found replaces it, unless exact, and the move of an earlier finished fail high pass may.
- **Where the old wording is amended:** the Javadoc of the two functions in `Searcher.java`, the comments of the tests of #356 and #240, a line in the errata of `docs/architecture/research/2026-12-02-playing-strength-roadmap.md`, a paragraph in `docs/architecture/research/phase18-search-contract-qualification.md`, the record and the ledger. The changelog and release texts describe released versions and are not changed. No existing assertion was changed.
- **The rule acts on the clock only,** as the owner confirmed on 2026-12-26. `go movetime` counts as a clock. A `stop` command, a cancellation and a node limit give develop's answer. The rule as first built also acted on those. It now asks whether the hard time limit of the running search has expired. Two engine-uci tests that cut by nodes and expected the bound now expect develop's answer, because that is the case the decision excludes. The core tests keep their expectations and let the node budget stand in for the clock.

**Broke / Fixed:** nothing broke. The narrowing was found by reading the code against the amended wording, pinned by the two cuts of the study and seen failing before the change.

**Measurements:** candidate `89de1595` against develop `ae50e6bc`, WSL2 with no timing.

- Replay of the study's 1,858 cuts: key off equals develop on all, the candidate differs only by a marked bound with another move (651 cuts), the 1,200 cuts outside the test set equal develop, 651 of 658 test cuts play the failing move. The narrowing changes 2 searches and #584 accounts for the other 5.
- Fixed depth: the same node count on all 31 bench positions with and without the rule, with both evaluators.
- Known mates at 1,000,000 nodes: 729 to 729 with Classical, 769 to 769 with Empyrean I.
- 780 UCI searches at short and long budgets: one `bestmove` each, all legal, none after the clock, 11 bound answers.
- Suites: engine-core 1,082 tests, engine-uci 178 and chess-engine-api 46, no failure.
- After the mark and the merge of `63c497ad` (`82ac52cb`): engine-core 1,082 tests, engine-uci 185 and chess-engine-api 46 without a failure, bench nodes equal to develop on every position, the key on replay unchanged line for line.
- A 2,000 game screen is written into the record as a proposal, seed 20261241, not approved. A void screen has no result whatever its score, and it is repeated only with the owner's word, from the first game under the same registration. The jars are built and hashed for the launch.

### [2026-12-26] The answer after a fail high: studied, built on a branch, not played

**Built:** on `feat/answer-after-fail-high`, a cut iteration plays a root move that failed high in an earlier pass of the same depth and was not searched to the end again. It goes ahead of the previous depth's move and of an exact score of another move in the cut pass, and not when its score is a mate or tablebase score. The score is reported as a lower bound in UCI and in the REST stream. `-Dvex.failhighanswer=off` restores develop. The record is `docs/engineering/investigations/2026-12-26-answer-after-a-fail-high.md`, with the study's tables and the replay table.

**Decisions Made:**

- **The rule was taken from an offline study with a registered decision rule**, and no filter or parameter was added to it in the build.
- **The key is a property of its own**, as for the partial root result. A new `vex.off` key would have required changing three existing tests, which pin the key set and require each key to change a fixed depth tree.
- **A move that already is today's answer changes nothing**, after the independent review. The first form replaced the report there too, which raised only the printed score (62 of 1,200 other cuts) in what is most of the cuts in the case (1,572 of 2,243). The last depth's move is searched first in every pass, so one comparison with it is enough. The played move is the same in every case.
- **Open, for the owner:** whether #356, which forbids playing a bound from an aborted iteration, covers this rule, and whether to run the proposed 2,000-game screen.

**Broke / Fixed:** no existing test changed. The first replay run hung because the harness passed the new property to the develop jar, which refused it in every worker thread while the threads stayed alive. The harness now exits on a failed search.

**Measurements:** develop `722c336a`, WSL2 with no timing, except the gate on native Windows.

- Native time to depth gate on `7950169b`: median ratio 0.992 with Classical and 1.000 with Empyrean I on identical node counts, PASS.
- Study: 658 cuts in 479 positions, the failing move agrees with the full search in 261 positions and today's move in 97, static loss lower by 31 cp, 0.55 changed moves per 100 (0.16 with Classical, 0.73 with Empyrean I).
- Replay: the candidate plays the failing move on 658 of 658 study cuts and develop's move on 1,200 of 1,200 other cuts. Key off equals develop on all.
- Fixed depth: 142 of 142 searches give develop's lines with the key on and off.
- Known mates at 1,000,000 nodes: 730 to 730 with Classical, 771 to 771 with Empyrean I, none lost or gained.
- Suites: engine-core 1,063 tests, engine-uci 178 and chess-engine-api 46, no failure.

### [2026-12-26] The answer after a fail high is on hold: #356 rules it out as decided

**Built:** a second check of the rule by a separate investigation, with its plan fixed first. The record has it as "Second check of 2026-12-26", with data in `second-check/`. No engine code changed.

**Decisions Made:**

- **The rule is against #356.** The issue says that a bound result from an aborted iteration is never played, and names the fail high lower bound. The pass had finished, the iteration had not. The pinning test does not notice, because the new path does not call the helper it tests.
- **No match is registered.** The condition for one was that the mechanism is sound and agrees with the intent of #356. The first half holds for the choice of the move, the second does not.
- **The data can support an amendment,** worded as "a move that failed high in a finished pass of the cut iteration may be played, and its score is never treated as exact". That is for the owner.

**Broke / Fixed:** the earlier check on a real clock kept no output per search and could not be recounted. It is replaced by one with saved lines, develop beside the candidate, and both evaluators.

**Measurements:**

- Stockfish 18 at 1,500,000 nodes, 479 positions, each move alone: +0.029 expected score for the failing move (95 percent +0.016 to +0.042), better in 116 and worse in 67. Classical alone +0.013, interval over 0.
- The printed bound equals the edge of the window in 611 of 658 cuts and holds in 48 percent of the later searches.
- Real clock, 1,500 positions, host reserved: no fault, no search past its hard limit, the rule decided 9 (0.60 percent).

### [2026-12-25] Late quiet pruning on the static value built behind `late_quiet_static`, screened and timed; not accepted, no match

**Built:** at a node outside the principal variation, a quiet move that late move reductions would reduce is skipped before it is made when the static value plus 40 cp for each ply left after the reduction is not above alpha. Checking moves, killers, the table move, nodes in check, sides with only pawns, alpha at a mate or tablebase score and nodes whose searched moves are all mated are excluded. The key is `-Dvex.off=late_quiet_static`. The reduction is now computed in one place for the reduction and for the rule.

**Decisions Made:**

- **The margin of the review's patch is kept, with no other value tried.** It does not change the saving, but on the 14,678 audit records of the review it reduces skipped moves that raise alpha from 14 to 2 at depth 5 to 7 and from 10 to 1 at depth 8 and more. The counts are small.
- **The `lmr` switch does not turn the rule off,** so that each key turns off one thing. With `lmr` off no reduction is taken, so the margin covers all of depth - 1 and the divisor of the reduction table does nothing.
- **The margin has no floor of one ply,** although the reduced search keeps one. It is 0 where the reduction takes the whole depth. The reviewed and screened form is kept.
- **Pawn pushes that the promotion extension would extend are skipped,** as late move pruning and futility already skip them.
- **Nothing is removed.** Futility acts at depth 1 and 2 and this rule from depth 3. Late move pruning overlaps at depth 3 only and acts whatever the static value.
- **Internal iterative reduction, built on another branch, acts on a large part of the same nodes.** Each is measured against develop, and their effects are not expected to add up.

**Broke / Fixed:**

- Two generated test positions for "one quiet defence" turned out to have a forced mate in two after the defence. The mate score was right and the fixtures were replaced.
- With the guard against mated scores removed, only the gate test failed at `154b99d1`: the searches from real positions could not tell the two apart. The independent review called this a gap. A test through `alphaBeta` was added for it, on a position where the four pawn moves tried first allow a mate in one and White has only pawns. It passes in CI, and with the guard removed it fails: Classical reports being mated.
- The engine-uci sweep that failed in CI on `75565210` was counted before anything was changed. On develop only 1 of its 30 cuts discards a first line, and 0 with this rule, so the fixture was thin by itself. A second position, chosen on develop by a rule fixed before the count, discards a first line in 6 cuts on both. It is added on `fix/multipv-cut-sweep` (`36b46e0e`), with every assertion and the first position kept.
- CI found that `LMR_LOG_DIVISOR_X100` changed a search with `lmr` off, because the rule still read the reduction table. No reduction is taken then. Nothing changes with `lmr` on.
- Three pins of the shape of the tree were recaptured: four of five node counts and two scores in `NodeCountRegressionTest`, one node count in `SearchSwitchEffectTest`, and `SearchRegressionTest` E5 from a2a6 to a2e2, which keeps rook and pawn against a bare king.

**Measurements:** develop `722c336a`, WSL2, one thread per engine, shared host, no timing. Node counts and mates do not establish strength.

- Key off: 31 of 31 bench positions at depth 13 give develop's lines with Classical and with Empyrean I. Key on: all 31 bench and 40 middlegame positions give the lines of a build of the review's patch, and of the instrumented prototype.
- Search calls to the same depth, from that prototype: 0.85 and 0.86 of develop on the bench (total, Classical and Empyrean I; geometric mean of positions 0.90 and 0.88), 0.77 and 0.52 on the middlegame positions.
- Reported nodes: 1.016 and 0.953 of develop on the bench, 0.931 and 0.915 on the middlegame positions.
- Known mates of 1,050 at 1,000,000 nodes: 730 to 729 with Classical (10 lost, 9 gained, p = 1.0) and 771 to 771 with Empyrean I (11 and 11). No illegal move or engine error. Truncated mate lines number 162 and 161 with Classical and 188 and 188 with Empyrean I. No mate is claimed shorter than known that develop does not also claim. Classical newly misses `mates-287` and `mates-354`, both mate in 3 where develop itself reports mate in 4. Empyrean I misses no mate in 3 or less.
- The two mates in 3 at 10,000,000 nodes, verified lines: `mates-287` mate in 4 at depth 7 with both builds, `mates-354` mate in 3 at depth 6 with the rule and mate in 4 at depth 5 on develop.
- Time to depth 13 on a quiet native Windows host, 7 rounds with rotated order, rule over develop: 0.934 with Classical (0.917 to 0.947) and 0.860 with Empyrean I (0.844 to 0.874). Jar of `3bf982ed`. The time falls while reported nodes hardly change because the removed calls are mostly children that reverse futility pruning would have cut, which the node count never included: on the bench those returns fall by 4.0 million with Classical and 4.5 million with Empyrean I.
- CI on `154b99d1`: 1,063 engine-core tests, 4 failures, 15 skipped, no mate assertion among them, engine-uci not reached.
- CI on `75565210`: 1,065 engine-core tests, 0 failures, 15 skipped. 176 engine-uci tests, 1 failure: the 30 cuts of `UciInfoLineTest.multiPvKeepsEveryLineExceptADiscardedFirstOne` no longer discard a first line, while every assertion about the output passes. It is examined on `fix/multipv-cut-sweep` and not changed here. The widened test passes on develop and on this rule.
- Final commit: the screened build's lines on the 31 bench and 40 middlegame positions, and develop's lines with the key off, with both evaluators. Affected engine-core tests 131 run, 0 failures, 10 skipped, and the search regression profile passes.
- At 1,000,000 nodes on the 40 middlegame positions: mean depth 13.20 to 13.72 with Classical (deeper in 22, shallower in 6) and 12.88 to 13.38 with Empyrean I (18 and 5). The best move agrees with develop's at 20,000,000 nodes on 29 and 29 positions with Classical, and on 30 and 31 with Empyrean I, develop first.
- Record: `docs/engineering/investigations/2026-12-26-late-quiet-static-pruning.md`.

### [2026-12-26] Late quiet pruning taken onto the develop with #584 and #589, screened again, gain match registered

**Built:** the merge of develop into `feat/late-quiet-static-pruning`, a new screen in the data folder of the record (`after-584/`) and a match registration in the record. The rule is unchanged.

**Decisions Made:**

- **The rule stays out of the second pass of #584.** It skips only after a move with a score above the mated range, and the best score of a node never falls, so such a node cannot claim to be mated. Its skips are not kept for the pass.
- **No pin moved in the merge.** Node counts, best moves and mate assertions of both sides hold as they were.
- **The timing of 0.934 and 0.860 stays with the old build.** The two jars of the match were timed again on the native host: 0.957 with Classical and 0.811 with Empyrean I.
- **Single mates are listed beside the totals.** All 40 changed ones were searched again at 10,000,000 nodes, gained ones included, so that a late discovery and a lasting miss are told apart in both directions.
- **The match is a proposal.** It needs the owner's approval by name.

**Broke / Fixed:** the engine-uci sweep that failed on this branch passes with the second position of #589.

**Measurements:** develop with #584 against the merged branch, one thread, WSL2. The timing above is native.

- Key off: 31 of 31 bench positions identical with both evaluators.
- Known mates at 1,000,000 nodes: 729 to 728 with Classical (10 lost, 9 gained) and 769 to 768 with Empyrean I (11 and 10). 40 of the 41 mates that changed before the merge change again.
- At 10,000,000 nodes the rule still misses 4 of the 21 lost mates (`mates-516`, `mates-493`, `mates-750` with Classical, `mates-950` with Empyrean I), and develop still misses 1 of the 19 gained ones (`mates-75`).
- Reported bench nodes at depth 13: +4.8 percent with Classical and -9.7 with Empyrean I, against +1.6 and -4.7 before the merge.

### [2026-12-26] `go movetime 0` no longer ends the engine process

**Built:** the UCI layer raises a `movetime` below 1 to 1 ms before it reaches `TimeManager`. Two new tests with six cases in `UciSearchLifecycleTest`.

**Broke / Fixed:** `go movetime 0`, a negative value, and either of them with `ponder`, ended the process with exit status 1. `TimeManager.configureMovetime` rejects a time of zero or less (since `f549bdcf`), and `buildTimeManager` passed the parsed value through unchecked, on the command thread, so the exception left `main`. `go infinite` builds no time manager and was not affected, and neither was a position with fewer than two legal moves unless the search was a ponder search.

**Decisions Made:**

- **A value below the minimum is raised to it.** The UCI text defines `movetime x` as "search exactly x mseconds", gives no rule for an invalid value and requires a `bestmove` for every `go`. Vex already raises `depth 0` and `nodes 0` to 1 and clamps its numeric options, and a clock of zero or less already gives 1 ms. An unparsable or missing value still means 1,000 ms, unchanged.
- **The check in `TimeManager` stays.** It states what the class accepts, and input from outside is checked where it enters. The other callers are the warm-up (a constant) and the REST analysis stream, which uses `movetime` only above zero and otherwise searches to the requested depth, so it was not affected.

**Measurements:** 28 inputs, each in its own process followed by `isready` and `go depth 2`, on develop `ae50e6bc` and on the fix, Classical, WSL2.

- On develop, 9 inputs with a `movetime` of zero or less ended the process. With the fix each answers one legal `bestmove`, then `readyok`, answers the later search and exits with status 0.
- `wtime` and `btime` of zero or less, `movestogo 0`, a `movetime` that the move overhead uses up, and a missing or unparsable value were answered by both builds. `movestogo` is not read by the time control.
- Before the fix, the cases `go movetime 0`, `go movetime -5`, and `go ponder movetime 0` released by `ponderhit` and by `stop` failed in the new tests. The first two got no `bestmove`, the last two no `readyok`.
- `--bench` at depth 13 searches 4,387,839 nodes with both builds.
- engine-core 1,063 tests and engine-uci 182 tests, 0 failures, 6 and 9 skipped.
- Not changed: a budget of 1 ms often ends before depth 1 does, and the answer is then the first legal move. A `position` with a malformed FEN still ends the process (`InvalidFenException`). It is not a search command and was left for its own decision.

### [2026-12-26] `go movetime` uses its whole time

**Built:** `TimeManager` ignores the stability scale while the budget is a fixed time for the move. `SearchTimeStats` records the scale that is in force instead of the one that was asked for, which is the same value for every clock search. Four new tests in `StabilityScaleTest`. `TimeManagerTest.shouldStopSoftRespectsStabilityScale` tested the scale with a fixed time and now uses a clock.

**Decisions Made:**

- **The scale belongs to the allocation from a clock.** It was added in phase 12 (`bb683666`) to spend less of a game clock on settled moves, and its comment in the search says "clock-based search". It was active for every `TimeManager`, so `go movetime` lost up to a quarter of its time once the best move was stable for three depths. UCI defines `movetime` as the exact time to search. No record of a decision to shorten it was found.
- **One flag in `TimeManager`, not a condition in the search.** The manager knows which kind of budget it holds, and the flag survives a ponder hit and is cleared when the manager is configured from a clock.
- **Other early ends are unchanged:** a proven mate, a node limit, `stop`, a single legal move and a book move. A `depth` beside `movetime` is ignored over UCI, as before.

**Broke / Fixed:** found while reading the time control for the study of time by effort. The first timing of the fixed build still showed two answers after 1.1 s. The cause was the measuring script: the wall clock of WSL2 steps back by about 0.88 s now and then, and the same answers took 1,971 ms on the monotonic clock. Time measurements under WSL2 have to use the monotonic clock.

**Measurements:** develop `722c336a` against the fix, `go movetime 2000` on the 31 bench positions, Classical, one thread, WSL2, monotonic clock, move overhead 30 ms.

- Answers before 1,900 ms: 10 of 31 with develop, the earliest after 1,640 ms, and 0 of 31 with the fix, where every answer took 1,970 or 1,971 ms.
- `--bench` at depth 13 searches 4,393,349 nodes with both.

A second session on 2026-12-26 had the host to itself, with develop after #584 against the fix, 201 searches per build at budgets from 50 to 10,000 ms, both builds in turn:

| | Develop | Fix |
|---|---|---|
| Answers more than 3 percent before the usable time | 58 of 201, the earliest after 75 percent of it | 0 |
| Latest answer, compared with the budget | 28.9 ms before it | 29.2 ms before it |
| Empyrean I, 100 and 1,000 ms | 14 of 46 early | 0 |
| Ponder with a fixed time, counted from `ponderhit` | 2 of 12 early | 0 |

- A move overhead of 0 and 200 ms and four threads give the same picture. With an overhead of 0 the answers come up to 0.6 ms after the budget. `stop` is answered in 0.3 ms or less.
- The first search of a new process also stays inside its budget (31 to 150 ms, five processes each). At 31 ms it answers with the first legal move, since 1 ms is left after the overhead.
- `go wtime 20000 btime 20000 winc 200 binc 200` gives the same move and depth in 31 of 31 positions. A run on a clock that counts nodes gives the same limits, scale and depths in 310 clock searches.
- The recovered time changed 3 of 201 moves and added a completed depth in 14 searches (one was shallower). That is no measurement of strength.
- The defect is in v0.7.0 to v0.9.0. It became reachable with #356. All registered matches on record since then used a clock and are not affected. The informal games at 15 seconds per move are, those of 2026-12-05 and those of `c2ea26d` against chess22k, and both notes say so.
- Not measured: strength at a fixed time per move. Not changed: `go movetime 0` ends the engine process, as on develop.
- An independent review (Gemini Helium, high effort) of the last test repair, the new assertion and the clock data found nothing blocking. The new flag is not volatile: it is written before the search thread starts, and no caller writes it later.

### [2026-12-25] Proposed rule for correctness corrections (#495)

**Built:** a section "What binds a change" in `docs/engineering/strength-testing-policy.md`, with one sentence each changed in its queue order, in `performance-regression-gates.md` and in `search-development.md`. It is a proposal for the owner and binds nothing before adoption.

**Decisions Made:**

- **Four things are told apart:** tree-preserving optimizations, search improvements, correctness corrections, and the production resource requirements that apply to all three.
- **For a correction the time to depth gate becomes advisory.** Its tree differs on purpose, and time to a fixed depth then does not measure strength at equal time. The time still has to be measured and explained.
- **A correction restores a rule of chess, the truth of a reported score or line, the protocol or a stated contract of the code.** It needs a reproduction and a failing test, the owner decides its class before anything is measured, and in doubt it is an improvement. Without that, a tuning change that fails the gate could be renamed afterwards.
- **An explained increase above 5 percent needs the 2,000-game screen with that evaluator.** An explanation alone does not make a slowdown small, and 1,000 games would often miss a loss of 20 Elo.
- **Adoption is one sentence in section 4 of `CLAUDE.md`,** quoted in the new section. Until then the other documents say "once adopted", so that nothing contradicts `CLAUDE.md`. The independent review (Gemini Helium, high effort) asked for this and for the narrower definition.
- **Nothing is retroactive.** The registered condition of PR #584 stays, and its result stays on record.
- **Not changed:** the limits for tree-preserving changes and the production screening of network candidates.
- **Open:** adoption is the owner's. Section 4 of `CLAUDE.md` is unchanged.

**Broke / Fixed:** nothing.

**Measurements:** none. Documentation only.

### [2026-12-26] The rule for correctness corrections is adopted (#495, PR #585)

**Built:** section 4 of `CLAUDE.md` names the three cases in which the time to depth gate is advisory and points to "What binds a change" in `docs/engineering/strength-testing-policy.md`. The gate document and the search protocol point there too.

**Decisions Made:**

- **The owner adopted the rule in principle.** Tree-preserving changes keep the binding gate. Improvements are decided by games at equal time. A correction needs demonstrated correctness, a measured cost and a screen in proportion.
- **A material cost is a question for the owner and no automatic rejection.** Above 5 percent with either evaluator, the larger screen is needed and the decision names the figure. The proposal had let an unexplained increase hold the change by itself.
- **A release is not blocked by its time to a fixed depth alone.** It is judged by games against the last release and by the limits on resources. The wording "production qualification included" is gone, because it bound a release to the gate. The limits of a network qualification (0.80 of the node rate of Classical, start time, memory) are resource limits and stay as registered.
- **#584 is not covered.** It was accepted by an exception under its own registration, and its result stays a FAIL.
- **An independent review (Gemini Helium, high effort) found nothing blocking.** Its points on the wording are taken in: one name for the class in all documents, one list of the resource limits, and a sentence for changes of the evaluator, the table or time handling, which keep the binding gate.

**Broke / Fixed:** two statements in the record of #584 went further than their data, found by the same review. The allocation in WSL before the second start also moved about 500 MiB into swap, which the paragraph on it did not repeat. The paragraph on the discarded compiled code named a first execution and a cause of the slowdown, and the traps show only that the compiler had no such path. No verdict changes.

**Measurements:** none. Documentation only.

### [2026-12-26] Aimed computation on disputed moves (#581): the decision rule was not met

**Built:** a study outside the engine on the 962 development positions, with Vex searching the positions after both disputed moves and the network's saved outputs on the other side. The record is `docs/engineering/investigations/2026-12-26-aimed-verification-of-disagreements.md`, with its data folder. Nothing under `src` changed.

**Decisions Made:**

- **Only Vex obtains new evidence.** lc0 and its network are not on the computer used, so stages 0 and 1 of the issue were not run as written.
- **The control spends the same extra visits on one deeper root search of the same positions.**
- **Stop.** Neither registered resolver passed, and one reading of the room between the two moves was below its floor. No held-out test.
- **The positive mechanism comparison is not carried into a conclusion.** A check added after the results shows that about half of it came from the aimed verdict switching to Vex's move less often. The independent review found two asymmetries in that check, third moves and the network's change of mind, and both are now named in the record without changing its conclusion.

**Broke / Fixed:** Vex prints no score when the position has one legal reply, which left 4 of 1,224 child searches without one. The position after the forced reply was searched instead, before any result was read.

**Measurements:** develop `722c336a`, Empyrean I, one thread, WSL2, no timing. Gains are expected score per position over the network's 400-evaluation move, Stockfish 19 and Stockfish 11.

- Best resolver: +0.0016 and +0.0012, with 0.0015 required under both.
- Aimed minus ordinary verdict with no fitted number: +0.0033 and +0.0021. At equal switch counts no comparison is above zero under both graders.
- The base search repeated the saved 256,000-visit move in 962 of 962 positions.

### [2026-12-26] Correction history saturation: no repair, pawn index undecided

**Built:** a record at `docs/engineering/investigations/2026-12-26-correction-history-saturation.md` with the two plans, the measurement patch as text, the replay scripts, position lists, result tables and a check script. No engine code changed.

**Decisions Made:**

- **No repair.** Colour in the key, decay, dropping mate scores, using only bounds that give a direction, using only quiet best moves and all of these together were replayed from one log. None met the rule fixed beforehand. The present table predicts an independent 30,000 node search better than no correction, so the saturation is benign by that rule.
- **The pawn index is undecided.** On reads whose judge score is within 200 cp of the raw value, the present table did not beat one entry per side or the entry of a random other key by 0.5 cp with both evaluators, and the intervals do not exclude such a benefit either. The controls serve corrections 3 to 4 cp larger or smaller than the table's, so the comparison is partly one of magnitude.
- **After an independent review the text was corrected** and no number of either verdict changed: the sizes of the corrections, the reads the 200 cp filter keeps and the judge's offset are now stated, and the judge agreement of changed reverse futility cuts is no longer presented as correctness of the correction.
- **Direction 2 stays as written.** On against off is the only test of whether the table gains anything. No match is proposed here.

**Broke / Fixed:** nothing in the engine.

**Measurements:** develop `722c336a`, one thread, WSL2, 200,000 nodes per position, no games and no timing.

- 53.3 percent (Classical) and 48.8 percent (Empyrean I) of reads are at the 32 cp cap, on 128 positions.
- M1 difference, present table minus no correction, on 74 held out positions: -8.24 and -6.21 cp. A constant +32 cp, a control, was 0.67 and 2.58 cp better than the table.
- Capped reads are at +32 in 89.0 and 78.6 percent of cases, on 640 fresh positions.
- About half of all updates come from a bound that says nothing about the direction of the error.

### [2026-12-26] Time by effort studied on node budgets and dropped before building

**Built:** nothing in the engine. A study of direction 3 of search development: `docs/engineering/investigations/2026-12-26-time-by-effort.md`, with the plan, scripts, the temporary trace patch, the positions, per position results and a script that recomputes the decision.

**Decisions Made:**

- **The control is a cheaper way of saving the same time, not the engine as it is.** Any rule that only shortens saves time, so the effort rule was compared at an equal average budget with a uniform cut and with the stability rule scaled down.
- **Node budgets stand in for the clock.** The host was shared and no time measured on it counts. One search of 1,000,000 calls per position, with a root log, replays every smaller budget, the partial root result included.
- **Dropped by the registered rule.** The effort rule did not beat the scaled stability rule, so no engine code, key or test was written.

**Broke / Fixed:** nothing. The plan's calibration of the node clock by move time could not work, since simulated time barely depends on the constant. An amendment replaced it with depth before any simulation. Seen and not examined: the stability scale also applies to `go movetime`.

**Measurements:** develop `722c336a`, 500 and 978 held out positions, Classical and Empyrean I, no timing.

- Changed moves against the full budget search: effort rule 2.20 and 2.25 percent, scaled stability rule 2.60 and 2.23, uniform cut 4.92 and 4.72. The effort rule saves 9.2 and 8.7 percent of the calls of the current rule.
- Pooled difference to the stability rule +0.12 points with a one sided 95 percent lower bound of -0.50. An observed difference of 0.63 points would have passed.
- The share predicts that the move stays with an area under the curve of 0.64 and 0.62.
- Saved matches at 5+0.05: total time is 1.28 and 1.30 times the soft limit, and 22 and 27 percent of the moves reach the hard limit.

### [2026-12-25] Aspiration fail-high carry-forward built, measured and dropped on the call bar

**Built:** commit `d6da07b6` on `feat/aspiration-carry-forward`: after a fail high the next aspiration pass searches the failing move first, behind the key `asp_carry`, with four order tests. It is kept for the record and is not for merging. The record is `docs/engineering/investigations/2026-12-25-aspiration-carry-forward.md`.

**Decisions Made:**

- **The drop rule was declared before any build.** The geometric mean of the call ratios over four sets had to be below 0.97. It was 0.9823, so the work stopped there. The known-mate screen, the full suites and the warm-table sequence of #489 were not run.
- **The measure counts every position**, including the 87 of 142 searches that the change never touches. Over the 55 it touches the geometric mean is 0.949. The rule was not changed after the result.
- **The drop says nothing about strength.** A bootstrap added after the result puts the measure between 0.922 and 1.048, so these positions cannot separate a small saving from none.

**Broke / Fixed:** nothing on develop. On the candidate branch the node count pin of position 2 goes from 9,579 to 7,808 and was not recaptured.

**Measurements:** develop `722c336a`, one thread, Hash 16, WSL2, no timing.

- With the key off, all 142 searches (31 bench positions at depth 13 and 40 middlegame positions at depth 12, both evaluators) give develop's lines and best moves.
- Total calls 101,143,668 to 102,084,768. Per set geometric means 0.995 and 0.998 with Classical, 1.008 and 0.931 with Empyrean I.
- Calls in passes after a fail high fell in all four sets, from 11.77 to 5.29 million in the largest case, while that set's total rose by 1.04 million.
- The first aspiration window is 25 cp to each side, widened to 50 cp after one failure.

### [2026-12-26] The four studies are closed, and #581 is rejected only in the form that was tested

**Built:** the scope of the stop is written into the record of #581. The other three records keep their verdicts.

**Decisions Made (owner, 2026-12-26):**

- **#581:** the stop rejects one mechanism, Vex alone checking the two disputed moves against a network held at 400 evaluations. The hypothesis about a neural search and alpha-beta as a whole is neither supported nor rejected. That lc0 is missing on this computer limits the coverage and is no evidence. No further experiment starts and nothing is installed for it at present.
- **Correction history:** no further repair work. The saturation is benign under the registered rule.
- **Time by effort and aspiration fail-high carry-forward** stay dropped under their own rules.

**Broke / Fixed:** nothing.

**Measurements:** none new. The check scripts of the three data folders were run again and give the committed numbers.

### [2026-12-25] Skipped moves are searched before a node claims to be mated (#495), native checks and match pending

**Built:** a second pass in the move loop of `alphaBeta`, behind the key `mate_verify` of `-Dvex.off`. A node that skipped moves by futility or losing-capture pruning and would end in a mated claim searches these moves first. The nine disabled tests of `UnprovenMateScoreTest` are enabled unchanged, and six are new. The record is `docs/engineering/investigations/2026-12-25-mate-verification.md`, with data, scripts, the desktop commands and a proposed match registration.

**Decisions Made:**

- **Only the skipped moves are searched, not the whole node.** The proposal of the reproduction repeated the node and had to reset six pieces of loop state. The moves already searched have a proven bound, so nothing has to be reset and no move is rewarded or penalized twice.
- **The pass stops at the first move that is not mated.** The node then makes no mated claim, and skipping is as sound as elsewhere.
- **The conservative guard is not built into the engine.** It was compared in a separate build from the published patch. It is correct and smaller, but it changes nearly every tree (34 and 28 of 3,000 late positions keep theirs, against 2,753 and 2,703), so it would need a non-regression match. It stays the fallback.
- **No mate assertion, node count or best move was recaptured.**
- **Nothing is qualified for strength or speed.** The work ran on a laptop. The time to depth gate and the screen are prepared for the desktop, and each needs its own go-ahead.

**Broke / Fixed:** the false mate in 4 at the root of `1r2k3/5pQp/8/p3q3/4Pp2/6NP/b5P1/3R3K w - - 0 34` is now the true mate in 5. The independent review found no blocking defect in the correction. It named one read of a stale ordering score, which had no effect and is gone, and gaps in the tests, which are closed. Quiescence search still has no fifty-move test. That is older than this change and stays open.

Later: closed on 2026-12-29, see `docs/engineering/investigations/2026-12-29-quiescence-fifty-move.md`.

**Measurements:** develop `722c336a` against `90e9bc54`, one thread, WSL2.

- Switch off: every info line of the 31 bench positions equals develop with both evaluators.
- Mixed diagnostic, 298 searches per evaluator: unsupported claims 89 to 0 with Classical and 222 to 0 with Empyrean I. In all four runs together none is left, and 8,798,427 distinct mate claims up to 6 plies are true by legal moves.
- Cost of the second passes: 0.002 to 0.01 percent of the node budget. The most expensive single pass took 32,441 entries, and the worst search spent 8.0 percent of its budget in passes.
- Bench nodes: -0.13 percent with Classical, +3.32 percent with Empyrean I, where two positions make the difference. Depth 10 on 3,000 late positions: +1.9 and -1.0 percent, neither distinguishable from zero. No time was measured: the laptop was not idle, so the one attempt is void.
- Known mates at 1,000,000 nodes: 730 to 729 and 771 to 769. One of the three lost announcements was false, and the other two are found at 10,000,000 nodes. Of the known mates in 3 or less that were searched again there, none that develop finds is missed.
- Suites: engine-core 1,059 tests with 6 skipped (15 before), no failure in any module.

### [2026-12-25] The mate verification correction on the desktop: the registered gate condition is not met (#495, PR #584)

**Built:** a section "Qualification on the desktop" in `docs/engineering/investigations/2026-12-25-mate-verification.md`, the files of the runs in `desktop/` of its data folder, and checks of them in `check.py`. No engine code changed.

**Decisions Made:**

- **The gate's FAIL with Empyrean I stays on record** (1.061, limit 1.05; Classical passes with 1.012). The registered rule is unchanged. The owner granted an explicit exception for competitive evaluation, which is not production acceptance, and both screens rest on it.
- **Both screens passed, each under its own rule.** The reading of the two together was fixed before the second match. The second start was refused three times at unchanged limits, twice by the quiet-host check and once for free memory.
- **Recommended: merge, under an explicit exception by the owner for the failed gate.** Nothing is decided. The policy proposal of PR #585 is not in force and is not used as a reason.

**Broke / Fixed:** nothing.

**Measurements:** develop `722c336a` against `90e9bc54`, native Windows.

- Position 6 has 111,776 of the 149,659 extra bench nodes with Empyrean I at 16 MB and about half of the extra time. With 64 MB it needs fewer nodes with the correction (358,743 to 154,003).
- Classical screen: 1,000 games, -11.1 Elo, standard error 8.3, threshold -13.6, PASS, no time loss. It does not show non-regression.
- Empyrean I screen: 2,000 games, +5.7 Elo, standard error 5.6, threshold -9.25, PASS, no time loss. Host memory fell to 1,576 MiB during it. The two estimates differ by 16.9 Elo, standard error 10.0.
- All five mates on the board in that screen were won by develop. A search of the last ten positions of the correction in each game, under a rule written first, gives the same move and the same mate scores from both builds and no finding. The tables were empty, unlike in the games.
- The cost with Empyrean I is explained only in part: 1.030 without position 6 in a fresh JVM, 1.047 at 64 MB and depth 15. The recommendation is kept, on the equal-time screen.
- Part of the time per node has a cause (probe on WSL2, not reviewed). In five fresh JVMs out of five the correction discards the compiled `alphaBeta` at bench positions 6 and 30, where its new path runs for the first time, and develop does not. That this acts on native Windows too is inferred.
- 4,000 positions of the screen's games, 300,000 nodes: the move differs in 14 with Classical and 16 with Empyrean I.

### [2026-12-26] The mate verification correction is merged under an owner exception to the failed gate (#495, PR #584)

**Built:** nothing new in the engine. The record has a section with the decision and the checks before the merge, a separate recomputation of both screens (`desktop/tools/recheck.py`) and a table of host memory by process.

**Decisions Made:**

- **The owner accepted the time to depth failure with Empyrean I (1.061, limit 1.05) as an explicit exception and approved the merge.** The correction removes a demonstrated defect that users can see, and both screens passed their rules. The gate result stays FAIL. Neither screen shows complete non-regression.
- **It is an exception under the original registration.** The policy for correctness corrections (#585) does not apply to it and does not turn the result into a pass.
- **Low host memory violated no registered requirement.** 8,192 MiB was required at the start, 9,275 were free, and a record during the match was required and exists. No limit applies after the start.
- **Allocating memory in WSL to pass the start check is not to be repeated.** It changed no limit and no game, but the reserve was gone a few minutes later.

**Broke / Fixed:** the ledger row still called the native checks pending. It now has their results.

**Measurements:** the separate computation gives the recorded numbers (-11.12, standard error 8.27, and +5.73, 5.62). In the second screen the mean depth is 12.77 against 12.78, the mean time per move 0.1170 against 0.1171 s, and the longest move 0.31 s. The twelve engines held 5,369 to 5,876 MiB over both screens, the WSL virtual machine about 3,250 MiB in the first and 7,050 in the second. Every class of a new build of the pull request head equals the tested jar.

### [2026-12-27] A refused FEN no longer ends the engine process (#594, PR #595)

**Built:** `position fen` now builds the new board aside and takes it only when it can be searched. Otherwise the previous position stays and the engine prints `info string position refused: <reason>`. A FEN with fewer than six fields, ignored without a message before, prints the same line. The moves that follow a refused FEN are not applied.

**Decisions Made:**

- **The previous position is kept.** It matches what a short FEN and an illegal move in the list already did, so one rule holds. The other choice, answering the next `go` without a search, was not taken.
- **Positions that `Board` accepts but cannot search are refused too**, with the existing `Board.isLegalFen`: one king per side, no pawn on the first or last rank, the side not to move not in check, and an en passant square that is empty and on rank 6 with White to move or rank 3 with Black. Without a king, or with a king that can be taken, a later move or `go` ended the process. This also refuses two kings of one colour and a pawn on its own first rank. What the `Board` constructor accepts is unchanged.
- **The en passant conditions went into `isLegalFen`**, not into the constructor or the move generator, after an independent review found that an en passant square on rank 1 or 8 passed both checks. A capture onto it left a pawn on a back rank. On an occupied square the generator offers the capture onto the piece that stands there, the mover's own king included, and the move removes two pieces.
- **An en passant square with no pawn to capture stays accepted.** Both move generators need an enemy pawn behind the square before they add the capture, so nothing is generated, and a graphical interface that writes the square after every double push can send it.
- **Two exception types are caught, around the constructor only:** `InvalidFenException`, and `IllegalStateException`, which `Board` throws when an en passant square is set and the side to move has no king. No catch-all around the command loop.

**Broke / Fixed:** a malformed FEN left the command loop as an uncaught exception. A missing king did the same at `go`, or inside the constructor. A move list that took a king did the same at the next move, and so did one that captured onto a misplaced en passant square.

**Measurements:**

- CI run 52160551708 on the test-only commit `763f2ada`: all 16 new cases fail, 11 with no `readyok` after the process ended and 5 with no refusal line.
- En passant round: CI run 52163992131 on `b0d57254` fails the 3 new move list cases with no `readyok`, and CI run 52164015689 on `04e4151d` fails the 2 new refused cases of `isLegalFen`.
- Actions run 52163287402 checked the packaged jars of `304279a5`, before the en passant change, against develop `63c497ad`. The 31 bench positions at depth 13 are identical with both evaluators (4,387,839 and 4,660,948 nodes), and of 14 malformed inputs develop ends or answers wrongly on 13 and the branch on none. The later change is in `isLegalFen`, which the bench calls only to validate its positions before it searches. No match was run.

### [2026-12-28] The studies of where the search effort goes are written into the repository (#401)

**Built:** the record `docs/engineering/investigations/2026-12-28-where-the-search-effort-goes.md` with its data folder (preregistrations, independent checks, compact tables, analysis scripts, run ids), a short note, a proposal and five ledger rows in `docs/engineering/search-development.md`. No engine code changed and no game was played. The results existed only in a working folder outside the repository.

**Decisions Made:**

- **Engines ran on GitHub Actions from temporary `lab/**` branches** while the registered match held the development host. The runner's develop jar has the hash of the pinned match baseline and the instrumented builds gave develop's lines. The lab decides moves, lines and counts. It decides nothing about time or strength.
- **Only the reading that survived the adversarial check is recorded,** with a table of what was first claimed. Among them: razoring off has no demonstrated gain on moves played (its reported mates still rise, and strength is not measured); the hindsight figure for late quiets is the size of part of the tree and not avoidable work; the evaluator does not add mates beyond what razoring explains; the hold on #593 is not resolved (61 times develop's calls to its first mate with both sides bounded).
- **The order of search directions and every criterion stay.** Reporting moves played beside reported mates on the known mate screen was written as a proposal for the owner. It was not adopted, and its paragraph left the protocol page when this record was integrated: the screen of #613 judges the move selected with proofs.
- **The studies' own reports are not committed.** Their first readings were corrected, so the record, the checks and the tables replace them.

**Broke / Fixed:** nothing in the engine. Two defects of instruments were found by the studies and are named in their checks (a warm-up search carried into one recorder, a transposed mate screen row).

**Measurements:**

- Calls per reported node on the bench at depth 13: 5.37 (Classical) and 5.38 (Empyrean I).
- Calls under a node that a memory which never forgets would cut: 3.0 to 3.5 percent at 1,000,000 calls, 4.2 to 6.2 at 5,000,000.
- Known mates, 1,550 positions, Classical: develop reports 1,071 and plays a mating move in 1,508; with the node bound from the mate distance 1,291 and 1,528.
- A change of move order alone: 16 to 27 reported mates lost and 12 to 27 gained on the 1,050 of the screen.

**Three further studies were added to the same record:**

- ProbCut (`d03b78c4`) was stopped before a match by its own rule: at margin 200 four assertions that are not pins of the tree's shape fail, three on a singular extension and one on null move pruning. A saving of calls is not shown with Classical (0.940 [0.859, 1.023]) and is borderline with Empyrean I (0.865 [0.735, 0.998]), and singular extensions fall by 26 to 43 percent. Its 0 wrong cuts are close to automatic.
- A multicut of the singular search (`8a6d852c`) was stopped at its gate on the skipped move loops, which hold 1.30 and 0.93 percent of calls against a bar of 2. That share does not bound the saving: with the rule on, calls were 0.960 and 0.871 of develop's (the second undecided), with 11 and 17 of 71 best moves changed.
- No simple soft limit rule passed the gate of the clock study, and nothing was built. The gate had no power for Empyrean I. By the point estimates of single move Stockfish expected score on fixed reported node budgets, a doubling is worth most at moves 10 to 29 after the book. Over 16,000 to 128,000 nodes that contrast includes zero with Empyrean I, and the sample is skewed by game length. Running out of time without an increment is followed in #601.

The two candidates are kept as patches in the data folder, since a stopped candidate has no branch on the remote.

**Review:** an independent review of `06266fe7` (Gemini Helium, high effort) agreed with eight recomputed figures and returned two blocking, seven material and four minor findings. One correction round followed: the mate cost section now shows three separate causes with the stop and prune arms, the candidate table carries Empyrean I (the loss of played mates of #493 is Classical only, and it stays closed), the falsification table says where a rule was not met, and the departures from the preregistrations are listed. A second review of `83f48f4f` covered the three further studies, and a third one the corrections after it with #611. The third returned nothing blocking.

### [2026-12-27] A game of 768 or more plies no longer ends the engine process (#596, PR #597)

**Built:** `Board` keeps its undo entries and position keys in arrays that grow. A move outside search mode leaves 160 free entries above the game, and `SearchSnapshot.newBoard` reserves the same above the history it copies. `UNMAKE_POOL_SIZE` (768) is now the initial length.

**Decisions Made:**

- **Grow, and drop nothing.** The other direction of #596, dropping what can no longer matter, was not taken. The REST API undoes moves with `unmakeMove`, which needs the undo entries of played moves. It also does not help a long reversible stretch, where every key can still repeat.
- **The growth check sits behind the existing `searchMode` test of `makeMove`.** A search-mode move runs the bytecode instructions it ran before. `javap` shows `makeMove(int)` going from 901 to 915 bytes of code, all 8 added instructions behind that test, and `unmakeMove`, `isRepetitionDraw` and `makeNullMove` unchanged. That is a statement about bytecode: the compiled machine code was not compared.
- **`zobristStack` and `unmakePool` lost `final`**, because growth replaces them. The native time to depth gate under Measurements covers this and the added call.
- **The headroom is 160.** A search adds at most 128 plies (`Searcher.MAX_PLY`) and one make of a legality check.
- **The search overflow was real.** A search board gets the whole reversible stretch as history. After 767 plies without a capture or a pawn move the first search move wrote past the array. The search thread died and the engine still printed a move, so the UCI test requires the depth to be reached.
- **`PgnReplayer` and self-play generation keep their own length limits.** Both refuse long games with a message of their own, and neither was part of the issue.

**Broke / Fixed:** a `position` command with 768 or more moves ended the process. A reversible game of 767 plies ended the search thread.

**Measurements:**

- CI run 52167665370 on the UCI tests alone (`689c174e`): 4 cases fail with no `readyok`. The 767 ply reversible case passed, which led to the depth requirement. CI run 52167728516 on `25541d4a`: all 6 `Board` cases fail with `ArrayIndexOutOfBoundsException`.
- Actions run 52168876378: the final UCI test fails 5 of 5 on develop `22735a51` and passes 5 of 5 with the fix. In the same run the 31 bench positions at depth 13 are identical to develop with both evaluators (4,387,839 and 4,660,948 nodes).
- Actions run 52168876378, `lab/long_game.py`: the packaged jar answered `go depth 12` with a legal move after games of up to 6,000 plies and reversible games of up to 3,000 plies with both evaluators. The script did not check that depth 12 was reached, which the UCI test does at depth 8. Develop's jar, run with the classical evaluator, fails from 768 plies, and at 767 reversible plies its search thread fails.
- CI run 52168876852 on `97891f72` passes. No match was run.
- Native time to depth, the binding gate of a change that keeps the tree: native Windows, 2026-12-28, exclusive host lock, 31 positions at depth 13, 7 rounds with rotating order, `72ecaf38` (jar `ee084fd35a34b8cc`) over develop `22735a51` (jar `bb64287f2a15d57c`), judged by `tools/bench_gate.py`. Median time ratio 0.997 with Classical (rounds 0.983 to 1.005) and 1.005 with Empyrean I (0.981 to 1.012), both pass at the 1.05 limit, with the same node counts (4,387,839 and 4,660,948). Develop against itself in the same session gave 1.004 and 0.994. The later commits change comments and tests only, and their bytecode listings are identical to `72ecaf38`.
- A later review found that no test noticed a growth that drops the earlier position keys. `8ce86f3d` counts the occurrences of the root position on the search board in the four reversible stretch cases. Actions run 52172352457: `BoardLongGameTest` passes 6 of 6 with the fix, and with the key array replaced by an empty one on growth the four cases fail (9 instead of 161 occurrences at 640 plies, 99 instead of 251 at 1,000).
- Final independent review of `72ecaf38` (Gemini Helium, high effort): nothing blocking, one material test gap, eight minor points. The gap was that no test noticed `makeMove` reserving nothing above the game, because every test searched a snapshot, which reserves its own room. `3a7a899f` adds a board that is switched to search mode after 639, 640 and 767 plies (639 also refuses a headroom of 128), checks the key stack after unmaking to the start, sends a long game from a FEN and a very high half move clock over UCI, states on `setSearchMode` that game moves do not belong in search mode, and corrects a stale comment in `NnueEvaluator`. Not taken: a draw assertion that would let the UCI tests alone notice dropped keys, since `BoardLongGameTest` notices it.
- Actions run 52181860710: the 17 long game tests pass with the fix, and each of six changes to `Board` fails at least one of them (no room above the game 3, headroom 128 2, keys above the initial length not popped 9, no growth in `makeMove` 11, growth drops the keys 5, snapshot trusts the half move clock 1).
- Repeated for the integration into develop on 2026-12-28, on `803af2a5` (develop `fc9ab02f` with #604, #605, #606 and #610). The change is the reviewed one by `git patch-id`. The 31 bench positions at depth 13 and 40 middlegame positions at depth 12 give the same move, score, node count and line as `fc9ab02f` with both evaluators (4,119,334 and 4,010,286 bench nodes). Native time to depth, exclusive host lock, 7 rounds with rotating order, `702143de3514a5b4` over the jar of `fc9ab02f` (`f69787201848fddc`): median time ratio 0.998 with Classical (rounds 0.950 to 1.033) and 1.003 with Empyrean I (0.923 to 1.098), both pass at the 1.05 limit. The jar of `fc9ab02f` against itself in the same session gave 1.012 and 1.008.

### [2026-12-28] Continuation history rebuilt on develop 22735a51 and checked again without games

**Built:** `feat/continuation-history-22735a51` (merge commit `4da982fe`, draft PR #602): the candidate of 2026-12-23 with develop `22735a51` merged in. The rule, its constants and its table are unchanged, and the engine diff against develop is line for line the diff of the old candidate against its own base. `feat/continuation-history` and the jars of the first match are untouched. No match was played.

**Decisions Made:**

- **A second build, so that the baseline is a choice.** The first gain test is void, so it gives no result for either build. A new run can use the frozen pair (old candidate against develop `0c9d0f7a`) or this build against develop `22735a51`. Only the second applies to the engine of today, which searches a different tree in mated nodes (#495, PR #584). The choice is the owner's.
- **The second pass of PR #584 needs no code of its own.** It runs the same loop body, so its moves are recorded for the history context at the same place, and a beta cutoff still ends the node, so a history is updated at most once per node. It visits the skipped moves in the order of the first pass, which continuation history takes part in.
- **Two textual conflicts, both kept whole.** The dev log, where both sides had appended entries, and the list of ablation keys in `SearchSwitchesTest`, which now holds `cont_hist` and `mate_verify`.
- **No pin moved.** All suites pass with the node counts and best moves of the old candidate.

**Broke / Fixed:** Nothing broke. The stop rule was written before the first run (a suite failure that is not a pin, a loss in moves played at sign p below 0.05, a mate in 3 or less that stays missed at 10,000,000 calls, or one mismatch of the context check) and none of the four happened.

**Measurements:** all deterministic, one thread, on GitHub Actions (suites: run 52187000446, the rest: run 52187278148 of `lab/conthist-requal`).

- Suites: engine-core 1,078 run, 0 failed, 6 skipped. engine-uci 202, 0 failed, 9 skipped. engine-tuner 210, 0 failed, 1 skipped. Search regression suite 3 of 3.
- Key off: every info line of the 31 bench positions at depth 13 and of 40 middlegame positions at depth 12 equals develop, with Classical and with Empyrean I.
- Context: a second record of the moves, kept inside `Board`, agreed with both earlier moves at all 102,856,963 nodes that order moves, at the start of all 2,419 second passes (3,047 moves searched in them) and at all 37,854,859 history updates, one of them in a second pass. No node updated twice. With a planted defect (a null move that keeps the old key) the check halts.
- Known mates, 1,550 positions at 1,000,000 calls, develop and candidate. Mating moves played: 1,508 and 1,506 with Classical (gained 3, lost 5, p = 0.73), 1,528 and 1,525 with Empyrean I (gained 0, lost 3, p = 0.25). Mates reported: 1,071 and 1,063 (gained 15, lost 23, p = 0.26), 1,142 and 1,144 (gained 20, lost 18, p = 0.87). On the 500 held out rows alone Classical reports 342 and 333 (gained 4, lost 13, p = 0.049), one of twelve such comparisons and not a measure of the stop rule.
- Short mates: 2 (Classical) and 3 (Empyrean I) mates in 3 or less were newly missed at 1,000,000 calls, two of the latter also on the move played. All are found and played at 10,000,000. No false mate line and no illegal move from either build.
- Calls to a fixed depth, candidate over develop, geometric mean with a 95 percent interval over positions: Classical 1.000 (0.859 to 1.156) on bench31 and 1.086 (0.969 to 1.217) on the middlegame set, Empyrean I 0.948 (0.798 to 1.103) and 0.902 (0.727 to 1.090). Every interval includes 1. Best move changed on 6, 9, 5 and 10 positions.
- Allocation, by reading the diff: none per node. One table of 1,179,648 bytes per search thread on first use, one `int[]` of the line per searcher, one static table.
- Native time to depth 13 against develop `22735a51`, 31 bench positions, 7 rotating rounds in one native Windows session, jars built from clean checkouts (`4da982fe`: `0a54313d...`, develop: `bb64287f...`): median time ratio 1.012 with Classical (4,074,428 nodes against 4,387,839) and 0.996 with Empyrean I (4,549,794 against 4,660,948). The develop jar run a second time in the same rounds gave 1.008 and 1.007, so neither figure differs from the noise of the session. The gate passes with both evaluators. It is advisory here, because the candidate searches another tree. Nodes per second fall by 8.5 and 2.0 percent, so the smaller tree saves no time at this depth.

**Proposed registration of the gain test of this build. Not authorized.**

| Item | Value |
|---|---|
| New engine | jar of commit `4da982fe` (first `-engine`) |
| Baseline | jar of develop `22735a51` |
| Evaluator | Empyrean I (`490f8216...`) on both sides, with the vector module |
| Test | SPRT, elo0 = 0, elo1 = 10, alpha = beta = 0.05, LLR bounds -2.944 and +2.944. H0: a gain of 0 Elo. H1: a gain of 10 Elo |
| Cap | 8,000 games |
| Conditions | 5+0.05, one thread, Hash 16, six games at once, paired openings, native Windows or the qualified WSL2 setup, one match at a time, host check passing, no other work on the machine |
| Seed | 20261245, in no file of the tree before this entry |
| Identities | SHA-256: new jar `0a54313d...`, baseline jar `bb64287f...`, network `490f8216...`, opening book `2011193b...`. The argument manifest is written (`4967d718...`, launch script `f41f8cbc...`, native Windows). It equals the manifest of the void match but for the jars, the seed and the folder. No game was played |
| Expected length | by the formula of the testing policy about 4,750 games for a true effect of 0 or 10 Elo, about 7,900 for 8, and the cap near 5 |
| Reading | as in "Matches" of `search-development.md`. A Classical check after H1 is a separate approval with its own seed |

A match needs the owner's approval of this table or of a change to it.

### [2026-12-28] Late quiet pruning on the static value passes its gain test with Empyrean I (PR #588)

**Built:** nothing new in the engine. The registered match was played with the two pinned jars, and the record has its result and the prepared check with Classical.

**Decisions Made:**

- **H1 at [0, 10] is read as registered:** a gain is shown with Empyrean I at 5+0.05, and not a gain of 10. The rule is not merged on it.
- **The check with Classical uses the same two jars**, so that both tests judge one build. It has its own seed and needs its own approval.

**Broke / Fixed:** nothing.

**Measurements:** 1,172 wins, 1,057 losses and 1,853 draws in 4,082 games, log likelihood ratio 2.97, +9.8 Elo (1.9 to 17.7). No game lost on time, 4 of 299 host samples disturbed, least available host memory 3,387 MiB. Details: `docs/engineering/investigations/2026-12-26-late-quiet-static-pruning.md`.

### [2026-12-28] Late quiet pruning on the static value is accepted (PR #588)

**Built:** quiet moves that late move reductions would reduce are skipped when the static value plus 40 cp per remaining ply is not above alpha, on by default, key `late_quiet_static`.

**Decisions Made:**

- **Merged on both registered matches:** a gain with Empyrean I at [0, 10] and no loss of 10 with Classical at [-10, 0]. The second is read as registered: it is no proof of zero regression and shows no gain with Classical.
- **The match jars are from before #595.** The integrated jar differs from them only in the classes of #595, and parity and the screen of known mates were repeated on it, so no match was replayed.
- **Known cost, accepted:** four known mates in 4 to 6 are reported two to three depths later. Every move played there still forces mate.
- **Open search candidates (#591, #598, #602) are measured against a develop that now contains this rule**, so each takes it and repeats its checks before a match.

**Broke / Fixed:** nothing.

**Measurements:** Classical 527 wins, 487 losses and 636 draws in 1,650 games, log likelihood ratio 2.99, +8.4 Elo (-4.7 to 21.6), no game lost on time, 1 of 124 host samples disturbed. Integrated build: key off gives develop's lines on 31 of 31 bench positions with both evaluators, and all 1,070 screen positions equal the match build.

### [2026-12-28] The fail high answer taken onto the develop with #588, screen registered again with two sided resignation (#591, #356)

**Built:** a new branch, `feat/answer-after-fail-high-a417664c`, from the head of #591 (`1b5667f0`) with develop `a417664c` merged in. No engine code of #591 or of #588 was changed, and the branch of #591 stays as it is. The cut pins of `FailHighAnswerTest` were recaptured, one test was added, both screen jars were built again and the registration was updated. No match was played.

**Decisions Made:**

- **Requalify what the new baseline can change.** #588 changes trees below the root, so the suites, the key off and no clock equalities, the replay of the 1,858 cut points, the pinned cases and the jars were done again. The study, the Stockfish grades, the real clock runs, the UCI behaviour check and the known mates were not, and the record says which baseline each belongs to.
- **The two rules meet only through scores.** No root move is pruned and neither rule reads the other's state. A root fail high can now rest on more skipped replies than before, so the bound is somewhat more selective.
- **The replay is checked by a second reading.** A copy of develop with a root logger and without the rule says what the rule should answer at each cut. The candidate equals it on all 1,858.
- **Eight cuts recaptured, no assertion changed.** Late quiet pruning changed the trees they are pinned to. Three of them had no fail high left, and the test of one of the three still passed, so a test that passes on a recorded cut after a tree change does not show that the cut still tests its case.
- **Resignation judged by both sides** (`--resign-twosided`). The candidate prints a lower bound that Cute Chess 1.5.1 records as an exact score. With `twosided=true` no game ends by resignation on one engine's numbers. `tools/fixed_count_match.py` already had the flag, and the match of #588 used the same setting. Draw adjudication already needs both engines and is unchanged. The entry above left one sided or two sided open. The owner decided it on 2026-12-28, in the brief for this preparation: symmetric resignation where the launcher supports it, and no resignation on evaluations otherwise.
- **The threshold stays -9.2.** The standard error of 5.6 behind it is from a one sided screen. The 2,040 complete pairs of the #588 match, judged by both sides, give 5.66 for 1,000 pairs.
- **The stop that meets an expired clock now has a test.** It documents what the code does. Which reading is meant is still undecided.

**Broke / Fixed:** on the merged tree 7 of the 29 tests of `FailHighAnswerTest` failed, all on pinned cuts. A sentence of the registration that named adjudication on a printed bound as a possible cause of a large loss was wrong in direction: the bound can only favour the candidate in the resignation rule.

**Measurements:** Linux container with shared cores, no timing.

- Fixed depth 13 on the 31 bench positions: develop, the candidate, the key off and an unreachable clock give the same lines, at 4,598,870 nodes with Classical and 4,210,493 with Empyrean I.
- Replay: key off and no clock equal develop on all 1,858. With the clock set 237 differ, all marked bounds with another move, against 651 on develop `ae50e6bc`.
- Suites: engine-core 1,108 (6 skipped), engine-uci 205 (11 skipped), chess-engine-api 46, engine-tuner 210 (1 skipped), `search-regression` 3, no failure.
- Jars, built twice each and identical: NEW `072f608dc1fda7ddff8ef48bbd360d581ebff4d75bf7a39a7fadb3cd6468c7e1`, OLD `f10fd431072e3aa9ae97928fa49f9b969ddcbf151e3f41fa9f4dd1e00fc6f6b1`.
- Dry path: `--prepare-only` with a stub Cute Chess passes the network preflight on both sides and writes two sided resignation. The call without the flag is refused. No game was started.
- Pending: the native time to depth gate on the new jars, external independent verification (Gemini Helium) of the merged engine code and the registration, and the owner's approval of the match.

### [2026-12-28] A search that scored no root move answers with the root's first move (#601)

**Built:** when the hard limit, a stop or a node budget ends a search before any root move is scored, the answer is now the move the root searches first: the table move of an earlier search when it is legal here, else the first in the move ordering. It was the first generated legal move. The same holds for `movetime`, `go nodes` with a tiny budget and a ponder search stopped that early, and for a REST analysis with `movetime`. `searchmoves` is respected, a terminal root has no move, and an answer with a scored root move is as before.

**Decisions Made:**

- **The root's own ordered list is kept when the root loop ran.** Ordering it again after the abort, as the exploratory prototype did, gives another move at 121 of the 59,975 cuts of the sweep, all at start depth 5, where quiet history has changed in between. Only Lazy SMP helpers start there.
- **Depth 1 is not completed past the hard limit.** That would change the contract that a passed hard limit ends the search.
- **Its own branch**, not a further commit of #603. It changes no limit, and develop has the same answer.
- **The criteria were committed before the change and before the held out positions were used.** The figures that chose the candidate are exploratory.

**Broke / Fixed:** the answer in generation order, given also while the table held a root move and while the ordered move was being searched.

**Measurements:** all four criteria met. No clock change. The 31 bench positions at depth 13 give identical lines with both evaluators (4,598,870 and 4,210,493 nodes). Poll cut sweep: 57,592 cuts with a scored move equal the baseline, 2,367 without one equal the first searched move. On 429 positions at plies 200, 250 and 310 of a 5+0.05 match, judged at depth 9, the mean loss of an answer given at an expired limit fell from 186 to 190 cp to 51 to 107 cp over the four cells, and answers losing 300 cp or more from 18.6 to 19.8 percent to 4.4 to 11.2 percent (sign test p at most 3.4e-8; with one observation per game, 237 games, at most 9.0e-7). A separate verification run also measured a prototype on these plies of the same file, after this run and without either result informing the other, so they are no longer unseen positions. No match was run, games lost on time were not measured, #601's criteria stay unmet, and the review by Gemini Helium is pending. Details: `docs/engineering/investigations/2026-12-28-unscored-root-fallback.md`.

**Added 2026-12-28, the class and the exposure.**

**Decisions Made:**

- **The owner's decision:** a behavioural search improvement, not a correctness correction, and separate from #603.
- **A screen is not the validation of the changed answer.** At the rate of committed games, a 2,000 game screen at 5+0.05 would give 0.022 unscored answers of the changed build (95 percent upper limit 0.105), which can add at most 0.04 Elo. Whether the screen of the testing policy is run for harm elsewhere is the owner's decision.
- **Proposed, not registered:** a test on 1,400 positions from games no earlier test of this change used, with the answers of both jars through `go nodes` and a judge other than Vex. It replaces no match that the testing policy requires.

**Measurements:** in 199 committed PGN files, 61,435 games, builds with develop's limits gave 1 unscored answer in 5,140,569 moves with a choice at 5+0.05 (the first network search of a fresh process) and none in 143,405 moves at the other controls with an increment. The 2,000 games the D4 positions come from have none in 239,107. No game on a sudden death clock without an increment has been committed. No game of the builds counted was lost on time, so no late move is missing from the count. The first root move needs a median of 4 to 6 clock polls and at most 157 on the positions tried (cold table), so at an assumed 50 polls per ms or more, and without a pause, only a hard limit of 1 to 4 ms, about 40 ms of clock or less, leaves it unscored. No game was played and nothing was timed for this.

**Added 2026-12-28, the position study is registered and not run.**

**Built:** the preregistration, the sample and the scripts of the authorized position study: 1,400 positions from 1,400 games and openings of 15 match records at 5+0.05, at moves with less than 400 ms. No position of `lab/g1/match.pgn` and no position that a study file, test or tool of the repository writes down is among them. Both jars answer them through `go nodes` two plies earlier and then `go nodes 1`, and Stockfish 17.1 at 1,000,000 nodes a move scores every distinct answer.

**Decisions Made:**

- **The primary figure is the paired difference of the two moves' scores**, with a one sided 95 percent lower bound above zero in all four cells and no larger share of answers that lose 300 cp or more. A failure draws no second sample.
- **Positions, not only games, are excluded**, so that a position of an earlier test cannot come back through an opening or a repeated line.
- **The judge's budget was chosen on positions of D4**, which were examined before.
- **The result is not a match.** It gives no Elo and no frequency, and does not satisfy the testing policy.

**Broke / Fixed:** nothing in the engine.

**Measurements:** none of the study. Script checks and the budget pilot ran on D4 positions only. Details: `docs/engineering/investigations/2026-12-28-unscored-root-fallback-study.md`.

**Added 2026-12-28, the registered sample was redrawn before any run.**

**Built:** `study.py examined`, which lists every position that the repository's study files, tests and tools write down and that the draw could take, on every branch and tag. The sample was drawn again with it.

**Decisions Made:** every file that is not a PGN game record counts, including the PGN diagnostics of two SPRTs, so that no file has to be judged one by one. Game records themselves do not count, apart from `lab/g1/match.pgn`: every sampled position comes from one.

**Broke / Fixed:** the first registered sample (commit `7730c0e3`, never published) claimed to hold no position examined before, and that was false. It excluded only this record, the clock study and uncommitted work. A review found positions of earlier studies in it before anything ran. 94 of its 1,400 positions are excluded by the complete rule.

**Measurements:** none of the study. No build answered and no judge scored a position of either draw.

**Added 2026-12-28, the position study ran and passed its frozen rule.**

**Built:** the result document, and beside the frozen files the rows of the run, its output and manifest, their checksums and `recompute.py`, which rebuilds `result.txt` from the rows with the frozen `study.py`. No frozen file changed and nothing in the engine changed.

**Decisions Made:**

- **The rows are kept, not only the output**, as one compressed archive, so that every figure can be recomputed without a jar or the judge. One line of the run manifest was removed, the JVM's message about `JAVA_TOOL_OPTIONS` with system paths and proxy settings, and the last line of the run log, which named the output directory.
- **The verdict is stated with what it does not cover.** It gives no Elo and no frequency, says nothing about time losses, does not satisfy the testing policy and was not measured on develop `fc9ab02f`. The owner decided its class on 2026-12-28, a behavioural search improvement and not a correctness correction. Which match it gets is still the owner's decision.
- **The first registered sample stays on record** as replaced before any run.

**Broke / Fixed:** nothing.

**Measurements:** the study ran once, on the container, on 1,400 positions from 1,400 games, with Stockfish 17.1 at 1,000,000 nodes a move. PASS in 4 of 4 cells (two evaluators, 2,000 and 50,000 nodes for the earlier search). Mean paired difference 109.96 to 157.67 cp, one sided 95 percent lower bounds 93.69 to 141.73 cp. Answers losing 300 cp or more: 25.00 percent for develop and 5.36 to 11.57 percent for the change. The change's move scores worse than develop's in 182 to 224 positions of a cell, 300 cp or more worse in 37 to 72 (2.64 to 5.14 percent). Severe improvements: 261 to 311. At 4,000,000 nodes 28 of 37, 34 of 45, 55 of 66 and 57 of 72 severe regressions stay severe. Where the table held no root move (219 to 526 positions) the mean is 34.38 to 58.07 cp, with lower bounds 5.59 to 32.90. No `go nodes 1` search printed a score, no answer was illegal, and 0 of 11,200 probe rows differ. Details: `docs/engineering/investigations/2026-12-28-unscored-root-fallback-study-result.md`.

**Added 2026-12-28, corrections to the record of the position study after review.**

**Built:** corrections in the result document. No frozen file, figure of `result.txt` or verdict changed, and nothing in the engine.

**Decisions Made:** the preregistration stays as frozen, with its two outdated or inexact sentences, and the result document says what holds instead. The count of severe regressions by table group is added there, marked as made after the run.

**Broke / Fixed:**

- The entries above and the preregistration call the first registered sample's commit `7730c0e3` "never published". It is the parent of the frozen commit `374ae5ac` and was pushed with it at 10:47:25 UTC, 8 seconds before the run's recorded start.
- "0 of 11,200 probe rows differ" covers the answer and the earlier search's move, with a forced move counted as no search. It does not cover the depth of the earlier search, which differs by one ply in 3,574 rows.
- The preregistration's run command asks for the commit that added it. The run named `374ae5ac`, which revised the frozen files, not `7730c0e3`, which added them.
- "Less than 400 ms" in these entries means the clock rebuilt from the printed move times, which is approximate.

**Measurements:** none new from an engine or a judge. Counted from the stored rows after the run: severe regressions are 4.6 to 9.0 percent of the positions where the table held no root move, against 2.2 to 3.5 percent of the others, over the four cells. 1,052 of 5,863 judge scores come from a line printed before 900,000 nodes, 761 of them below depth 245.

**Added 2026-12-28, integrated with develop `7b347c2b`, checked again, and the screen is registered.**

**Built:** a merge of develop with #602, #604, #605, #606, #610, #597, #613, #600 and #611. The change is the same by `git patch-id`. The registration of the screen, its start and verdict scripts and the outputs of the repeated checks are in the record and its data folder. No game was played.

**Decisions Made:**

- **The owner's decision:** a bounded screen of 2,000 games and no SPRT for a gain. The launch needs a separate word.
- **The policy's own pass rule**, 1.645 standard errors of the run from the opening pairs, and no fixed threshold as in the registration of #609.
- **Harm done by the change must not end as a void run.** A crash, a stall, an illegal move or more than 5 games lost on time by the changed build hold the change for an explanation, before the void rule is looked at. The independent review (Gemini Helium, high effort, nothing blocking) found two ways around that in the first verdict script, and both are closed.
- **Empyrean I on both sides, and Classical is not screened.** Its slower searches are the likelier ones to be cut before a root move is scored.
- **The screen is not evidence about the changed answer.** About 0.02 such answers are expected in 2,000 games. `exposure_count.py` counts them afterwards.

**Broke / Fixed:** nothing in the engine.

**Measurements:** 71 of 71 positions identical to develop with both evaluators. Interruption sweep met: 59,966 cuts, 57,581 with a scored root move as on develop, 2,369 without one answered by the first root move develop searches, 1,415 of them another answer than develop's. Tactical screen of #613: exit status 0 and 2,140 equal rows. Native time to depth over develop: 1.003 with Classical and 1.005 with Empyrean I, limit 1.05.

### [2026-12-28] The tactical screen classifies the move each build selects, with proofs

**Built:** `tools/mate_moves.py` and `tools/MateProver.java`, with their controls in `tools/tests/test_mate_moves.py`, and a new "Tactical screen" section in `docs/engineering/search-development.md`.

**Decisions Made:**

- **Five categories, by the owner:** shortest mating move selected, longer forced mating move selected, winning move without a proven mate, false mate announcement, unresolved proof. The primary paired comparison is the first, with no extra moves accepted.
- **No tolerance.** A tolerance of two moves was considered after its effect on data was known, and was not adopted, by the owner's decision. Comparisons with 1 to 4 extra moves are printed as sensitivity analyses.
- **One rule for every mate report.** A report of mate in k moves claims that the mate comes within k, so a winning report is false only when the returned move does not force mate within k, a report of being mated only when some legal defence is not mated within k, and a mate that comes sooner than k makes neither of them false. Where a build reports being mated in k and the returned move is mated in fewer than k, that is listed as "mated sooner than reported" and changes no exit status, also when its proof is unresolved. An early mate alone does not make the report false, it only makes it loose, and a different depth is never a reason to reject.
- **A forced mate holds against every draw claim** (fifty-move rule, third occurrence with the game history). Vex's search scores a single repetition as a draw, and the proof does not follow it.
- **The prover uses the reference jar's move generator, never the candidate's.** python-chess checks every proof tree and decides refutations again up to 3 moves.
- **The exploration bound** (shortest distance plus 4) is set by cost, and the winning threshold of the judge is +200 centipawns, where Stockfish's win model gives more than nine wins in ten.
- **It applies from its merge on.** Registered candidates (#591, #598, #599, #602) and the successors #609 and #612 keep their rules, which the protocol links at a fixed commit. A test holds that sentence. #608 had no registration, so the new rules apply to it.
- **A false report of the candidate blocks also when develop makes the same one, by the owner.** Each is marked as new, inherited, or of unresolved origin, so that a defect of develop is not read as a regression of the candidate. Inherited means that the reference's report on the same row is false in the same direction (winning, being mated or mate 0). The mark never lifts the block.
- **The exploration bound and the +200 are operating defaults, by the owner.** They prove nothing.

**Broke / Fixed:** the first design of the tool was replaced before it was committed. A table key without the halfmove clock carried a proof from one search depth to another; a control covers it. A review then found that rows searched at different node limits were compared, that a cache kept the verdicts of an older checker, and that the rewritten protocol had dropped the 10,000,000-node re-search after a significant net loss. All three are corrected. The same review found that a returned move mated sooner than announced passed. It was first made a blocking finding and then, before publication, a listed diagnostic, because an early mate does not make the report false.

**Measurements:** develop `a417664c` against itself: no difference. With `mate_verify` off it blocks on two false announcements (`mates-670`, `src-37`). On the committed rows of the razoring ablation the primary comparison is 16 lost and 54 gained (p = 5.9e-6), and two more accepted moves give 3 and 10 (p = 0.09, from 0.0002 to 1 with the unresolved positions). All four sensitivity analyses read as undetermined there, the one with one extra move included (p from 0.00002 to 0.04). Record: `docs/engineering/investigations/2026-12-28-verified-mating-moves.md`.

### [2026-12-29] One unit for comparing node counts between engines

**Built:** `docs/engineering/node-counting.md`, one page that says what Vex, Stockfish and chess22k count as a node, with the records in `docs/engineering/investigations/2026-12-29-node-accounting-audit-data`. `--bench-node-accounting` prints one more line, `Node-accounting-moves`, with the moves made and their ratio to the reported nodes.

**Decisions Made:**

- **Moves made is the only Vex figure set beside another engine's nodes.** Vex reports alpha-beta calls that reach move generation, Stockfish and chess22k report moves made on the board. The page states it as a rule because the explanation of 2026-12-09 sat in a phase log and the two units were mixed again afterwards.
- **No conversion factor.** The 4.39 moves per node of #473 is right for `f757868` and is 3.38 (Classical) and 3.11 (Empyrean I) on `7b347c2b`. By position it runs from 2.1 to 6.3.
- **One line and no new tool.** The counters already existed, but a reader had to know which four of them to add. A line per position was tried for the spread, and it stays in the data folder as a patch.
- **`info nodes` keeps its meaning.** Changing it would break every recorded node count and signature for a gain in presentation only.
- **The older documents stay as they are.** The page lists the ones that rest on 4.39 or mix the units.

**Broke / Fixed:** nothing in the engine. Found on the way and recorded on the page: the last `info` line of a search that is cut off can leave out the nodes of the unfinished iteration (72,039 printed, 84,616 counted).

**Measurements:** 31 bench positions, depth 13, `7b347c2b`: 13,914,028 moves for 4,119,334 nodes with Classical, 12,458,537 for 4,010,286 with Empyrean I. The bench node lines are unchanged by the new line. Counts only, no speed was measured.

### [2026-12-28] The table move ordering test counts quiescence nodes (#533)

**Built:** one assertion of `MateTtRepetitionRegressionTest` now compares interior plus quiescence nodes where it compared interior nodes alone. No engine code changed.

**Decisions Made:**

- **The sum of both node counts is the measure.** The property is that a table move still orders first when its mate score may not cut. What that saves depends on the window. In this test on develop beta is open and nothing cuts off, so every move is searched in both orders, and the mating move searched first saves its own second search with the full window, one interior node. Where a bound lets the mate cut off, as with the mate distance bounds, it saves the moves ordered before it, and their nodes are interior or quiescence by the depth they have left.
- **On its own branch.** The mate distance candidate (#598) makes the interior counts of the two orders equal, and the search protocol has an expectation that is not a tree shape pin examined apart from the candidate that exposed it.

**Broke / Fixed:** nothing on develop. The old comparison passed there.

**Measurements:** on `a417664c`, table move that mates against one that does not: 2 and 3 interior nodes, 20 quiescence nodes each, so 22 against 23. With a mutant that drops the table move when the stored score is in the mate range the counts are equal, 3 and 3 interior, 26 and 26 in total, and both forms of the assertion fail. On develop `fc9ab02f` with continuation history the clean and the mutant counts are the same as these.

**Limits:** the margin is one node. The sum can hide a loss of interior nodes when the quiescence nodes fall by more. An independent review (Gemini Helium, high effort) found nothing blocking. It found that the first explanation of the saving did not hold for this test, which is corrected here and in the test, and the failure message now gives both counts.

### [2026-12-28] go searchmoves no longer takes a book move

**Built:** `UciApplication` reads the `searchmoves` list before the opening book and leaves the book out when the list is not empty.

**Decisions Made:**

- **A restricted go searches, even when the book move is in the list.** Filtering the book's answer by the list would need a rule for which of the listed book moves to take.
- **A list with no legal move counts as empty**, as the search already treats it, so the book still answers.

**Broke / Fixed:** with `OwnBook` on, `position startpos` and `go depth 6 searchmoves a2a3` answered `bestmove e2e4`. The new test in `UciApplicationIntegrationTest`, which asks for depth 2, failed with that answer before the change.

**Measurements:** none. Search and evaluation are unchanged, and no game was played.

### [2026-12-28] Eight mated nodes are asked for a real mate and not for one bound (PR #605)

**Built:** `UnprovenMateScoreTest.trueMatesInAMatedWindowKeepTheirScore` compares 42 of its 50 nodes with the recorded score, as before. For the other 8 it asks for a score below alpha and lets the legal move solver of the class confirm the mate. No engine code changed.

**Decisions Made:**

- **The assertion mixed a correctness property with one search result.** A correction of #495 has to find the true mate and must not claim a mate that does not exist. That stays. In 8 nodes the recorded score claims a longer mate than the shortest, so it depended on which mating reply was tried first.
- **The 42 nodes keep the exact comparison**, although order can still reach some of them (see Measurements). In the internal check they were the only part of the class that noticed a mate 2 plies too long below alpha from a node that had searched its skipped moves. The same fault at every node is also noticed by `withTheVerificationOffEveryRecordedFalseClaimComesBack`.
- **The candidate of #599 stays stopped by its preregistered rule.** This change was judged against the history of the test and not to let that candidate pass.

**Broke / Fixed:** the record of 2026-12-25 said that all 50 nodes return their exact score. It is corrected there.

**Review:** Gemini Helium at high effort, read only, on the branch with develop `fc9ab02f`. Nothing blocking. A solver of its own gave the same split of 42 and 8. Taken in: the test now also pins the total of 50 nodes, so a new row cannot enter the looser side unnoticed, and the accepted range is stated in full below.

**Measurements:** an internal check separate from the author's, on develop `a417664c`. Repeated on `fc9ab02f`: 25 of 25 tests pass with 42 exact nodes, and alpha handed back, a mate claimed 8 plies too short and no mate claimed each fail the test, on all 50 nodes and on the 8 alone. A search that returns a mate 2 plies too short from every mated window fails 9 tests.

- A solver written with python-chess, which shares no code with Vex, gives the same split of 42 and 8.
- For each of the 8 nodes the accepted scores are the range from the shortest mate to one below alpha. A mate claimed shorter than the shortest, a score that is no mate and alpha itself are refused. What the old assertion caught and the new one lets through on these 8: any mated score in that range, so a distance that is longer than the recorded one or has an odd number of plies, and a mate 2 plies too short that is still true. None of them is a false claim.
- Twelve wrong searches were tried. Each one that the old assertion catches is caught by the new one. These searches are not committed. Neither assertion notices the mate verification switched off, and other tests of the class do.
- The class has 25 tests on this baseline and passes with develop's search and with the search of #599 ported onto it. The figure of 22 in the commit message belongs to the older base of #599.
- Limit: 6 of the 42 nodes (numbers 1, 16, 20, 30, 31 and 38 of the list, counted from 0) return a longer true mate under some legal order of moves or some table move. A later change of move order can fail this test again without a false claim. The orders were sampled, so there may be more such nodes.

### [2026-12-28] Info time no longer restarts at ponderhit

**Built:** `TimeManager.searchedMs()`, the time since the clock origin of the search, and the info lines report it. `ponderhit` does not move that origin once the search has started. A hit that arrives before the worker starts the search is the origin itself, and no info line has been printed by then.

**Decisions Made:** The budget still runs from receipt of `ponderhit`, so `elapsedMs()`, the soft and hard limits and the `TIMEDIAG` line are unchanged. Only the reported time needs a second origin, because the node count it is divided into starts at `go ponder`. Without ponder both origins are the same value, the request origin of #424 included, so those searches print the same time as before.

**Broke / Fixed:** After `ponderhit` the `time` field started again at zero while `nodes` kept counting from `go ponder`, so `nps` was far too high and time ran backwards within one search.

**Measurements:** `go ponder wtime 60000 btime 60000` from the start position with `ponderhit` after 4 s, on a shared Linux host, so the rates are not comparable between runs. Develop `7b347c2b` printed `time 1983 nps 552374` for depth 16, less than the `time 3291` of depth 15. The fixed build printed `time 5826 nps 188012`, with the same node counts at every depth shown. The new test fails on develop with info times of 5021, 1, 23 and 68 ms over four depths.

### [2026-12-28] Continuation history takes develop with late quiet pruning, one stop condition is met (PR #602)

**Built:** develop `a417664c` merged into `feat/continuation-history-22735a51` (`741f1e60`). The rule, its constants and its table are unchanged. The frozen branch, its jars and its void match are untouched.

**Decisions Made:**

- **This build replaces the one of `4da982fe` as the candidate**, and its proposed registration replaces the one above. The seed 20261245 was never played and is retired with it.
- **All checks were repeated and none carried over**, because late quiet pruning reads the index of a move and continuation history changes it. The order of the quiets now decides which ones are skipped.
- **The stop rule stands as written.** Two known mates in 3 whose mating move develop plays are not played by the candidate at 10,000,000 calls, which is condition 3. The causes were looked for and are on record: neither build finds either mate in 3 at that budget, one case is an error of the judge, and one is a real difference in a longer mate. Whether the match goes ahead is the owner's decision.

**Broke / Fixed:** pins of the shape of the tree are recaptured with their reasons: against develop five node counts with two scores and the depth 8 moves of P7 and E5, against `4da982fe` three node counts with three scores and one move, and the depth 8 moves of P7 and E1. The message of `741f1e60` mixes the two baselines. Stockfish 18, the judge of the screen, crashes on a composed board with more pieces than a game can have, so the judge now starts again and asks Stockfish 16 there.

**Measurements:** key off equals develop on 71 of 71 positions with both evaluators. Mating moves played on 1,550 known mates 1,499 to 1,499 with Classical and 1,523 to 1,521 with Empyrean I, no false mate. Native time to depth 13 0.957 and 0.977. CI run 52230339800 passes. No match was played. Details and the proposed registration: `docs/engineering/investigations/2026-12-28-continuation-history-requalified.md`.

### [2026-12-28] Two gaps in draw recognition: stalemate behind the delta cut, bishops on one colour

**Built:** two corrections, one commit each. Quiescence asks for a legal move before its node-level delta cut returns the static score with 8 pieces or fewer, and returns 0 without one. `Board.isInsufficientMaterial` answers true for any number of bishops of either side on one square colour, beside the two kings.

**Decisions Made:**

- **The stalemate test sits inside the cut.** The guard further down was never reached from there. It runs only when the cut is about to fire with 8 pieces or fewer, uses the node's own move buffer and allocates nothing. The stand-pat beta cutoff keeps its pinned behaviour.
- **The dead position test is not added to quiescence.** It changes the bench tree, so it needs a match decision. A position that quiescence reaches by its own captures therefore still gets the static score.
- **Null move and razoring at a stalemated node are unchanged.** No effect at the root was found.
- **The other callers take the new answer.** Self-play adjudication, the game status of the REST service and the flags of the PGN replayer now report these positions as drawn by material, which they are. None of them depended on the old answer, and the tuner does not call it.

**Broke / Fixed:** with 7 or 8 pieces quiescence could score a stalemated side by its material: `k7/P7/1K6/8/8/8/8/4RRRR b` with the window (-101, -100) returned -2747. In `1k6/8/8/2QQ4/8/2BR4/3K4/Nq6 b` the engine missed the draw by b1e1 at depths 2 to 4 with both evaluators, and now plays it. At depth 1 it still does not, because after Kc2 the draw needs a second quiet check, which quiescence does not search. With 9 or more pieces nothing changes: both stalemate tests of quiescence stop at 8, and in a later check all of 1,800 random stalemates with 9 to 14 pieces were scored by the material, as on develop. It is rare, 3 of 10,717 games ended in one. `4k3/8/8/8/8/4B3/8/2B1K3 w` was scored as a win for White and is now 0. This was a known limit in the reliability fixes of Empyrean I.

**Measurements:** bench to depth 13 (`--bench-raw 13`) has the node count of develop in all 31 positions with both evaluators (4,119,334 Classical, 4,010,286 Empyrean I). Against python-chess on 46,080 random positions over all 256 counts of 0 to 3 knights and bishops per side, some with a pawn, rook or queen added: 0 differences, where develop missed 1,164 of the 2,081 dead positions. A second check with its own generator searched every placement of the kings and one to three bishops on one colour, 137 million positions, and found no checkmate. Times were not measured natively, and no game was played.

### [2026-12-28] Continuation history may play its gain match under an exception to condition 3 (PR #602)

**Built:** nothing. The jars, the arguments and the launch script are those of the registration.

**Decisions Made:**

- **The owner admits the build to the gain match although condition 3 of its stop rule is unmet.** `src-29-L33` is classed as a judging error, `mates-801` as a genuine tactical regression at the specified search budget. The results over all mates, the absence of correctness defects, the native timing and the independent review are the reasons.
- **The criterion, the results and the verdict stay.** The qualification is not a full pass and is not cited as one. The exception covers this build and this match, not a merge.
- **The registered match is authorized**, SPRT [0, 10] with Empyrean I, seed 20261246, at most 8,000 games. It starts after the owner has confirmed that the machine is free. The host rules are unchanged.

**Broke / Fixed:** nothing.

**Measurements:** none. No game was played.

### [2026-12-29] Quiescence applies the fifty-move rule (#495), native gate and review pending

**Built:** a test of the halfmove clock at every quiescence node below the entry node. New `QuiescenceFiftyMoveTest`. The record is `docs/engineering/investigations/2026-12-29-quiescence-fifty-move.md`, with data and scripts.

**Decisions Made:**

- **The test stands before the repetition test and every move**, in the order `alphaBeta` uses. A node at clock 100 without a legal move keeps its mate or stalemate score.
- **The table guard is not widened.** `fiftyMoveSensitive` allows for 16 check extensions, and quiescence can add at most 9 quiet evasions to them. A build with the 9 plies raised nodes to depth 8 by 24.0 and 22.6 percent at clocks 66 to 83. The old allowance covers every entry of an iteration of depth 15 or less. Beyond that it takes 8 or more extensions below one node and then a chain of cross-checks. No position for it is known, and the false mates are gone without it. The comment at the guard names the gap.
- **No new switch, option or allocation.**
- **The native time to depth gate is not measured.** It is advisory for a correctness correction and stays with the owner, as does the external review.

**Broke / Fixed:** a mate that the rule forbids, announced at clocks of 96 to 98 with the drawing check played instead of a winning move. Smallest case `8/8/8/3r2Q1/8/1K6/8/1k6 w - - 98 1`.

**Measurements:**

- Tests: 4 of the 6 new ones fail on develop. The targeted search test classes pass.
- Bench: `--bench-raw 13` node lines equal develop, 4,119,334 nodes with Classical and 4,010,286 with Empyrean I.
- Reproduction: develop answers 13 of 13 positions with a drawing move with Classical and 12 of 13 with Empyrean I, the corrected build none.
- Fuzz at clocks 94 to 99, 48,032 searches per build: 61 false mate claims on develop, none on the corrected build, none unresolved. With game history, a warm table and clocks of 70 to 99, all 519 claims in 2,508 searches of the merged build are true.
- Fixed depth 8 on 400 positions per band of clocks: identical output at 0 to 30, 40 to 65 and 66 to 83 with both evaluators. At 84 to 99 the best move differs in 5 (Classical) and 12 (Empyrean I) positions. No time was measured.

### [2026-12-28] Continuation history gains with Empyrean I (PR #602)

**Built:** nothing. The registered match was played with the registered files.

**Decisions Made:**

- **H1 is accepted: a gain is shown with Empyrean I, and not a gain of 10.** The estimate comes from a test that stopped early and is likely too high.
- **The exception and the verdict of the qualification stay as recorded.** A won match does not turn the unmet condition into a met one.
- **No merge follows from this.** The check with Classical at [-10, 0] comes first, with its own seed, registration and approval.

**Broke / Fixed:** the start check refused the first attempt, because another process had used 1.47 s of processor time in 60 s (limit 1.0). No game was started. The second attempt was approved separately and passed the same check after two idle minutes. The optional PGN analysis of the launcher failed after the match for want of a module in the match folder, which touches neither the score nor the verdict.

**Measurements:** 1,149 games, 346 wins, 274 losses, 529 draws, log likelihood ratio 2.97, +21.8 Elo (7.1 to 36.6). None of 85 host samples was disturbed, no loss on time, validator `COMPLETE_BOUNDARY`. Details: `docs/engineering/investigations/2026-12-28-continuation-history-requalified.md`.

### [2026-12-28] Check of continuation history with Classical registered (PR #602)

**Built:** the arguments and the launch script of the check, in the folder of the gain match. Nothing was played.

**Decisions Made:**

- **The owner accepts the gain result with Empyrean I and authorizes the check with Classical**, SPRT [-10, 0], seed 20261247, at most 8,000 games, with the same two jars. Only the evaluator options, the bounds, the output path and the seed differ from the gain match.
- **The start is tried once**, after the other session is quiet, two further minutes have passed and the owner has confirmed that the machine is free. The host rules are unchanged.
- **A pass does not merge the build.** The exception stays an exception, `mates-801` stays an unresolved tactical regression, and develop takes no engine change until the decision.
- **The failed analysis after the gain match is recorded and not repaired in the match folder.** It is optional and separate from the verdict, and the valid match is not repeated.

**Broke / Fixed:** nothing.

**Measurements:** none.

### [2026-12-28] The root tablebase answer gives way to the search in four cases (#524)

**Built:** four corrections to the root probe that `SyzygyOnline=true` uses. An online answer with no category is invalid. The online cache key includes the halfmove clock. A `go mate` search makes no root probe. A won root whose table move would complete a repetition is searched.

**Decisions Made:**

- **A repetition means what `Board.isRepetitionDraw` means.** One ply from the root, that rule only finds positions from before the root and needs two of them, so it is a third occurrence. A second occurrence is not a draw yet and keeps the table move.
- **Only a win falls back to the search.** With a lost or drawn root the repetition is welcome, so the table move stands.
- **The table move is kept for a search that completes no depth.** The probe can use up the clock. The first form of this change then played a move nobody had searched, and an independent check found three positions where that loses a game develop draws. The repetition draws at worst, so it is played there.
- **Left open:** a reply by the opponent that completes a threefold after the table move. The fallback search also has no table result per move, so it can itself choose a move that does not keep the win. The HTTP timeout against the clock, MultiPV presentation, a different root design and `SyzygyPath` are unchanged.

**Broke / Fixed:** the comment on the cache key said the halfmove clock does not affect tablebase results. It does affect the category the server returns.

**Measurements:** bench, 31 positions at depth 13 with the default options, against develop 7b347c2b: every per-position node count and both totals are identical (Classical 4,119,334, NNUE 4,010,286), and again after the merge of develop da1ae749. Against a local stand-in for the server with a delay of 0.4 s, the three positions are drawn at `movetime 100` and at 3 s on the clock, and won at 60 s, where develop repeats at all three. The live server was not used. No strength test.

### [2026-12-28] Continuation history passes its check with Classical (PR #602)

**Built:** nothing. The registered check was played with the registered files, at its single start attempt.

**Decisions Made:**

- **H1 is accepted: a loss of 10 Elo with Classical is rejected.** The interval lies above 0, but the test was not registered as a gain test, and a run of 411 games that stops at its bound overstates the size.
- **The size was checked for a cause other than strength**, because it is larger than expected of a change to the move order. The archive shows none: an even lead over the match, no repeated games, equal time and options.
- **No merge follows by itself.** The exception, the verdict of the qualification and the unresolved regression `mates-801` stay as recorded, and the acceptance is the owner's decision.

**Broke / Fixed:** nothing. The optional analysis after the match failed as expected.

**Measurements:** 411 games, 161 wins, 102 losses, 148 draws, log likelihood ratio 2.96, +50.2 Elo (23.5 to 77.6). 1 of 32 host samples was disturbed (3.1 percent, limit 5), no loss on time, validator `COMPLETE_BOUNDARY`. Details: `docs/engineering/investigations/2026-12-28-continuation-history-requalified.md`.

### [2026-12-28] Continuation history accepted for develop, with one known tactical regression (PR #602)

**Built:** continuation history for the order of quiet moves, key `cont_hist`, goes into develop as it was played (engine code of `741f1e60`).

**Decisions Made:**

- **The owner accepts the build and accepts `mates-801` as a known tactical regression, by explicit exception.** It stays unresolved.
- **The qualification stays failed under condition 3.** Two won matches and two exceptions do not make it a pass, and it is not cited as one.
- **A gain is claimed with Empyrean I only.** The match with Classical was a check against a loss of 10 Elo. Its +50.2 is not an established gain. Both tests stopped at their upper bound, so both sizes are likely overstated.
- **The void run, the refused start and the frozen branch are kept** beside the two valid matches.

**Broke / Fixed:** nothing.

**Measurements:** none new. The two matches are in the entries above.

### [2026-12-29] Search correctness audit: seven defects, five corrected, one correction not recommended (#495, #533)

**Built:** an audit of develop `7b347c2b` for defects left after #584, #588 and #602, in mate scores and the table, draws, interrupted searches and pruning. The record is `docs/engineering/investigations/2026-12-29-search-correctness-audit.md`. Each correction is a draft pull request of its own: #615, #616, #617, #618.

**Decisions Made:**

- **The queen value of delta pruning stays at 900.** The bound is wrong for Classical, which values a queen at 1,200, and a corrected build was tested. At equal nodes Stockfish prefers develop's moves (171 to 129 of 505 changed ones in two sets) and the tree grows by 9.1 percent at depth 13. A changed margin would need its own match, and nothing here speaks for one. The patch and the counts are kept with `docs/engineering/investigations/2026-12-29-delta-pruning-queen-value.md`.
- **The dead position in quiescence is left.** The correction is one line and changes the tree in 3 of 31 bench positions. It can go along with a change to quiescence that is tested anyway.
- **`go depth N` with a clock is left to the owner.** It ignores N, which was on record before.

**Broke / Fixed:** nothing in this change, which is documentation.

**Measurements:** 92,000 searches with every mate score checked under the fifty-move rule, 23 false ones, all from the fifty-move gap that #618 closes. 234,556 interrupted searches and 280,337 draw queries without a finding.

### [2026-12-29] The root fallback passes its screen and goes into develop (PR #608, #601)

**Built:** nothing new. The registered screen of 2,000 games was played with the change as registered on 2026-12-28.

**Decisions Made:**

- **Merged under the owner's conditional approval of 2026-12-29:** each of #608, #609 and #612 goes into develop when its own acceptance requirements are met.
- **PASS means that no large regression was detected.** It is reported neither as neutrality nor as a gain.
- **The evidence for the changed answer stays the position study.** The match never reached it, as the exposure count had predicted.

**Broke / Fixed:** nothing.

**Measurements:** 560 wins, 535 losses, 905 draws, +4.3 Elo, standard error 5.6 from 1,000 pairs, threshold -9.1. 0 of 148 host samples disturbed, no loss on time, no fault. A second count of the PGN with separate code agrees. 241,308 moves, 1,171 unscored and forced, none unscored with a choice. Details: `docs/engineering/investigations/2026-12-28-unscored-root-fallback.md`.

### [2026-12-29] Endgame errors in the committed games, counted with exact tables (#524)

**Built:** a replay of all 42,123 distinct committed games against Syzygy tables of up to 5 men, and searches of the errors with current develop at 200,000, 2 million and 6 million nodes. The record is `docs/engineering/investigations/2026-12-29-endgame-error-census.md`.

**Decisions Made:**

- **No evaluation term and no training goal is proposed.** Play with 5 men or fewer changed the result in 0.97 percent of the games, so a match could not see such a gain.
- **The label "limited by the evaluation" was withdrawn.** It rested on a correlation per kind of ending, and the independent check showed that this does not predict which evaluator holds a position.
- **A term for the right corner in bishop and knight against king was tried and dropped.** It mates in 2 of 25 positions against 0 of 25. No second form was tried.
- **Local tables are judged by correct play, not by Elo.** Probed at the root with distances, 4 men reach 11 percent of the errors and 5 men all of them.

**Broke / Fixed:** nothing in the engine. A resignation limit decided by one side awarded 165 drawn endings as wins, 77 of them rook and bishop against rook.

**Measurements:** 214,416 of 215,009 moves with 5 men or fewer checked, 1,653 errors in 642 games, 818 of them in rook and pawn against rook. Of the 1,182 errors by Classical that were searched again, develop repeats 65 percent at 200,000 nodes and 42 percent at 2 million. No game was played.

### [2026-12-29] The fail high answer on develop with continuation history and the root fallback, screen registered again (PR #609, #356)

**Built:** develop `ea35fde3` merged into the branch, without a conflict in an engine file. Ten recorded test cuts were replaced and one assertion was added. The screen of 2,000 games is registered again for the two new jars.

**Decisions Made:**

- **The rule and its registered terms are unchanged:** threshold -9.2, seed 20261241, 2,000 games, both sides judge a resignation.
- **The new cuts were chosen with the root logger on develop, which does not have the rule,** so the choice does not use the code under test.
- **Every study cut now has to fall in a later pass of its depth.** One old cut had stopped showing its case and its test still passed.
- **A crash, stall or illegal move, or more than 5 games lost on time by the changed build, hold the change** and cannot end as a void run, as in the screen of #608.

**Broke / Fixed:** 12 tests failed after the merge, because continuation history searches another tree. A first replacement at 1,175 nodes failed two timed tests in CI: after 1,024 polls a timed search reads its clock only once in 1,024. A cut at 840 nodes replaced it.

**Measurements:** fixed depth and known mates equal develop with both evaluators. 144 of 1,858 replayed cuts change, all predicted by the logger. Eight of eight planted faults are caught. Native time to depth over develop 0.998 (Classical) and 0.996 (Empyrean I). Details: `docs/engineering/investigations/2026-12-26-answer-after-a-fail-high.md`.

### [2026-12-29] The fail high answer passes its screen and goes into develop (PR #609, #356)

**Built:** nothing new. The registered screen of 2,000 games was played.

**Decisions Made:**

- **Merged under the owner's conditional approval of 2026-12-29.**
- **PASS means that no large regression was detected.** It is reported neither as neutrality nor as a gain. The case for the rule is the offline study.

**Broke / Fixed:** nothing.

**Measurements:** 622 wins, 529 losses, 849 draws, +16.2 Elo, standard error 5.8 from 1,000 pairs, fixed threshold -9.2. 0 of 146 host samples disturbed, 0 losses on time by the changed build and 0 by develop, no fault. A second count of the PGN with separate code agrees. Details: `docs/engineering/investigations/2026-12-26-answer-after-a-fail-high.md`.

### [2026-12-29] The qualification cycle of #608, #609 and #612 is closed

**Built:** `tools/ci_gate.py`, which refuses a match launch until every check on the commits of both builds has completed and passed. The testing policy asks for it as item 8 of its launch list.

**Decisions Made:**

- **#608 and #609 are accepted integrations** (owner). Both passed a bounded screen. Neither shows a gain.
- **#612 is rejected and archived** under the tag `archive/mate-distance-bounds-612` with its implementation, records and measurements, and the pull request is closed without its engine changes. H0 was accepted at [0, 10] with Empyrean I. The candidate is not tuned further.
- **Tactical improvement and competitive acceptance stay apart.** The candidate finds more known mates and loses none. That, and the exception to its clause on longer mates, only led to the match.
- **The low free memory during the matches breached no requirement.** The 8,192 MiB of the host gate are a condition for the start (`CLAUDE.md`, the WSL qualification of 2026-11-24, the match record of 2026-12-22). No document sets a limit during play, and the registrations of the three matches ask only for a start check and a record. One earlier match, the time odds match of 2026-12-15, registered a floor of its own at 2,048 MiB. The three matches stay valid, and the search shows no effect (below).

**Broke / Fixed:** the screen of #609 was started at 4:11 AM IST on 2026-12-29 while the CI of its last commit `9930ed36` was still running. That commit changed one test and documents, the jar of the match was built from sources that had passed CI, and the run passed during the match. So the result stands, and the order was still wrong. The gate above would have refused the start.

**Measurements:** least free host memory 5,565 MiB (#608), 3,451 (#609) and 3,255 (#612). It was no short dip: 145 of 146 samples of #609 and 480 of 484 of #612 were below 8,192 MiB, with medians of 3,513 and 3,890. WSL swapped nothing, no game was lost on time and nothing failed. Paging on the Windows side was not measured. The search did not slow down either: over the ten tenths of the match of #612, in the order of play, the mean depth was 11.99 to 12.10, the mean move time 0.117 to 0.120 s and the longest move 0.33 s. The other two matches look the same (longest moves 0.43 and 0.30 s).

### [2026-12-29] One candidate for the draw rules in quiescence, screen registered (#617, #618, #495)

**Built:** `fix/draw-rules-in-quiescence`, #617 and #618 on develop `a13cfa2e`. No new engine code.

**Decisions Made:**

- **One candidate and one screen for three corrections.** They touch the same lines and are too rare to be told apart: about one other move in 6 to 20 games.
- **Kind 2, 1,000 games, Classical.** It is not kind 1, because other moves are played. The policy's default size applies: neither root nor time is touched, and there is no cost. That the fifty-move rule acts late in a game is not read as scaling with its length. The owner can ask for 2,000.
- **The match asks GitHub first.** `run_match.sh` calls `tools/ci_gate.py` before it reserves the host. It refused as intended while a check of develop was still running.

**Broke / Fixed:** nothing in the engine. The record of the fifty-move correction called a ten-man position a seven-man one and described the reach of the table guard wrongly for deep iterations.

**Measurements:** 0 false mate claims in 60,000 searches near the limit, where develop makes 12. 3,000,000 placements of minor pieces and 300,000 positions at clock 100 without an error. Main search nodes equal develop's, native time to depth 0.998 (Classical) and 1.010 (Empyrean I). No match was played. Details: `docs/engineering/investigations/2026-12-29-draw-rules-candidate.md`.

### [2026-12-29] The draw rules in quiescence pass their screen and go into develop (PR #625)

**Built:** nothing new. The registered screen of 1,000 games was played with the jars of the registration.

**Decisions Made:**

- **Merged under the owner's conditional approval.** The corrections stand on their tests and the independent check. The screen only excludes a large loss.
- **The negative estimate is stated as it is.** -6.6 lies within one standard error of zero. No second run was made and none is planned.

**Broke / Fixed:** nothing.

**Measurements:** 326 wins, 329 draws, 345 losses, -6.6 Elo, standard error 8.8, threshold -14.5, PASS. No time loss, no fault, 0 of 74 host samples disturbed, least free host memory 6,662 MiB. Details: `docs/engineering/investigations/2026-12-29-draw-rules-candidate.md`.

### [2026-12-29] Native benchmark of develop a13cfa2e, and a host with two speeds

**Built:** a benchmark of the build with #608, #609 and #624, on native Windows with both evaluators. The record is `docs/engineering/investigations/2026-12-29-develop-benchmark.md`.

**Decisions Made:**

- **All three runs are reported, with the median and the range.** The first two were 15 percent slower than the third. The third matches the timing session of the same day, which does not make it representative.
- **Reported nodes and moves made are kept apart.** They are different units, see `docs/engineering/node-counting.md`.

**Broke / Fixed:** the host has two speeds that lie 15 percent apart, and changed between them while nothing else was busy. The cause is not known. The same jar changes with it, so absolute speeds of two sessions must not be compared. The regression gate alternates its builds and is not affected.

**Measurements:** `--bench-raw 13`, one thread, Hash 16, median and range of 21 rounds. Classical: 4,119,334 reported nodes in 9.08 s (7.84 to 9.43), 453,871 reported NPS, 13,914,028 moves made, 1,533,057 a second. Empyrean I: 4,010,286 reported nodes in 8.16 s (7.06 to 8.40), 491,456 reported NPS, 12,458,537 moves made, 1,526,781 a second.

### [2026-12-29] Two more gaps of the online tablebase answer, found by an independent check (PR #619, #524)

**Built:** two corrections on top of the four of 2026-12-28.

**Decisions Made:**

- **A first depth that is cut between two root moves no longer replaces the kept table move.** The rule that a repeating table move is played when no depth completes had a way around it: the best of the moves searched so far was taken over with its exact score. Moves not yet searched could be better.
- **The limit of 5 seconds covers the whole answer.** The timeout of the Java client ends with the response headers. A server that stalled in the middle of the body held the search for good, so no `bestmove` came, the next `go` blocked the command thread, and `quit` was not read. This is on develop as well.
- **Left open:** a request can still take up to 5 seconds, also when the move has less time, and `stop` waits for it. A search that completes a shallow depth instead of the repeating table move can give the win away, and in 2 of 360 judged positions it lost at depth 1. An answer with status 200 and an unreadable body is remembered for the session.

**Broke / Fixed:** the statement of 2026-12-28 that the table move is played when no depth completes was not true for a cut after the first root move. It is now, and a test cuts at 1 to 100 nodes.

**Measurements:** with `go nodes 3` in `8/8/p3r3/8/1k4Q1/8/7K/8 b` after `b4a5 g4g1 a5b4 g1g4 b4a5 g4g1 a5b4` the old form played h2h3 and lost a game that the table move draws. Each new test fails without its correction. The check also confirmed the four corrections of 2026-12-28, each gone at the head and present on develop, and equal output of the 31 bench positions with the option off.

### [2026-12-29] The online table request keeps to the limits of the search (PR #619)

**Built:** `SyzygyProber.probeDTZ(board, giveUp)`. The search says when to give up: at a stop, at the hard limit, and when half of the soft limit is spent. `OnlineSyzygyProber` reads that every 5 ms while it waits.

**Decisions Made:**

- **Half of the soft limit, the other half for the search.** A wait that uses the whole limit would leave a move that no depth has looked at.
- **No request when that half is below 50 ms.** An answer over the network is not to be expected in that time, and starting the first request of a process alone used up a limit of 15 ms. So moves with a soft limit below 100 ms do not use the online tables.
- **The client is built when the option is switched on.** Doing it in the first move took 105 ms of that move.
- **A request that was given up is not remembered as an outage.** Only failures of the server are, for 30 seconds as before. The price: while a server stays silent, every move with a table position waits again and loses half of its soft limit. The move is still made in time. Remembering slow answers for all positions was left out, because the option is off by default and one slow answer would switch the tables off.
- **Without a clock the limit of 5 seconds stays,** and `stop` now ends the wait. Asking in the background while the search runs was not done: it would make a search to a fixed depth depend on the network.

**Broke / Fixed:** a slow or silent server cost up to 5 seconds whatever the clock said, and `stop` waited for it. develop does this since the option exists.

**Measurements:** a silent local server and a name lookup that hangs for 8 seconds, packaged engine in a fresh process: `movetime 100` answers after 71 ms, `movetime 300` after 271 ms, a clock of 60 ms after 16 ms, each with a completed depth. Without the change the tests of these cases are red with 5.0 seconds each. A focused review by Gemini Helium (high effort) found nothing blocking and calls the earlier finding resolved. Its points on the tests and on an interrupted wait are taken over. With the option off nothing is called.

### [2026-12-29] The first stage of local Syzygy tables: the decoder and the root (#524)

**Built:** `feat/local-syzygy-root`, the proof of concept without its probing inside the search. `Searcher` keeps `rankRootMoves` and the list of allowed root moves, and nothing else changed there. Seven tests that were only about probing below the root are out, six for the root alone are in.

**Decisions Made:**

- **Two stages** (owner). The root part is exact, can be checked against other programs and does nothing with the option empty. Probing inside the search changes the tree and needs its own evidence. It stays on `feat/local-syzygy-probing`.
- **`rankRootMoves` answers yes or no.** Its finer answer only told the search whether to probe below the root.
- **No match for stage 1.** With the option empty it is tree preserving. With tables it only drops moves that the tables show to be worse, and no match sets the option. No strength is claimed.
- **The score shown stays the one of the search.** Putting a table score there would need the ranges of stage 2.

**Broke / Fixed:** after a repetition the only move left could be a win that lets the opponent complete a threefold, as in Fathom and Stockfish. Two real rook endings of the census showed it. Such a move now ranks just above the draws. And a table file cut short while the engine had it open ended the search thread with an `InternalError`, and every later `go` answered with the first legal move. The probe fails now.

**Measurements:** engine-core 1,228 and engine-uci 232 tests. The packaged engine agrees with Fathom on 5.1 million positions and about 5 million root rankings, among them 885,188 random positions of 40 official files of 3 to 5 men. With these files all 1,010 positions of the endgame census keep their result on Windows and on Linux with both evaluators, and the recorded answers are the same on both. Native Windows: ranking a root takes 40 microseconds in the median, opening the files 11.6 ms, resident memory grows by 11 to 17 MiB, and an ordinary search visits the same nodes. Time to depth with the option empty 0.986 (Classical) and 1.011 (Empyrean I). No match was played.

### [2026-12-29] Repository cleanup: branches and worktrees, with archive tags

**Built:** an audit of all branches and worktrees, 60 new archive tags on GitHub, and the deletion of what they or develop preserve. Branches went from 78 to 10 locally and from 68 to 10 on GitHub, worktrees from 39 to 3.

**Decisions Made:**

- **A tag holds what a branch held.** Every deleted tip that is not in develop's history has an annotated tag `archive/...` on GitHub that peels to it, or to a commit that contains it. The temporary branches `lab/<name>` are the tags `archive/lab-<name>`. Records that name a lab branch mean this tag. The two handoffs of the cloud sessions are `archive/cloud-handoff-20261228` and `archive/cloud-handoff-20261229`.
- **Kept:** the branches of the open pull requests, `fix/unscored-root-fallback`, because `study.py` of its record checks a commit against the branch by name and is itself checksummed, and one local research branch whose files name local folders and which is therefore not published.
- **Seven commits that records cite were on no branch or tag.** They are now `archive/cited/<commit>`.

**Broke / Fixed:** a link in `phase-21.md` to a branch that was gone, two links in the texts of #602 and #612, and four records that named a branch as the place of a commit. The records of the search audit said that 31 raw logs were missing. They were recovered, match their hashes and confirm the numbers.

**Measurements:** all 832 commits that the records cite stay reachable. A backup with all refs was restored in a scratch folder before the first deletion, and the 40 recovered logs were checked from it.

### [2026-12-29] The Tomcat advisory on the default branch is the one fixed by #604

**Built:** nothing.

**Decisions Made:** no second update. The open critical alert is GHSA-hjgg-fgrg-v37h, Tomcat 10.1.20 to 10.1.61. The alerts read the default branch, `master`, which still has 10.1.59. develop has 10.1.62 since #604. The alert closes with the next promotion. #604 records why the engine is not affected.

**Broke / Fixed:** nothing.

**Measurements:** none.

### [2026-12-29] Inactive candidates settled, and two mistakes of the cleanup repaired

**Built:** nothing in the engine. #587, #593, #599 and #628 are closed and their branches are archive tags. The ledger in `docs/engineering/search-development.md` has rows for the three search candidates.

**Decisions Made:**

- **#587 stays rejected.** It fails ply 109 of `MateTtRepetitionRegressionTest`, and nothing merged since is evidence for it.
- **#593 is closed.** Its record promised a second look after #588. The only later evidence is the study of 2026-12-28, which finds the slowdown on the failing mate over 25 move orders.
- **#599 is deferred and not rejected.** The expectation that stopped it was changed by #605. What is left is a rule that acts in 0.3 to 0.4 percent of entries, a mate screen without a significant difference, and a gain test nobody approved. A return needs a new registration.
- **#628, a reserve of 200 ms for a clock without increment, failed criterion 3 of #601:** one of 24 games at 10+0 without lag still ran out of time (Classical, move 193). No larger value is chosen from the same sample. Record and data are in the tag `archive/clock-reserve-628`. #601 stays open with its criteria.
- **The study script of the root fallback keeps its text.** It asks for the branch `fix/unscored-root-fallback` by name and is part of a frozen set. Its result document says how the tag `archive/unscored-root-fallback-608` is fetched under that name, so the branch is not needed.

**Broke / Fixed:**

- The reference corrections of #629 changed one line of the frozen registration `2026-12-28-unscored-root-fallback-study.md`. Its hash is in the `SHA256SUMS` of the study, so `study.py` refused to run on develop. The line is restored and the new places are in the result document. No other file changed by #629 has its hash recorded elsewhere, apart from the regenerated `SHA256SUMS` of its own folder.
- The deletion of `fix/syzygy-root-answers` closed #621, which was stacked on it. The base was restored from its tag, #621 was reopened and moved to develop, and the base was deleted again. Before a branch is deleted, open pull requests are checked for it as head and as base.

**Measurements:** the checks of hashes and of the published commit in `study.py` refuse without the fetched name and pass with it, tried in a separate clone. The study was not run again.

### [2026-12-29] A clock without increment: late moves without repeated work

**Built:** a candidate for #601, not merged. The floors under the time limits follow the increment (the rule of #603). A `position` command that continues the last one plays only the new moves, and the logarithms of the reduction table are computed once. Record: `docs/engineering/investigations/2026-12-29-late-move-cost.md`.

**Decisions Made:**

- **Less work, and no other rule for time.** A late move took 3.9 to 4.2 ms, and 0.5 to 0.6 ms of it was the search. The replay of the whole game took 1.8 ms and a new searcher 0.8 to 1.1 ms.
- **No emergency answer.** Playing the first legal move would save 0.7 ms and give away 10.6 points of expected score a move with Classical and 5.7 with Empyrean I. The late moves as they are give away 2.2 and 0.3.
- **#603 and #607 are superseded** by this candidate, which contains the rule of #603. They are the tags `archive/no-increment-clock-603` and `archive/no-increment-clock-limits-607`.
- **Lag stays unsolved.** 10 ms a move cost 2 seconds in 200 moves, outside the engine. That needs a setting of the user or an increment.

**Broke / Fixed:** the first evaluation of the stamps took late stamp lines for clocks that differ. The independent review found it, and the rows are left out now. No conclusion changed.

**Measurements:** 0 of 228 games without lag ran out of time, 144 of them with openings outside the first sample, 60 beyond 150 moves. A side at move 200 of 10+0 has 245 to 377 ms left, and had 6 to 144 with the rule of #603 alone. Bench nodes equal develop's, native time to depth 0.995 (Classical) and 1.002 (Empyrean I). With lag of 10 and 20 ms 4 to 14 games in each setting are still lost. No match was played.

### [2026-12-29] #631 merged, #601 closed

**Built:** late moves without repeated work and the clock rule of #603 are on develop as `ca7850cf`.

**Decisions Made:**

- **Merged without a match, by the owner.** Fixed searches are equal to develop's, and the limits change only for an increment below 50 ms, which no usual match of the project has. The games of the release qualification are the wider check.
- **#601 is closed in its registered scope:** 10+0 and 60+0 without lag, up to 200 moves a side. Lag is a known limit and no part of the claim. With 10 and 20 ms a move, 4 to 14 games in each setting are lost.
- **The failed reserve stays on record** in the tag `archive/clock-reserve-628`, the branch of #631 with its registration in `archive/late-move-cost-631`.

**Broke / Fixed:** nothing.

**Measurements:** 2,075 searches in random UCI sessions equal to develop's, three broken builds found. The frozen registration of the root fallback study matches its hash again, and its checks pass in a fresh clone with all 227 sources and 85 commits present.

### [2026-12-30] Unused Java members and redundant tests removed

**Built:** production classes and members without a caller are gone, together with tests whose behaviour stronger tests already cover.

**Decisions Made:**

- **Removed from production:** `BitboardPosition` with `Board.toBitboardPosition`, `PieceSquareHandler`, `ZobristHash.getEPFileFromTargetSquare`, `Move.isEpTarget`, `Piece.hasReaction`, `Searcher.clearTranspositionTable`, `Searcher.getTranspositionTableHitRate`, `Evaluator.getPawnTableSize`, `SeededDiversitySelector.lastEligibleCount`, `UciApplication.hashSizeMb` (written and never read), `EvalParams.isScalarParam` of the tuner and four convenience overloads of its two optimisers. No Java code, script, reflective lookup or configuration names them. The compiler plugin block of `engine-tuner/pom.xml` repeated the parent.
- **`NnueOracleBatchReportTest` and its nightly step:** it printed the error between integer and float scores and asserted nothing about it. `NnueOracleTest.integerAndFloatScoresAgreeWithinOneCentipawnOnAllFourHeads` runs the same comparison over the same positions in every build, with a limit of one centipawn. It uses networks of width 256, and the removed test used one of width 8.
- **`ChessEngineApplicationTests`:** an empty test that the Spring context loads. Five other classes load the same context and use it.
- **`boardToBitboardSnapshotPreservesPieceAndOccupancyState`:** it covered only the removed snapshot class. The fields it copied are checked by the perft counts, `FeatureIndexParityTest` and `BoardStateDeterminismTest`.
- **Shared test helpers:** two datasets of the tuner tests, the writer of small network files and `RepoPaths` had copies. The copies were compared before they were merged, and no assertion changed.
- **Kept:** `matingThreatExtensionsApplied`, a counter that only a getter without a caller reads. It is increased inside the search, so removing it would touch an executed path. `Syzygy50MoveRule` belongs to #621.

**Broke / Fixed:** nothing.

**Measurements:** the engine and tuner sources were compiled without debug information and compared with those of `c6a06c81`. Of 169 classes 158 are byte-identical, and the other 11 lose the members above. Six remaining methods changed, none of which runs during a search: the constructor and option handler of `UciApplication`, `Evaluator.setPawnHashSizeMb`, and the constructor and two selection methods of the self-play selector. `--bench` at depth 13 gives 4,119,334 nodes with Classical and 4,010,286 with Empyrean I, the same as before. In 82 further searches for each evaluator (31 positions with a limit of 200,000 nodes, the same at depth 9, and 20 with three lines at depth 7) every score, node count, principal variation and best move is equal. No timing run was made, because no executed search path changed.

### [2026-12-30] Search efficiency study closed, history pruning comes before reductions from history

**Built:** nothing in the engine. The study of 2026-12-29 is accepted and closed. It is kept outside develop as the tag `archive/search-efficiency-gap-20261229` (commit `803d94d2`), with its [report](https://github.com/coeusyk/chess-engine/blob/803d94d2a14ca29b7d78479c2aca1286cc342afd/docs/engineering/investigations/2026-12-29-search-efficiency-gap.md), its own log entry and its data.

**Decisions Made:**

- **Direction 1 of `search-development.md` changes its order:** history pruning first, then reductions from history. Shallow pruning was the one group that met the study's rule for a demonstrated source. This is a priority and no evidence of strength in Vex, because the combined attribution failed its registered check.
- **The candidate waits for the release.** It is neither built nor qualified before that.
- **The report is linked and not copied**, so the numbers have one place.
- **The study is not repeated to recover the lost output** described below.

**Broke / Fixed:** the full output of the engines is lost. It lay in a temporary folder that was cleared after the study had been committed. The tag and the backup on the second drive hold only what `pack.py` kept in `raw.tar.xz`.

- **Kept:** the position sets, the chosen move of all 334,800 searches to a fixed budget, the depth and moves of every growth iteration, all counters for one iteration of each of the 1,800 growth searches in the main comparison, and the judges' scores.
- **Lost from the budget searches:** depth, score, time and every counter.
- **Lost from the growth searches:** the counters of the other iterations, and all counters of the searches with groups of rules replaced.
- **Lost altogether:** the win, draw and loss figures of the judges, the output of the parity and repeat checks, the evaluations sampled inside searches, and the run logs. `HARNESS.md` states the results of these checks, and they cannot be checked again from the archive.
- **One published figure is affected directly.** The report says that develop makes 20 to 22 moves per failing loop again when the skipping of late quiets is off. That came from the counters of the budget searches and is in none of the result files. The `README.md` in the tag calls the result files the source of all figures of the report, which is not true for this one and for the checks in `HARNESS.md`.

**Measurements:** none new. Before the push the manifest matched, and the patches applied to the upstream sources at the recorded commits. The six result files were first computed from the full output and then reproduced byte for byte from the archive. This shows that the published tables follow from the data that was kept. It does not preserve the original observations, and it is no repetition of the searches. The patches and scripts allow one, which has not been tried since the loss. The research branch was deleted after the tag and a restored backup had been checked.

### [2026-12-30] Obsolete tooling and stale documents removed

**Built:** 89 files are gone from the checkout, and `.ignore` keeps raw evidence out of default searches. The last commit of develop that holds every removed file is `c6a06c81`. `git show c6a06c81:<path>` prints one, and a worktree of that commit has all of them in place.

**Decisions Made:**

- **Trainer:** the 18 runners of finished experiments (`phase1_*` to `phase5_*`, `phase_e15_phase_e_evaluation.py`, `dr_m1_cp_only_noise_floor.py`) and the test of one of them. Nothing imports them, and they can overwrite an existing `outputs/` folder.
- **Tools of phases 16, 20 and 21:** `Phase20Stage6Harness.java`, `phase20-stage6.ps1`, `Phase21ControlHarness.java`, `Phase21DecisionTrace.java`, `phase21-stage4-trace.py`, `phase21-stage5.ps1`, `phase21-logback.xml`, `p16-2-native-baseline.ps1`, `logback-debug.xml`.
- **Old scripts:** `explain_white_losses.ps1`, `extract_draw_failures.ps1`, `annotate_corpus.ps1`, `generate_texel_corpus.ps1`, `analyze_h0_losses.ps1`, `count_pgn_stats.ps1`, `sprt_pgn_pipeline.ps1`, `tune-groups.ps1`, `engines.json`, `SeeDecisionDiff.java`.
- **Phase 13 seeds:** the 14 files of `tools/seeds/` and `SeedExtractor.java`.
- **Outputs that hold no measurement:** `validator-report.txt` (0 iterations) and `tools/eval_params_override.txt`, whose five values are in the phase 13 log.
- **Patches:** `tools/measure-277/patches`, `tools/measure-307/patches` and `build-variants.sh`. Those of #277 apply to `a09303d` and those of #307 to `92aedb8`, both on develop.
- **Documents:** the 18 reports in `docs/architecture/graph-audits/`, five finished plans of `docs/superpowers/plans/` (`2026-07-12-phase-b-adr-freeze`, `2026-07-13-trainer-architecture-doc`, `2026-11-28-268-fixed-node-search`, `2026-11-28-277-classical-quick-wins`, `2026-11-28-sprt-pgn-post-processing`) and `docs/vex_phase13_experiment_roadmap.md`. Its entries B-4 and B-5 are named in no log and no result of them was found.
- **`docs/sprt-guidelines.md`:** it called [0, 50] the policy of the project, against `strength-testing-policy.md` and `search-development.md`. One registered document of phase 21 still links to it and stays as it is.
- **`nightly-sprt.yml`:** it tested for a gain of 50 Elo over the last release. In its last 60 runs all 39 failures were that verdict and none was a fault of the engine or the build. Nothing replaces the match. It was also the only job on a Windows runner. There it built the jar with Maven, without tests, started it with the vector module and let it play Classical under a clock. A crash during a game did not fail it. The `windows` job of `ci.yml` keeps that coverage for every change and does fail when a move is missing. NNUE never ran on Windows in CI, and still does not.
- **Kept after a closer look:** the four CLOP result files, `coverage-audit-report.csv`, `wdl_tuned_params.txt` and two tuner logs, because records rest on them or they are the only trace of a run. `phase20_hash_resize_repro.py`, because its registration keeps it as the standalone reproducer. `FilterLegalDiff.java`, which compares the legal moves of any two jars. `generate_release_report.py`, which the network PRD asks for. `mvnw` and `mvnw.cmd`, because `phase20-stage2.ps1` and `phase20-stage3.ps1` call them. They still fail in a fresh clone, since `.mvn/` is ignored.
- **`.ignore` hides files from ripgrep and from nothing else.** Markdown in the evidence folders stays searchable. `git grep` and `rg --no-ignore-dot` see everything.

**Broke / Fixed:** `tools/README.md` described `sprt.sh`, `sprt.bat` and other scripts that no longer exist, with bounds of [0, 50].

**Measurements:** the text that ripgrep reads by default falls from 258 to 21 MB, and the matches of seven common terms from 3,819 to 2,168 lines. This is a measurement of ripgrep. What it saves in the token use of an agent session was not measured. No engine source changed.

### [2026-12-30] Repository pruning closed

**Built:** #635 and #636 are merged, develop is `79ce9279`. The pruning is closed, and no further cleanup follows from it.

**Decisions Made:**

- **Windows coverage:** the nightly match had been the only job on a Windows runner. The `windows` job of `ci.yml` keeps its build, start and moves under a clock (#635).
- **Left as they are:** the release SPRT scripts, `matingThreatExtensionsApplied` and the attack maps of `Board` that are filled on demand. Each needs a decision of its own.

**Broke / Fixed:** nothing.

**Measurements:** tracked files and their size, `c6a06c81` against `79ce9279`:

| | Before | After |
|---|---|---|
| Tracked files | 5,604 | 5,513 (94 removed, 3 added) |
| Size | 313.1 MB | 308.8 MB |
| Production Java | 132 files, 29,056 lines | 129 files, 28,632 lines |
| Java tests | 190 files, 35,142 lines | 189 files, 34,993 lines |
| Code in `tools/`, without its tests | 84 files, 26,009 lines | 67 files, 21,377 lines |
| Trainer Python | 150 files, 22,276 lines | 131 files, 17,925 lines |
| Markdown | 481 files, 1,318,145 words | 456 files, 1,283,835 words |

Ripgrep with its default settings, for `alphaBeta`, `lateMoveReduction`, `NnueEvaluator`, `sprt.ps1`, `TranspositionTable`, `cutechess` and `quiescence`:

| | Before | After | After, with `--no-ignore-dot` |
|---|---|---|---|
| Matching lines | 3,819 | 2,168 | 3,674 |
| Output | 955 KB | 635 KB | 932 KB |
| Text searched | 258 MB | 21 MB | 254 MB |

- **Most of the gain comes from `.ignore`.** The removals alone account for 145 of the 1,651 lines.
- **Not measured: the token use of Claude sessions.** The figures describe the output of seven searches. A session also reads files, runs commands and searches with tools that do not read `.ignore`, `git grep` among them. No saving is claimed for it.

Checks of the combined state: the full Maven suite (1,728 tests), the search regression group and develop's CI pass. `--bench` and 82 fixed searches for each evaluator equal those of `c6a06c81` in every score, node count, line and move.

### [2026-12-30] v0.10.0 frozen, qualification fails at the played endgames

**Built:**

- The candidate is `80d662dc`, registration `e7f3d45e` (#632). Results are in `docs/engineering/investigations/2026-12-30-release-0100-qualification-results/`.

**Decisions Made:**

- Identities, CI and the tactical screen pass. The owner accepted the explanations of `mates-354` and `src-37`, which need no exception. `mates-123` with Empyrean I is recorded as a tactical deterioration without a proven preserved mate, and does not block.
- The played endgames fail with both evaluators. The run stopped there, as the owner asked. By the registered rules the candidate is not released, and what follows is the owner's decision.
- The README was made a landing page in #639. It changed `README.md` and `DESIGN.md` only, and the engine trees of develop and of the candidate are equal.

**Measurements:**

- Shortest mating moves 883 to 891 with Classical and 907 to 908 with Empyrean I, no significant difference. False mate reports went from one to none with each evaluator.
- Won endgames converted: 8 to 6 of 9 with each evaluator, one fewer is allowed. `mate-kbbk` is lost with both, `queen-knight-pawn` with Classical and `imbalance-saavedra` with Empyrean I, each to the fifty-move rule. The causes are in the entry on the diagnosis below.

### [2026-12-30] Backup checksums that do not verify, unresolved

**Decisions Made:**

- A check of the second-drive backup found 352 manifest entries that do not verify, and a fresh copy of it shows the same ones, so copying is not the cause. 270 name files that are absent. 82 name files with other content, 77 of them in `results/SHA256SUMS.study` of the direction study.
- **The cause is not known and was not looked into.** The figures are those of the session that made the copy and were not repeated. The manifests stay as they are and nothing affected is deleted. It is taken up after the qualification of v0.10.0, which uses none of these files.

### [2026-12-30] The endgame failures of v0.10.0 traced to two features, one of the four is a regression

**Built:**

- A lab that repeats the recorded games and plays random endings against exact tables, and diagnostic builds in separate worktrees. No engine change. The record is `docs/engineering/investigations/2026-12-30-endgame-regression-diagnosis.md`.

**Decisions Made:**

- None on the release. The failed check stands, and no exception was given.
- Late quiet pruning (#588) and continuation history (#602) together cause all four failures. With both off the candidate searches the tree of v0.9.0.
- Two bishops against a king is a real regression. The other three failures are older weaknesses, and random positions show no regression there.
- A narrow correction for the regression exists and was tried as a prototype: both features stay off when the root of a search has a bare king and no pawns. It would not make the candidate pass, because the first move of `imbalance-rook-bishop` with Empyrean I stays wrong at 20,000,000 nodes.

**Broke / Fixed:**

- The results of the check named 10,000,000 nodes for the deep first move. The tool uses 20,000,000. Corrected in the results.

**Measurements:**

- Two bishops against a king, 120 starts: 39.5 plies with v0.9.0, 49.0 with the candidate, p = 0.0001. With the transposition table emptied before each search the difference is gone.
- Prototype: 40 of 40 of these games equal v0.9.0 in every move, score and depth, and the bench equals the candidate with both evaluators.

### [2026-12-31] Kept table scores in bare-king endings, the rook ending of v0.10.0, and `h512_s8_a` on the current search (#632 / #640 / #641)

**Built:** two corrections for the mate of a bare king, both as drafts. #640 switches late quiet pruning and the continuation history off at such roots. #641 sets aside scores of earlier searches that went deeper than a node asks for. Record: `docs/engineering/investigations/2026-12-31-retained-table-and-rook-ending.md`.

**Decisions Made:** none. Open for the owner:
- Which of the two corrections is taken. The record recommends #641.
- How the first move of `imbalance-rook-bishop` with Empyrean I is handled. It still blocks v0.10.0.
- Whether `h512_s8_a` gets a new registered screen on the next candidate.

**Broke / Fixed:**
- One of two predictions about the mechanism was not tested, because its script failed. The queue logged the failure as a success, and a waiting script hung on the missing file.
- The first hypothesis about the mechanism failed its test. The one that replaced it was written down before its own test and held.

**Measurements:**
- Held out, 160 mates with two bishops: 43.3 plies for the candidate, 37.0 for #640, 32.8 for #641. Difference -4.19 (-6.18 to -2.19), against a limit of -4 and -2.
- Rook against rook and bishop at 20,000,000 nodes, saving moves of 300: Empyrean I 264, Classical 284, `h512_s8_a` 260. In four other endings Classical is not better, and in rook and pawn against rook it is worse by 7 points.
- 58 percent of the decided positions of that class in the training data are labelled below 100 cp for the winner.
- `h512_s8_a`, stage 1 as a diagnostic: `mates-60` found, `mirror-4` missed, played endgames 7 of 9 wins and 9 of 9 draws against 7 and 8 for Classical.

### [2026-12-31] #641 corrected, and Classical's score for rook and bishop against rook (#632 / #640 / #641)

**Built:** the correction of the storing in #641, and a change that lets Classical score rook and bishop against rook for a network when the search starts there. Record: `docs/engineering/investigations/2026-12-31-rook-bishop-classical-score.md`. Plan and proposal for the next candidate: `docs/superpowers/plans/2026-12-31-release-candidate-readiness.md`.

**Decisions Made** by the owner:
- #641 is taken in place of #640 and merged as `79b04c58`, after a narrow third review of its last correction. #640 is closed.
- Empyrean I stays the optional network of v0.10.0 and Classical the default. `h512_s8_a` is qualified after the release, as a possible replacement and not as a second network.
- The confirmation on 900 new positions is not started.
- The change for rook and bishop against rook is included and merged with #643 as `c09f9463`, although its preregistered primary diagnostic failed. That is a departure from the rule that was to select it, on evidence from games that was not predicted. The alternatives were the confirmation and leaving it out. It is no exception from a gate of the qualification.
- Second candidate for v0.10.0: develop `c09f9463`, qualified from the start under a fresh registration. The first candidate `80d662dc` and its failed result stay as they are.

**Broke / Fixed:**
- #641 set old deep entries aside and left them in the table, where they refused new results. It cost 2 to 4.6 plies of depth on a warm table. The tests had planted entries too old to show it.
- The first form of the change made Empyrean I refuse saving captures into the ending, because Classical calls the drawn ending lost. The final form acts only from a root inside it.
- The change switched the evaluator without emptying the table, against #259. A ponder search could carry scores out of the ending.
- Defended games were scored wrongly twice, by an attacker that gave its rook away and by a repetition that was only possible. All were played again.
- `lane.sh` lost exit codes, and its wait had no end. Both are repaired and tested in `lane_test.sh`.
- One jar held a class of a deliberately wrong version, because a restored source had an older time stamp. A comparison that had to be equal showed it after two minutes.

**Measurements:**
- Mates with the corrected #641 against #640, known starts: two bishops -4.8 plies (-6.7 to -2.8), rook -2.1, queen -2.0, no win lost.
- Saving moves of 300 at 20,000,000 nodes with the change: 280 against 270 with Empyrean I, +3.3 points (-0.1 to 6.8), 283 against 273 with `h512_s8_a`.
- Draws held against Stockfish 19: 37 of 40 against 20 with Empyrean I, 38 against 24 with `h512_s8_a`, 56 of 60 against 27 in games that enter the ending.
- The ending comes up in 0.54 percent of 64,346 recorded games. The change is worth about half an Elo.
- Processor time of the bench on WSL: 0.99 to 1.00 of the candidate, equal nodes.

### [2026-12-31] The second v0.10.0 candidate misses the memory limit with Empyrean I (#632 / #641 / #643 / #644)

**Built:** develop `c09f9463` with #641 and #643, a registration of its own (`26ea77f6`), and the qualification up to the memory session. Results: `docs/engineering/investigations/2026-12-31-release-0100-second-qualification-results/README.md`.

**Decisions Made:**
- The run stopped at the first missed limit, as registered. The session was valid, so it is not measured again.
- The owner made an exception for this figure alone, so that the remaining checks and matches run on the same candidate. The check stays failed and the limit unchanged. The alternative was a search for the cause, a third candidate and a full qualification, which the practical impact does not justify. The cause remains unestablished.

**Broke / Fixed:**
- The first registration asked for closed Claude sessions, and the draft of the second replaced that by a check that three native steps did not have. The independent reader found it, and the check is now made before every native step.

**Measurements:**
- Peak working set with Empyrean I, depth 13, one thread: 248.5 MiB against 233.4, +15.1 where 10 are allowed. With Classical +7.5.
- Retained heap with Empyrean I: 71.7 MiB against 70.6 to 70.8, no growth in five minutes.
- Played endgames: 7 of 9 wins with both evaluators against 8, draws 8 against 8 with Classical and 9 against 8 with Empyrean I, all first moves right. This check had failed the first candidate.
- Tactical screen: 2,140 searches of each build equal those of the first run.

### [2027-01-01] The second v0.10.0 candidate passes its matches (#644)

**Built:** the rest of the qualification of `c09f9463`: root tables, clock, time to depth and matches A, B and C. Results: `docs/engineering/investigations/2026-12-31-release-0100-second-qualification-results/README.md`.

**Decisions Made:**
- The candidate meets every registered requirement except the peak memory with Empyrean I, which stays failed under the exception of the owner. The release is open for the owner.

**Broke / Fixed:**
- The first attempt of match B is void. The owner asked to stop it during the preflight, and the stop ended the runner but not the match script, which opened six games. None finished. Stopping a match means ending its own cutechess process by the registered stop, and not its runner.

**Measurements:** against v0.9.0, one thread, native Windows, one-sided 95 percent bounds
- A, Classical, 5+0.05, 2,000 games: +48.6 Elo (+38.4 to +58.8).
- B, Classical, 20+0.2, 1,000 games: +79.5 Elo (+66.1 to +93.0).
- C, Empyrean I, 5+0.05, 2,000 games: +67.2 Elo (+57.9 to +76.5).
- Time to depth 13: 0.936 with Classical and 0.802 with Empyrean I, different trees.

### [2027-01-01] Release preparation of v0.10.0, "Quiet Move Search" (#632 / #644 / #645)

**Built:** the README, the CCRL guide and the release notes for v0.10.0, and the release procedure with the expected identity of every asset, `docs/releases/v0.10.0-checklist.md`.

**Decisions Made:**
- The record of the first candidate is merged unchanged as evidence of a failed qualification. Only the log had a conflict, and both sides are kept.
- The identity of the jar is settled before the tag, because tags of the form `v*` can be neither moved nor deleted here.
- The master merge of #556 is taken into develop, because master only accepts a head that is up to date. It changes no file.

**Broke / Fixed:**
- The CCRL guide said that local Syzygy files are not read, that the engine has no third-party chess code, and that it is mainly tested at 10+0.1 and 40/4. It now names tables at the root only, the decoder from Fathom, and the controls of the qualification. It claims no CCRL rating or test.

**Measurements:**
- Develop `b5443aa4`, built from a clean clone with Temurin 21.0.13.1+2: SHA-256 `c32c299e5e2a81b961022a9ca1dc199af8418af56a642f1973c9a765f6dd932c`, equal to the qualified jar of `c09f9463`.

### [2027-01-01] v0.10.0 tagged and drafted, and a new artwork for its card (#645 / #648)

**Built:** the promotion to master (`6f3edc06`), the tag `v0.10.0`, the draft release, and the artwork of `docs/releases/v0.10.0-card.svg`.

**Decisions Made:**
- The first artwork, a grid of match results, is replaced. It repeated the Elo figure, said nothing about quiet moves, and its key could not be read at phone width. A second draft, the same moves as a field of place against static score, was not taken because it needs more explanation.
- The new one groups 170 recorded late quiet moves by depth and place, and colours them by the released rule. It used existing records of the study of 2026-12-28, so no engine was run.
- Caption, labels and alt text say that the records are aggregated and older than the rule.
- The tag keeps the first card. The release page shows the new one, pinned to its commit, and says so.

**Measurements:**
- The jar of the workflow has the SHA-256 of the qualified one, `c32c299e5e2a81b961022a9ca1dc199af8418af56a642f1973c9a765f6dd932c`.
- On all 426,762 records the rule prunes 315,025 (73.8 percent), in the sample 123 of 170.

### [2027-01-01] v0.10.0 published (#648 / #649)

**Built:** [Vex v0.10.0, "Quiet Move Search"](https://github.com/coeusyk/chess-engine/releases/tag/v0.10.0), published at 06:09 UTC and marked as the latest release.

**Decisions Made:**
- The exception for the peak memory with Empyrean I (15.1 MiB more than v0.9.0, limit 10) holds for this release only and is named in the release notes.
- The merge commit of the promotion is taken into develop. It changes no file.

**Measurements:**
- Downloaded without a login, all five files answer and have the checksums of the draft. The jar has SHA-256 `c32c299e5e2a81b961022a9ca1dc199af8418af56a642f1973c9a765f6dd932c`, as qualified.
- The tag `v0.10.0` points to master `6f3edc06`, as before the publication. The card and all links of the release notes load, and so do the release links of the README.

### [2027-01-01] Assessment of a default network: registration prepared, nothing run

**Built:** the plan `docs/superpowers/plans/2027-01-01-strength-cycle-after-v0100.md`, and the suite, openings, scripts and checks in `docs/engineering/investigations/2027-01-01-default-network-assessment-data/`. `tools/external_match.py` has profiles for the three evaluators of v0.10.0 and an option for the order of the openings.

**Decisions Made:**
- Which network Vex ships and which evaluator is the default are two questions with separate gates. `h512_s8_a` is assessed first. If it fails, Empyrean I can still become the default.
- The owner approved the direction, the four stages and the rules: 1.5 percent for the aggregate, 1.0 percent for short mates, at most three severe misses that the comparator does not share, 320 and 368 MiB, fixed anchors of v0.9.0. Moves per second are a diagnostic. Every stage still needs its own start.
- If `h512_s8_a` is stronger and only Empyrean I qualifies as a default candidate, Empyrean I is preferred as the single bundled network, once it completes the remaining checks.
- A mate counts when the move played gives it. Every move is recorded as proved, refuted, adjudicated by Stockfish 19 or unresolved. An adjudication is the finding of a finite search and no proof, so the verdict is also printed with the proved moves alone. Counting open proofs as misses was dropped, because 34 of the 39 one-sided positions of the old suite were open proofs.
- Correctness is one gate for both questions. Unresolved is no pass and stops every game.
- A failed run is repeated only after a demonstrated failure outside the engine. An unknown cause stays HELD until there is evidence or the owner decides.
- The owner accepts or refuses the measured memory before any game, so that no score can influence it. An acceptance is for one report. It moves no anchor.
- A rehearsal of the native scripts with released configurations and unrelated openings is prepared and not launched.
- A match without the vector module is needed before a default, because the README starts Vex with plain `java -jar`. It is proposed and not authorized.

**Broke / Fixed:**
- The first draw of the fresh suite left out every earlier pawn structure and with that most sparse endings. It was discarded before any search and drawn again with a near-duplicate rule.
- The review found broken runs without a next step, a tablebase outage that would have counted against the network, and a time limit that skipped the check of who played. All are repaired and have tests.
- A focused review of the corrections found three ways to lose a fault of `h512_s8_a`. The endgame tool calls a crash, an illegal move and a tablebase outage all "unresolved", so the first two could have been replayed as an outage. A good second native session could have erased a fault of the first. External blocks could have started before their stage. All three are closed, and made-up runs cover them.

**Measurements:**
- Fresh suite: 1,500 mates, none among 4,436,554 used positions, the training file or the three holdout files.
- Saved rows of v0.10.0 on the old suite under the new definition: Classical solves 1,018 of 1,050, Empyrean I 1,028. Only Classical 8, only Empyrean I 18.
- No search of the fresh suite, no search of `h512_s8_a`, no game and no training took place.

### [2027-01-01] Assessment of a default network: the first rehearsal failed on its tooling

**Built:** repairs of the run folder, `verdict.sh`, `prepare_matches.sh` and the rehearsal match, all in `docs/engineering/investigations/2027-01-01-default-network-assessment-data/`.

**Decisions Made:**
- The identity check of every match is asked before its first game whether it can tell the sides apart. The alternative was a check of the rehearsal alone, which would leave 30 registered matches to find out after their last game.
- The rehearsal match is now Empyrean I against Classical. A repair of the check itself was not considered further, because two sides with one network really cannot be told apart.
- All tables of 3 to 5 men are copied into the run folder. A path to the existing set was not used, because the Windows Stockfish finds no tables under a Linux path and goes on without them.

**Broke / Fixed:**
- The rehearsal match had Empyrean I on both sides, which `evaluator_check.py` refuses. A stand-in had hidden this.
- The run folder had 20 endings of the 145 that the check of adjudications needs. Stage 3 would have been HELD after a finished match.

**Measurements:**
- First rehearsal: 14 minutes, native session passed, 24 of 24 games finished, no fault in the log, no disturbed host sample, no process left. Verdict HELD.
- The same games with all tables: 12 adjudicated results, all confirmed, and the totals of the log are met (7 wins, 5 losses, 12 draws).
- No rule, limit, suite or opening changed. A second run needs the owner's word.
