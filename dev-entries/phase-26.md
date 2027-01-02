# Phase 26. NNUE Qualification and Default Adoption

Opened 2027-01-01 by the owner, after the release of v0.10.0. Phase 25 had closed on 2026-12-23 with stronger networks and no new default (`dev-entries/phase-25.md`). This phase takes up what its exit table left unmet.

The first two entries below were written in `dev-entries/misc.md` on the day the phase opened and moved here. Their text is unchanged.

## Plan

**Objective.** Deliver the strongest practical configuration of Vex to users who download it and change nothing.

**Baseline.** The released v0.10.0: Classical is the default evaluator, and Empyrean I is bundled as the optional one.

**Target release.** v0.11.0, only if an improvement is demonstrated. Since 2027-01-02 that means more playing strength than v0.10.0 with Empyrean I, in addition to the new default.

**Scope.**

- The assessment of `h512_s8_a` as the replacement of Empyrean I.
- External strength calibration of the released evaluators and, if it qualifies, of `h512_s8_a`.
- The qualification of a network as the default evaluator.
- Since 2027-01-02: the cause of the memory use of `h512_s8_a` with four threads and the vector module, and whether the network can be qualified as the next generation after Empyrean I. It has no such name before it is qualified.
- What a default network needs from the distribution. A plain `java -jar` starts Vex without the vector module, so this includes how Vex is started and packaged.

Replacing the network and adopting a default are two questions with separate gates. A justified replacement of Empyrean I is a result of its own, also when Classical stays the default.

**Outside this phase.** History pruning and other search work stay under `docs/engineering/search-development.md`. The next network architecture, more endgame supervision and tablebases inside the search (#621) are deferred directions and no commitments of this phase.

**Registration.** The rules, limits, stages and the next step for every outcome are in `docs/superpowers/plans/2027-01-01-strength-cycle-after-v0100.md`. The frozen suite, openings and scripts are in `docs/engineering/investigations/2027-01-01-default-network-assessment-data/`. Nothing of them is repeated here.

**Work of the phase.**

| Work | State | Record |
|---|---|---|
| Registration of the assessment | merged 2027-01-01 as `8e76218b` | #651 |
| Repairs after the first rehearsal | merged 2027-01-01 as `73db4751` | #652 |
| Rehearsal of the native tooling | first run failed, second run passed, both 2027-01-01 | section 4.10 of the plan, entries below |
| Stage 1, screening | closed 2027-01-01. Both networks pass | #653, #655, `docs/engineering/investigations/2027-01-01-default-network-assessment-results/README.md` |
| Stage 2, native session | run on 2027-01-01. `h512_s8_a` misses the memory ceiling with four threads, and its assessment ends. Empyrean I keeps every limit | the same |
| The owner's decision on the memory of Classical and Empyrean I | all three figures accepted, 2027-01-01 | the same |
| Stage 3, match of the networks | not played, because `h512_s8_a` is out | #653 |
| Stage 4, external campaign without `h512_s8_a`, 1,100 games | played on 2027-01-01, all eight blocks valid. Empyrean I meets the external criterion for the default | `docs/engineering/investigations/2027-01-01-default-network-assessment-results/README.md` |
| Default evaluator: matches against Classical without and with the vector module, then a longer control with four threads | played in the night of 2027-01-01, all three passed. The matches for a default are complete | #657, `docs/engineering/investigations/2027-01-01-empyrean-default-matches-results/README.md` |
| Default evaluator: distribution | assessed from the existing findings. The plain jar with one default for every start is enough, and a download with its own Java runtime is optional | the same |
| Default evaluator: the owner's decision | Empyrean I is adopted on 2027-01-02, subject to the qualification of the release build | entry below |
| Default evaluator: the change itself | merged into `develop` with #659 | entry below |
| Release qualification of v0.11.0 | on hold since 2027-01-02, until an improvement in strength is demonstrated | section 5 of the plan |
| Memory of `h512_s8_a`: cause and remedies | investigated on 2027-01-02. The cause is a compiler limit that affects Empyrean I as well. A correction is recommended and not decided | `docs/engineering/investigations/2027-01-02-vector-store-allocation.md` |

The external campaign also serves #414 under Parallax (#397). It replaces none of the results recorded there.

**Boundaries.** Opening the phase authorizes no search of the fresh suite, no match, no training, no packaging work and no release. Earlier qualification verdicts and exceptions stand as they are.

**Success.** The strongest justified and qualified configuration is shipped.

**Exit.** The phase ends in one of two ways, by a decision of the owner that is recorded here:

1. v0.11.0 is released with the strongest configuration that met its requirements. Since 2027-01-02 a new default alone is not enough for that: the release has to play stronger than v0.10.0 with Empyrean I.
2. The phase closes without a release, because no configuration is shown to be stronger. The decision records the reasons and what stays unresolved. The default that was adopted on 2027-01-02 stays on `develop` in that case.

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

### [2027-01-01] Phase 26 opened, and the second rehearsal passed

**Built:** this file, and issue #653, which tracks the state of the assessment. `CLAUDE.md` and the README of this folder name the phase. No tool, rule or engine file changed.

**Decisions Made:**
- The phase has number 26, the next one after Phase 25. The heading "legacy Phase 26" in `dev-entries/phase-22.md` names an older label and no allocated phase.
- The assessment got one issue and no new epic. Synapse (#405) stays closed, and the external campaign is linked to #414.
- The first rehearsal stays recorded as failed. The second one ran in a new folder from the merged repairs.

**Measurements:**
- Identity check, handshakes only, with the real jar and both networks: it accepts `h512_s8_a` against Empyrean I with their own identities and refuses swapped networks, one network on both sides and a wrong expected identity. Its 86 tests cover the same cases.
- Tables: 145 of 145 endings with 3 to 5 men are in the run folder and in its list of hashes, which every match checks before it starts.
- Second rehearsal: 23 minutes, every check of section 4.10 passed. Session PASS. `rehearsal-match` ended by itself after 24 games. `rehearsal-stop` was ended by the watcher at its limit of 60 seconds, after 19 games. `rehearsal-block` was valid with 12 games against Carballo 1.8. No fault in any log, no disturbed host sample, and no process was left.
- Free host memory was 12,671 MiB before the start and fell to 7,692 MiB during the first match. The floor of 8,192 MiB applies to the start of a match.
- The scores of the rehearsal are thrown away. No search of the fresh suite, no search of `h512_s8_a`, no registered match and no training took place.

### [2027-01-01] Stage 1: both networks pass the screening, one step of the analysis crashed

**Built:** the results in `docs/engineering/investigations/2027-01-01-default-network-assessment-results/`, and two repairs of analysis scripts, each with a test that failed before it.

**Decisions Made:**
- The part with the registered suite stopped at its last step. The other three parts do not depend on it and were run as registered.
- The rows of that part were kept and not searched again. The repaired script judged a copy of them. The run folder keeps the part as unfinished until the repair is merged.
- The repair leaves positions out that decide nothing by the rule of 2026-12-23. Catching the crash was not chosen, because it would also hide a failure on a position that decides.
- Nothing was tuned or repeated.

**Broke / Fixed:**
- `analyze_stage1.py severity` asked Stockfish 19 about `mates-438`. Stockfish refuses that position, because White has more pieces than a game allows, and ends itself. The position was classed `diagnostic` in December. It had not come up then, because `h512_s8_a` found that mate at 10,000,000 moves in the older build.
- `screening.py` printed zero for all but the first kind of settlement of the short mates. No rule reads that table.

**Measurements:**
- Fresh suite, solved of 1,500: Classical 1,468, Empyrean I 1,478, `h512_s8_a` 1,478. Upper limit of the loss against Classical: -0.19 and -0.07 percent, limit 1.5. On the 1,000 short mates 0.45 and 0.43 percent, limit 1.0. No severe miss by any evaluator there. No verdict changes when only proved moves count.
- Correctness: `pass` for all three. No illegal move, no false mate report, no open report and no search without an answer in 4,610 searches.
- Registered suite: `h512_s8_a` finds 778 of 1,049 known mates, Classical 732. One deciding short mate is missed (`mirror-4`), and its move still wins by force.
- Four threads: 50 searches, no failure. Played endgames: 7 of 9 wins and 9 of 9 draws, against Classical's 7 and 8.
- 51 minutes in all. The next step by `decide.py`, on the copy with the repaired verdict, is stage 2.

### [2027-01-01] Stage 1 closed, and `h512_s8_a` misses the memory ceiling in stage 2

**Built:** the formal verdict of stage 1 and the evidence of stage 2, in `docs/engineering/investigations/2027-01-01-default-network-assessment-results/`.

**Decisions Made:**
- Stage 1 was closed by running the repaired analysis on the original rows, in a run folder of the repaired commit. The searches were not repeated. The rule to start a part anew protects against a lost engine failure in an interrupted search, and these searches had ended before the crash.
- The assessment of `h512_s8_a` ends by the registered rule. Empyrean I stays the bundled network, and no match of the two networks is played. The missed round is not measured again.
- The memory of Classical and Empyrean I against v0.9.0, and that of Empyrean I as the default, wait for the owner. No game starts before that.

**Broke / Fixed:**
- The first native session was void. The load of the WSL machine stood at 3.0 from a restart on, with almost no processor time used. The start check reads busy threads and passed, and the final check reads the load. The cause of the constant load is not known, and another restart removed it. The second session is the only repetition that the rules allow. The load was watched for seven minutes before it.

**Measurements:**
- `h512_s8_a`, four threads with the vector module: 315, 320, 347, 516 and 352 MiB, ceiling 368 in every round. Without the module 213 to 216. All its other limits are kept.
- Empyrean I: at most 272.8 MiB with one thread (limit 320) and 276.3 with four (limit 368). Start-up 78 ms above Classical (limit 300).
- Above the anchors of v0.9.0: Classical by 12.4 MiB with four threads and the module (room 10.0). Empyrean I by 17.1, 18.6 and 20.3 MiB in three of four configurations (room 11.7, 12.5 and 10.0).
- Empyrean I needs up to 72.9 MiB more than Classical. Without the module it searches 0.41 of Classical's moves per second, with it 0.96. This is a diagnostic.
- Session 2: 20 minutes, 0 of 35 host samples disturbed.

### [2027-01-01] The measured memory is accepted, and the path of Empyrean I to the default

**Built:** nothing. The decisions are in the results folder and in the run folder.

**Decisions Made:**
- The owner accepted the memory of Classical and of Empyrean I above their anchors of v0.9.0, and that of Empyrean I above Classical as a possible default. This holds for the measured configurations of one report. It moves no anchor, raises no later allowance and waives no absolute limit.
- The owner accepted the failure of `h512_s8_a`. Its current assessment has ended and stage 3 is skipped. The network and its evidence are kept. The high memory with several threads and the vector module is recorded as an anomaly without an established cause, and it is not investigated in this phase for now.
- What is left for Empyrean I as the default: stage 4 (900 games with Empyrean I and 200 with Classical against external engines), then the checks of section 5 of the plan, among them a match without the vector module and the distribution. None of it is authorized yet.

**Broke / Fixed:** nothing.

**Measurements:** none. The eight blocks of stage 4 have their arguments, passed the identity question and are unplayed.

### [2027-01-01] Stage 4: Empyrean I meets the external criterion for the default

**Built:** the results and evidence of stage 4, in `docs/engineering/investigations/2027-01-01-default-network-assessment-results/`.

**Decisions Made:**
- The owner authorized stage 4 without `h512_s8_a`, and, if it passed, the three matches that section 5 of the plan asks for. Their registration is #657.
- The external criterion is the comparison of Empyrean I with Classical on 50 shared openings against chess22k. It is met. The scores against the other engines are a calibration and decide nothing.
- Classical stays the default. The external games were played with the vector module on, so they say nothing about a plain `java -jar`.

**Broke / Fixed:** nothing. One of 181 host samples was disturbed by work in the repository during a block, which stayed inside its limit.

**Measurements:**
- On the shared openings Empyrean I scores 65.0 percent and Classical 8.0, a difference of 0.570 per game (0.470 to 0.671).
- Empyrean I, 300 games each: 58.0 percent against chess22k 1.14, 56.3 against Stockfish 4, 16.5 against Stockfish 8. Classical, 100 games each: 8.0 percent against chess22k 1.14, 60.5 against Carballo 1.8.
- The older builds had 59.5 (Empyrean I) and 9 percent (Classical) against chess22k, and 53 percent against Carballo (Classical).
- No loss on time, stall, lost connection or illegal move in 1,100 games. A second count with its own code agrees.

### [2027-01-02] Empyrean I passes the three matches for a default

**Built:** the switch `-NoVectorModule` in `tools/sprt.ps1`, the scripts of the three matches (#657), and their results with a distribution assessment in `docs/engineering/investigations/2027-01-01-empyrean-default-matches-results/`. No engine change.

**Decisions Made:**
- By the registered rules Empyrean I is justified as the default candidate for a plain `java -jar` and for a start with the vector module. Section 5 of the plan gives one default for every start in this case, so the default does not have to depend on the Java start, as the plan of 2026-12-23 had proposed.
- The plain jar is the simplest distribution the evidence supports. A download with its own Java runtime would only add speed for users who set nothing. It stays open and is no condition of the default.
- Classical stays the default until the owner decides. That decision, the change itself and the release qualification each need their own approval. The results folder lists four cases the change has to settle, among them builds without a network, which would end at their first search.
- No further match was started. The registered path is used up.

**Broke / Fixed:**
- The first start of the longer match ended before an engine ran, because `launch.ps1` passed `-debug` without a value and Cute Chess 1.5.1 refuses that. The match was void by the rules and had its one repetition on the spare seed.
- Six starts were refused by the host check, four of them because the vector check before the match raises the load by itself. `run.sh` now waits up to three minutes for the load to fall. The limit is the same.

**Measurements:** from the side of Empyrean I, against Classical on the jar of v0.10.0.
- Without the vector module, 5+0.05, one thread: H1 after 196 games, 130 won, 25 drawn, 41 lost, 72.7 percent (67.4 to 78.0).
- With it: H1 after 128 games, 108 won, 6 drawn, 14 lost, 86.5 percent over complete pairs (81.1 to 91.9). Those 126 games alone stay a little below the bound (LLR 2.895 of 2.944). The registered rule counts all 128.
- 60+0.6 with four threads and the module: 88 won, 8 drawn, 4 lost, 92.0 percent (87.6 to 96.4).
- No loss on time, stall, lost connection or illegal move in 424 games, and none of 291 host samples disturbed.

### [2027-01-02] Empyrean I is adopted as the default evaluator

**Built:** the change of the default on `feat/empyrean-default`, with its build, checks, benchmark rules and documents.

**Decisions Made:**
- **The owner selected Empyrean I as the default evaluator for every start,** subject to the qualification of the actual release build. The registered strength assessment is complete, and its matches are neither repeated nor extended.
- **The tactical record has two results, and both stand.** Empyrean I failed the tactical gate of #533, which allowed no lost short mate. The owner accepted `mates-60` and `src-3` on 2026-12-20 for the optional evaluator only, and that acceptance is not stretched to the default. The decision rests on the rules of section 4.2 of the plan, which the owner approved for default decisions before any result. Empyrean I passed them on 1,500 new mates: 1,478 solved against 1,468, and no severe miss that Classical does not share. The weakness that #533 describes is not repaired: v0.10.0 with Empyrean I still gives up the mate in 3 of `mates-60`. The issue stays open.
- **One default, without a rule that depends on the Java start.** The engine does not look for the vector module to choose its evaluator.
- **A missing or changed network ends the engine, as an explicit request did before.** Falling back to Classical would change the evaluator of a user without a word. The message now names the ways out. The handshake and `EvalType=Classical` work without a network.
- **The network goes into every `engine-uci` jar, and the check sits at packaging.** It had been an opt-in profile that checked at the start of the build. Every jar now needs the network, while compiling and the other modules do not, so the check moved to `prepare-package` of `engine-uci`. It reads the copy that goes into the jar. The root project was no option, because the REST module, the tuner and the Docker image are built without that module. The release workflow lost its choice `none`, which would have built a jar that ends at its first search.
- **`--bench` stays Classical, and a session measures its own evaluator.** The recorded series would have changed its meaning with the default otherwise. The gate tool names the evaluator, records it and refuses to compare two of them.
- **Parameter tuning names Classical.** SPSA and CLOP never named an evaluator. With the new default the evaluation parameters would have had no effect, and every candidate would have measured as equal. Both pass `EvalType=Classical` now, and the launchers refuse evaluation parameters for any other side.
- The REST module keeps Classical. It uses the search without the UCI layer and has no network.
- A release measures the performance of Empyrean I as well, now that most users run it. Classical stays in, and each evaluator has its own baseline (`docs/engineering/performance-regression-gates.md`).
- **A match that names no evaluator still runs, with a warning.** Two jars that both start with NNUE would test a change of Classical without ever running it. Refusing every such match was tried. It fails 128 tool tests and refuses a closed release script whose v0.5.7 side has no such option. The owner decided for the narrower rule: registered research and qualification matches name both evaluators and have them verified, through strict inputs or a segmented campaign, and general use stays as it was. The preflight judges the network that an engine loads.

**Broke / Fixed:**
- A session that starts with NNUE announced "transposition table cleared: evaluator changed" at its first search, because the table was marked as Classical's from the start. It has no owner now until the first search.
- Nine tests had the old default built in and were changed on purpose. Four that used to be skipped in a build with a network now make that case themselves, by taking the network out of the class path.
- Two independent reviews (Opus 5.6 and Gemini Helium, both read-only and without the author's conclusions) called the first version not ready. Confirmed and repaired:
  - The build checked the source file of the network and not the copy in the jar. With `-Dmaven.resources.skip=true` it succeeded and the jar had no network. CI has this case now.
  - The preflight passed a side without `EvalType` as if it were Classical. It refuses a side that loads a network without naming NNUE now.
  - The warning about evaluation parameters also came with `--bench`, which measures Classical.
  - `rfp_mate_suite.py` and `time_diag_measure.py` would have changed their evaluator. They name Classical.
- Left as they are: a build that overrides the pinned hash on the command line can still pack another file, which the engine refuses when it starts. Five UCI test classes run on the network now and no longer on Classical, whose search is tested in `engine-core`.
- The scripts of the v0.10.0 qualification select Classical by sending no option. Against the new jar they would measure Empyrean I twice. The plan lists them.

**Measurements:**
- 957 entries in the jar as in v0.10.0. Of the classes only `UciApplication` and `EvalParams` (one new method) differ in their code. At depth 13 all 31 node counts equal those of v0.10.0 with both evaluators (4,119,334 with Classical, 4,010,286 with Empyrean I).
- A fresh engine answers `isready` after 108 ms with the network and 75 with Classical (WSL, medians of 8). The first move stays inside its time at 50 and 100 ms in every start.
- `tools/check_uci_jar.sh` passes on the new jar and fails on v0.10.0, on a jar without the network and on another hash.

### [2027-01-02] The release waits for more strength, and the memory of `h512_s8_a` is investigated

**Built:** nothing in the engine.

**Decisions Made:**
- **v0.11.0 has to be stronger than v0.10.0 with Empyrean I.** The network has been in the jar since v0.9.0, so a user who selects it gains nothing from a new default. The default is adopted on `develop` and ships with the next release that adds strength. No version change, no release candidate and no release qualification is prepared.
- **`h512_s8_a` is the leading candidate for the next network, and its memory is the first question.** The phase now includes finding the cause of 516 MiB with four threads and the vector module, and whether the network can be qualified after all.
- **The failed assessment stays as it is.** The registered limit was 368 MiB and one of five rounds reached 516. The measured results, the limits and the decision to skip stage 3 stand. Diagnostic runs of the investigation are no qualification evidence and replace nothing. A new attempt needs its own registration and the owner's approval.
- Read-only work, temporary instrumentation and bounded diagnostic runs are authorized. Engine changes, training, matches and new qualification attempts are not.

### [2027-01-02] The memory of `h512_s8_a` comes from a compiler limit, and Empyrean I has it too

**Built:** nothing in the engine. The study `docs/engineering/investigations/2027-01-02-vector-store-allocation.md` with its data folder. All runs are diagnostic.

**Findings:**
- **Cause.** With several threads, some starts compile the accumulator update so that every stored vector becomes two heap objects, for the rest of the process. HotSpot adds up failed class checks over all inlined methods, and from 100 on (`PerMethodTrapLimit`) it compiles in a way that loses the vector's class. Raising the limit removed the behaviour (0 of 24 runs against 18 of 24). In the compiler's logs the border at 100 holds at all 1,448 calls that were looked at.
- **The 516 MiB were garbage in real pages.** Live objects take about 100 MiB with four threads for both networks. The measurement of 2027-01-01 was right.
- **It costs speed and memory.** An affected process allocates 4 to 17 GiB per second. With eight threads its main thread searches 30 to 47 percent fewer nodes per second with `h512_s8_a`, and 11 to 36 percent fewer with Empyrean I.
- **Empyrean I is affected as well,** in 16 of 22 long runs with eight threads, and with 256-bit vectors in 2 of 16 with four. So this is a defect of the default evaluator on `develop` and of NNUE in the released v0.10.0, whatever becomes of `h512_s8_a`. One thread was never affected, and matches with one thread are not touched.

**Decisions Made:**
- **The failed assessment stands.** The limit of 368 MiB, the five recorded rounds and the skipped stage 3 are unchanged. That the cause is now known does not turn the failure into a pass.
- **Recommended, not decided: state the exact vector class after every operation of the five accumulator kernels.** One constant and three small methods in `NnueAccumulatorVectorOps`. As a diagnostic class in front of the released jar it had no affected run in 56 with several threads, in 32 more with 256-bit vectors and in 24 games of twelve searches. It has the speed of an unaffected process and identical node counts. It does not make long games small: with eight threads they still peak at 0.9 to 1.2 GiB with either network, because the collector keeps the heap it has grown. Warming up on one thread also works, but it costs start-up time and depends on timing, so it is the fallback.
- **Rejected as remedies:** heap limits and another collector (they lower the number and keep the lost speed), one vector width everywhere (more garbage while the code warms up, and 1 of 44 runs still affected), and a JVM option (a jar cannot carry it).

**Proposed next, each step with its own approval by the owner:**
1. **The correction of the kernels, as a change of its own.** It is worth making for Empyrean I alone. Accepted when the vector kernels equal the scalar ones in the existing tests, the 31 node counts at depth 13 are unchanged for Classical and both networks, the native time gate passes with Empyrean I and Classical, and a new test that starts Java with a limit of 0 fails on the old kernels and passes on the new ones. In the study that separated them with one thread in 12 of 12 runs. In addition, 20 fresh processes each with four and eight threads and both networks stay below 100 MiB of garbage per second after the first two seconds of a search of 12.
2. **A fresh registration of the resource check of `h512_s8_a`** on a build with that correction, approved before its first run. Proposed: the limits of 320 and 368 MiB unchanged, the same scenario, 20 rounds in place of 5, and the allocation limit of step 1 as an additional gate. Classical and Empyrean I run beside it. The peak in a game of twelve searches is reported without a limit, because both networks reach about 500 MiB there with four threads, with or without the correction.
3. **Only after step 2 passes: the match of `h512_s8_a` against Empyrean I** by the rules that were registered for stage 3, and a control with four threads, where this defect showed. The change moves no score, so the tactical results of stage 1 can be carried over if the node counts agree. The owner decides that in the registration.
4. v0.11.0 comes back into view if that match shows the gain that the phase now asks for.

**Broke / Fixed:**
- The first explanation was wrong: two vector classes in a shared type profile are present in every affected run, and producing them on purpose prevented the behaviour. The failed prediction led to the real cause. The study keeps it.
- Two independent reviews (Opus 5.6 and Gemini Helium) found the cause supported and the correction right. They also found that mixed vector widths are not the only source of the failed checks, and several sentences that said too much. All of it is corrected in the study.
- The first remedy, the exact class at the five stores only, passed 148 runs and was not complete. Lowering the compiler's limit showed it.
- Two arms of one series had the same name and overwrote each other's heap logs. The series was discarded and repeated.

**Measurements:** in the study. The engine, the networks and the registered records were not changed.
