# Phase 22. Post-0.6.0 Engineering Hardening

Consolidated phase approved 2026-11-25. It covers the work since Phase 21 under four workstreams:

- Engine correctness
- NNUE and tuner integrity
- Search and runtime performance
- Validation infrastructure

Work goes on independent `fix/`, `perf/`, `feat/`, `research/` and `infra/` branches. No phase after 22 is allocated until a roadmap decision says so, and such decisions are recorded in this file.

**Exit criteria (outcome-based):**
- Confirmed high-priority defects are fixed or explicitly dispositioned with a reason.
- Performance changes have controlled measurements.
- Strength changes have appropriate validation (SPRT per CLAUDE.md Section 6).
- Unresolved blockers are identified here.
- Closing every audit issue is not required.

**Legacy label mapping.** The dated entries below and the `phase-23` to `phase-30` files were written under per-topic labels. They are kept as written.

| Legacy label | PRs | Log | Workstream |
|---|---|---|---|
| Phase 22, API input correctness | | this file | Engine correctness |
| Phase 23, Opening-book correctness | | `phase-23.md` | Engine correctness |
| Phase 24, tooling correctness | #301 | none | Validation infrastructure |
| Phase 25, trainer contracts | | `phase-25.md` | NNUE and tuner integrity |
| Phase 26, WSL2 qualification | | `phase-26.md` | Validation infrastructure |
| Phase 27, search history and table contamination | | `phase-27.md` | Engine correctness |
| Phase 28, search overhead and measurement protocol | #307, #310 | none | Search and runtime performance |
| Phase 29, tuner parity | #309 | none | NNUE and tuner integrity |
| Phase 30, NNUE quantization audit | | `phase-30.md` | NNUE and tuner integrity |
| Phase 31, classical evaluation defects | #311 | none | Engine correctness |
| Phase 32, NNUE vectorization | #313 | none | Search and runtime performance |

Labels 24, 28, 29, 31 and 32 have no `dev-entries` file. Their PR branches were `phase/24-tooling-correctness`, `phase/28-search-overhead`, `phase/28-measurement-protocol`, `phase/29-tuner-parity`, `phase/31-eval-defects` and `phase/32-nnue-vector-dot`. Those branches are not renamed. Record their outcomes in this file.

Phase 15 keeps its status (the self-play/Stage-3 line is paused and every `[P15]` issue is closed, see `docs/architecture/research/phase15-nnue-closeout.md`). Phase 17 keeps its status (the PVS experiment is complete and not promoted, see `docs/architecture/research/phase17-closure.md`). The A to E scope in `docs/NNUE_PRD.md` is NNUE planning and is separate from engine-wide phases. Frozen experiments, #296 and #260 are unaffected by this consolidation.

## Roadmap decisions

### [2026-11-25] Consolidate post-0.6.0 work into Phase 22

**Built:** Documentation only: this header, the branch convention and phase rules in CLAUDE.md, and the logging rule in `dev-entries/README.md`.

**Decisions Made:** One phase with four workstreams replaces per-topic phase labels. The one-branch-per-phase rule and the ban on per-issue branches are dropped, because per-scope branches (for example `fix/tt-collision-policy`) were already how the work was done. Phase exit is judged on outcomes rather than on closing every audit issue. Existing branches, history and the legacy logs are left alone.

## Logged work

### [2026-11-24] Invalid FEN responses

**Built:** The board parser reports unknown piece characters and malformed FEN fields as invalid input. The legacy game load, game API, evaluation and SSE endpoints return a JSON HTTP 400 for that error.

**Decisions Made:** Map the specific parsing exception in the existing controller advice. Unrelated argument errors reach normal server exception handling.

**Broke / Fixed:** An unknown piece character failed during integer unboxing, and analysis treated an internal argument error as bad input. The tests-only CI run reproduced both behaviors and passed all five Perft cases.

### [2026-11-24] Remaining chess-engine-api defects from #276

**Built:** Move and setup responses carry a detached copy of the board taken under the session lock. The legacy load and new-game endpoints clear the redo stack, and make-move accepts an optional promotion letter. The session store is capped at 1,000 entries and drops the least recently used one, never the default session. Analysis takes ownership of the active slot atomically, releases it when an evaluate call finishes, reports a superseded evaluation as HTTP 409 instead of a truncated 200, serializes the final SSE send against the timeout thread, and stops its daemon executor on shutdown. FEN parsing requires eight ranks of eight squares and an en-passant square on the board. The API refuses positions without exactly one king per side. The API module now builds an executable JAR and the Dockerfile builds it from the repository root on Java 21.

**Decisions Made:** The snapshot replays the move history onto a fresh board so every serialized field matches the live board and the JSON contract does not change. The king check lives in the API layer because engine-core tests and tools build partial positions on purpose. The FEN shape and en-passant bounds sit in the parser because any valid FEN already satisfies them. The en-passant rank is only bounded to 1 to 8, not restricted to 3 and 6, to avoid rejecting input the parser used to take. Eviction is by recency and not by idle time, which keeps the store free of timers. A session dropped while a request holds its lock finishes that request on the detached session, and later requests get the existing not-found response. The legacy endpoints create a session for any id, so a dropped id comes back there as a fresh game, and enough distinct ids can push other sessions out. There is no per-client quota. A promotion letter on a move that is not a promotion is ignored, so a client that always sends one keeps working. A superseded SSE stream is now completed with no terminal event instead of staying open until the emitter timeout. A finished evaluation that a newer request supersedes in the instant before the abort check is reported as 409, which is accepted because the request was superseded.

**Broke / Fixed:** A rank that was too short or too long slid pieces onto the wrong squares, and an overlong one wrapped the bit shift past square 63. An en-passant square such as a0 or i3 produced an out-of-range index. The two lifecycle fixes with no deterministic test are the SSE completion race and the timeout-thread interleaving. They are covered by review of the synchronization, not by a test.

**Measurements:** 42 targeted API tests and 11 engine-core FEN tests pass locally. Perft and the full suites run in CI, because a native SPRT is using the host.

### [2026-11-25] Tuner parity, pipeline defects and review findings (#274, #309; legacy Phase 29, NNUE and tuner integrity)

**Built:** CoreTunerParityTest compares the static score of the production Evaluator and TunerEvaluator on hand-picked, seeded game and random-placement positions. Fixes found by it and by a read of the pipeline: baseline parameters read from engine-core, connected-pawn shifts, the opposite-flank shelter discount, the #138 hanging suppression, the SmokeTestRunner side-to-move test, the CoordinateDescent restore, the L-BFGS two-loop recursion and gradient norm, TunerRunMetrics wiring, and twin-aware corpus splitting. An independent review then returned HOLD with six findings, all reproduced and fixed in the same PR: (1) coordinate descent now records its termination reason, every optimizer rejects maxIters below 1, and Gate 1 fails closed on missing metrics, no termination reason, no iterations, no MSE, or a capped run with no delta evidence; (2) the Adam and L-BFGS feature extraction shares the static evaluator's net hanging count, with a feature-objective parity test; (3 and 6) parameter ownership is one definition, EvalParams.isActive, so frozen and out-of-group parameters are not clamped at start, carry no gradient into the L-BFGS history, recursion or descent check, and are restored after material ordering, in all three optimizers; (4 and 5) the CLI builds a TuningData from the train and val partitions and hands it to every optimizer, and twins are paired by identity from loadBalanced or, for foreign lists, by equal key, opposite orientation and a mirrored outcome inside each hash run.

**Decisions Made:** The production evaluator is the reference, so the tuner's copy was changed to match it. Mop-up stays out of the tuner as its header documents, so the parity test skips positions where mop-up is active. The L-BFGS gradient reuse was left out because it changes the trajectory and cannot be judged without a tuning run. K is now calibrated on the val partition itself. It used to be fitted on the last 10 percent of the train features, which left the val partition unused, so an empty val partition is now an error and K values from before this change came from a different sample. Coordinate descent now honors --param-group, which it ignored. An L-BFGS run that converges on its initial gradient completes zero iterations. That is legitimate, so it records the starting MSE and active gradient norm (TunerRunMetrics.recordImmediateConvergence) without counting an iteration, and Gate 1 accepts zero iterations only with a CONVERGED reason, a finite starting MSE and a finite gradient norm below the L-BFGS threshold. An optimizer that never started, or one with absent or non-finite evidence, still fails. The hanging term is asserted exactly: the feature coefficient is 0 for a suppressed piece and the 0 to 40 penalty differential is 0 on both the feature and static paths, using the review's FEN (7k/6pp/1b6/8/8/8/8/K5R1 w - - 0 1) and a queen fixture, plus an unsuppressed case where both paths move by exactly -40. The seeded feature-versus-static comparison allows 25 cp and is an approximate consistency check only, not parity: the float feature path and the int-truncating static path drift by up to 15 cp on crowded boards even with hanging and king safety zeroed. That residual rounding drift was seen and not chased, and the evaluator was not redesigned.

**Broke / Fixed:** Before the parity fixes the two evaluators differed on 308 of 311 fixed positions (mean 26.7 cp, worst 156 cp). Before the review fixes coordinate descent never recorded a termination, Gate 1 passed a run with no metrics, the feature path counted a mating-net queen as hanging, an out-of-group parameter was clamped and re-ordered, frozen gradients entered the L-BFGS history, coordinate descent trained and calibrated K on the full corpus including val and test, and twin pairing depended on rounding the label to a thousandth and on a 64-bit hash with no key check.

**Measurements:** The engine-core and engine-tuner reactor passes locally with 162 tuner tests, 0 failures and 1 pre-existing skip. The new regressions use APIs the fixes add, so they could not be run against the old revision. Instead each fix was disabled in turn on the final code and the tests run again: the original hanging path fails the coefficient test on the review FEN; removing the coordinate descent termination record or the maxIters check fails three tests; disabling the Gate 1 checks fails two validator tests; disabling the ownership restore, the init clamp rule and the gradient zeroing fails the frozen-parameter and inactive-gradient tests; passing train as the K set fails the two isolation tests; exact label comparison pairs 17 of 80 twins, a constant key fails the collision test, and disabling identity pairs 0 of 80; dropping the immediate-convergence record fails the L-BFGS gate test. One test is not a failing-before test: aGeneratedCorpusPairsItsTwinsByIdentity, because exact labels pair by inference too, so identityPairsTwinsWithoutLookingAtLabels is the one that pins identity. No tuning, strength or timing run was made. Tuned parameters, K values and splits produced before this change should be read with the old behavior in mind.

### [2026-11-25] King-safety table index clamp (#278; legacy Phase 31, engine correctness)

**Built:** The safety-table index is clamped to the table in KingSafety.safetyTablePenalty, in the core attackerPenalty path and in the tuner's copy. The EvalParams.CONTEMPT_VALUE note now says what is true: UciApplication starts Contempt at 0 and passes its own value to every searcher.

**Decisions Made:** A negative ATK_WEIGHT_* override (for example through --param-overrides) gave a negative attacker weight and an ArrayIndexOutOfBoundsException. The clamp changes nothing for non-negative weights, so it is the one part of #278 that is safe to merge without a strength test and is kept apart from the two evaluation changes. The contempt constant stays at 50 because it is the default of a bare Searcher that the regression tests rely on. The other two #278 defects are separate candidate branches off this baseline (fix/opposite-flank-shelter-discount and fix/rook-behind-passer-predicate), so each can be accepted or dropped alone.

**Broke / Fixed:** The core penalty with -3, core evaluation with ATK_WEIGHT_KNIGHT = -5 and the tuner evaluator with the same override all threw before the clamp.

**Measurements:** Rebased on develop after #309. engine-core 541 tests and engine-tuner 162 pass locally with 0 failures, and the regression group (NodeCountRegressionTest, SearchRegressionTest, NnueModeSearchRegressionTest) passes with no golden value changed. No match or benchmark was run.

### [2026-11-25] QA 1016 / QB 128 end-to-end compatibility evidence (#265; NNUE and tuner integrity)

**Built:** A frozen synthetic QA 1016 / QB 128 fixture (width 64, seeded random) with a Java golden CSV, a row in the Python and Java fixture lists, and tests. The trainer parity test compares Python with the Java CSV, the Java test pins the live evaluator against it and asserts both accumulator clamps are reached. The incremental-versus-rebuild fuzz also runs at width 256, QA 1016 / QB 128. Two loader tests cover an output layer whose `qa * sum|w|` exceeds int32 on the scalar path and an accumulator at the loader's int16 bound. The real-checkpoint probe is preserved under `docs/engineering/investigations/2026-11-25-265-qa1016-qb128-probe/` with its scripts, hashes and commands, next to the case study. Test and documentation files only.

**Decisions Made:** No production file, default scale or network changes, and nothing is retrained. Agreement is asserted within each scale, Java against Python on the same bytes, and nothing compares scores across scales, since a different grid rounds differently. Synthetic compatibility evidence and the one-checkpoint real measurement are recorded separately. The guard-rejection and vector-fallback assertions exist only on #313, so they are not claimed. The overflow test is named as scalar coverage, and the #313 assertions stay as Task 5 of the plan until #313 merges. #265 stays open.

**Broke / Fixed:** Nothing was broken. The gap was that no committed test evaluated a network at any QA other than 127.

**Measurements:** Real checkpoint (P5 control final, 393-position corpus): Java equals the Python reference on 393 of 393 at QA 127 and at QA 1016, 0 of 2,400 incremental-accumulator checks diverge at either scale, FT max weight 19 against 156, and `qa * sum|w|` is 0.0007 and 0.0106 of the int32 limit. The vector dot kernel on #313 matched scalar on 393 of 393. Synthetic fixture: 8.93 percent of accumulator values above `qa`, 35.29 percent below zero, 178 of 393 negative scores, Python equals Java with zero difference. Local runs: the focused NNUE test classes and the trainer parity tests pass. No match or benchmark was run. Review round 1 found two gaps, both fixed: the loader-edge test reached 32760 and now reaches exactly 32767 (bias 1023, weights 992, raw accumulators asserted), and the real-checkpoint probe could not be replayed from the pinned revisions, so the note now has a Replay section, the probe scripts fail explicitly and `check_probe.py` compares a replay with `results.txt`. The full checkpoint replay is pending until the #307 and #313 measurements finish.

### [2026-11-25] Diagnosis of the abnormal #296 native SPRT termination (validation infrastructure)

**Built:** A case study, `docs/engineering/investigations/2026-11-25-296-native-sprt-abnormal-termination.md`. Read-only: no match or watcher was resumed or restarted and no artifact in the run archive was changed.

**Decisions Made:** The run is treated as an aborted, inconclusive attempt, not a result. Cause: the host was powered off from the Start menu at 02:45:08 IST (21:15:08 UTC), which killed all twelve engine processes at once and abandoned the six games in flight. It was not an engine fault, a crash or an update. The 5,379 complete pairs from games 1 to 10,758 are a valid interim sample and the six abandoned games, which Cute Chess counted as wins and losses, are excluded. A protocol-correct continuation is not possible as the run was invoked (unseeded random opening order, and cutechess-cli 1.5.1 has no tournament file or resume option), so continuing, restarting or leaving it inconclusive is the owner's decision and any continuation needs a written amendment.

**Broke / Fixed:** The native launcher reported success for an aborted run. With `-recover`, Cute Chess finished the match after the engines died and exited 0, `sprt.ps1` checked that exit code and printed `SPRT complete`, and `native-followup.ps1` then wrote `finished.txt` and `native.complete` unconditionally. Nothing looks at abandoned or no-result games or at whether a boundary was reached. (The first version of the note said the exit code is never checked. It is, and it was 0; corrected on 2026-11-25.) Not changed here, tracked in #319. The #260 comparison never launched because it is prepared with the launch flag false and nothing is queued behind #296. Its prepared files verify intact and no launcher or watcher can start it.

**Measurements:** Clean 10,758 games: 3,533 wins, 3,607 draws, 3,618 losses for NEW. Pair level, 5,379 pairs: score 49.605 percent, standard error 0.385 points, Elo -2.75 with a 95 percent interval of -8.00 to +2.50, approximate LLR -0.17 against bounds of plus or minus 2.94 (the same method reproduces Cute Chess's logged -0.12 on its own tally). Cute Chess's final tally of 3537-3620-3607 over 10,764 games includes the six abandoned games.

### [2026-11-25] Fixed-count #260 characterization, and a correction to the #296 note (validation infrastructure)

**Built:** `docs/engineering/investigations/2026-11-25-260-fixed-count-characterization-proposal.md`. Nothing is launched or authorized. The same change corrects two statements in the #296 note, and the launcher defect is tracked in #319.

**Decisions Made:** The owner approved a 4,000 game (2,000 pair) paired comparison of the frozen #258 builds, analysed as a pooled pair estimate with a 95 percent interval, as a characterization and not a non-inferiority experiment. My first draft proposed keeping the runner and setting alpha and beta to 0.001 to make the SPRT inert. That was wrong: `-sprt` with any alpha and beta still stops a match at a bound, so the game count would depend on the results. The invocation is now a true fixed-count one (no `-sprt`, `-games 4000`, `-srand 260258`) from a new launcher written under the #319 plan, since `sprt.ps1` has no mode without `-sprt`. The historical `sprt.ps1` and `history-260/` stay untouched, a new run folder and manifest are prepared once the launcher exists, and the seed is recorded. The #296 note said nothing checks the Cute Chess exit code and suggested a tournament state file. Both were wrong: `sprt.ps1` checks the exit code and it was 0 because `-recover` lets Cute Chess finish after the engines die, and cutechess-cli 1.5.1 has no tournament file or resume option.

**Broke / Fixed:** Corrected the note and its dev entry.

**Measurements:** Pair variance 0.0799 from the 5,379 clean #296 pairs gives a standard error of 4.4 Elo and a 95 percent half-width of 8.6 Elo at 4,000 games, about 2.6 hours at the speed #296 ran. Power to show non-inferiority at -5 Elo is about 31 percent even at a true difference of 0, and 90 percent power needs about 26,450 games. No match or benchmark was run.

### [2026-11-25] Match completion integrity, opt-in seeds and a fixed-count launcher (#319; validation infrastructure)

**Built:** `tools/match_validation.py`, which puts a finished Cute Chess 1.5.1 run in one of five states (complete by cap, complete by boundary, interrupted, overrun, invalid evidence) from its log and PGN. Both SPRT launchers use it after checking the exit code, an opt-in `-Seed` and `--seed` append `-srand`, and `tools/fixed_count_match.py` is a fixed-count launcher with a required seed, a prepared manifest and a provenance record whose hashes it checks before launching. Fixtures are the real completed H1 run and the real #296 tail.

**Decisions Made:** Completeness is judged from opening pair identity and game identity, not from counts, because a real boundary run ends with a game still in flight and an odd number of finished games. Anything outside the supported Cute Chess vocabulary is invalid evidence, never a pass, and a non-zero Cute Chess exit fails the launcher on its own. The fixed-count launcher reuses `sprt_linux.py` for the argument construction, so its arguments are the `sprt.ps1` arguments minus `-sprt`, and it is Python so it runs on native Windows and on Linux. Resumable SPRT state stays out of scope.

**Broke / Fixed:** Running the validator on the real full #296 files showed that the log can list a `No result` game that the PGN never recorded (a game that made no move). That asymmetry is now tolerated and counted, and any other log versus PGN difference is still invalid. An existing launcher test treated exit 0 as success and was changed to use a recorded valid run.

**Measurements:** The real completed H1 run (185 finished games, one in flight) classifies as complete by boundary with 92 complete pairs and one explained orphan. The real full #296 run classifies as interrupted with 6 abandoned and 5 unterminated games and 5,382 complete pairs. 64 new tests pass locally and each rule fails a test when disabled. No match or benchmark was run.

### [2026-11-26] Measurement evidence for the #313 dot product and the #307 terminal change (#272, #307; NNUE and search performance)

**Built:** The archive of the 2026-11-25 and 2026-11-26 WSL2 measurement run, `tools/results/measure-307-313/20261125T0522Z/` (results, pressure samples, runner scripts, raw output, GC logs, `analyze_313.py`, three amendments and one incident note, without the JFR files and jars, whose hashes are recorded), and a results section in `docs/engineering/investigations/2026-11-24-307-search-overhead-measurement-protocol.md`. No engine code changed in this entry.

**Decisions Made:** The #313 speed comparison is read from the two clean rounds only (0 and 4), and rounds 1 to 3 stay in the record as supplementary because each has a unit window with a WSL CPU sample above 12 percent, the exclusion rule fixed in INCIDENT-1 before any candidate difference was looked at. Two confirmation rounds were added by AMENDMENT-2 because only round 0 was clean, and no more are planned. The base against repeated base differences are reported as the spread between two runs of the same jar, not as a noise estimate, and no interval or p-value is given. For #307 only the terminal change was measured again (AMENDMENT-3), in place of repeating the seven-variant campaign. The onmake, poll and searchmode changes are deferred, and their records in the archive are not analyzed.

**Broke / Fixed:** I ran unrelated local work on the host during the early Classical rounds, which flagged seven Classical units and stopped the runner (INCIDENT-1). The runner's foreign-load guard matched command lines that only named a match launcher, so it was changed to match executables and script names. The allocation driver stopped once after the NNUE base file was written and before its record, probably when the shell that launched it was closed by a driver update. I did not confirm that. It was restarted unchanged and re-ran from the NNUE base, and no partial record exists.

**Measurements:** #313, NNUE depth 13, same net and node counts (112,142,129): candidate against base +64.55% in round 0 and +66.17% in round 4, median +65.36%. The five rounds together give +64.33% to +69.17%, median +66.02%, and the repeated base differs from base by -2.10% to +2.04%. #307 terminal change, sampled allocation per node, two runs each: Classical 55.8 and 55.8 for base against 50.0 and 49.1 for terminal (about 11 percent less), NNUE 24.8 and 24.9 against 12.8 and 12.8 (about 48.5 percent less), young collections in NNUE 21 against 11. Node counts equal the Gate 1 counts in all eight runs and no run exceeded 8.6 percent CPU in its window. These are WSL2 relative comparisons, not native results, and the allocation figures are JFR samples, not timings. #313 as rebased on develop 34e58b9: NNUE main sources unchanged by the rebase, engine-core 549 tests, 0 failures, 6 skipped.

### [2026-11-27] Replay of the #265 real-checkpoint probe (#265; NNUE and tuner integrity)

**Built:** Nothing new in the engine or the trainer. The reproduction command in `docs/engineering/investigations/2026-11-25-265-qa1016-qb128-compatibility.md` is corrected and the replay result is recorded there.

**Decisions Made:** The replay used the revisions the note pins, `be7cfff` for the Python half and `1de80b2` for the Java half, and the unmodified probe scripts from develop. I did not rerun the Java half on the rebased #313 branch. Its NNUE main sources are byte-identical, so the run would add little, and the vector-specific fixture and fallback coverage stays deferred until #313 merges.

**Broke / Fixed:** The command in the note did not work. `-DargLine` is ignored because `engine-core/pom.xml` sets `<argLine>` in the surefire configuration, so the probe stopped with `probe.dir is not set`. `-Dsurefire.redirectTestOutputToFile` is not a property surefire reads, so the `PROBE` lines went into the XML report and `check_probe.py` found no output file. The note now uses `JAVA_TOOL_OPTIONS` for the property and `-Dmaven.test.redirectTestOutputToFile`. The probe's own error message still suggests `-DargLine`, and I left the fixture file as it is.

**Measurements:** `check_probe.py` reports that the replay matches the recorded `results.txt`: 7 of 7 `PROBE` lines and both score-file hashes. Java equals the Python reference on 393 of 393 at QA 127 and at QA 1016, vector dot equals scalar dot on 393 of 393, and 0 of 2,400 incremental checks diverge at either scale. The checkpoint SHA-256 matched the pinned `fef3ee90...`.

### [2026-11-27] Terminal node score without building a move generator (#270; search performance)

**Built:** `Searcher.evaluateTerminal` returns `-MATE_SCORE + ply` when the side to move is in check and 0 otherwise, in place of calling `Board.isCheckmate()`. `TerminalScoreTest` pins the mated root, the stalemate root, mate in one and the stalemate trap. This is the first of the four #307 changes taken on its own, from `tools/measure-307/patches/01-evaluate-terminal.patch`. The #307 branch and its history are unchanged, and the onmake, poll and searchmode changes stay deferred.

**Decisions Made:** All four callers (root, main search, quiescence evasions and the boundary score) have just generated the legal moves and found none, so the check state is all that separates mate from stalemate. `Board.isCheckmate()` computes in-check and no-legal-moves, and with no legal moves it equals `isActiveColorInCheck()`. It also builds a `MovesGenerator` and both move lists each time, which is what the change removes. A node count could not tell the two versions apart if they differed only at terminal nodes, so the check above is the argument for equivalence and the tests are there to catch a wrong implementation.

**Broke / Fixed:** Nothing was broken. My first mutation check of the new test ran against code the patch had not been applied to (the `git apply` failed on a path I had wrong, and the chain hid it), so I redid it. With `evaluateTerminal` forced to always return mate, the stalemate root test fails with 0 expected and -100000 returned. The trap test did not fail under that mutant.

**Measurements:** Sampled allocation per node over a depth-13 bench (JFR, SerialGC, 512 MiB heap, two runs per build, WSL2, same host session): Classical 55.8 and 55.8 for base against 50.0 and 49.1 for this change (about 11 percent less), NNUE 24.8 and 24.9 against 12.8 and 12.8 (about 48.5 percent less), with young collections in NNUE 21 against 11. Every run searched the Gate 1 node count (23,222,204 Classical, 112,142,129 NNUE) and none had a CPU sample above 8.6 percent. The figures are allocation samples, not timings, and no speed claim is made. Locally, engine-core passes with 548 tests, 0 failures and 6 skipped, including `NodeCountRegressionTest` and Perft. CI is pending.

### [2026-11-27] Guard rejection and vector fallback tests at QA 1016 (#265; NNUE integrity)

**Built:** Two tests in `NnueAccumulatorVectorOpsEquivalenceTest`, the planned Task 5 of #265, now that #313 is merged. One builds a QA 1016 network whose output layer has `qa * sum|w|` above int32 and checks that `dotFitsInt` rejects it and that `evaluate` equals an independent long reference on 50 corpus positions. The other compares `dotCrelu` with `dotCreluScalar` on the accumulators of all 393 corpus positions of the QA 1016 fixture.

**Decisions Made:** Test code and the case study note only. No production file, quantization default or existing fixture changed, and #265 stays open. The fallback test also asserts that the int-lane kernel disagrees with the reference on that network, because otherwise equality would hold whether or not the guard worked. Accumulators are summed by hand from the network weights so the check does not depend on the evaluator's own incremental state.

**Broke / Fixed:** Nothing failed. There is no accessor for the evaluator's chosen path, so the fallback is shown through its result and not by reading the flag.

**Measurements:** 8 tests in the class, 0 failures, 0 skipped, with the vector module on.

### [2026-11-27] Interrupted #260 fixed-count run and the validator's inactive SPRT line (#260, #319; validation infrastructure)

**Built:** A narrow correction to `tools/match_validation.py` so it recognizes the line Cute Chess 1.5.1 prints in a match run without `-sprt` (`SPRT: llr 0 (0.0%), lbound -inf, ubound inf`), regression tests and two fixtures cut from the real #260 run, and an outcome section in `docs/engineering/investigations/2026-11-25-260-fixed-count-characterization-proposal.md`.

**Decisions Made:** The #260 run was interrupted by a power outage at 1,217 of 4,000 games. The owner kept the 608 complete opening pairs as interim characterization evidence, excluded the orphan game 1217 from the paired analysis, and declined further sampling after reviewing the interim numbers. It is recorded as an interrupted run and an interim estimate, not as a completed fixed-count experiment or an SPRT result. The run is not resumed, the remaining opening schedule is not reconstructed and no resumability was built. For the validator I accepted only the exact inactive line. Finite bounds, acceptance messages, malformed lines, the inactive line inside an SPRT run and the inactive line next to a finite statistic all stay invalid. I did not make the fixed-count check ignore `SPRT:` lines in general because that would also let a stray genuine SPRT line through.

**Broke / Fixed:** Both the launcher and the validator would have judged any complete fixed-count run INVALID_EVIDENCE, because the #319 tests never had a real fixed-count log. The #260 files showed it. After the correction the preserved #260 log and PGN classify as INTERRUPTED (1,217 games, 608 complete pairs, one orphan, no `Finished match`).

**Measurements:** 608 pairs, 1,216 games: 491 wins, 432 draws, 293 losses for NEW, paired score 0.5814, Elo +57.1, nominal 95 percent interval +41.6 to +72.8. Half-width about 15.6 Elo against about 8.6 planned at 4,000 games. The interval is nominal because the sample size came from the outage and the stopping decision was made after the numbers were seen. No match or benchmark was run for this entry; the work read the preserved artifacts only.


### [2026-11-27] NNUE strength assessment (NNUE and tuner integrity)

**Built:** `docs/engineering/investigations/2026-11-27-nnue-strength-assessment.md`. A read-only assessment with no training, export or match. No engine, trainer or default changed.

**Decisions Made:** E-3's -636 Elo is consistent with Cute Chess's `0 - 95 - 5` (wins, losses, draws from the NNUE side; the PGN has Classical winning 95 and 5 draws), though both E-4 gauntlets used one start position and their intervals are not real 100-game intervals. The E-5 "parity at 60+0.6" is withdrawn as reliable strength evidence because its two sides show identical score and depth statistics, like a known Classical against Classical run. A silent Classical fallback for an unloadable network is one hypothesis and is not proven, since the E-5 launch command is not in the artifacts. Inverted Stage 1 labels for Black to move are a confirmed training-data defect (#263), measured on the local shards: mover-material against label correlation +0.37 for White to move and -0.30 for Black to move, with Black to move 47.4 percent of Stage 1. Existing checkpoint metrics (held-out correlation, quantization error) do not establish playing strength, and only E-3 has ever been played. Higher-QA requantization stays deferred until a net is near contention. Roadmap: Threads=1 screening may use the qualified WSL2 setup under `CLAUDE.md` section 6, assess failing closed when a requested network cannot load, consider an early original-label against corrected-label comparison with the same recipe, seed, split and budget, and do not label all 725,000 Stage 2 positions before repaired data is shown to help.

**Broke / Fixed:** Nothing changed. The footprint check found the checked networks are not sign-confused on the 393-position corpus (float evaluation against mover material 0.94 to 0.98 for both colours), so the effect of the inverted rows on play is unmeasured.

**Measurements:** E-4 gauntlets 0-95-5 (-636.4 Elo) and 1-87-12 (-449.4 Elo). Mean absolute score on the bench corpus 110 cp (E-3) and 244 to 258 cp (P1-G04, P3A-001, P5 control, E-15 control). No match or benchmark was run.

### [2026-11-27] Ponderhit retains the original move budget (#268 follow-up)

**Built:** A timed `go ponder` keeps its fixed or clock-based allocation in its per-search `TimeManager`. `ponderhit` restores the allocation and uses its UCI receipt timestamp, including when the worker has yet to start.

**Decisions Made:** Allocate once using the position and options from `go`. Restore that result at the hit before releasing a held response. The same transition fixes the clock-origin overwrite noted in #268. A backdated hit in the ordering test makes startup delay observable without waiting or coordinating two threads.

**Broke / Fixed:** With `go ponder movetime`, the old hit path treated missing clocks as zero and fell back to a 1 ms hard limit. The first integrated run exposed a test waiting for a duplicate allocation log. It now checks the logged game age at `go` and the response after the hit.

**Measurements:** The new subprocess test failed on the baseline and passed with the fix. The final core and UCI runs reported 564 and 98 tests, with zero failures and six and eight skips. On the demo and updated packaged JARs, a 700 ms fixed ponderhit took 2 ms and 670 ms respectively. The ordinary fixed-time control took 671 ms on both and the clock-based ponder control took 510 ms on both. One independent review found no actionable issues.

### [2026-11-27] First-search time origin (search correctness)

**Built:** `TimeManager.markRequestReceived(nanos)`. The UCI loop takes `System.nanoTime()` right after a line is read, and `go` hands that value to the time manager it builds. `startNow()` uses the marked origin once and clears it, so a manager that is reused starts its next clock fresh. `Searcher` now returns a legal root move when the budget runs out before depth 1 completes (the cut-off first iteration's best move if it had one, else the first legal move; it respects `searchmoves`, and still returns none for a mated or stalemated root). Tests: `RequestOriginTimingTest` (engine-core) and `GoRequestOriginTest` (engine-uci). Write-up: `docs/engineering/investigations/2026-11-27-first-search-time-origin.md`.

**Decisions Made:** The clock used to start at the top of `Searcher.searchWithTimeManager`, after the `go` parse, legal-move generation, the time manager, the worker and helper threads, the table check and `new Searcher()`. On the first search of a process that also includes one-time class loading, so a fixed `movetime` came back 12 to 28 ms late and Cute Chess forfeited it. I moved the origin to the moment the line is read instead of adding warm-up work, because that charges every pre-search cost whether the JVM is cold or warm. MoveOverhead (30 ms), the clock allocation formulas and the search itself are unchanged. I did not add the optional warm-up search at `isready`, and I did not raise MoveOverhead. A `ponderhit` discards a pending origin and restarts the clock at the hit, so ponder time is never charged to the move; the ponder search itself is unbounded and unaffected. Depth, `nodes` and infinite searches have no time manager and are unaffected (`go nodes` is parsed but not enforced, as before).

**Broke / Fixed:** Fixed the late first move. No other behaviour changed. The deterministic tests fail on the old `startNow()` (5 of 11 in the engine-core class) and pass on the new one.

**Measurements:** Native Windows, packaged jar, direct pipes, go sent to bestmove, overshoot against `movetime` (negative means early), 5 fresh processes per row unless noted. White cold, Threads=1, Hash=64, movetime 1000: +12.8 ms median before, -29.1 after. Same at movetime 15000 (3 runs): +12.6 before, -29.0 after. Threads=8, Hash=256: +24.2 before, -28.6 after. Black cold: -20.2 before, -29.0 after (Threads=8: -8.5 before, -28.5 after). Warm second and later searches: about -28 before, about -29.6 after. Clock-based `go wtime/btime` times are within run-to-run noise of before. After the fix every case finishes about 29 ms inside the limit, which is MoveOverhead less about 1 ms.

### [2026-11-27] Screening readiness: network identity, shortlist, export wrapper and Stage 0 checks (NNUE and tuner integrity)

**Built:** `trainer/export/identity.py` (`tensor_sha256`, `network_content_sha256`), `trainer/export/shortlist.py` with `shortlist_groups.json`, `scripts/checkpoint_inventory.py`, `scripts/export_screening_net.py`, `trainer/validation/orientation.py` with `orientation_positions.epd`, `scripts/screen_stage0.py`. Note: `docs/engineering/investigations/2026-11-27-screening-readiness-inventory.md`. The exporter, quantizer, loader and evaluator are unchanged. Nothing was run on the real checkpoints.

**Decisions Made:** Networks are identified by content over every inference-relevant parameter, because `export()` assigns a fresh uuid and timestamp on every call and file hashes cannot find duplicates. The shortlist is a pure function of the inventory and a committed group file with no quality input, fixed before any rescoring, which removes the rescoring and inventory dependency cycle. Comparisons are kept whole or dropped whole, the cap tie-break is the fixed group order, and network execution is deduplicated while experimental relationships are not: a comparison reuses an identical arm and adds only its distinct counterpart, the cap counts distinct network identities once each, and each network records every checkpoint label that has its identity. The first version dropped a whole comparison when either arm duplicated an earlier network, which would have discarded a relationship to save a network that costs nothing to reuse. The first order was chronological and not supported by #327: the file now orders by tier with a written reason per group (distinct training signals before replicates, P3A-001 after the M-1 seed replicates because its +0.0002 held-out difference is inside the seed spread). Exact identity, loader safety, Java against Python parity and controlled-position orientation are hard gates. Corpus material sign agreement, side gap, correlations and the mirror difference are measurements with no threshold, because material is a poor proxy and sign agreement and correlation are different metrics. Orientation is validated on 24 controlled positions with sign-inversion negative controls, since float-versus-quantized parity cannot see a sign inversion. Duplicate and provenance identity go in a sidecar, so the exporter and manifest schema are untouched. The controlled positions live in the package next to the validator (not in the test fixtures) because the tool needs them at run time.

**Broke / Fixed:** Nothing changed in production code. The UCI `eval` output prints every line behind `info string `, which the score parser in the strict-mode PR now accepts.

**Measurements:** None on real networks. Tests only: 61 new trainer tests (identity 7, shortlist 15, inventory 5, export wrapper 14, orientation 13, Stage 0 7) and the full trainer suite passes (627). The engine parity gate and the strict-engine loading gate were also exercised once, by hand, against the real strict JAR and a synthetic random network: the export wrote all three files with identity and engine loading passing, and Stage 0 passed parity on all 417 positions with a maximum difference of 0. That run also showed the engine needs move clocks on a `position fen` (fixed in the scorer), and the synthetic network correctly failed the controlled-orientation gate (8 of 24), as an untrained network should. No real checkpoint was touched.

### [2026-11-27] Stage 1 repair: label-semantics evidence and verification tooling (NNUE and tuner integrity)

**Built:** `trainer/scripts/probe_stage1_label_semantics.py` (read-only measure of which perspective a Stage 1 directory's labels are in) and `trainer/scripts/verify_stage1_repair.py` (read-only proof that a repaired directory keeps row count per shard, order, FENs, White-to-move rows, line terminators and extra columns, negates exactly the Black-to-move `cp` and `mate`, matches its `repaired_from` provenance, and that repair did not move any position between the training and held-out sets). Evidence note: `docs/engineering/investigations/2026-11-27-stage1-repair-provenance.md`. `repair_stage1_perspective.py` is not changed and the real shards were not repaired.

**Decisions Made:** The sign repair is authorized by three agreeing kinds of evidence (acquisition code, source convention, a data statistic), not by commit age or a missing marker. The commit recorded in the 20k manifest (`15e021a1`) does not contain the acquisition script and predates its first commit (`44dce25`), and the dataset was created 28 minutes before that commit, so the recorded commit cannot establish the code. Repair invariance and reproduction of the historical P5 held-out hash are separate claims: the first is a gate, the second is reported and may fail for reasons unrelated to the repair. `split_membership` repeats three lines of `combine_and_split` and a test compares it with the production function so drift fails; production code is not edited. The isolated historical-label control that a corrected-versus-original comparison needs is specified in the plan and not implemented.

**Broke / Fixed:** Nothing changed in production code.

**Measurements:** Probe on the real files (gitignored; reproduced by `python -m scripts.probe_stage1_label_semantics <directory>`), read-only: correlation of `eval_cp` with White-minus-Black material +0.260 / +0.201 (20k, White / Black to move) and +0.236 / +0.199 (100k), verdict white-perspective for both. No repair, training, labeling or match was run.

### [2026-11-27] Fail-closed NNUE experiments (NNUE and tuner integrity)

**Built:** `StrictNnue` UCI option in `UciApplication` (exit status 2 before `readyok` when an explicitly requested NNUE network cannot be used), `tools/nnue_preflight.py` (verifies the exact engine command, options and pinned network identity), pin and pre-flight wiring in `tools/fixed_count_match.py` and `tools/nnue-gauntlet.ps1`. Write-up: `docs/engineering/investigations/2026-11-27-nnue-strict-mode.md`. Issue #330.

**Decisions Made:** Strict mode is opt-in, because the PRD (US-2) intends the Classical fallback and existing scripts rely on it. The engine and the launcher are separate guarantees: the engine cannot see an option sent under a misspelled name, so the pre-flight checks the effective options against what the engine advertises, rejects duplicates and conflicts, and requires a pinned uuid and file hash that it rechecks before launch. An absent manifest never counts as verified provenance. The engine does not take an expected-uuid option; the pin is checked from outside. SPRT scripts are unchanged (they hard-code Classical), and strict verification is recorded as a prerequisite for any future NNUE SPRT.

**Broke / Fixed:** Nothing changed in the default behavior. The native Windows run found that `fixed_count_match.py` loads helper modules without registering them in `sys.modules`, which breaks a dataclass under `from __future__ import annotations` on Python 3.12 (not on 3.15). The pre-flight avoids that import.

**Measurements:** No match or benchmark was run. engine-uci tests 82 to 96 (14 new), tools tests 61 new, all passing; native Windows `--prepare-only` accepted the pinned strict configuration and refused the four bad ones.

### [2026-11-27] Shortlist budget, held-out rescoring and the Stage 2 record comparison (NNUE and tuner integrity)

**Built:** `candidate_cap` in the shortlist (10 distinct candidate networks plus the E-3 anchor, at most 11), `scripts/rescore_held_out.py`, `scripts/compare_stage2_records.py`, and the corrected real-data sequence in `docs/engineering/investigations/2026-11-27-screening-readiness-inventory.md`. Nothing was run on real data.

**Decisions Made:** The #327 stage 1 budget reads "about 10 nets and the E-3 anchor", so the anchor is outside the candidate count, and a candidate arm identical to the anchor reuses it at no cost. The rule was frozen before any real checkpoint was measured. Rescoring builds the held-out set once, from positions and indices the way `combine_and_split` does, so the original and corrected records are the same ordered records and differ only in labels, and it scores one prediction vector against both label sets with the existing `evaluate_held_out`. The Stage 2 comparison migrates a legacy shard into a temporary directory with the existing migration functions and compares records, so no legacy layout is decoded in new code, and it reports identical, ordering mismatch, content mismatch and reader failure as separate outcomes.

**Broke / Fixed:** Writing the Stage 2 comparison showed that the production Stage 2 reader rejects a legacy shard (it has no header), so the sequence's held-out steps could not have read `stage2-quiet-sf-wdl`. They now read the `-v1` copy, whose equality with the legacy shard the comparison establishes.

**Measurements:** None on real data. Tests only: shortlist 18, rescoring 12, Stage 2 comparison 10, and the full trainer suite passes (688). The focused review of this change found no defect in the core logic, and its weaker findings (a perspective guard on both Stage 1 directories, checkpoint hash binding to the inventory, per-network errors, runbook wording) are fixed. Mutations that fail tests: cap charged per member or arms not reused, the corrected set built from the original labels, a wrong seed or held-out fraction, a comparison that cannot tell order from content, a reader that swallows only one exception type.

### [2026-11-27] Manual Chess.com games and mate conversion

**Built:** Archived the original game records and Claude's experiment artifacts under the ignored tools output directory. Recorded the full PGNs, replay tools, diagnostic patch and conversion matrix in the [case study](../docs/engineering/investigations/2026-11-27-manual-chesscom-games.md).

**Decisions Made:** Keep the whole move prefix in the regression. The current-node draw guard comes before the table probe, so the [#287 plan](../docs/superpowers/plans/2026-11-27-mate-tt-repetition.md) calls for tracing the skipped descendant and isolating the early stop before choosing a production fix.

**Broke / Fixed:** The 2500 Black game reached its third occurrence on 63.Kh2. The warm-table failure remains open. The 2500 White case identifies weak sensitivity to the f3 pawn and its tactical and king-restriction effects.

**Measurements:** Recovered 11/16 persistent repetitions, 12/12 cleared or fresh mates, and 5/5 mates with mate-range TT returns disabled. Moving Black's f3 pawn back to f4 in the move-52 comparison improved the White score by 46 cp in Vex's static evaluation and 295 cp in Stockfish 18 at depth 18. The net passed-pawn term was unchanged.

### [2026-11-27] Fixed-depth trace of the manual-game mate cutoff (#287)

**Built:** A disposable trace build and deterministic replay of the played 2500 Black prefixes. The case study records the exact stored entry, its lookup in a different reversible history, the descendant sequence, and the early-stop control.

**Decisions Made:** Use ply 109 to test the cutoff and early stop separately. Keep ply 123 as a full-history versus FEN-only control for the played move that allowed threefold. The plan proposes comparing bounded root verification against continuing search and against the blanket mate-cutoff reference. Candidate choice awaits review.

**Broke / Fixed:** A depth-13 EXACT entry learned after `53...Kxf6` returned at depth 2 after `55...Kf6`. Suppressing the cutoff let the engine reach a repetition under that child, but another line still returned the same move and mate. The production search remains at its existing policy.

**Measurements:** Ply 109 with cutoff and stop enabled returned Kf6 at depth 2, M8. Suppressing that single key returned the same move at depth 4. Disabling the stop while retaining all cutoffs changed the preferred move to Kf5 at depth 6 and returned M6 at depth 13. At ply 123 the forced played move produced the contempt draw score with the full prefix and M10 with a FEN-only root.

### [2026-11-27] Mate-range TT candidate comparison (#287; engine correctness)

**Built:** Compared a blanket mate score-cutoff guard, a root verification pass, and continued iterative deepening in disposable builds. The [plan and execution record](../docs/superpowers/plans/2026-11-27-mate-tt-repetition.md) preserve both fixed-history fixtures, the verification lifecycle evidence and the #305 environment decision.

**Decisions Made:** Propose the blanket guard for production approval. It preserves hash ordering while changing one cutoff decision, and the verification pass showed no observed conversion benefit over it. Continued search consumed more time and could still report a stale score at the depth cap. Freeze a short 1T non-inferiority protocol only after the production checks, with longer-time-control work conditional on the results.

**Broke / Fixed:** The seeded test exposed both false mate-score signs under baseline and continuation, while the blanket guard and verification returned ordinary scores. The genuine cached mate still scored M2 after the blanket guard recalculated it. Cancellation during verification retained the last completed result, and the timed replay used the original deadline.

**Measurements:** The blanket guard mated six times in six native conversions at 1T and 8T. The baseline mated three times and repeated three times. Both native depth-13 bench runs reproduced 22,431,869 nodes for the guard against 23,222,204 for baseline (-3.40%). The guard measured 361,710 and 362,582 NPS. This is screening evidence, with no strength verdict.

### [2026-11-28] Blanket mate-range TT score-cutoff guard (#287; engine correctness)

**Built:** Added the approved mate-range score-cutoff guard in `Searcher.applyTtBound`, rejecting entries with `Math.abs(entry.score()) >= MATE_SCORE - MAX_PLY` before `scoreFromTT` across both signs and all three bounds (`EXACT`, `LOWER_BOUND`, `UPPER_BOUND`), which covers all mate-range converted scores as well while keeping `ttEntry.bestMove()` for move ordering and leaving score normalization, TT storage, singular verification, root mate stopping and ordinary centipawn cutoffs intact. Added unit and integration regressions at the `Searcher.applyTtBound`, `Searcher` + `Board` + shared `TranspositionTable` (`MateTtRepetitionRegressionTest`), and `UciApplicationIntegrationTest` seams covering the ply-109 and ply-123 `2500_black.pgn` fixtures, signed synthetic mate seeds across all bounds, interior TT hash-move ordering preservation when a mate score cutoff is rejected, genuine fast mate-in-one, valid cached mate-in-two PV recomputation, mate loss and direct threefold draw controls. Updated `NodeCountRegressionTest` `FEN[4]` golden (`7829` to `7831`) with the same best move (`d7d2`), score (`1567`) and 8-move PV.

**Decisions Made:** Placed the guard in `Searcher.applyTtBound` on the stored score before `scoreFromTT` and the bound switch, so rejected mate cutoffs allocate nothing in the hot search loop and cannot slip below `MATE_SCORE - MAX_PLY` at deep probe plies (`distance + ply > MAX_PLY`). Root verification and continued iterative deepening were not selected and were not implemented. Issue `#287` stays open because this guard addresses mate-range TT cutoffs without claiming a complete graph-history solution for ordinary centipawn scores. Prepared, without launching, the Classical `Threads=1`, `5+0.05` non-inferiority SPRT (`Elo0=-5`, `Elo1=0`, `alpha=beta=0.05`, `MaxGames=30000`) under `#305` on qualified WSL2. Under the `#296` / WSL2 Stage 3 pair variance (`0.0799` / `0.08216`), the 30,000-game owner-specified cap gives about 12% headroom above the SPRT worst-case expected length (~26,750 games at true Elo `-2.5`, though below a 95%-power fixed-sample size of ~33,400 games, so reaching 30,000 games resolves as `INCONCLUSIVE`), and launch and merge remain gated on owner approval.

**Broke / Fixed:** Before the guard, `SearcherTest.ttBoundRejectsMateRangeScoresOfBothSignsAcrossAllBounds`, 4 of 5 methods in `MateTtRepetitionRegressionTest`, and `UciApplicationIntegrationTest.warmTableAndFullPositionHistoryRejectPrematureMateCutoff` failed on `a09303d` (ply 109 played `e6f6` instead of `e6e5`; ply 123 FEN-only stopped at depth 4 M10 instead of depth 13 M8; signed mate seeds leaked mate scores; cached mate-in-2 returned a 1-move PV). With the guard applied, all new and existing tests pass.

**Measurements:** Full Maven reactor (`mvn -B clean test`, post-review build): `engine-core` 570 passed, 0 failed, 6 skipped (`MateTtRepetitionRegressionTest` 31.50 s locally); `engine-uci` 100 passed, 0 failed, 8 skipped; `chess-engine-api` 43 passed, 0 failed; `engine-tuner` 162 passed, 0 failed, 1 skipped. Search regression suite (`-Psearch-regression`): 3 passed (`wac 20/20`, `flips 0/20`). Tooling suite (`tools/tests`): 303 passed, 9 skipped (`pwsh` absent in WSL). CI NPS benchmark gate (`NpsBenchmarkTest`, pre-review `applyTtBound` build): 383,848 mean NPS, pawn-hash 94.7%. Fresh native Windows conversion matrix on production JARs (`baseline-a09303d.jar` SHA-256 `30275026bc7bd0396e86cc772e9b39679f9bbf8a687aef6e69fb4dad4ad2f616` vs pre-review `candidate-guard.jar` SHA-256 `ec43e3774e35c4725fd8373b1e3576dfae55be1538f681dcd703e0ab2944a82a`, preserved under `tools/output/manual-games-2026-11-27/mate-tt-production/conversion/`, 3 alternating rounds per profile from ply 93 of `2500_black.pgn`, Vex 3000 ms vs Stockfish 18 150 ms): baseline mated 2/6 (1/3 at 1T, 1/3 at 8T, 4 threefold repetitions, a fresh production-JAR run separate from Codex's 2026-11-27 screening run using the disposable `candidates.jar` SHA-256 `995816c9e49383236041c25a18eaebd63679326a96947400886b6c4735d92d87` where baseline mated 3/6); guard candidate mated 6/6 (3/3 at 1T, 3/3 at 8T, 0 repetitions). Phase 21 native Windows NPS qualification (1 discarded warm-up + 7 interleaved measured `--bench-raw 13` runs per arm on Zulu 21.0.10, `tools/output/manual-games-2026-11-27/mate-tt-production/nps-qual/`): control (`30275026bc7bd0396e86cc772e9b39679f9bbf8a687aef6e69fb4dad4ad2f616`) reproduced 23,222,204 nodes/run with median 360,006 NPS (range 358,788 to 363,090, aggregate 360,394, CV 0.43%); pre-review candidate (`ec43e3774e35c4725fd8373b1e3576dfae55be1538f681dcd703e0ab2944a82a`) reproduced 22,431,869 nodes/run (-3.40%) with median 359,727 NPS (range 357,497 to 365,060, aggregate 361,129, CV 0.842%), clearing the 301,116 floor. Post-review `candidate-guard.jar` (`f4a541077afc6814ddc05ec4a62ce512588187da56f6e997e92bca9457f219a5`, which only moves the mate check ahead of `scoreFromTT` and is behaviorally identical whenever mate distance plus probe ply stays within `MAX_PLY`) re-verified `--bench-raw 13` at 22,431,869 nodes (373,136 NPS).

### [2026-11-28] wide-network NNUE coverage (#269)

**Built:** Added wide-network NNUE search coverage and UCI SIMD integration tests.

**Decisions Made:** Use the wide fixtures to exercise search and SIMD through the Java and UCI entry points.

**Broke / Fixed:** Removed redundant boxing on an `Integer` stream after the initial compile failure.

**Measurements:** [Backend CI](https://github.com/coeusyk/chess-engine/actions/runs/46164050765) passed on `e1ec26f`. Independent review passed. Maven and JVM verification ran on GitHub-hosted Ubuntu.
### [2026-11-28] residual tuner fixes (#274)

**Built:** Clamped L-BFGS scalars at `PARAM_MIN` and fixed split logging.

**Decisions Made:** Keep the lower-bound regression assertion sensitive to removal of the clamp.

**Broke / Fixed:** The first review flagged a vacuous sigmoid test. `86476cc` corrected the test and passed follow-up review.

**Measurements:** [Backend CI](https://github.com/coeusyk/chess-engine/actions/runs/46164055145) passed on `86476cc` on GitHub-hosted Ubuntu. No local Maven run.
### [2026-11-28] P5 periodic checkpoint metadata (#265)

**Built:** Added `experiment_metadata` to periodic P5 checkpoints.

**Decisions Made:** P5 recovery used separate copies so the original checkpoint bytes could be preserved.

**Broke / Fixed:** Recovered `P5-control-selected-step-003999-recovered.pt` and `P5-treatment-selected-step-003999-recovered.pt`, with `recovery-provenance.json`, under `trainer/outputs/screening-2026-11-27/recovered-p5/`.

**Measurements:** [Backend CI](https://github.com/coeusyk/chess-engine/actions/runs/46163651194) and [Trainer CI](https://github.com/coeusyk/chess-engine/actions/runs/46163651178) passed on `8548c08`. Independent review passed. Historical P5 checkpoint `.nnue` export and Stage 0 remain gated on local acceptance after host resources are free.
### [2026-11-28] fixed-node UCI search (#268)

**Built:** Added `go nodes`, a shared aggregate node budget for Lazy SMP, and UCI coverage for legal fallback and helper drain.

**Decisions Made:** Single-thread fixed-work search is repeatable from identical state and options. With active Lazy SMP helpers, the aggregate cap and drain are guaranteed and scheduling can change search output.

**Broke / Fixed:** The review notes were addressed in `75d5d93`. `9fd6065` corrected the stdout history and stderr diagnostic calls in the test harness. The focused independent follow-up passed.

**Measurements:** [Backend CI](https://github.com/coeusyk/chess-engine/actions/runs/46164417214) passed on `9fd6065` on GitHub-hosted Ubuntu. No local Maven run.

### [2026-11-28] Tuner acceptance coverage (#274)

**Built:** Extended exact core and tuner parity to at least 1,000 distinct positions actually compared. Added a fixed-depth smoke test against a deliberately weakened material evaluation and a monotone convergence check on a known two-variable quadratic.

**Decisions Made:** Reuse the seeded game and sparse-position generators and keep the hand-picked cases for edge-file pawns and opposite-flank kings. Keep the existing exclusion for Classical mop-up, which the tuner intentionally omits. Use color-mirrored tactical games where normal parameters draw by capturing the queen and crippled parameters retreat into mate. Exercise the real smoke runner with both colors and retain the existing clamp, non-convergence, rollback, and mirrored-split tests.

**Broke / Fixed:** The prior smoke regressions used identical parameter arrays and verified mate attribution. The new fixture makes the result depend on the two different evaluators. The quadratic test checks the objective after each exact line-search step, alongside the existing direction and bound tests.

**Measurements:** Verification uses the GitHub-hosted test suites. No native benchmarks, tuning run, or strength experiment was run.

### [2026-11-28] Pinned NNUE configuration for SPRT launchers (#330)

**Built:** Connected both SPRT launchers to the fixed-count preflight contract, with per-engine UUID and SHA-256 pins and recorded effective UCI configurations.

**Decisions Made:** Keep the existing per-engine options and Classical argument manifest. The PowerShell launcher passes its exact argument array to Python as UTF-8 JSON so both launchers use the same validation. Keep the preflight records alongside the run and recheck both JARs and pinned network files after writing them.

**Broke / Fixed:** The SPRT launchers accepted NNUE options without checking identity or strict-mode readiness. The targeted test reproduced the missing-pin path before the guard was added.

**Measurements:** Stub-based verification only. No NNUE match, training, tuning, or native benchmark was run.

### [2026-11-28] PGN post-processing pipeline verification (#181)

**Built:** Added cross-platform SPRT and manual-game post-processing with quarantine, diagnostics, and optional Stockfish labels.

**Decisions Made:** Exclude quarantined games by default. Use the same history decision before and after each move when either position repeats. Restart on timeout and verify the replacement engine identity before reusing the cache.

**Broke / Fixed:** Fixed Python 3.14 dynamic validator registration and the trainer's missing `time` import. The timeout test uses a mock engine to force the failure and verify recovery. The focused independent review found a cache provenance gap on restart, and the follow-up passed after the SHA-256 and UCI ID check in `7bf702f`.

**Measurements:** Seven local stdlib and stub tests passed in 0.106s. [Backend CI](https://github.com/coeusyk/chess-engine/actions/runs/46164888896) passed on `b09defe`, including the post-JAR Java-to-Python test. [Trainer CI](https://github.com/coeusyk/chess-engine/actions/runs/46165133763) passed on `7bf702f`. Local archive acceptance passed on the 8 historical manual games (`47` diagnostic events: `29` eval-outcome divergences, `13` repetitions after advantage, `5` mate conversion failures; `71` unique FEN4 quiet positions; `Stockfish 18` `go nodes 50000` mode `689` entries / `1,044` cache hits) and the terminated `#337` SPRT archive (default mode quarantined `12,112` games; `--include-quarantined` processed `12,112` games, `126,629` unique FEN4 quiet positions, `11,388` pre-blunders, `86,500` diagnostic events).

### [2026-11-29] Classical evaluation quick-win optimizations (#277)

**Built:** Isolated and verified three search-invariant Classical evaluation optimizations: zero-weight `backwardPawnCount()` guards in `Evaluator` and `TunerEvaluator.backwardPawn()`, `AttackTables.KNIGHT_ATTACKS[sq]` lookup in `Attacks.knightAttacks(int)`, and reuse of piece attack masks from `Evaluator.computeMobilityAndAttack()` to eliminate `Board.recomputeAttackedSquares()` on the evaluation hot path.

**Decisions Made:** Keep `TunerEvaluator.addBackwardPawnFeatures()` unconditional so Texel gradient and Fisher diagnostics remain unchanged when starting weights are zero. Preserve zero heap allocation in `Evaluator` by storing accumulated attack masks in primitive `tempWhiteAttacks` and `tempBlackAttacks` fields. Preserve standalone patches and native paired benchmark evidence under `tools/measure-277/`.

**Broke / Fixed:** Added `EvaluatorQuickWinParityTest` to pin nonzero backward-pawn config activity, full knight-table equivalence across all 64 squares, and exact inclusion of friendly-defended squares in reused attack masks for `hangingPenalty`.

**Measurements:** `engine-core` and `engine-tuner` test suites pass after merging `develop` (`36f3858f`). Deterministic `--bench 13` node count is unchanged at `23,222,204` (`17,543` PV evals, `26,202,800` cut evals) across all four isolated builds. Seven-paired-run native Windows `--bench-raw 13` measurements (`28` interleaved runs) improved median NPS from `368,220` (`base-a09303d`) to `384,441` (`slice1`, `+3.77%`, `7/7` pairs), `388,610` (`slice12`, `+1.06%`, `7/7` pairs), and `395,614` (`slice123`, `+1.87%` incremental, `+7.09%` median / `+7.31%` mean overall vs `base`, `7/7` pairs). No playing-strength claim is made from NPS alone.

### [2026-11-29] Texel barrier dominance, continuous L-BFGS optimization, and coverage classification (#274)

**Built:** Replaced the artificial interior log barrier in `GradientDescent` (`Adam` and `L-BFGS`) with continuous box-projected optimization (`clamp`, projected gradients, and projected Armijo backtracking line search with Gauss-Newton diagonal initial scaling). Updated `TunerMain` coverage classification to separate sample support (`activation_count`) from conditional sensitivity (`fisher_diagonal * N / activation_count`), adding `conditional_fisher` to `coverage-audit-report.csv`. Added finite-difference gradient parity, boundary-optimum preservation, multi-scale quadratic L-BFGS convergence, and coverage-separation unit tests.

**Decisions Made:** Keep the continuous optimization vector `x` (without per-step integer rounding of parameters evaluated in the MSE objective or curvature pairs) and defer integer rounding strictly to final export, avoiding quantized zero-change secant steps (`y_k = 0`) and premature stall. Retain the existing `COVERAGE_STARVED_THRESHOLD = 1.753763e-8` reference constant while applying it to conditional sensitivity on active positions alongside the minimum activation support gate (`min(1000, max(1, N / 100))`), instead of diluting sparse PST and conditional terms by `1 / N`. Leave production parameters unchanged, leave the baseline two-parameter pilot archive intact, and keep the held-out test partition un-evaluated during optimizer verification.

**Broke / Fixed:** Before this fix, `BARRIER_GAMMA_INIT = 0.001` added `-10.0` at `PARAM_MIN`, dominating ordinary MSE gradients (`~1e-5` to `1e-4`) by five orders of magnitude; L-BFGS pushed `DOUBLED_MG` from `0` to `10` despite zero sample gradient and stalled after 11 iterations (moving only 2 of 49 parameters), while baseline Adam pushed `SHIELD_RANK2` and `SHIELD_RANK3` to `40` and worsened validation MSE (`0.05771516` to `0.05933999`, failing the convergence cap). Meanwhile, dividing unconditional Fisher information by `N` marked `779` of `828` adjustable parameters as `STARVED`.

**Measurements:** `mvn -B -pl engine-core,engine-tuner -am test` passed locally (`0` failures). On the balanced validation-only split (`K = 1.499442`, `1,125,980` train, `140,778` validation, `val_split_id=e00d88dda558f4bb6060be5e598a3f1a0e8014535aa062d3bf873809164ba182`, test unevaluated), projected continuous L-BFGS on the 49-parameter set converged in `8` iterations (`7` steps) with `val_int` improving from `0.05771230` to `0.05686599` (`34/49` integer weights updated, `DOUBLED_MG` retained at `0`), barrier-free continuous Adam on the same 49 parameters converged in `20` iterations (`val_int = 0.05687100`), the updated coverage audit classified `706` of `828` adjustable parameters as `ok` (`122` `STARVED`, `4` `LOCKED`), and projected L-BFGS across the `706` covered parameters converged in `8` iterations (`val_int = 0.05686835`, `556/706` integer weights updated). No test-partition evaluation, parameter promotion, or strength match was run.

### [2026-11-29] Mate-range TT guard integration under explicit correctness-fix exception (#287, #337)

**Built:** Merged `origin/develop` (`9129f4f`) into `fix/287-mate-tt-cutoff-guard` and integrated PR `#337` into `develop` under an explicit owner correctness-fix exception, while preserving all frozen `#337` SPRT evidence under `tools/output/mate-tt-sprt-2026-11-28/` and leaving `#287` open.

**Decisions Made:** The prepared Classical `Threads=1`, `5+0.05` non-inferiority SPRT (`Elo0=-5.0`, `Elo1=0.0`, `alpha=beta=0.05`, `MaxGames=30000`, `seed=287`, qualified WSL2 under `#305`) was owner-terminated early before reaching either SPRT boundary and is recorded honestly as statistically inconclusive (`INTERRUPTED`). Integration rests on the owner correctness-fix exception (mate-range TT repetition bug reproduction and `6/6` native conversion vs `2/6` baseline), not on statistical SPRT acceptance. Issue `#287` stays open for remaining ordinary centipawn graph-history reuse.

**Broke / Fixed:** Resolved the `dev-entries/phase-22.md` conflict across `#337` and post-`#350` `develop` cleanly with zero search or test conflicts. Verified targeted unit, repetition, node-count, and UCI integration regressions on the merged tree prior to hosted CI and merge.

**Measurements:** Terminated `#337` SPRT archive (`candidate-guard.jar` SHA-256 `f4a541077afc6814ddc05ec4a62ce512588187da56f6e997e92bca9457f219a5` vs `baseline-a09303d.jar` SHA-256 `30275026bc7bd0396e86cc772e9b39679f9bbf8a687aef6e69fb4dad4ad2f616`): `12,106` scored games (`6,053` complete opening pairs, `0` abandoned, `6` unterminated `No result` at stop), score `3974-4035-4097` (`0.497`), Elo `-1.8 +/- 5.0` (`LOS 24.8%`, `DrawRatio 33.8%`), `LLR 0.568` against bounds `[-2.94, +2.94]` (`INTERRUPTED`, statistically inconclusive). Resource monitor (`881` samples): `host_cpu_mean_pct=42.095`, `host_cpu_max_pct=98.212`, `host_ram_free_min_mib=3590.0`, `vm_mem_available_min_mib=6953.6`, `vm_swap_used_max_kb=200`.

### [2026-11-29] NNUE Stage 1 screening closeout and Texel candidate status (#263, #265, #274)

**Built:** Recorded NNUE Stage 1 completion in `docs/engineering/investigations/2026-11-27-nnue-strength-assessment.md` and preserved all corrected Classical Texel validation candidates under `tools/output/texel-fix-validation-2026-11-29/` (`lbfgs-49`, `adam-49`, `lbfgs-cov`).

**Decisions Made:** Close out NNUE Stage 1 with `0 / 11` networks surviving the `0.10` score cutoff against Classical (`b343aeaa`). Stage 2 and any further matches on these historical checkpoints will not be launched. Among the three corrected Classical Texel validation candidates, `lbfgs-49` (`val_int = 0.05686599`) is retained as the provisional preference, while final Classical Texel tuning (including `--eval-test`) and candidate promotion are deferred until the `#278` evaluation-formula candidates (`#315` and `#316`) are decided.

**Broke / Fixed:** Stage 1 confirmed cleanly (zero dropouts, pinned hashes, `StrictNnue=true`) that none of the eleven historical Stage 0 checkpoints (`E-3`, `P1-G04`/`M1-s42`, `P4IV-001`, `P5` pair, `E16` pair, `E15` pair, `M1-s43`, `M1-s44`) are competitive with Classical at `5+0.05`, ending that screening sequence at Stage 1 without spending Stage 2 budget.

**Measurements:** Across `660` completed NNUE Stage 1 games (`11 x 60` games, `30` pairs per net, `seed=197`, `tc=5+0.05`, `concurrency=6`, `engine_threads=1`, JAR `a6ca51b9`): `E-3` scored `3-56-1` (`0.0583`, SE `0.0291`), `P4IV-001` and `P5-treatment-selected` scored `2-56-2` (`0.0500`), `P5-control-selected` scored `2-58-0` (`0.0333`), `P1-G04`/`E16-treatment-s42`/`M1-s44` scored `1-59-0` (`0.0167`), `E16-control-s42`/`E15-treatment`/`M1-s43` scored `0-59-1` (`0.0083`), and `E15-control` scored `0-60-0` (`0.0000`). Resource monitor (`41` samples): `host_cpu_mean_pct=46.026`, `host_cpu_max_pct=88.334`, `host_ram_free_min_mib=5062.0`, `vm_mem_available_min_mib=9312.7`, `vm_swap_used_max_kb=196`.

### [2026-12-02] NNUE corrected-label ladder: data, CUDA support and measured training budget (#353)

**Built:** Acquired a 1,300,000-row mover-relative Stage 1 set (`trainer/outputs/datasets/stage1-lichess-ladder-1p3m`, sha256 `52ce9117376f...`, 1,299,204 unique position keys). Added a `device` argument to `train()` (`cpu`, `cuda` or `auto`, default `cpu`, so existing callers are unchanged) and a `--device` option (default `auto`) to `scripts/ladder_corrected_labels.py`. The model is built on the CPU and then moved, feature encoding stays on the CPU, checkpoints and optimizer state are written from CPU tensors, and the gradient norm is computed only at logged steps. 120 trainer tests pass, including CUDA against CPU loss agreement within 1e-4 and CPU-side checkpoints.

**Decisions Made:** The ladder skips the first 100,000 rows, holds out the next 50,000 as the common holdout, and trains each arm on the next N unique rows, so the 100k and 1M arms are nested and the 1M arm fits in the acquired set (510 duplicates skipped). The holdout has 49,991 unique keys. Of those, 4 appear in the 20k set and 15 in the 100k set that earlier nets trained on (0.03 percent), which is recorded and accepted. Arm rows are disjoint from the holdout by position key. Orientation holds (mover material against label, r = +0.377 White to move, +0.355 Black to move). Batch size stays 256 because it is part of the recipe. CUDA is the primary backend, but at that batch size it gives no speedup (below), and the recipe was not changed to make it faster.

**Broke / Fixed:** The first acquisition launch was killed by a 10 minute timeout and its partial file removed. Profiling showed what limits the GPU: feature encoding (`encode_batch`, CPU, Python records) runs at about 65,000 samples per second whatever the device, and a batch of 256 on the GPU is launch-bound at about 125,000 samples per second against about 160,000 on 8 CPU threads.

**Measurements:** Real `train()` loop, 2,000 steps, batch 256: CPU 40,294 samples per second, CUDA 34,411 (100k rows) and 33,017 (1M rows). Peak RSS: CPU 881 MiB, CUDA 1,362 MiB (100k rows) and 1,780 MiB (1M rows). Loader cost is about 0.55 KiB per row, about 3.2 GB extrapolated at 5.05M rows. VRAM peak is 22 MiB allocated and 26 MiB reserved on the RTX 4060 (8 GB), so memory is not a constraint. Step-only probe (encoding excluded), CUDA against CPU: batch 256 125k against 160k, batch 1024 418k against 277k, batch 4096 1.28M against 389k, batch 8192 2.13M against 309k samples per second. End-to-end serial throughput stays between 43k and 62k because encoding is the cap. One held-out diagnostic on 50,000 rows costs 1.9 s on the CPU. At 8 passes and about 35k samples per second on either device: the 100k arm takes about 25 s, the 1M arm about 4 minutes plus 31 evaluations (1 minute), and the 5M arm about 20 minutes plus 156 evaluations (5 minutes). Six arms (three sizes, two loss scales) cost roughly 1 hour of training. Acquisition is the larger cost: the 1.3M rows took about 35 minutes of streaming, so 5.05M rows would take about 2.5 hours. No arm was trained at full size and no match was run. Larger batches would make the GPU worthwhile (about 7x step speed at 8192) but change the recipe, and encoding would first have to move off the main thread. That is not built.

### [2026-12-02] NNUE corrected-label ladder: arms, strict Stage 0 and Stage 1 screen (#353, #359)

**Built:** Trained the four ladder arms (100k and 1M rows, loss scales k62 and k400) on CPU with the pinned batch-256 recipe, plus the repaired historical E-3 control (stage1-lichess-mover-relative-v2 and stage2-quiet-sf-v1, 2,000 steps, K 2.773456). The common holdout now drops every position that an earlier net trained on and repeats inside the block: 49,976 rows kept from 50,000 (15 historical overlaps, 9 repeats), sha256 `636c5cde9888...`. All five nets were exported through `export_screening_net` (identity and strict engine load against jar `2ca86a43`) and passed strict Stage 0: exact Java against Python parity on 417 positions with 0 mismatches and 24 of 24 orientation checks. The Stage 1 screen is `tools/fixed_count_match.py`, same jar both sides (EvalType NNUE against Classical), `5+0.05`, Threads=1, concurrency 6, `noob_3moves.epd`, seed 353, StrictNnue, pinned uuid and sha256, resource monitored.

**Decisions Made:** The 1M k62 arm first diverged to NaN at step 2883 because `texel_sigmoid` overflows float32 below about -5,480 cp at K 2.773456. The exponent is now capped at 30, which is bit-identical wherever the old code worked (#359, commit `5e5d5fd`). The 100k k62 arm retrained under the fix reproduced its pre-fix result bit for bit. The stage2 directories without a version suffix hold the same 20,000 positions in a text layout the provider can no longer read, so the control uses stage2-quiet-sf-v1 (checked once: same positions, same order). The screen budget was set to 60 games per net. The control had already started as a 300-game match before the budget was corrected, so it was allowed to finish and the other four ran at 60 games. That deviation is recorded here and the control is compared on matched openings. All five nets are held to the historical 0.10 score cutoff for comparison only, not as automatic Stage 2 qualification.

**Broke / Fixed:** The Stage 1 launcher needed four attempts, all from my driver script and none touching a game: cutechess-cli was not on PATH, an exact process-name check replaced a `pgrep -f` that matched my own shell, and the NNUE pre-flight requires an absolute EvalFile.

**Measurements:** Held-out correlation on the clean holdout: 100k k62 0.632, 100k k400 0.650, 1M k62 0.652, 1M k400 0.677, control 0.627. Training time on CPU: about 30 s (100k) and 4.2 to 4.3 minutes (1M). Stage 1 (NEW is the NNUE side, W-D-L): control 28-19-253 over 300 games, score 0.125 (95% 0.090 to 0.160, about -338 Elo, interval -401 to -289), all `COMPLETE_CAP`. On the 30 openings that the four arms share with the control (the control's 60 games on those openings: 4-4-52, score 0.100), 100k k62 scored 1-0-59 (0.017), 100k k400 2-0-58 (0.033), 1M k62 3-2-55 (0.067) and 1M k400 3-0-57 (0.050), each `COMPLETE_CAP` with 30 complete pairs and the network unchanged after the run. Paired by opening against the control the arms differ by -0.083 (+/- 0.063), -0.067 (+/- 0.080), -0.033 (+/- 0.092) and -0.050 (+/- 0.094) in mean score. No arm reached the 0.10 cutoff or beat the control, and the ordering across the four follows data size more than loss scale (1M above 100k). Higher held-out correlation than the control did not translate into more strength. The old E-3 scored 0.058 over 60 games on the earlier screen. Resource monitor: control run 23 samples, mean CPU 37.3 percent, max 52.9, minimum available memory 7,482 MiB, swap max 44 KB; arm runs 21 samples, mean CPU 29.1 percent, max 51.3, minimum available memory 7,539 MiB, swap max 44 KB. No Stage 2 and no 5M training was run. Calibration by score range (`docs/engineering/investigations/2026-12-02-nnue-ladder-calibration.md`, recomputed from the stored checkpoints because the arms saved no per-position predictions): every net is compressed toward zero (mean prediction over mean label in the 300 to 600 cp bin is 0.10 to 0.16 for the control and the k62 arms, 0.35 for 100k k400 and 0.46 for 1M k400), the k400 arms are less compressed but noisier near equality (central RMSE 139 and 155 cp against 48 to 57), and the 9,075 mate-labelled rows (18 percent) carry 39 to 54 percent of the squared error. This is label fit, not playing strength.

### [2026-12-02] NNUE zero-game evaluation scoreboard and the A/B/C data ablation (#353)

**Built:** `trainer/scripts/eval_scoreboard.py` scores any evaluator on fixed positions with no game: the mean evaluation drop when the mover loses one of its own pieces, the share of positions where losing a pawn raises the evaluation, the spread over equal-material rows by phase, the knight drop over that spread, the side-to-move term, and on real game positions the correlation with Classical. Classical is measured through the engine's own `eval` command. `extract_stage1_game_positions.py` takes 3,294 positions from the stored Stage 1 games (3,130 with 24 or more pieces are scored). `ablation_quiet_filter.py` builds the arm B dataset and `train-mixed` in `ladder_corrected_labels.py` trains arm C. Write-up: `docs/engineering/investigations/2026-12-02-nnue-eval-scoreboard-and-data-ablation.md`.

**Decisions Made:** The thresholds (order pawn < knight <= bishop < rook < queen, pawn error under 5%, knight over spread at least 1.5 at 24 or more pieces) stay provisional. Classical now gives a reference and it passes with a knight over spread of 7.4, so 1.5 is a low bar. Arm A is the existing 100k k400 net, arm B is 100k rows from the same stream and start with mate labels, in-check positions and winning captures or promotions removed, arm C is the original 36k mixed E-3 corpus. All three use the ladder recipe and the same holdout, and C is not read as an isolated data effect because its source, label engine, row count and steps all differ from A. No match was run.

**Broke / Fixed:** The first scoreboard run fed the engine four-field FENs, which it rejects, and reported Classical as zero everywhere. That output was set aside and the script now cleans FENs to six fields, reads the engine's stderr, and refuses an evaluator that returns one value for every position. The arm B dataset first lost its CRLF line endings and then rejected every row because of a trailing carriage return, both caught by checking the holdout block bytes and the kept row count.

**Measurements:** Piece-removal drops on the holdout in cp (pawn / knight / bishop / rook / queen): Classical 91 / 417 / 446 / 541 / 1196, control 23 / 69 / 82 / 107 / 201, A 31 / 58 / 82 / 86 / 181, B 44 / 49 / 75 / 15 / 69, C 50 / 41 / 75 / 57 / 134. Knight over spread: Classical 7.38, control 2.22, A 1.15, B 1.22, C 0.62. Correlation with Classical on game positions: control 0.75, A 0.24, B 0.23, C 0.21, the other three arms 0.23 to 0.30. 100k k400 is ordered, which corrects the earlier claim that every arm is disordered. B against A: spread 50.1 to 39.9 and pawn error 1.2% to 0.2%, but the rook drop falls to 15 cp and B fails the order, so quiet filtering alone did not reproduce the control's value structure (one seed). C against the control, same rows and a different recipe, differs more than A against B. Training time 31 s (B) and 13 s (C). Holdout sha256 `636c5cde...` in every arm record.

### [2026-12-02] NNUE recipe factors, one at a time, on the mixed E-3 corpus (#353)

**Built:** `train-mixed` in `trainer/scripts/ladder_corrected_labels.py` takes `--lr-schedule` and `--steps`, and `config()` takes the schedule (a constant schedule means no warmup). Four arms on the 35,995 row mixed corpus with the common holdout: the reference retrained (K 2.773456, constant lr 0.01, 2,000 steps), K set to 1/ln(10), the 200 step warmup plus cosine schedule, and 8 passes (1,125 steps). Each changes one factor. Write-up: the recipe factors section of `docs/engineering/investigations/2026-12-02-nnue-eval-scoreboard-and-data-ablation.md`.

**Decisions Made:** The existing control checkpoint is the reference, because the retrained reference is bit for bit identical to it (every tensor equal, held-out correlation 0.627). Only the three single-factor arms were added to the earlier C arm, and the two-factor combinations were not run. No match, no larger dataset.

**Measurements:** Scoreboard, holdout, drops in cp (pawn / knight / bishop / rook / queen), knight over spread, correlation with Classical on game positions: reference 23 / 69 / 82 / 107 / 201, 2.22, 0.75. K 1/ln(10): 44 / 160 / 196 / 248 / 483, 2.60, 0.73. Cosine: 20 / 46 / 58 / 76 / 126, 1.81, 0.69. 8 passes: 20 / 48 / 60 / 80 / 133, 1.83, 0.69. All three together (arm C): 50 / 41 / 75 / 57 / 134, 0.62, 0.21, piece order lost. Each factor alone keeps the order and passes the three provisional gates, so the C failure is not explained by any one factor and points to an interaction that this design does not locate. Held-out correlation 0.640, 0.617, 0.619 for the single factors and 0.549 for C. One seed per net. Training time about 25 to 30 s per arm on CPU.
