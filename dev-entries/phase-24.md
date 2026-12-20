# Phase 24. Production Parameter Optimization

Closed 2026-12-15 by the owner. The closing decision is the last entry of this file.

Opened 2026-12-10 by the owner. Phase 23 (External Strength Calibration) keeps its historical scope and its record in `dev-entries/phase-23.md`; the work already approved under it (the v0.8.0 release, the #469 SPRT, the runtime qualification of #471, #473 and #474 under Flux #400, and the remaining Parallax searches) finishes there.

## Plan

**Objective.** Validated production parameter improvements, produced by the tuning tools that were qualified in Phase 23 (SPSA under #410, production-ranked Texel selection under #411) and accepted only through native strength tests.

**Campaigns.**

- #480, production SPSA of four pruning and reduction constants (`LMR_LOG_DIVISOR_X100`, `RFP_MARGIN`, `FUTILITY_MARGIN_DEPTH_1`, `RAZOR_MARGIN_DEPTH_1`), under Horizon (#401). Settings and acceptance as specified in `docs/engineering/2026-12-09-next-tuning-and-evaluation-work.md` section 1 and in #480.
- #481, production Classical Texel campaign for the supported scalar evaluation groups on corpus `classical-2026-12-08`, under Equilibrium (#403). Offline stages 0 to 4 first; game testing only after the offline results are reported and approved.

**Order.** The Texel offline stages run first because they are cheap, then the SPSA tuning run, then the strength tests of each candidate, one compute workload at a time.

**Baseline.** One frozen integrated develop baseline for both campaigns, fixed after the Phase 23 queue above: engine commit, jar SHA-256 and the values of every exposed parameter, recorded in #480 and #481 before either campaign starts. Both campaigns produce candidates against it without changing production.

**Acceptance.** Per candidate: native Windows SPRT [0, 5], alpha = beta = 0.05, cap 10,000 games, 5+0.05, Threads=1, Hash 16, `8moves_v3.epd`, a fresh seed; then, only on H1, 400 games at 60+0.6 under the numeric rule fixed in #480 (complete run and a score of at least 50.0 percent); correctness suites and the paired native time to depth as a slowdown guard. If both campaigns yield accepted candidates, their interaction is assessed and the combined configuration validated before both are promoted.

**Boundaries.** No tuned parameter is merged without owner approval. No new tuning framework, no broad research campaign, no speculative tuning group, no strength match outside an approved window. A campaign is repeated only when a baseline change is shown to invalidate its result. The structural candidates #469, #470, #472, #475 and #476 stay recoverable and unmerged and are not rerun against the new baseline automatically. The confirmation archive `singular-296` is read once, for the frozen Texel candidate, as supporting evidence only.

**Exit.** Each campaign ends with a promoted parameter set or a recorded null result, and the phase closes on that outcome.

### [2026-12-10] Production Classical Texel campaign (#481), offline stages 0 to 4

**Built:** `tools/stratified_error_report.py` with `tools/tests/test_stratified_error_report.py` (the natural and adjudicated reporting of the #354 label rule, game-clustered intervals, standard library only) and `CandidateEvalDump.java` in the data folder (the ResidualProbe pattern, writes per-position production evaluator scores of whole parameter files). The harness is therefore two files, a Java evaluation front end and a Python statistics back end, because the production evaluator is Java. The campaign records are in `docs/engineering/investigations/2026-12-10-texel-production-campaign-data/` (`RESULTS.md`, `MANIFEST.md`, `PREREGISTRATION.md`, `FROZEN.md`, the frozen `candidate/tuned_params.txt`). A build carrying the candidate exists on the local branch `research/texel-production-candidate-applied` (two commits, patches in `stage4/`), not pushed and not merged.

**Decisions Made:** K calibrated once on `validation.epd` at the production parameters (1.128359) and frozen for optimization and for checkpoint selection. Stage 0 found no starved parameter outside the piece-square tables, so no candidate group was excluded by the audit. Four arms (pawn structure core, mobility, bishop pair and rook file terms, shield and file penalties) were run with the existing group and freeze masks, and a pass rule was written and committed (`5c061e3`) before any arm ran. Only the pawn structure arm passed. Mobility failed because its all-positions interval contains zero, the bishop pair and rook file arm because its natural interval lies wholly above zero, and the shield and file arm selected its start. The joint candidate is therefore the pawn structure arm (the joint run reproduced its parameter file byte for byte), checkpoint 50 of the run, frozen with its hash (`401cca8`) before `test.epd` was read once. The preregistered test gate was not met at the frozen K: the all-positions difference is negative (-0.000225, interval -0.000500 to +0.000048) but the natural stratum is wholly worse (+0.000480, +0.000264 to +0.000692). Per the preregistration no other candidate was taken from the test split. Stage 4 was still carried out because it is an offline check requested for the campaign, and it says nothing in favour of the candidate. The apply tool could not be run from the WSL path (unsigned script on a UNC path under the execution policy), so it was run on a local copy on the Windows drive without changing any policy, and the committed edit was made in the worktree and checked equal to the tool output.

**Broke / Fixed:** The applied build failed `mvn -B clean verify` twice before passing: five engine-core tests (pinned node counts, scores and two depth-8 best moves of equally winning moves, and one assertion written for the old DOUBLED_MG) and one tuner test that pins the production defaults of the four pawn terms. Each moved expectation was updated after a depth 6 to 12 probe on develop and on the candidate (the old goldens were reproduced exactly on develop, and the two moved best moves alternate among winning moves on both builds). No test was skipped or excluded by this work.

**Measurements:** Production evaluator MSE on the selection carve, start 0.12787198, candidate 0.12746963 (-0.00040236, interval -0.00074329 to -0.00007321). The gain sits in adjudicated results (-0.00076433, interval -0.00126684 to -0.00027562) while natural results are worse at the pooled K (+0.00026681 on the carve, +0.00048036 on `test.epd`, +0.00051755 on `singular-296`) and about equal at a K fitted for the natural stratum. `test.epd` all positions 0.12520819 to 0.12498317, `singular-296` all positions 0.13073219 to 0.13044004 (-0.00029215, interval -0.00046348 to -0.00012887). Displacement: isolated 14/7 to 5/4, doubled 0/13 to 5/9, connected 9/4 to 11/11, backward 0/0 to 14/13, no parameter at a bound, 824 parameters unchanged. Applied build: selection parity 0 differing of 29,750, production and tuner evaluator MSE equal on validation, the loaded candidate and the rebuilt build agree on all 29,750 selection positions, 902, 158, 44 and 206 tests with 0 failures including perft and mirror symmetry, bench 4,318,213 nodes against 4,439,253. No game was played, and no strength claim follows from any of this.

**Outcome (owner decision, 2026-12-10):** The offline rejection stands. The gate is not relaxed, no other checkpoint is selected with held-out data, K is not refitted to rescue the candidate, and no strength game is played. #481 is closed as a completed campaign without a promoted result. The exact applied candidate (parameter change `5bcd671` and the moved expectations `1f89b71`) is kept as tag `archive/texel-production-candidate-481`; the frozen parameter file, configuration and results are in `docs/engineering/investigations/2026-12-10-texel-production-campaign-data/`. Production parameters on develop are unchanged; only the reporting tools and the evidence were merged.

**Review of the six moved test expectations:** none weakens a correctness assertion. `NodeCountRegressionTest` (four node counts and five scores, best moves unchanged) and `SearchSwitchEffectTest` (9,579 to 6,548) pin the tree that the parameters produce. `SearchRegressionTest` P5 (c1d2 to c1c2) and E8 (g1g5 to h1g2) pin one of several equally winning depth-8 moves; the probes kept the win in both (+312 to +491 cp and +708 to +883 cp), so the pin moved and the property it guards did not. `EvaluatorTest.doubledPawnPenaltyFires` has its middlegame line flipped from "doubled at least spread" to "spread above doubled": it encodes the sign of `DOUBLED_MG` (0 on develop, where the comment still describes an older -2 bonus; 5 in the candidate), not a chess rule, and its endgame penalty assertion is unchanged. `SelectionProtocolTest` exists to fail when the production pawn defaults change, so its update is the intended signal.

**Limitation of the corpus-based tuning method:** This is the second time that a fit on this corpus improves error on adjudicated results while natural results get worse or stay flat (the first was the TEMPO signal in the #413 audit, which left both primary cells inconclusive). Pooled MSE is dominated by the adjudicated class (about 64 percent of training games, MSE about 0.18 against about 0.03 for natural results, and a fitted K of 1.79 against 0.05). A candidate selected on pooled error can therefore follow the adjudicated labels, which come from Vex's own evaluation at a resign or draw threshold. Which class is closer to the true game value is not established by this work, and neither class is claimed to be correct. Until a method can separate the two, an improvement in pooled corpus error is not evidence of a better evaluation by itself, and evaluation parameters are better judged by games.

### [2026-12-10] Replacement-policy restriction lifted for one four-way TT candidate

**Built:** Nothing in this entry. The evidence index row for #290 was relabelled: it was recorded as a "4-entry TT bucket policy", but `c9d20e6` kept the one-slot table and only refused a shallower colliding store (the #266 closing comment says the four-entry cluster was never built).

**Decisions Made:** The owner lifted the Phase 21 decision that authorized no new replacement-policy experiment (`dev-entries/phase-21.md`, the #290 rejection entry) narrowly, for one isolated four-way associative TT candidate. The earlier read-only assessment proposed deferral on an estimated 6 percent per-move occupancy at 5+0.05 and 16 MB; the owner rejected that basis because it ignores warm-table retention across moves and measures neither stores nor evictions of valuable entries. The candidate is prepared separately. No benchmark, match or merge is authorized by this decision, and the lift covers no other replacement-policy experiment and no multi-thread SPRT.

**Broke / Fixed:** None.

**Measurements:** None. The prior #290 figures stay as recorded (cold 16 MB depth 13 nodes -17.5 percent, warm 4 MB hit rate 27.2 to 24.2 percent, native SPRT [0, 10] H0 at 3,552 games, -1.66 Elo).

### [2026-12-10] Transposition-table architecture study closed without a new architecture

**Built:** Documents only. `docs/architecture/research/2026-12-10-tt-architecture-research.md` holds the study, `docs/architecture/research/2026-12-10-tt-architecture-prior-art.md` its prior-art survey, and `docs/engineering/investigations/2026-12-10-clean-context-mate-reuse-hypothesis.md` a hypothesis kept under #287. Issue #495 was opened for mate-range scores that pruning can leave without a proof. No engine code changed.

**Decisions Made:** The owner accepted the study's outcome. Conventional associativity is the preferred candidate for empirical qualification, and it is not yet a demonstrated improvement. A nine-bit history-context tag in the entry was not accepted, because a matching short fingerprint would authorize history-sensitive reuse without verifying the history, and a collision would change a search result. Prism and its split-plane variant were rejected on the cost analysis in the study. A five-entry quotient-coded bucket is recorded as conditional future research: its criterion (the node ratio of Hash 32 to Hash 16 at the chosen width, dropped when above 0.91) can be evaluated after conventional associativity qualifies, and meeting it authorizes no implementation. The clean-context mate-reuse idea stays a hypothesis under #287. The mate-range guard of #305, the fifty-move guard of #259 and the deferred status of #287 are unchanged. The eight-arm campaign drafted in the study is not scheduled.

**Broke / Fixed:** An independent source review refuted one lemma of the first draft for nodes entered by a null move, and refuted the transfer of the other to Vex's entries, since a mate-range score can come from selective search with no proof below it (#495). The premise that every stored score fits 21 bits turned out to be an expectation about the shipped evaluators and no property of the code: the evaluator is pluggable and unclamped. The study now says that a narrower score field needs a guard at the store.

**Measurements:** None. Every figure in the study is quoted from an earlier record or derived from a cost model, and the derived ones are predictions.

### [2026-12-10] Launcher options for the acceptance runs, ordering-fix preregistrations and two structural search candidates

**Built:**
- **PR #491 (merged, `b94f151`).** Opt-in two-sided resign for `sprt_linux.py`, `fixed_count_match.py` and `spsa_tune.py` (`resign_twosided`, no default entry). Override files for `sprt_linux.py` (`--new-param-overrides`, `--old-param-overrides`), with the engine echo check moved there from `fixed_count_match.py`. A `clipped` list in every SPSA `iteration_start` record.
- **PR #492 (merged, `c94bf6e`).** `tools/warm_tt_sequence.py`: fixed-depth searches of real games with one engine process per game and the table kept between moves, reporting node ratios, best-move agreement and the number of searches whose node count changed.
- **Draft PR #493.** Adaptive null-move reduction.
- **PR #494, closed unmerged.** PV-aware LMR with earlier eligibility, archived as `archive/pv-aware-lmr-494`.
- **A draft E-A configuration**, posted on #403 and not frozen.

**Decisions Made:**
- **#480's acceptance SPRT needed #491.** It was preregistered as the end vector applied as an override file on the baseline jar, and the native SPRT launcher had no override option. Two-sided resign stays off for #480, because that campaign was preregistered without it.
- **The new SPSA key changes no existing hash.** `resign_twosided` has no default entry so that existing configs keep their canonical form. Loading the #480 config and the recovery-loop config with the new code reproduces their recorded config hashes (`6cb8dd7d...` and `60239091...`).
- **The #489 and #490 qualifications were preregistered on the PRs before any run.** The rule, from the paired-opening results as the strength policy asks: fail if m + 1.645 x se < 0.5, where m is the mean pair score and se its standard error from the sample variance of the pair scores.
  - The rule is a bounded regression screen. A pass is not a non-inferiority result.
  - #489 adds a warm-table sequence: the first 40 games of the #469 SPRT PGN at depth 10, Hash 16. A zero count of changed searches means that the screen cannot test the mechanism.
  - The #489 text was amended twice the same day, before any run. The PGN location was wrong, and the bench equality became a recorded comparison. The amendments are stated in the comment.
- **#493 changes the reduction amount only.** R = 3 + depth / 6 + min(3, (staticEval - beta) / 200), and the null child depth is clamped at 0, because `alphaBeta` hands only a depth of exactly 0 to quiescence. The eligibility and safeguards stay as on develop. The #401 note of eligibility from depth 3 is not taken, because the threshold is a tuned parameter with a minimum of 4. The owner accepted it as a candidate for later qualification, with targeted zugzwang and tactical checks added to its validation.
- **#494 was held by the owner, then closed.** Its three failing expectations stay unchanged. A factor split was run on the three tests: earlier eligibility alone, and the PV step alone.
  - The root mate delay follows the earlier eligibility.
  - The extra nodes from LMP appear only when the two are combined.
  - Each factor alone makes one search on the ply 109 line return a principal variation two plies longer than the forced mate in six.
  - No narrower candidate was prepared, because neither single factor passes the mate suite.
  - The owner then closed #494 unmerged. The tested implementation failed. PV-aware LMR as a general mechanism is not rejected.
  - The exact candidate `61ac650`, its unchanged failing expectations and the factor findings are preserved in the annotated tag `archive/pv-aware-lmr-494`. The raw test logs are kept on the bench host with checksums.
  - No further LMR investigation is planned now.
- **The E-A configuration uses seed 20261223.** Its pairs were checked offline over 600 planned iterations from six starting points: no negative value, and every pair distinct. The preview is not evidence of what the optimizer will do, so the actual pairs and clips are recorded and checked during the run.

**Broke / Fixed:** The tools suite has one local error, `test_release_workflow`, which needs PyYAML (CI installs it). It fails the same way on develop.

**Measurements:**
- #491: 151 tests in the three launcher suites pass.
- #493: engine-core 904 tests, 0 failures. The node-count goldens move from 5536, 1274, 9579, 2729, 2056 to 5805, 1274, 7298, 2082, 1788, with the same five moves.
- #494: 904 tests, 3 failures, recorded on the PR.

### [2026-12-10] Production SPSA campaign (#480): null result at the acceptance SPRT cap

**Built:** The evidence folder `docs/engineering/investigations/2026-12-10-spsa-480-production-data/`, with `MANIFEST.md` and `SHA256SUMS`. It holds the SPSA config, log, iteration records and monitor files, and the acceptance SPRT's provenance, override file, wrapper and monitor files. The 10,000-game SPRT PGN and log stay in the run folder on the bench host and are listed by hash.

**Decisions Made:**
- **The candidate is not promoted.** The acceptance SPRT ([0, 5], cap 10,000, native, 5+0.05) reached its cap with LLR 0.393, inside the bounds of ±2.94. The preregistration in #480 says that H0 or the cap ends the candidate as a null result, so production parameters stay as they are. The 60+0.6 games, conditional on H1, were not played.
- **No retuning, no extension and no second SPRT.** The final vector is exactly the preregistered mean of iterates 81 to 100: `LMR_LOG_DIVISOR_X100` 181, `RFP_MARGIN` 80, `FUTILITY_MARGIN_DEPTH_1` 140, `RAZOR_MARGIN_DEPTH_1` 287. It was neither changed nor rounded differently.
- **Two-sided resign stayed off**, as preregistered.
- **The first SPRT launch did not start.** The host preflight measured a free host RAM minimum of 8,145 MiB against its 8,192 MiB floor. Following the WSL2 qualification precedent, the attempt was archived and the unchanged protocol was retried after a few minutes. The retry passed at 8,286 MiB.
- **Host memory pressure is recorded and not attributed.** The free host RAM minimum was 2,318 MiB during the SPSA and 2,590 MiB during the SPRT, with no swap at any point. A read-only inspection during the SPRT found the 12 engine JVMs (4.5 GiB private), the WSL VM (6.7 GiB private, of which Linux used about 5 GiB) and a browser (3 GiB) as the largest Windows allocations. The cause of the minima is not established.

**Broke / Fixed:** Nothing broke. No iteration was discarded and no game was forfeited, illegal or left unterminated.

**Measurements:**
- **SPSA:** 100 iterations and 6,400 games in 4 h 33.7 min; draw ratio 0.395; SD of the per-iteration plus/minus Elo difference 33.6.
  - Final theta +0.2636, -0.0227, -0.2468 and -0.2105.
  - No iterate at a range edge and no clipped perturbation.
  - Slopes over iterations 81 to 100: +0.0004, +0.0014, -0.0001 and -0.0035 theta per iteration.
- **SPRT:** 10,000 games, 2,983 wins, 2,895 losses, 4,122 draws for the candidate (50.4 percent), Elo +3.1 ± 5.2 (Cute Chess).
  - 5,000 complete pairs, mean pair score 0.5044, SE 0.0038, 95 percent interval -2.1 to +8.2 Elo.
  - `COMPLETE_CAP`.
  - 6 h 23 min from the first game; host CPU mean 49.2 percent.
- **What it shows:** no gain of the size the test was built for was established. A small effect in either direction is not excluded.

### [2026-12-10] Overnight qualification of #489: four steps done, the screen blocked by host memory

**Built:** Nothing merged. PR #498 fixes `tools/warm_tt_sequence.py`, which stopped at the first position with one legal move: Vex plays such a move without searching and prints no score. The fix records such a move as a forced row with 0 nodes. The #489 run folder on the bench host holds the jars, bench outputs, time-to-depth records, the warm-table sequence and results, and the prepared screen manifest.

**Decisions Made:**
- **The overnight plan ran in order, one workload at a time.** #480 came first. Its SPRT ended at the cap, so the 60+0.6 screen did not run. Then #489.
- **The #489 baseline is develop `aab23b8`, built once.** The preregistration names develop after #480's decision, and develop's engine sources are unchanged since `79edf3b`.
- **The bench difference was recorded and the sequence continued.** The candidate's bench differs from the baseline at 10 of 31 positions. The amended preregistration made bench equality a recorded comparison, so this did not stop the run. The preregistered expectation, that the change does nothing on a cold table, was wrong. The mechanism inside one search is inferred and not traced.
- **The forced-move failure was fixed, not worked around.** The warm-table step was rerun with the fix of #498, recorded by commit and hash. The stopped first attempt is archived.
- **The screen waits.** The host preflight refused at 3,403 MiB against the 8,192 MiB floor. The unchanged protocol was retried once memory recovered, checking every 10 minutes for 2 hours. Windows available memory instead fell steadily from 3,535 to 2,161 MiB with no workload running, while the per-process totals stayed level (about 18.1 GiB private, the WSL VM at 7.4 GiB). The consumption is not attributed.
  - Freeing memory (dropping caches, changing WSL settings, stopping processes) was outside the authorized scope, so the overnight plan stopped here as a genuine blocker.
  - #490 and the #495 attempt were not started.

**Broke / Fixed:** `tools/warm_tt_sequence.py` stopped on forced moves. The fix is in #498, not merged.

**Measurements:**
- **Verification:** `mvn -B clean verify` passed. engine-core 907, engine-uci 158, chess-engine-api 44 and engine-tuner 206 tests, 0 failures.
- **Bench, depth 13:** 4,439,253 nodes for the baseline against 4,363,463 for the candidate.
- **Native time to depth:** median ratio 0.984, PASS. The nodes differ, so this is a slowdown guard only.
- **Warm-table sequence:** 2,084 searches at depth 10.
  - Total node ratio 0.904; median per-search ratio 0.971.
  - 2,018 searches with a different node count; 1,336 with the same best move; 14 forced moves on each side.
- **Screen:** not played.

### [2026-12-11] #489 and #490 qualified, the #495 attempt finds nothing at the root, WSL resource settings changed

**Built:** Nothing merged into the engine. #497 (the #480 records) and #498 (the warm-table forced-move fix) were merged, both outside `engine-core` and `engine-uci`. The #489 screen ran from its prepared run folder. #490 was rebased onto `aab23b8` (`e8a06d2`) and taken through its four preregistered steps. A throwaway probe for #495 was run and removed; its source is on #495. The Windows `.wslconfig` was rewritten after the last measurement.

**Decisions Made:**
- **The host was rechecked after a restart, and the screens ran unchanged.** The restarted host had 13.5 GiB available. Before the first screen, a game was started on the host and took about 7 GiB, so the native steps waited until it closed. Each native step then passed its own preflight with at least 17.6 GiB free. No threshold, seed or setting was changed. The cause of the 2026-12-10 memory decline is not established.
- **#489 kept its overnight preparation.** The jars, the openings file and the seed were checked against the record (SHA-256 `eafe0a1d...4155`, `a044364e...f87a`, `1f055af4...41e5`, seed 20261221), and the copies of the match tools in the run folder were confirmed identical to the repository. Nothing was rebuilt or re-prepared. The watcher's hard stop was set to 3 hours, well above the expected 80 minutes. The value used for the overnight attempt was not recorded.
- **#490 shares #489's baseline jar.** That is the preregistered baseline. The baseline's depth-13 bench from the #489 run folder was reused, and the baseline jar was rerun once and reproduced its 4,439,253 nodes exactly.
- **The #495 attempt stopped at about 10 of its 30 minutes.** Two passes over the whole corpus found no candidate. Instrumenting `Searcher` to look below the root was outside the approved attempt.
- **The WSL resource settings were changed after all measurements.** The new `.wslconfig` keeps `networkingMode=mirrored` and adds `memory=12GB`, `swap=4GB` and `processors=16` under `[wsl2]`, and `autoMemoryReclaim=dropCache` under `[experimental]`. Before the change the VM ran with the defaults (about 15.6 GB of memory, 4 GB of swap, 16 processors). The only effective change is the memory cap. For `autoMemoryReclaim` the documentation gives `dropCache` as the default, so that key may change nothing. The settings apply after the next `wsl --shutdown`, which the owner runs. The WSL2 qualification (`docs/engineering/investigations/2026-11-24-wsl2-operational-qualification.md`) describes a VM with default resource settings. Qualified WSL runs made after the restart run on a 12 GB VM, and that difference should be recorded with them. The cap was not chosen as a remedy for the 2026-12-10 decline: during that decline the WSL VM's working set stayed at about 7.4 GiB.

**Broke / Fixed:** None.

**Measurements:**
- **#489 screen:** `COMPLETE_CAP`, 2,000 games, 1,000 pairs, no illegal moves. 636 wins, 560 losses and 804 draws for the candidate. Mean pair score 0.5190, se 0.00839, m + 1.645 x se = 0.5328: **PASS**. +13.2 Elo, 95 percent interval +1.8 to +24.7. PGN SHA-256 `baa634a8...9664`. Free host RAM 14,216 to 17,702 MiB, no VM swap.
- **#490 verification:** `mvn -B clean verify` passed on `e8a06d2`. engine-core 905, engine-uci 158, chess-engine-api 44 and engine-tuner 206 tests, 0 failures. Candidate jar `dcb7cc7d...e891`.
- **#490 bench, depth 13:** 4,439,253 nodes for the baseline against 4,202,593 for the candidate (-5.3 percent), with 26 of 31 positions different.
- **#490 native time to depth:** median ratio 0.976 (0.930 to 0.996) over 7 rounds, NPS ratio 0.978, **PASS**. The native node counts match the bench.
- **#490 screen:** `COMPLETE_CAP`, 1,000 games, 500 pairs, no illegal moves. 322 wins, 258 losses and 420 draws for the candidate. Mean pair score 0.5320, se 0.01211, m + 1.645 x se = 0.5519: **PASS**. +22.3 Elo, 95 percent interval +5.7 to +38.9. PGN SHA-256 `129f450b...8837`. Free host RAM 12,215 to 15,638 MiB, no VM swap.
- Both screens are bounded regression screens. Their intervals lie above zero, but neither was designed as a gain test, and neither result is a measured gain.
- **#495 probe:** 4,147 positions (the 40 games of the #489 warm-table sequence and the two EPD suites). Production searches were compared with searches with losing-capture pruning off. At depths 6 and 8 (16,588 searches), 114 production mate-range root scores occurred, all identical with the rule off. At depth 10 (8,294 searches) there were 70, also all identical. No candidates. The rule changed 3,871 and 3,108 root scores in the two passes.
- **Host memory, 10:18Z to 14:13Z (snapshots every 10 minutes during the runs):** available physical 6.7 to 18.7 GiB, the low point while the game ran; commit 18.7 to 31.4 GiB; nonpaged pool 923 to 1,093 MiB, a slow rise; paged pool 979 to 1,068 MiB; vmmemWSL working set 1.1 to 6.7 GiB. These are recorded as separate series. No cause is attributed from them.

### [2026-12-11] #489 merged, the incremental #490 verification fails on two mate pins, #493's CI failure diagnosed, #495 deferred

**Built:** #489 merged into develop (`0ba0aa7`), with #499 (documents) after it (`51a56af`). The standalone #490 candidate `e8a06d2` was published to its PR with a lease pinned to the previous remote head `3b7c6ed`, and kept as the annotated tag `archive/490-standalone-qualified`. #490 was then rebased onto `51a56af` as `3cccf01`, which is local and unpublished.

**Decisions Made:**
- **#489 merged on owner approval** after its five preregistered steps. #490's standalone pass was not enough to merge it, because both changes touch move ordering and were each screened alone against `aab23b8`.
- **#490 is qualified incrementally against #489 alone.** The plan is full verification, the depth-13 bench and a 1,000-game screen with the established rule, settings and thresholds. Seed 20261226 was checked as unused (20261223, 20261224 and 20261225 are taken or reserved) and is held for the screen.
- **The incremental sequence stopped at verification.** Two `MateTtRepetitionRegressionTest` pins fail only for the combination (details under Measurements). The bench and the screen were not run, and the seed stays unused. The ply 123 pin is stale: the same mate is found earlier. The ply 109 warm repeat pin guards the #287 property that a warm table does not degrade the result, so relaxing it would weaken that guard. Re-pinning both, treating ply 109 as an interaction defect, or deferring #490 is left to the owner.
- **#493's CI failure is a wall-clock test meeting a slower mate discovery.** `UciGoMateTest` waits 30 s for two more iterations after the first longer mate. With the adaptive reduction, that mate appears at depth 12 in place of depth 9, and depth 14 cannot arrive inside the window. The search does not end, which contradicts the test's message. No code or test was changed. The tactical cost belongs to the targeted checks the owner attached to #493's qualification. A decoupled form of the test is decided when #493 is qualified, without loosening what it proves.
- **#495 deferred by owner decision**, with the negative bounded attempt as its recorded result. No pruning fix is authorized.
- **No new baseline is frozen yet.** The freeze follows the #490 decision. If #490 is deferred, develop `51a56af` (#489 alone) is the new baseline. The associative TT handoff waits for that freeze.

**Broke / Fixed:** None. The incremental #490 build failed verification and was not changed.

**Measurements:**
- **Combined #490 verification (`3cccf01`):** engine-core 910 tests, 2 failures, both in `MateTtRepetitionRegressionTest`. The class passes on `51a56af` (5 of 5) and passed on `e8a06d2` alone.
- **What the failing assertions read, `51a56af` against `3cccf01`:**

| Search | `51a56af` | `3cccf01` |
|---|---|---|
| ply 109, warm repeat search | e6e5, mate in 6 (11 plies), depth 10 | d4e3, mate in 7 (13 plies), depth 11, line ends in mate |
| ply 123, FEN only, forced g7f6, depth 13 | +1116 cp at depth 13 | mate in 8 (15 plies) at depth 12, line ends in mate |

- In both searches the ply 109 warm first search and the cold search are unchanged (mate in 6, depth 10), and so is the ply 123 mate distance at depth 14 (mate in 8). Both new lines pass through the quiet queen promotion `f2f1`, which is the move #490 reorders. This mechanism is inferred, not traced.
- **#493 trace** (`go mate 2` on `1N3B2/5p2/2R2p2/1p1kpp2/1P2rp2/2P1pB2/2P1P1K1/8 w - - 0 1`, where only a mate in 3 exists): the baseline jar `eafe0a1d...4155`, whose engine is identical to #493's base `e7dedb9`, first reports the mate in 3 at depth 9 (134,256 nodes, 0.4 s). `e95b15d` first reports it at depth 12 (7,987,945 nodes, 13.4 s), then depth 13 at 42.5 s.

### [2026-12-11] #490 deferred, new engine baseline frozen at develop `51a56af`

**Built:** A new baseline jar was built from a clean detached worktree at develop `51a56af` and passed `mvn -B clean verify`. The combined #490 candidate `3cccf01` is kept as the annotated tag `archive/490-combined-on-489`, with its failing-test evidence in the tag message. The standalone candidate stays at the head of PR #490 and as `archive/490-standalone-qualified`. A bounded diagnostic plan for #493 was posted on its PR and has not been run.

**Decisions Made:**
- **#490 deferred by owner decision.** The ply 123 expectation of `MateTtRepetitionRegressionTest` is stale. The ply 109 warm-table mate distance (a mate in 7 on the repeat search where develop keeps the mate in 6) is a genuine regression against the current test contract. Neither test was changed. No further #490 investigation is planned now. PR #490 stays open with its standalone qualification, and the held seed 20261226 was never used.
- **The Phase 24 baseline moves to develop `51a56af`, which is #489 alone.** It replaces `79edf3b`, frozen on 2026-12-10. Later candidates, including the associative TT qualification, measure against this jar and leave production unchanged.
- **#493: the test deficiency and the tactical regression are separate findings.** The wall-clock `UciGoMateTest` check is not extended, because a longer timeout would hide the 59.5 times larger node count to the same mate. The plan tests the reduction terms, the clamp to quiescence, the interaction with the mate-window guard, and the other selective rules. It runs on WSL, takes at most 90 minutes, and uses throwaway variants only.

**Broke / Fixed:** None.

**Measurements (the baseline record):**

| Identity | Value |
|---|---|
| Develop commit | `51a56af` (engine sources and POMs identical to `1a41ce8`, the #489 candidate qualified on 2026-12-10 and 2026-12-11). The only engine change since `79edf3b` is #489's `Searcher` root ordering |
| Baseline jar | `engine-uci-0.8.0.jar` built from `51a56af`, SHA-256 `316641aba76718fcfb9bac761aa9b295ec248691f0408f1ab2659a2b8be86c29`. Its 805 class files are identical to the #489 candidate jar `a044364e...f87a` of the native time to depth and the 2,000-game screen |
| Verification | `mvn -B clean verify` at `51a56af`: engine-core 907, engine-uci 158, chess-engine-api 44, engine-tuner 206 tests, 0 failures |
| Bench signature | depth 13, 31 positions, Hash 16, Classical, 4,363,463 nodes, per position identical to the #489 candidate bench |
| Core parameter source | `engine-core/.../eval/EvalParams.java` blob `eb9f20ed50839e2b38e62030506ff1bb06db4fba` (unchanged) |
| Tuner parameter source | `engine-tuner/.../tuner/EvalParams.java` blob `720132b0dd3cc023f2f15f15b5750e496c693874` (unchanged) |

Per-position bench nodes, positions 1 to 31:
```
177351 237719 8848 235395 69799 246524 72493 174476 142697 90780 200886 110225 25030 72909 201279 90013
176494 81872 381789 57409 35986 303271 82307 81190 39391 73437 36342 23142 163646 346289 324474
```

The search keys exposed through `--param-overrides` keep the values and ranges recorded for `79edf3b` on #480. #480's candidate was not promoted, and no parameter source changed. UCI option defaults of the jar: Hash 64, PawnHashSize 1, MultiPV 1, MoveOverhead 30, Threads 1, Contempt 0, EvalType Classical, OwnBook false, Ponder false, SyzygyOnline false, SyzygyProbeDepth 1, Syzygy50MoveRule true, BookDepth 20, BookVariance 50, NnueDebug false, StrictNnue false. Matches and benches set Hash 16 and the option list of their manifests explicitly.

Not in the baseline, and kept recoverable: #490 (deferred), #493 (diagnosis planned), #470, #472, #475 and #476 (open drafts). #494 is archived. The associative TT candidate is rebased onto `51a56af` in its own worktree and has not been compiled or run against this baseline.

### [2026-12-11] Associative TT qualification concluded: no width selected, direct-mapped table kept

**Built:** Nothing in engine code. The bucketed table candidate (widths 1, 2 and 4 chosen per JVM by `-Dvex.tt.ways`) was rebased onto `51a56af`, compiled, tested and run through stages S0 to S2 of the version 2 plan on native Windows (platform amendment 2.1, recorded before any measurement). Two defects of the candidate were found and fixed on the experimental branch: a test class that had never compiled, and the `SearchSwitches` whitelist rejecting `-Dvex.tt.ways`. The results, the raw data of the 56 guarded runs and the incomplete attempts are in `docs/engineering/investigations/2026-12-09-chess22k-comparative-assessment.md` and `docs/engineering/investigations/2026-12-11-tt-bucket-width-qualification-data/`. The final experimental tip `45c7020` is the annotated tag `archive/tt-bucket-width-qualification-20261211`, and the candidate before the rebase, `fb28162`, is `archive/tt-four-way-bucket-on-407a1b4`. Both tags are on origin. The experimental branch and its worktree were removed after the tags and this documentation were verified on origin.

**Decisions Made:**
- **No width is selected, by the preregistered rule, and the production direct-mapped table is unchanged.** Width 2 was screened out at S1 (lower node totals in only 3 of 6 sequences at each Hash, the rule needs 4). Width 4 passed S1 and went through S2, where E1 and E2 disagree: nodes and time to depth fall at Hash 64 (-58.4 percent nodes, time ratio 0.390) and rise at Hash 16 (+46.5 percent nodes, time ratio 1.550). The rule resolves that as no selection. The owner accepted the outcome on 2026-12-11. It is a recorded null result and is not retried.
- **E4 is ambiguous and the outcome does not depend on it.** The rule names no run and no metric for the Hash 256 check. Read on the warm depth 13 run, width 4 is worse than width 1 by more than the warn line (+18.7 percent nodes) and would be dropped. Read on the warm depth 15 run (-47.1 percent) or the cold depth 13 run (-25.0 percent), it would not. Neither reading changes the selection outcome.
- **Deterministic hash size dependent search variation is kept apart from measurement noise.** Counter runs are deterministic (one thread, same jar, flags and input), so the swing of the direct-mapped table across Hash sizes (cold sequence 0: 16.6, 11.0 and 21.5 million nodes at Hash 16, 64 and 256) is variation of the search itself, and it is as large as the differences between widths. Wall time noise only enters the timing runs and is small against the effects (timing rounds agree within about 8 percent). A width effect on nodes to a fixed depth cannot be separated from the table-content variation with these runs.
- **Not run:** stage S3 and the D3 contamination evaluation, depth 15 timing, strength matches, any further TT experiment or alternative architecture. Two considerations are deferred in the investigation record (cache-line alignment after a width is selected, and Hash 16 against Hash 32 sensitivity before any quotient coding).
- **WSL restart.** The owner restarted WSL with `memory=12GB`, `swap=4GB`, `processors=16` and `autoMemoryReclaim=dropCache` during S2. 35 guarded runs preceded it and 21 followed. The interrupted run was repeated, the three interrupted attempts are kept as incomplete evidence, and no resource gate was relaxed.

**Broke / Fixed:** The warm table driver stopped on a forced mate found before the requested depth. It now accepts an early end only for a mate range score (fixed on the experimental branch, `c544a99`). The paired gate's `-MinFreeMiB 4096` floor and the 15 percent CPU threshold were applied unchanged.

**Measurements:**

| Item | Result |
|---|---|
| Baseline and equivalence | Reference jar `316641ab...` (develop `51a56af`) and the candidate with width 1 give 4,363,463 bench nodes with all 31 positions equal, and signature rows equal in every column except `elapsed_ns`. Paired gate reference against width 1: median time ratio 0.9893, same nodes |
| Paired gate against width 1 (31 positions, depth 13, Hash 16) | Width 2 0.9925, width 4 1.0136, both PASS. NPS ratios 0.9647 and 0.9368 |
| Warm S1, depth 13, nodes against width 1 | Hash 16: width 2 -2.0 percent (3 of 6 lower), width 4 +46.5 percent (2 of 6). Hash 64: width 2 -34.9 percent (3 of 6), width 4 -58.4 percent (5 of 6) |
| Fresh evictions of a deeper entry per 1,000 stores, warm | Hash 16: 84.2 (width 1), 27.4 (width 2), 11.1 (width 4). Hash 64: 38.1, 3.4, 0.054 |
| S2 warm timing, width 4 against width 1, 5 paired rounds | Hash 16 median time ratio 1.5502 (NPS ratio 0.9453, nodes ratio 1.465). Hash 64 median time ratio 0.3897 (NPS ratio 1.0665, nodes ratio 0.416) |
| S2 counter runs, width 4 against width 1 | Warm depth 15: -56.9 percent (Hash 16), -42.5 percent (Hash 64), -47.1 percent (Hash 256). Warm depth 13 Hash 256: +18.7 percent. Cold depth 13: -1.6 percent (Hash 64), -25.0 percent (Hash 256) |

### [2026-12-11] Adaptive null-move reduction (#493) rejected after the bounded diagnosis

**Built:** Nothing merged. A throwaway worktree at `51a56af` with `e95b15d` applied, a static switch for the reduction rule and a counter of null-move attempts at watched positions. The patch, the probe and the raw output are on #493 (comment of 2026-12-11). The worktree was removed afterwards.

**Decisions Made:**
- **The `UciGoMateTest` failure and the tactical regression are separate findings.** The test is tied to wall-clock time. It was not changed, and its timeout was not extended, because a longer timeout would hide the second finding.
- **Two mechanisms explain the slower mate discovery.** The margin term gives the defending side the full +3 plies when its static evaluation sits far above a very low null-window beta. The null child then lands in quiescence at depths 4 to 7, which cannot see a quiet mating threat. On the target position every null move of the mated side at ply 1 fails high (4 of 4, 3 children in quiescence), against 2 of 2 at a mean child depth of 3.5 on develop. The mate-window guard plays no part, because beta is an ordinary score before the first mate.
- **The candidate is rejected as written.** Removing the margin term and flooring the null child at depth 1 removes the large outliers, but a mate is still lost within depth 12 and two arrive one ply later. That corrected rule would be a different candidate with its own full qualification. It is not proposed in this batch, and no strength campaign was run.
- **The broader selective-rule ablations were not run.** The two mechanisms were already isolated. Compute used was about 39 minutes of the 90-minute ceiling.

**Broke / Fixed:** None.

**Measurements:**
- **Target position, first iteration with the mate in 3** (16 MB, one thread): develop rule depth 9 (135,530 nodes). #493 depth 12 (9,384,247, 69.2x). No margin term depth 9 (186,763). Develop rule plus margin depth 13 (15,879,818). #493 with the child at depth 1 or more depth 10 (887,269). Both corrections depth 9 (186,769).
- **Mate suite**, 50 positions, depth cap 12, 45 solved by both: #493 later on 5, same on 39, earlier on 1, median node ratio 1.00, total 115x, worst #3 (14,614 to 595,434,966 nodes, depth 5 to 12). No margin term: total 1.83x, worst #3 217x. Child at depth 1 or more: total 70.5x, worst #43 336x. #28 is solved at depth 10 on develop and by no variant within depth 12.
- Case study: `docs/engineering/investigations/2026-12-11-adaptive-nmp-mate-discovery.md`.

### [2026-12-12] Equilibrium evaluation candidates #475, #472 and #470 qualified alone against `51a56af`

**Built:** Nothing merged. Each branch was rebased onto `51a56af`. Each rebase only had to resolve a conflict in `dev-entries/phase-23.md` where both sides appended entries, and no code changed. The original heads and the tested commits are annotated tags on origin (`archive/<pr>-original-<sha>`, `archive/<pr>-tested-on-51a56af`). Each candidate was preregistered on its PR before any timing or match evidence, with its own unused seed (20261227, 20261228, 20261229). The records are in `docs/engineering/investigations/2026-12-11-eval-candidates-screen-data/`. The rebased branches were not pushed. The PRs still show the original heads, which the `original` tags also keep.

**Decisions Made:**
- **Verification uses the owner's criterion:** correctness contracts must hold, and search-tree pin changes are recorded. #475 and #470 passed with no failure.
- **#472 failed one pin.** `MateTtRepetitionRegressionTest` ply 109 pins the warm search's discovery depth at 10, and the candidate reaches it at 12 (11 on the repeat). It gives the same mate in 6, never `e6f6`, and the cold search stays at depth 10. Every mate-distance and move assertion holds. This was classified as a search-tree pin change, unlike #490, whose warm repeat search returned a longer mate, which breaks the contract. It is recorded that the warm table finds this mate later than the cold table on #472. CI passed on the original head, so the failure is inferred to come from the combination with #489. That is the only engine change between the two bases that alters search behaviour, but it was not isolated directly. No test was edited, and merging would need the pin changed by owner decision. #472 also carries its own earlier test changes: P7 accepts either of two documented winning moves, and the `SearcherTest` move-ordering check runs with all switches off, so it no longer exposes the #477 root score that #478 pins.
- **Only #475 gives a positive indication.** All three pass the bounded regression screen. #475's 95 percent interval lies above zero. #472 and #470 have negative point estimates and intervals that reach losses of about 16 and 19 Elo. A screen pass is not a confirmed gain, and nothing is promoted without the owner.
- **Combined qualification is not warranted now.** Only one candidate shows a positive signal, so there is nothing to combine it with.

**Broke / Fixed:** None. #472's time to depth warned and did not fail.

**Measurements:**

| | #475 blocked passer | #472 queen king-zone weight | #470 queen pawn threat |
|---|---|---|---|
| Verification (core, uci, api, tuner) | 912, 158, 44, 209, 0 failures | 911 (1 pin failure), 158, 44, 206 | 908, 158, 44, 206, 0 failures |
| Bench nodes, depth 13 (baseline 4,363,463) | 4,360,731, 30 of 31 differ | 4,468,383 (+2.4 percent), 25 differ | 4,286,733 (-1.8 percent), 14 differ |
| Native time to depth, median ratio | 0.992 (0.976 to 1.002), PASS | 1.037 (1.007 to 1.048), WARN | 0.995 (0.965 to 1.021), PASS |
| Screen W-L-D, `COMPLETE_CAP` | 671-577-752 | 586-615-799 | 595-636-769 |
| Pair score counts 0 / 0.25 / 0.5 / 0.75 / 1 | 85 / 208 / 349 / 244 / 114 | 92 / 232 / 362 / 241 / 73 | 97 / 229 / 375 / 216 / 83 |
| m, se, m + 1.645 se | 0.5235, 0.00880, 0.5380 | 0.4928, 0.00842, 0.5066 | 0.4898, 0.00853, 0.5038 |
| Rule | PASS | PASS | PASS |
| Elo, 95 percent interval | +16.3 (+4.3 to +28.4) | -5.0 (-16.5 to +6.4) | -7.1 (-18.8 to +4.5) |
| Free host RAM during the screen | 9,421 to 12,671 MiB | 8,611 to 12,251 MiB | 8,604 to 11,480 MiB |

Every screen validated as `COMPLETE_CAP` with 2,000 games, 1,000 complete pairs, no illegal move, no disconnect and no time loss. VM swap stayed at a constant 356 KB during all three. Every preflight passed on its first attempt.

**Outcome (owner decision, 2026-12-12):** #493, #472 and #470 were closed. Their original and tested commits are kept as the annotated `archive/` tags on origin, and their branches and worktrees were removed after the tags were verified. #475 went on to acceptance.

### [2026-12-12 to 2026-12-14] #475 accepted, and the v0.8.1 candidate qualified against the published v0.8.0

**Built:** No production merge. The candidate holds every engine change since v0.8.0, each merged with its own evidence:
- #467, the tuner tool fixes, with an `Evaluator` refactor of the pawn-attack term.
- #471, incremental pawn hashing.
- #473, node accounting, which also adds the diagnostic `--bench-node-accounting` flag and leaves default search unchanged.
- #489, root TT move ordering.
- #475, the blocked passed-pawn bonus.

Records are in `docs/engineering/investigations/2026-12-15-release-081-qualification-data/`. The tested commit `7c1570d` was pushed to the #475 branch with a lease pinned to its former head `87515e8`. A local integration branch `release/0.8.1-candidate` at `bfc4afe` (develop `f6cc87f` plus `7c1570d`, `--no-ff`) was built and qualified. It is not pushed. The run folders on the bench host are `sprt-475-20261212`, `sprt-475-20261213`, `ltc-475-20261213` and `release-081-20261215`. Registrations and results are on #475 and #504.

**Decisions Made:**
- **The first acceptance SPRT was interrupted, not read.** It was stopped for a host shutdown through the stop file after 964 games, with LLR 0.375 and no boundary crossed. It is classified as an interrupted run. Cute Chess 1.5.1 cannot resume, so the owner approved a fresh, independent SPRT with seed 20261232. The 964 games were not pooled into it.
- **#475 meets the Phase 24 acceptance rule.** The restarted SPRT accepted H1, and the 60+0.6 confirmation passed (seed 20261231). Its first launch failed the CPU preflight, and its records are kept in `out/attempt-1-preflight-failed/`. Host contention late in the SPRT and during the confirmation is recorded as a caveat. It is not a validity failure, and both runs validated clean.
- **The integration carries the tested engine code.** `git diff 7c1570d bfc4afe` over all four modules' sources and POMs is empty, and the depth-13 bench equals the tested #475 jar on all 31 positions.
- **The cumulative comparison followed the v0.7.0 method:** the published jar, checked against its release `.sha256`, as reference, `noob_3moves.epd`, and SPRT [0, 5]. The first launch failed the CPU preflight by 0.15 percentage points. One unrelated background agent used about one core. It was not touched, and the second attempt passed.
- **Release steps are left to the owner:** merging #475, the version bump, the tag and publication.

**Broke / Fixed:** None.

**Measurements:**

| Run | Result |
|---|---|
| #475 acceptance SPRT, restart (seed 20261232) | H1 at 3,177 games, LLR 2.96, W-L-D 1051-902-1224, pair Elo +16.2 (+6.9 to +25.5). 36 consecutive samples below the 8,192 MiB floor in the last 19 min (minimum 6,497 MiB) |
| #475 confirmation, 60+0.6 (seed 20261231) | `COMPLETE_CAP`, 400 games, 107-82-211, **212.5 of 400** (rule at least 200), pair Elo +21.7 (-0.7 to +44.3). 30 samples below the floor (minimum 6,518 MiB) between 18:29Z and 19:27Z, CPU maximum 95.1 percent |
| v0.8.1 candidate verification | 912, 158, 44 and 209 tests, 0 failures. Jar `fd9e0884...5c60` |
| Bench, depth 13 | v0.8.0 4,439,253 nodes, candidate 4,360,731 (30 of 31 positions differ) |
| Native time to depth against v0.8.0 | PASS, median ratio 0.953 (0.941 to 0.976), NPS ratio 1.031 |
| Cumulative SPRT against v0.8.0 (seed 20261233) | H1 at 979 games in 40 min, LLR 2.95, W-L-D 366-235-378, Elo +46.8 ± 17.1, pair interval +29.7 to +64.1. Stopped early on a boundary, so the estimate overstates the gain. 8 samples below the floor (minimum 7,626 MiB) |

### [2026-12-15] Resumable SPRT assessment and the next evaluation SPSA proposal

**Built:** `docs/engineering/investigations/2026-12-15-resumable-sprt-feasibility.md`. Nothing was implemented, and no tuning or fitting was run.

**Decisions Made:**
- **Resumable SPRT is feasible with the current tools.** Use a thin segment supervisor over Cute Chess 1.5.1: a fixed opening schedule with `start=`, an append-only ledger of validated segments, the cumulative LLR from the existing port of the Cute Chess model, and an incomplete segment discarded and replayed. The guarantees hold without a model change (the simulation in the note). Fastchess documents a resume, but it was not verified here, and switching to it would change the qualified pipeline. Estimated effort is 1 to 1.5 days. Awaiting approval.
- **The proposed evaluation group is reconciled with #472.** The four king-attack weights and `HANGING_PENALTY` were set on 2026-04-12 (`67c6c61`) from CLOP runs whose result columns were later found to be read in the wrong order (#426). They therefore have no sound game record:
  - knight 5 to 6, bishop 3 to 2, rook 9 to 12, queen 5 to 0, hanging 52 to 40.
  - `KING_SAFETY_SCALE` (100) was set by hand.
  
  `ATK_WEIGHT_QUEEN` stays out of any SPSA group. Production sits at the meaningful floor of 0, and the only game record, 0 to 4 in #472, is -5.0 Elo (-16.5 to +6.4). An offline sign is not evidence of a game gain. `ATK_WEIGHT_BISHOP` (2) also stays out: the loop's minimum radius of 4 would put half of its range at negative weights.
- **Proposed design.** Stage 0 is one 2,000-game paired screen of the pre-CLOP phase B values (knight 5, bishop 3, rook 9, hanging 52) against production, through `--param-overrides` with no code change. It tests whether the region has headroom worth an SPSA. Bishop stays in Stage 0 because Stage 0 tests the CLOP bake as a whole, not the SPSA group. The decision rule for 2,000 games (pair interval about ±11 Elo):
  - If the 95 percent interval lies wholly above zero, the reverted vector itself goes to the Phase 24 acceptance, which is cheaper than an SPSA.
  - If it lies wholly below zero, the region is sensitive and Stage 1 may run.
  - If it contains zero, no SPSA is run, because a gain small enough to hide in that interval could not be confirmed affordably.
  
  Stage 1, only if Stage 0 allows it, is the qualified loop of #480 unchanged on `ATK_WEIGHT_KNIGHT` (6, radius 4), `ATK_WEIGHT_ROOK` (12, radius 4), `KING_SAFETY_SCALE` (100, radius 20) and `HANGING_PENALTY` (40, radius 12): 100 iterations of 64 games, followed by the Phase 24 acceptance. Two caveats:
  - The attack weights and the scale act through the same `SAFETY_TABLE` lookup, so the group is partly redundant and poorly conditioned.
  - #480 found no detectable gain from 6,400 SPSA games near hand-set constants.

**Broke / Fixed:** None.

**Measurements:** Stage 0 costs about 1.3 h. Stage 1 costs about 4.5 h for the SPSA, up to 6.5 h for the acceptance SPRT and 3.3 h for the confirmation.

### [2026-12-15] v0.8.1 published, and Stage 0 finds the pre-CLOP vector weaker

**Built:** #475 merged into develop (`b31e2ea`). Its engine sources equal `7c1570d` and `bfc4afe` across all four modules and the POMs. v0.8.1 was published from master `fbae178` (tag `v0.8.1`):
- **Release prep:** #506, the five POMs at 0.8.1, the dated CHANGELOG section and the README.
- **Workflow:** run 49455546234 built a verified draft.
- **Back-merge into develop:** #508 (`583a9b6`).
- **Published:** 2026-12-15 03:38Z, titled "Vex v0.8.1 — Search Efficiency and Positional Evaluation" by owner decision.
- **Assets:** `engine-uci-0.8.1.jar` `360c6b38178b38878960a28550e3e1341d5eca85698c3c11cbcfcb08c9663843`, its `.sha256` file, and `release-manifest-0.8.1.json` naming source `fbae178`.

Stage 0 ran as registered on #509. Its records are in `docs/engineering/investigations/2026-12-15-stage0-preclop-data/`.

**Decisions Made:**
- **Release gates.** The source differs from `bfc4afe` only in the five POM version lines, `CHANGELOG.md` and `README.md`. Both the local build and the CI-built release jar:
  - have the same 831 files as the qualified jar `fd9e0884`, with all 805 class files byte-identical;
  - search 4,360,731 nodes at depth 13, equal to `bfc4afe` on all 31 positions.

  In the local build, only the version metadata and the build timestamps differ. The CI jar's `MANIFEST.MF` also differs in format (`Created-By: Maven JAR Plugin 3.5.0`, `Java-Version`, `Build-Jdk-Spec`, no timestamp in `pom.properties`). The published v0.8.0 jar has the same CI format. `Main-Class` is identical, and `Implementation-Version` differs only in the version number. The published assets are byte-identical to the verified draft. The v0.8.0 and v0.7.0 tags and v0.8.0's assets are unchanged.
- **The second launch of the cumulative SPRT is accepted by the owner as a documented procedural deviation.** The release notes report the result with its game count and state that host contention may explain part of the observed difference.
- **Stage 0.** The pre-CLOP phase B vector (knight 5, bishop 3, rook 9, hanging 52) is weaker than production. The pair interval lies wholly below zero. The values set by the CLOP bake have no sound tuning record (#426), but they are now measured in games as better than their predecessors. Strength is sensitive to these parameters over moves of this size. As registered, this does not show that an SPSA near production would gain anything, and none was started.
- **Redundancy between the attack weights and the scale.** The penalty is `SAFETY_TABLE[clamp(sum of attackers x weight, 0, 31)] x KING_SAFETY_SCALE / 100`, and the table grows roughly quadratically. Multiplying every weight by k is therefore close to multiplying the scale by k squared, apart from the cap at index 31 and integer rounding. Tuning the weights and the scale together leaves one direction almost unidentifiable. The weights are also small integers on a coarse index. The four-parameter Stage 1 group of the previous entry is withdrawn. If an evaluation SPSA is wanted, the group that avoids the redundancy is `KING_SAFETY_SCALE` (100, radius 20) with `HANGING_PENALTY` (40, radius 12). Both are fine-grained, and they act on different terms. The attack weights are held at the values Stage 0 just supported. Given #480's null result and this group's likely small headroom, the campaign is not recommended ahead of other work. It is recorded as the preferred design if one is approved.

**Broke / Fixed:** None.

**Measurements:**

| Run | Result |
|---|---|
| Release prep verification | 912, 158, 44 and 209 tests, 0 failures. CI passed on #506 and #508 |
| Stage 0 (seed 20261234, 5+0.05, 2,000 games) | `COMPLETE_CAP`. Pre-CLOP 591-663-746 (48.2 percent). Pair counts 100 / 237 / 365 / 231 / 67. Pair Elo **-12.5 (-24.0 to -1.1)**, m + 1.645 se = 0.4958 |
| Host during Stage 0 | preflight passed at 8,928 MiB and 5.9 percent CPU. Before launch, free memory had been below the floor (8,071 MiB) and recovered within about 13 minutes of watching. During the run, 140 of 141 samples were below the 8,192 MiB floor (minimum 5,547 MiB), mean CPU was 45.5 percent and VM swap stayed at 0. Both sides ran the same jar, and no game was lost on time |

### [2026-12-15] Phase 24 closed: both campaigns ended in null results, v0.8.1 accepted, evaluation SPSA shelved

**Built:** No engine change. `docs/superpowers/plans/2026-12-15-segmented-sprt-supervisor.md` is the implementation plan for pausing and resuming an SPRT. The owner approved it on 2026-12-15 with one correction, that an invalid segment is quarantined and never counted. Its native drill needs a separate approval. Nothing of it is implemented at the closure. The resumable SPRT assessment got a correction on selection bias, with `length_bias.py` next to it.

**Decisions Made:**
- **The exit condition is met.** It asked for a promoted parameter set or a recorded null result from each campaign. #480 (search SPSA) ended at its acceptance cap without a promotion, and #481 (Texel) failed its offline test gate. Production parameters are unchanged by both.
- **The strength changes that shipped were structural.** #489 (root TT move ordering) and #475 (blocked passed pawn) are in v0.8.1, and the owner accepted that release (#504). The other engine candidates of the phase were rejected, closed or deferred, as their entries above record.
- **Stage 0 accepted (#509).** Production outperforms the tested historical parameter group, -12.5 Elo (-24.0 to -1.1) for the historical values. It does not establish a local optimization opportunity around production.
- **The evaluation SPSA is shelved and not launched.** The two-parameter design (`KING_SAFETY_SCALE` 100 with radius 20, `HANGING_PENALTY` 40 with radius 12) stays in the deferred list of #403. Its description is in the previous entry. Reopening it needs new evidence of headroom near production and a separate approval.
- **No phase follows automatically.** Phase 25 is not allocated. The v0.9.0 direction is a separate owner decision. Until then, repository-wide decisions go to `dev-entries/misc.md`.

**Left open, unchanged by the closure:** the drafts #476, #478 and #490, and the issues #287, #477 and #495. None of them is queued.

**Broke / Fixed:** The assessment had called discard and replay unbiased. It is not exactly unbiased when a segment's score is correlated with its duration. The estimated shift is about 0.0002 LLR per interruption on the #475 data. A pause at a completed segment boundary avoids it.

**Measurements:** None beyond the entries above and the bias estimate. No game was played for the closure.
