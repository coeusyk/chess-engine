# Production qualification of `h512_s8_a`

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to carry out this plan stage by stage. Steps use checkbox (`- [ ]`) syntax. Section 10 names the approval each stage has.

**Status:** revision 2 of 2026-12-23. The owner approved stages 1 and 2 with the decisions built into this revision. It is frozen by the commit that adds it, before the first search. Stage 2 also needs the owner's confirmation that the machine is free. Stages 3 to 5 are not approved.

**Goal:** decide with the smallest set of experiments whether `h512_s8_a` can replace Empyrean I as the optional network, and what still stands between it and the default evaluator.

**Approach:** two levels of acceptance with one frozen engine and one frozen network. The cheap checks that can block a default run first. Matches would run only when nothing before them has failed.

**Spec:** the exit criteria of Phase 25 (`dev-entries/phase-25.md`), the gates of `docs/NNUE_PRD.md` (section 1), the tactical rule of #533, and the rules registered in `docs/superpowers/plans/2026-12-18-empyrean-1-qualification.md`. Tracking: #405, #533. Tools: `docs/engineering/investigations/2026-12-23-h512-s8a-production-qualification-data/`, called "the data folder" below.

## 1. What is qualified

| Item | Identity |
|---|---|
| Network | `h512_s8_a.nnue`, 512 wide, SCReLU, eight material buckets, scale 451, format version 2, 803,952 bytes, SHA-256 `31adc06fe061b11d2b9bf0575ef6d7973b760fd4d9af3f7d0e7c65548bf58585` |
| Engine | develop at `bca0e4ae` (#572 merged), built clean, SHA-256 `4d7e7a8dc9e3b5d9a26b5c7e84a66f735edeab9e217847ece4c78c54aee61dda`. The same bytes passed the engine checks and played the match of #575 |
| Reference | Classical in the same jar |

The network is loaded with `EvalFile` and `StrictNnue=true`. Classical stays the default throughout. Nothing here changes the engine, the search or the network.

## 2. Already satisfied, not repeated

| Requirement | Evidence |
|---|---|
| Integer inference, vector and scalar | 200 of 200 positions exact on both paths (#575, engine checks) |
| Accumulators | 100 searches with `NnueDebug` without a desync. Incremental equals rebuild over 1,800 random games of up to 60 plies in each of seven test cases (#572). The update path does not depend on the weights |
| Overflow and format validation | 31 percent of the `int` range used, 64 loader tests |
| Classical unchanged by #572 | Bench count equal to develop, native time ratio 0.9918 against a limit of 1.05 |
| Bare king and KPK endings | Classical scores them whatever network is loaded, and searches that start there are Classical's |
| Endgame moves | 6,301 of 6,315 tablebase results kept, KPK 435 of 435 |
| Strength against the network it would replace | Two accepted matches in sequence (#562, #575). Their Elo estimates are not added up |

## 3. The two levels

*Optional* means that the network takes the place of Empyrean I in the release jar and Classical stays the default. *Default* means that `EvalType` starts as NNUE. Optional use does not excuse a correctness failure or a material tactical defect.

| Requirement | Optional | Default | Stage |
|---|---|---|---|
| **Correctness**, at any count, on every position, reachable or not, with one and with four threads: no crash, no missing answer, no illegal move, no false mate, no static score in the mate range, no accumulator desync | required | required | 1 |
| **Mates found**, against Classical: not both a net gap above 2 percent of the known mates and p below 0.05 in the one-sided sign test | required | required | 1 |
| **Short mates**, 3 moves or less, that Classical finds and the network still misses at 10,000,000 nodes | no severe miss (see below). Other misses are published | none, as registered in #533 | 1 |
| **Played endgames**, 20 positions: no verified win or draw lost on the first move, outcomes at most one win and one draw worse than Classical's | required | required | 1 |
| **Speed**: at least 0.80 of Classical's nodes per second, with the vector module | required | required | 2 |
| **Start-up**: first move at most 300 ms later | required | required | 2 |
| **Peak working set** above Classical at Hash 64 and one thread | published. Above 30.52 MiB only with the owner's acceptance of the measured figure for this network | at most 30.52 MiB | 2 |
| **No growth**: the last 30 seconds of a 2-minute search at most 5 MiB above the peak of the first 30 | required | required | 2 |
| **Playing strength** against Classical, against two external engines, and at a longer control with several threads | not required | required | 3, not approved |
| **Distribution**: weights in the repository, licence, provenance, bundled build, recovery copy | required | required | 4, not approved |
| **Starts without the vector module and builds without a network** | unchanged from today | needs the policies of sections 7 and 8 | 4, not approved |

- **Severe miss.** After the network's move at 10,000,000 nodes, Stockfish 19 at 10,000,000 nodes no longer reports a forced mate for the attacker. The move has given the forced win away. This is the material tactical defect of the optional level. The acceptance of `mates-60` and `src-3` was given for Empyrean I and does not carry over.
- **An optional pass is eligibility.** Distribution still needs stage 4 and the owner's decision.

## 4. Positions that cannot occur

The owner decided on 2026-12-23 that positions that are provably unreachable are diagnostic: they are searched and published, and they do not decide the tactical gate. Correctness failures on them still block. The rule looks at the position alone, never at the network, and was applied to the whole suite before any search.

**The proof** (`reachability.py`). Material beyond a side's initial pieces can only come from promotions. A promotion uses up a pawn, and pawns never come back. So a side's pawns plus the promotions its material needs can never exceed 8, and no pawn can stand on the first or last rank. `mates-438` breaks this: White has 3 pawns and eight bishops, which need at least 6 promotions, so 9 pawns would be needed.

**Checks of the proof:**
- 1 of the 1,070 registered positions is diagnostic, `mates-438`. 1,069 stay blocking, among them `mates-60` and `src-3`.
- python-chess 2.0 has a material check of its own and gives the same answer on all 1,070.
- None of the 244,588 positions that arose in the 1,951 games of #575 is flagged, 196 of them with promoted material.

**A correction to an earlier record.** `2026-12-20-empyrean-1-adoption-policies.md` left out six more positions as illegal. Only their castling rights are wrong. That is a flaw of the notation and proves nothing about the placement, so all six stay blocking here. Both evaluators found all six mates then, so no earlier result changes.

The gate is reported twice, over all 1,070 positions as it was written and over the 1,069 that decide.

## 5. Stage 1: tactics, threads and played endgames (WSL)

- [ ] **Inputs.** `prepare.py` rebuilds `mates.tsv` from the committed records of 2026-12-18. The original file (`4074329b...`) and its source are no longer on disk, so its hash cannot be checked. The check instead runs the registered harness's own reader and compares all 1,070 positions, goals and their order with those records.
- [ ] **Tactical gate** (#533). `stage1.sh tactics`: the registered harness `step1.py`, both evaluators, 1,000,000 nodes, Hash 64, one thread, a fresh table per position, then every mate that only Classical finds again at 10,000,000 nodes.
- [ ] **Four threads.** `stage1.sh threads`: the 50 positions of the Empyrean I run, 5 seconds each, `Threads=4`, `NnueDebug=true`.
- [ ] **Played endgames.** `stage1.sh endgames`: `tools/endgame_assessment.py`, once per evaluator, at most 600 tablebase requests per run.
- [ ] **Verdicts.** `analyze_stage1.py`, which reproduces the published figures of Empyrean I and of candidate C from their raw records before it is used.

**Diagnosis of a failure.** Each failed position goes through these questions in order, and the first "yes" names the class. The diagnosis explains. It changes no verdict, and no search or network change follows from it.
1. **Harness defect?** The same search in a fresh process gives another move, score or node count, or the log does not show what the record says.
2. **Invalid assumption of the test?** Stockfish 19 does not confirm the labelled mate, or the position is unreachable.
3. **Engine defect?** The scalar path plays another move or counts other nodes than the vector path, the static score differs from the integer reference, or `NnueDebug` reports a desync.
4. **Search interaction?** The mate is found at the same budget with one pruning or reduction feature switched off (`-Dvex.off=`, available in the production jar).
5. **Otherwise an evaluation limitation.** The static scores along the mating line are recorded.

## 6. Stage 2: one native session (Windows, exclusive reservation)

`native_session.sh`, about 25 minutes. It starts only after the owner has confirmed that the machine is free, and only if 60 seconds pass without other work, mean CPU is at most 15 percent and at least 4,096 MiB are free. The monitor of #575 runs throughout, and more than 5 percent disturbed samples void the session.

| Part | Content | Used for |
|---|---|---|
| Paired benches | Classical and the network, 7 rounds at depth 13 | speed |
| Start-up | `go depth 1` in a fresh process, 10 rounds | start-up |
| Peak memory | `go depth 13`, 3 rounds, with and without the vector module | peak working set, private bytes |
| 30-second searches | 3 rounds, one and four threads | sustained working set, private bytes |
| 2-minute searches | 2 rounds | growth |
| Benches without the vector module | 3 rounds at depth 13 | the 0.40 of the requirements document, section 7 |

- **Tool change.** The registered start-up and memory script can only measure a network inside the jar. `mem-series.ps1`, also from the Empyrean I records, starts and reads the process the same way and takes the network by file. Runs, commands, Hash and medians stay as registered.
- **Why growth needs 2 minutes.** The working set of Empyrean I moves between about 189 and 220 MiB within a 30-second search as the garbage collector runs. The earlier statement that it is flat from second 10 to second 30 is not exact. It never went above its early peak. A leak would.

**What the memory limit protects.** The limit came with the requirements document of 2026-07-07: at most 32 MB more than Classical for "network + accumulator stack". It guards against a network or accumulator design that costs users noticeably more memory. For this network those data structures need about 2.3 MiB at one thread. The Empyrean I plan then applied the same number to the peak working set of the whole process, which also counts Java heap pages the compiler and the vector code touch before they are optimized. That is stricter than the original wording. No document gives an operational reason for the number: no supported way of running Vex sets a memory ceiling. The limit stays in force all the same, and a failure is reported as a failure. A different allowance would be a product decision of its own.

## 7. Classical when vector support is missing: a proposal, not implemented

Without `--add-modules jdk.incubator.vector` the network runs on the scalar loop. Empyrean I reached 0.31 of Classical's speed that way, below the 0.40 of the requirements document, and a jar cannot switch the module on for itself. If NNUE becomes the default one day, this is proposed:

- **The default depends on the start.** With the module the engine announces `EvalType` with default NNUE, without it with default Classical, and one info line says why and how to add the module.
- **The announced default must be the real one.** Graphical interfaces often send every announced default back as if the user had chosen it. If the engine announced NNUE and quietly preferred Classical, such an echo would look like an explicit request.
- **An explicit NNUE request is never replaced.** `EvalType=NNUE` runs the network, slowly if need be, and a network that cannot load ends the engine with status 2, as today.
- **Open points:** a processor on which the module loads but runs slowly, a saved interface profile that carries NNUE to a start without the module, and the bench command.

## 8. Distribution, decided and open

- **Licence:** GPL-3.0, subject to the checks of stage 4. The sources are those of Empyrean I: the Lichess evaluations at the pinned revision (CC0) and the bullet trainer at the pinned commit (MIT).
- **Name:** Empyrean II is reserved as the intended production name. The qualified file keeps its name and its bytes.
- **Bundling in every build:** decided after the packaging assessment.
- **Known gap in reproducibility:** the training file is the one of Empyrean I without 127 of its 253,793,559 positions. The list used to leave them out is not in the repository, because it contains keys of material that is not published. Someone else can rebuild the file with those positions, not this exact file.

## 9. Later stages, not approved

**Stage 3, only for a default.** In this order, native Windows, one attempt each:

| Match | Setup | Pass | Cap |
|---|---|---|---|
| SPRT against Classical | 0 against +10 Elo, alpha = beta = 0.05, 5+0.05, one thread, Hash 16, concurrency 6 | Upper bound reached, also after the adjudication check | 2,000 games or 2 hours. The cap is not a pass |
| chess22k 1.14 and Carballo 1.8 | 100 games each, settings and opening seeds of the Empyrean I matches | Mean paired difference to the committed Classical baseline, 95 percent interval above 0 | 1 hour each |
| Representative conditions against Classical | 100 games as 50 pairs, 60+0.6, `Threads=4`, Hash 64, concurrency 2, no adjudication | 95 percent interval of the mean pair score above 0 Elo | 4 hours |

`tools/evaluator_check.py` cannot verify the third match, because it replays searches and a four-thread search does not repeat its scores. A two-game rehearsal with engine output switched on would have to show which network each side loads.

**Stage 4: packaging.** `networks/<name>/`, identity page, recipe, the hash pins in `BundledNetwork.java`, `engine-uci/pom.xml` and `release.yml`, `NOTICE`, `README.md`, the 13 cases of `packaging.sh`, a recovery copy off this machine.

**Not part of acceptance:** the match of `h512_s1_a`, more seeds, a direct match against Empyrean I or `s512_base`, 20+0.2 on one thread, more external engines or a rating.

## 10. Budget, order and stopping

| Stage | Expected machine time | Hard cap | Approval |
|---|---|---|---|
| 1 | about 1 hour | 90 minutes for the tactical suite, 60 minutes per endgame run, 1 hour for the diagnosis of failures | given 2026-12-23 |
| 2 | about 25 minutes | 45 minutes per session. A second session only if the first is void | given 2026-12-23, start after the owner's confirmation |
| 3 | about 3 hours | 2, 2 and 4 hours | none |
| 4, 5 | CI only | | none |

- Stage 2 runs whatever stage 1 gives, because the optional level needs its figures too.
- A stage stops when a cap is reached or an identity in section 1 does not match. A stopped part gives no verdict and is not extended.
- No part is repeated because of its result. A run that breaks for an outside reason may be started again once, and that is recorded.
- One independent review follows stage 2 (Helium, high effort).
- The work ends after stages 1 and 2 with a report. Failures are reported as failures.

## 11. Most likely ways this goes wrong

- The jar or the network is not the pinned file. Both scripts check the hashes first.
- The rebuilt suite differs from the registered one. `prepare.py` stops on any difference.
- A tactical failure is argued away after it is seen. The classes of section 4 and the questions of section 5 are fixed here.
- The host is not quiet. The monitor decides, not an impression.
- A figure of the new report script is wrong. It reproduces the published figures of the Empyrean I session before it is used.

## 12. Execution record

- **Approved revision:** this one, for stages 1 and 2 (owner, 2026-12-23).
- **Stage 1, done 2026-12-23: failed for both levels.** Short mates: `mates-60` (severe) and `mirror-4` still missed at 10,000,000 nodes. Played endgames: 6 wins against Classical's 8. Passed: correctness on the suite and with four threads, and the count of mates found. Record: `docs/engineering/investigations/2026-12-23-h512-s8a-production-qualification.md`.
- **Decision of the owner, 2026-12-23:** both failed verdicts are accepted and this qualification is stopped. Stages 2, 3 and 4 are cancelled for this attempt and were not run.
- **Correction to section 5:** the source of the mate list is on disk after all. The list was regenerated from it with its registered hash `4074329b...`, and the rebuilt suite equals its first 1,000 rows.
- **Independent review:** done on 2026-12-23 with Gemini Helium at high effort. Nothing blocking or material, seven minor findings, resolved. Its scope, limits and prior involvement are in the record.
- **Next action:** none under this plan.
