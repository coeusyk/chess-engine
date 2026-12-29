# Phase 25. Empyrean

**Closed 2026-12-23 by the owner: accepted research networks, no new default evaluator.** The closing decision is the last entry of this file.

Opened 2026-12-21 by the owner, after Phase 24 closed with v0.8.1 (closing decision in `dev-entries/phase-24.md`). The phase covers the NNUE development that began on 2026-12-17, before it had a number.

The entries dated 2026-12-18 to 2026-12-21 below were written in `dev-entries/misc.md` and moved here on 2026-12-21. Their text and dates are unchanged. Where one of them says that no phase is active or calls itself part of the miscellaneous log, that was correct when it was written.

## Plan

**Objective.** Establish a stronger, production-ready NNUE evaluator that can justifiably replace Classical as Vex's default.

**Scope.** Work on the Empyrean networks under Synapse (#405), and the NNUE inference work done under Flux (#400) for them. Search work under Horizon (#401) and Classical evaluation work under Equilibrium (#403) are outside this phase.

**Record so far.**

- Feasibility, 2026-12-17: a borrowed network beat Classical by 446 Elo in the unchanged v0.8.1 engine. It has no journal entry of its own. The record is `docs/engineering/investigations/2026-12-17-playing-strength-direction.md`.
- Empyrean I, 2026-12-18 to 2026-12-20: training, production qualification, the failed gates and the corrections tried for them, and its release in v0.9.0 as an optional evaluator. The milestone Empyrean: Ascension covers this first generation and closed on 2026-12-21. The decision for Empyrean I is final: it stays optional, and Classical stays the default (#537). Its tactical weakness is unresolved and continues under Synapse (#533).
- Inference speed, closed 2026-12-20: one change kept and four rejected (#545).
- Successor data and the direction study, 2026-12-20 and 2026-12-21: no candidate accepted (#546).

**Work of the phase, all of it concluded.**

- #562, qualification of the H=512 and the reseeded H=256 network against Empyrean I (completed 2026-12-21; `s512_base` accepted against Empyrean I, and the research incumbent until 2026-12-23; `s0a` not played under stopping condition 9). Plan: `docs/superpowers/plans/2026-12-21-empyrean-candidate-qualification.md`.
- #563, the VNUE v2 output head (completed 2026-12-22: `s_screlu_ob8` rejected against `s512_base`; the engine change #572 was left unmerged, because no accepted network needed version 2 of the format. On 2026-12-23 it was merged for `h512_s8_a`, as `bca0e4ae`). Plan: `docs/superpowers/plans/2026-12-21-vnue-v2-output-head.md`.
- #575, the output heads at H=512, a 2 x 2 comparison of activation and material buckets with the width held constant (completed 2026-12-23: `h512_s8_a` accepted against `s512_base` and **the research incumbent**; `s512_base` is the previous accepted reference; `h512_s1_a` is qualified and unplayed, not rejected). None of these networks is released or qualified for production. Plan: `docs/superpowers/plans/2026-12-22-h512-output-heads.md`.
- Production qualification of `h512_s8_a` against Classical, with separate requirements for optional distribution and for a default (**stopped on 2026-12-23**: stage 1 failed for both levels, on two short mates and the played endgames; stages 2, 3 and 4 cancelled for this attempt). Plan: `docs/superpowers/plans/2026-12-23-h512-s8a-production-qualification.md`.
- Classical scoring for all endings with four men (**measured and dropped on 2026-12-23**: 128 of 150 difficult wins against the required 135, and 11 more than `h512_s8_a` against the required 15). Plan: `docs/superpowers/plans/2026-12-23-four-man-endings.md`.

**Boundaries.** The approvals stay as they are in the plans. Opening the phase authorizes no training, match or release.

Since 2026-12-23 a production-directed candidate has to pass the production screening (tactical gate, four threads and played endgames, against Classical) before it plays a competitive match. A research-only match without a passed screening needs an approval of its own that names the exception. The rule is in `docs/engineering/strength-testing-policy.md`, "Network candidates: production screening before a match".

**Exit.** The phase ends with an explicit adoption decision by the owner, recorded here. Making a network the default needs evidence on each of these points:

1. **Playing strength** demonstrated under representative operating conditions. The Empyrean I matches used one thread and time controls up to 20+0.2, which leaves several threads and longer controls open.
2. **Tactical and endgame reliability**, with known failures resolved or explicitly accepted for a default. The acceptance of `mates-60` and `src-3` covers optional use only.
3. **Inference and memory costs** that are acceptable for a default. The accepted memory cost of Empyrean I covers optional use only.
4. **Reproducible training and distribution**: a recorded recipe with pinned inputs, a verified network identity, settled licence terms, and a release build that carries the network.
5. **The adoption decision itself**, which cites the evidence for the other four points.

The phase can also end without a new default, when the owner decides that further investment is not justified. That decision records the reasons and what stays unresolved.

**State at the close, 2026-12-23.** The phase ended through the clause above, without a new default.

| Point | State | Why |
|---|---|---|
| 1 Playing strength | **not met** | Empyrean I beat Classical at one thread and up to 20+0.2 only. `h512_s8_a` has never played Classical. Nothing was measured with several threads or at longer controls |
| 2 Tactical and endgame reliability | **not met** | Empyrean I: `mates-60` and `src-3`, accepted for optional use only. `h512_s8_a`: `mates-60`, `mirror-4`, and 6 of 9 won endgames against Classical's 8 |
| 3 Inference and memory costs | **not met** | Empyrean I needs 53.3 MiB more than Classical at its peak, the limit is 30.52. `h512_s8_a` was not measured against Classical, because its qualification had stopped |
| 4 Training and distribution | met for Empyrean I in v0.9.0 | `h512_s8_a` has a recorded recipe, pinned inputs and a verified identity. It is not distributed |
| 5 Adoption decision | **made: no adoption** | the closing entry of this file |

These criteria contain no numerical thresholds. Each experiment sets its own before it runs, and the gates already registered, including those of #562 and #563, are unchanged.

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
- S: shallow reverse futility correction, `e68ae600` on `fix/empyrean-rfp-shallow`, rejected and kept in the tag `archive/empyrean-rfp-shallow`; report `2026-12-19-empyrean-1-rfp-shallow.md`.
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

### [2026-12-21] Phase 25 allocated, and its entries moved out of the miscellaneous log

**Built:** This file, with 17 entries moved from `dev-entries/misc.md`. The files of phases 1 to 9 are now `phase-01.md` to `phase-09.md`, so that they sort in order.

**Decisions Made:**
- **The NNUE work after Phase 24 is Phase 25, Empyrean.** The owner allocated the number on 2026-12-21. The entries keep the dates on which they were written.
- **The Flux entry on NNUE inference moved as well**, because its one retained change is in the network's accumulator. It also records the Classical candidates of the same phase.
- **The Horizon entry of 2026-12-21 stayed in `misc.md`**, with the entries on search, endgames and match tooling from before Empyrean I.
- **Completed plans and older reports were not edited.** They still cite `misc.md` and the old file names. Notes in `misc.md` and `dev-entries/README.md` say where to look.

**Broke / Fixed:** Nothing.

**Measurements:** None.

### [2026-12-21] Empyrean I stays optional, the Ascension milestone closes, and the phase gets its exit criteria (Synapse #405 / #533 / #535 / #537)

**Built:** Nothing in the engine. The plan section of this file has the owner's objective and exit criteria. The roadmap under `docs/architecture/empyrean/` shows the completed milestone apart from the active work. `phase-0.md` is now `phase-00.md`.

**Decisions Made:**
- **Empyrean I stays an optional evaluator, and Classical stays the default (#537).** This is the owner's final decision for Empyrean I. The recommendation rule of the qualification plan asks for steps 1 to 5 to pass before a default, and names a tactical regression and a failed performance gate as reasons to keep Classical. Both apply:

| Issue | Recorded result | Under the rule |
|---|---|---|
| #533, tactical reliability | the registered gate failed; `mates-60` and `src-3` are the practical misses | keep Classical |
| #534, endgame conversion and KPK | the three rules pass | no objection |
| #535, step 4 | peak memory failed, +53.3 MiB against 30.52; the other three rules pass | keep Classical |
| #536, matches | +308 Elo in self-play at 20+0.2, accepted through a protocol deviation; +0.4225 points per game against two external engines at 10+0.1 | no objection |

- **The default gates did not pass, and this decision does not say that they did.** Strength with more than one thread or above 20+0.2 was never measured. `docs/NNUE_PRD.md` asks for an SPRT before a default change. The qualification used fixed matches in its place, and no such SPRT was played.
- **The milestone Empyrean: Ascension is the delivery of the first generation, and it is complete with limitations.** It delivered a trained, qualified and released optional evaluator. It did not deliver a default.
- **#533 leaves the milestone and stays open under Synapse.** The weakness is real and not fixed. No experiment on it is authorized by this change.
- **#535 closes on the release.** v0.9.0 carries the network, and the recovery folder has a verified copy on a second drive. The memory rule stays failed, accepted for optional use only. That copy does not protect against losing the machine, so an off-machine copy is still recommended.
- **A later network gets its own adoption decision.** #537 is not reopened for it, and no successor milestone exists. #562 and #563 are unchanged.

**Broke / Fixed:** Nothing.

**Measurements:** None new. The figures above come from the entries of 2026-12-20.

### [2026-12-21] VNUE v2 output head Stage A selects `screlu_ob8` offline (Synapse #405 / #563)

**Built:** Research tooling and frozen Stage A records under `docs/engineering/investigations/2026-12-21-vnue-v2-output-head.md` and `docs/engineering/investigations/2026-12-21-vnue-v2-output-head-data/`. Copied `r3_tools` with `use_screlu: bool` support in `run_scratch_ob8`, corrected `detect_ob8_layout` in `eval_r3.py` to accept activation and fail on missing probe evaluations, generated two new excluded validation sets (`vnue-v2-endgame.jsonl`, 9,100 rows, seed `2026122104`; `vnue-v2-general.jsonl`, 3,000 rows, puzzle buckets 10 to 13, Stockfish 18 at 50,000 nodes), froze `protocol.md` at `37c0513d` before any training run, trained `s_screlu_ob8`, `s_screlu_ob8_b`, `s_screlu_b`, and `s_ob8_b` after a smoke run, and evaluated all eight networks with exact `int64` single-division arithmetic. No engine code, file format, default evaluator, or weights were changed or published.

**Decisions Made:**
- **Under the frozen Task 3 rule, `screlu_ob8` (named seed `s_screlu_ob8`) is selected by Rule 1.** Both seeds cleared every gate, and `d(screlu_ob8) = -4.092` points beat `screlu_ob1` (`-2.709`) by `1.383` points (exceeding the `1.0`-point margin).
- **Offline accuracy is not playing strength.** Stage A stops here. Stage B requires separate owner approval and must wait for the outcome of `s512_base` in #562 (currently running Task 4 native timing).
- **Scale sensitivity is disclosed without changing the frozen rule.** `protocol.md` fixed `mse_raw400` on `vnue-v2-general.jsonl` and `overall_cal.acc_100cp` on `vnue-v2-endgame.jsonl` before training; at `mse_cal` on `vnue-v2-general.jsonl`, all three candidate heads scored above the reference mean (`+0.100%`, `+2.535%`, `+1.758%`), reflecting higher fitted base-10 scales (`446` to `450` vs `441` to `443`) evaluated under base-e MSE.

**Broke / Fixed:** Corrected a transcription typo in `s_screlu_ob8`'s `raw.bin` SHA-256 in the initial end-of-block comment on #563 via a follow-up comment (`#563#issuecomment-7921026336`). Zero training retries were needed.

**Measurements:** GPU run wall time `2,054.4 s` (`0.571` of `1.5` GPU hours). Reference `crelu_ob1` holdout raw400 mean `0.00724575` (spread `0.263` points); `screlu_ob1` `-2.709` (`0.284` spread, pass); `crelu_ob8` `-1.790` (`0.161` spread, fails new-general Gate 2); `screlu_ob8` `-4.092` (`0.053` spread, pass). Interaction `d(both) - d(SCReLU) - d(buckets) = +0.406` points (sub-additive overlap). All four 8-bucket networks passed layout verification (`<= 0.0002 cp` float max error), and all eight networks stayed well within the `int32` perspective bound (SCReLU max `7,480 / 33,025` for `screlu_ob1`, `6,136 / 33,025` for `screlu_ob8`).

### [2026-12-21] `s512_base` accepted against Empyrean I as competitive research incumbent; `s0a` not played (Synapse #405 / #562)

**Built:** Two match-tooling PRs merged into `develop` with no engine-module changes: PR #568 (`2425f42d2347b603d1a54944302057459c195ae2`) added per-side `--network-sha256 SIDE=HEX` pins and opponent contrast in `tools/evaluator_check.py` plus opt-in `-ResignTwoSided` in `tools/sprt.ps1`; PR #571 (`42b3a18536f5cf08a30029375838fdf32cf4fe91`) added opt-in `-NewEngineDir` / `-OldEngineDir` to `tools/sprt.ps1` and `--new-engine-dir` / `--old-engine-dir` to `tools/sprt_linux.py` so manifests carry the exact `dir=` working directories Cute Chess uses. Fresh position sets (`qual-mates.jsonl`, `qual-endgame.jsonl`) were cut and committed at `c3319559` before the first search. Qualification record and redacted evidence live in `docs/engineering/investigations/2026-12-21-empyrean-candidate-qualification.md` and `docs/engineering/investigations/2026-12-21-empyrean-candidate-qualification-data/` (PR #570).

**Decisions Made:**
- **The owner accepted the `s512_base` qualification result under #562.** `s512_base` (`177ec9ae48d26f47f094231d115a75deb4d93420ea5b5376abf186acc0ca0f07`, H=512, scale 448) is the **accepted competitive research incumbent**. It is **not** a released or production-qualified network, is **not** named Empyrean II, and Classical stays the default evaluator. Empyrean I (`490f8216...`) stays the released optional evaluator in v0.9.0.
- **`s0a` is recorded as not played under stopping condition 9**, not rejected. It passed every correctness, tactical, and endgame disqualifier gate in Task 3.
- **Stage B of #563 (VNUE v2 output head) coordinates against `s512_base` as its opponent** when separately authorized. No match, training, weight publication, release, or default-evaluator change is authorized here.
- **Statistical caveats stand beside the verdict.** `pair_variance_ratio = 1.0854` exceeds `1.0`, so nominal error rates from the independent-game simulation can be exceeded. Sequential stopping biases the descriptive Elo estimate away from zero and invalidates exact CI coverage. The result applies to `5+0.05`, one thread, and `Hash=16` only; it does not establish an exact Elo gain, longer-time-control or multi-thread strength, or release readiness.
- **All `s512_base` provenance is preserved outside the repository:** `raw.bin` (`d8dde495...`), `quantised.bin` (`11cd7739...`), `optimiser_state`, `accepted-1-20.json`, `accepted-21-40.json`, `s512_base.nnue`, match artifacts (`match.pgn`, `match.log`, `arguments.json`, `match.log.provenance.json`), and reproducibility scripts.

**Broke / Fixed:** Initial `evaluator_check.py --preflight-only` returned exit code `2` because `tools/sprt.ps1` did not emit `dir=` in `-engine` blocks. Fixed cleanly via PR #571 without patching manifests or weakening `evaluator_check.py`; regenerating `arguments.json` added only the two `dir=` lines and preflight exited `0`. During Task 3, system `python3` lacked `chess` on the first `empyrean-1` mate run and on the post-search `check-endgame` step; both ran cleanly under `uv run --offline --with chess python`. Independent read-only reviews ran on PR #568 (3 low fixes), PR #571 (trailing-separator parity and whitespace validation fixed), and the final PR #570 primary evidence (no blocking or material discrepancies).

**Measurements:**
- **Task 3 (disqualifier gates, baseline Empyrean I):** Parity `200/200` exact (max diff `0`), `NnueDebug` accumulators `100/100` (`0` desyncs), and identical double depth-13 bench (`s512_base` `4,931,216`, `s0a` `4,200,515`) passed for both. Mates (1M nodes, Hash 64, 0 false mates, 0 real shorter mates removed, 0 M2/M3 10M re-searches): Empyrean I `995/1,000`, `s512_base` `995/1,000` (`b=1, c=1, p=0.75`), `s0a` `995/1,000` (`b=1, c=1, p=0.75`). Endgame (50k nodes, Hash 16, shipped, 6,279 won/drawn positions; 326 `KBBK` draws skipped): Empyrean I `6,260`, `s512_base` `6,262` (`b=8, c=10, p=0.760`), `s0a` `6,256` (`b=15, c=11, p=0.279`). KPK `431/431` for all three.
- **Task 4 (native Windows, `2026-12-21T17:46:27Z` to `17:52:20Z`):** Identical-tree width cost `pad512` vs `e1` (both `4,511,289` nodes, 7 pairs): `median_time_ratio = 1.0999` (range `1.083` to `1.124`, `nps_ratio = 0.9119`), well below stopping condition 4 (`1.25`). Depth-13 time medians: `e1` `10,015 ms`, `pad512` `10,983 ms`, `s512_base` `12,259 ms`, `s0a` `8,996 ms`. Peak working set medians (Hash 16, depth 13, 3 runs each): `252.09`, `246.95`, `249.4`, and `251.37 MiB`. Private memory medians: `653.45`, `657.78`, `653.58`, and `658.16 MiB`.
- **Task 6 (`s512_base` vs Empyrean I, `2026-12-21T18:13:28Z` to `18:25:52Z`, `5+0.05`, 1 thread, `Hash=16`, concurrency `6`, `twosided=true`, seed `2026122101`, bounds `[0, 10]`, `alpha=beta=0.025`, cap `10,000`):** `COMPLETE_BOUNDARY`, `288` finished games (`144` complete reversed-color pairs, `0` abandoned, `5` in flight, `0` orphan games, `0` faults). Score `137-53-98` (`0.6458`), draw rate `0.3403` (`NEW` White `68-26-50`, `NEW` Black `69-27-48`, White vs Black `95-95-98`). `pair_variance_ratio = 1.0854`. Descriptive Elo `+104.4`, pair-based 95% CI `[+70.5, +140.2]`. `evaluator_check.py`: **PASS** (`NEW` `145/147` own, `2/147` opponent; `OLD` `144/146` own, `4/146` opponent; `0` unverifiable). `adjudication_check.py`: **`201/201` confirmed, `0` wrong, `0` uncertain**; `wld_recorded = wld_corrected = [137, 53, 98]`, `llr_recorded = llr_corrected = 3.691` (Cute Chess `3.69`, bounds `+3.664` and `+2.944`). Monitor: preflight CPU `12.042%`, RAM min `16,171 MiB`; run RAM min `10,727 MiB`, `pswpout_delta = 0`, `nnue_inputs_unchanged_after_run = true`.

### [2026-12-21] The VNUE v2 head runs in the engine and passes every gate before its match (Synapse #405 / #563)

**Built:** `.nnue` format version 2 in the loader and in inference (engine branch `feat/vnue-v2-output-head`, an open PR, not merged). A converter, an integer reference and a gate runner, with the record, in `docs/engineering/investigations/2026-12-21-vnue-v2-stage-b.md` and `docs/engineering/investigations/2026-12-21-vnue-v2-output-head-data/stage-b/`.

**Decisions Made:**
- **The opponent is `s512_base`, for the gates and for the match.** The owner named it in the approval of stage B, after #562 accepted it. The cost limits keep develop and Empyrean I as their references, because the plan changes the opponent only for the gates and the match.
- **The integer check is per half of a bucket.** That is the unit the vector kernel sums. The earlier check over both halves would have been stricter than needed, and with the factor 65,025 of the squared activation the difference starts to matter.
- **The bucket is read from the board and never stored.** The accumulator code stays untouched, and a position with more than 32 pieces, which UCI allows, uses the last bucket.
- **The reference was written without access to the Java code.** Loader and converter were made from the same format description by separate work, so an agreement in all 200 positions tests the description too.
- **The match is prepared and waits for its own approval.** The prediction in the launch note is that a rejection is more likely than an acceptance, because `s512_base` has the larger offline gain. The candidate is the faster network.

**Broke / Fixed:** The first run of the mate judgement stopped before judging anything, because the path of Stockfish was empty. It ran again on the saved searches. The independent review found no blocking defect. After it, the launch script checks the digests of the jar and the book, the launch note has the stop after 8 hours, three tests are stricter, and the accumulator check was repeated with the depth of every search, because the first log did not show that they were finished and counted too many nodes.

**Measurements:**
- Parity 200 of 200 for all four heads, with and without the vector module. Three damaged copies of the candidate's file gave 0 of 200. 100 searches completed to depth 11 with `NnueDebug`, 5,300,995 nodes, 0 desync reports. Bench at depth 13: Empyrean I 4,511,289, Classical 4,393,349, `s512_base` 4,931,216, all as registered, and the candidate 4,477,358.
- Native session 1 of 3, `2026-12-21T19:11:51Z` to `19:21:47Z`: Empyrean I on the new engine 1.0132 times the time of develop, its version 2 copy 1.0029 times the version 1 file, Classical 0.9918, limit 1.03 each. Candidate 39.44 ns per evaluation against 35.73 ns for Empyrean I, a projected 0.65 percent of the bench against a limit of 10. Memory +0.56 MiB peak working set and -0.39 MiB private.
- Against `s512_base` on new positions: 990 against 992 of 1,000 mates (p = 0.25), 6,211 against 6,205 of 6,224 endgame results (p = 0.99), KPK 425 of 425 for both, no false mate among the final scores.

### [2026-12-22] The 256-wide network with the new head is rejected against `s512_base` (Synapse #405 / #563)

**Built:** The match of `s_screlu_ob8` (H=256, SCReLU, eight buckets) against `s512_base` (H=512, CReLU), prepared the day before and approved by the owner. Scripts that recompute the result from the PGN and the log without the match tools, and the outputs of every check, in `docs/engineering/investigations/2026-12-21-vnue-v2-output-head-data/stage-b/` (`match/` and `results/match/`). The record is `docs/engineering/investigations/2026-12-21-vnue-v2-stage-b.md`, sections 11 to 13.

**Decisions Made:**
- **Verdict: rejected, by the rule registered before the first game.** A gain of 10 Elo over `s512_base` is rejected at 5+0.05, one thread, Hash 16. `s512_base` stays the research incumbent. The rule has no hypothesis for "weaker", so that is not claimed, although the score is below one half.
- **The result is about this network and not about its head.** The two networks differ in width, activation and buckets at once. What SCReLU and buckets are worth at equal width is still unknown.
- **Recommended next: the new head at H=512, offline, against `s512_base`,** as a proposal of its own. It answers the question this match could not, and the engine of #572 can already run such a network. Nothing was started.
- **#572 stays unmerged,** by the owner's decision, because no accepted network uses version 2 of the format.
- **The owner accepted the result on 2026-12-22.** The condition was that the other session on the host breaks no invalidation rule. It does not: the frozen rules name crashes, illegal moves, disconnects, missing games, losses on time and failed checks, and no other load. The separate rule that only work which leaves the processor idle may run beside a match was not fully kept, and that is recorded as a deviation.

**Broke / Fixed:** The registered evaluator check reads 400 games and searches one move per game, so it cannot reach the 360 searches per side of the plan. The rest of the PGN was checked too, which gives 374 and 373, and the validity of the match depends on that addition. A plan that asks for a number of searches per side should name twice as many games. Another development session ran on the host in the last 18 minutes of the match. It left mean CPU and search depth unchanged, but the lock does not keep out work that does not use it. The independent review had no blocking finding, and its four material findings were about the wording, a local helper script and the architecture record. All are resolved. The replay of the adjudications showed that Cute Chess counts the draw rule anew from every capture and pawn move. With that, all 475 adjudications follow the registered rules exactly.

**Measurements:**
- 742 games in 30 minutes. The lock was requested at `2026-12-22T16:53:13Z`, the match started after the host check at `16:53:44Z`, and the lock was released at `17:23:51Z`: 197 wins, 248 losses, 297 draws, score 0.4656, draw rate 0.4003, LLR -2.971 against a bound of -2.944. 370 complete pairs, variance ratio 0.9944. Descriptive Elo -23.9, interval from the pairs -43.0 to -4.2, not corrected for the sequential stop.
- No crash, disconnect, illegal move or loss on time. 474 of 475 adjudications confirmed and one win of `s_screlu_ob8` judged a draw, which gives a corrected LLR of -3.026. Each side reproduced 98.7 percent of its scores with its own network, and the other network at most 2.1 percent.
- Host: mean CPU 1.5 percent and 16,386 MiB free before the start, at least 8,624 MiB free during the match, no swapping.

### [2026-12-22] Output heads at H=512: two networks nominated offline, with weak support on fresh positions (Synapse #405 / #575)

**Built:** a 2 x 2 comparison of CReLU and SCReLU with one and eight material-count outputs at H=512, in two blocks of seed and data order, with `s512_base` as the control of the first. Seven new networks, five fresh position sets, and the evaluation with its selection rule, frozen in `c9cb7ae6` before the first run. Record: `docs/engineering/investigations/2026-12-22-h512-output-heads.md`. No engine code changed, and no game was played.

**Decisions Made:**
- **The frozen rule nominates `h512_s8_a` (SCReLU, eight outputs) first and `h512_s1_a` (SCReLU, one output) second.** CReLU with eight outputs fails the confirmation. The networks that could play are those of the first block, fixed before the training.
- **The support is uneven, and that is part of the result.** On the holdout all heads are better in both blocks, by 1.8 to 4.1 percent. On fresh puzzle positions all three are worse than their control in the second block. The nominated heads pass through the first block.
- **The network that plays has to pass on its own.** The owner asked for this before the freeze, so that a good second seed cannot hide a weak candidate. Here it changed nothing: both candidates pass alone.
- **Intervals on the set from games are computed by opening.** The 30,000 positions come from different games, but these start from only 14,300 openings.
- **Recommended next: the engine checks of Task 4 for both networks,** as a decision of its own. Nothing was started. `s512_base` stays the research incumbent.

**Broke / Fixed:** The plan blamed the poor general set of stage A on its size. With ten times the positions the sampling error fell to 0.5 percent as expected, but the variation between seeds on puzzle positions stayed at 1.5 points. A larger set does not help against that, and a later plan should not rely on such a set with two seeds. Bucket 18 had only 136 usable mates in 5, so the unused gate set has 288 of each shorter length. A draft of the record counted KPPK among the endings that Classical scores. The code says otherwise, and the text was corrected before it was committed.

**Measurements:**
- Holdout, mean of both blocks against the control: eight outputs -1.80 percent, SCReLU -2.99, both -4.08. Run noise 0.12 points. Interaction +0.71 (0.18 to 1.25, exploratory).
- Fresh sets, both together: +0.91, -0.73 and -0.71 percent, with a run noise of 1.01 points.
- Endgame classification: every head above its control in both blocks, by 0.8 to 3.6 points.
- Cost: 1.89 of 2.5 GPU hours and 1.17 of 4 processor hours. No training run was repeated.
- One independent review (Gemini Helium, high effort): nothing blocking or material, seven minor findings resolved.

### [2026-12-23] Engine checks of the two H=512 heads: both pass every gate, and the first match is prepared (Synapse #405 / #575)

**Built:** Task 4 of the plan for `h512_s8_a` and `h512_s1_a` on the qualified engine jar of stage B, with `s512_base` as the reference: conversion to version 2, correctness, mates, endgames, one native session for cost and memory, and the configuration of the first match. No engine code changed, and no game was played. Record: section 13 of `docs/engineering/investigations/2026-12-22-h512-output-heads.md`.

**Decisions Made:**
- **Both networks stay eligible, in the frozen order.** The gates disqualify and do not rank, so nothing here favors one over the other. `s512_base` stays the research incumbent.
- **The points the plan left open were committed before the first search** (`19b4e890`): the files and their hashes, the calculation of the head cost, and the rule that only an invalid or incomplete session allows a second one. The first session was valid, so there was no second.
- **The set of mates was used as frozen.** It has 136 mates in 5 because the source holds no more. The plan names that number, so no amendment was needed. The lower sensitivity at this length is stated.
- **The native session waited for the owner.** Other development sessions were active when it was first possible. It started only after the owner had confirmed that they were closed and a new host check had passed.
- **Recommended next: the first match, `h512_s8_a` against `s512_base`,** as a decision of its own. Speed no longer decides it, so it tests the head itself at equal width.

**Broke / Fixed:** `native-memory.ps1` and the bench script needed no change. The run script of the match now contains the quiet-host check and the measurement of the WSL load, which stage B did not have. Its whole chain was tested against a throwaway folder with a wrong jar, so that it could not start a game. The independent review found that the watch script, taken over from stage B, noted a stop before it had succeeded and would not have tried again. Stage B never needed the stop. It is fixed here and tested with a stand-in process.

**Measurements:**
- Cost of the head: +4.38 ns per call with eight outputs and +4.22 with one, 0.82 and 0.79 percent of the bench time of `s512_base` (limit 5). Eight outputs against one: +3.78 ns in a direct comparison and 0.2 ns through `s512_base`, so between nothing and about 1 percent.
- Version 2 format on an equal tree: time ratio 1.002 (limit 1.03).
- Memory above `s512_base`: at most 6.0 MiB (limit 16), less than the spread between runs of one network.
- Mates solved: 994 for both against 996 of 1,000. Endgame results kept: 6,301 and 6,296 against 6,297 of 6,315. No false mate, no lost mate in 2 or 3, no KPK lost.
- Host: 0 of 12 samples disturbed. Processor time 1.49 of 4 hours, one of two native sessions.
- One independent review (Gemini Helium, high effort): every gate reproduced from the raw rows, nothing blocking, one material and five minor findings, resolved.

### [2026-12-23] First match of the H=512 heads: `h512_s8_a` accepted against `s512_base` (Synapse #405 / #575)

**Built:** the registered match of the network with SCReLU and eight outputs against the research incumbent of equal width, on the qualified engine jar of stage B, with its verification from the PGN and the log. No engine code changed. Record: section 14 of `docs/engineering/investigations/2026-12-22-h512-output-heads.md`.

**Decisions Made:**
- **Verdict: accepted.** The recorded LLR passed +3.664, and the LLR after the check of all adjudications passed +2.944, as the rule for two nominated networks asks.
- **Recommended: `h512_s8_a` as the research incumbent.** This waits for the owner's acceptance of the evidence, and until then `s512_base` stays.
- **The second match is not played.** The plan ends the question with an acceptance. What the buckets add to the activation would be a new question with a plan of its own.
- **#572 stays unmerged for now.** With this result a network that needs version 2 of the format exists for the first time, so the merge becomes a real question, decided separately.

**Broke / Fixed:** nothing broke. The stop procedure that the review of the engine checks had corrected was not needed. The evaluator check ran over the whole PGN from the start, which stage B had to add afterwards.

**Measurements:**
- 637 wins, 532 losses and 782 draws in 1,951 finished games, LLR +3.703 recorded and +3.716 corrected. 975 complete pairs, variance ratio 0.958.
- Descriptive Elo +18.7, interval from the pairs +6.9 to +30.3. The early stop pushes the estimate away from zero. The prediction was -10 to +30.
- 1,265 adjudications: 1,260 confirmed, 4 wrong (two for each side), 1 uncertain. No crash, disconnect, illegal move or loss on time.
- Evaluator identity: 98.0 and 98.2 percent of the scores reproduced with the own network, 3.0 and 3.3 percent with the other.
- Host: 79 minutes, 0 of 149 samples disturbed, at least 3,233 MiB free, nothing swapped out in WSL.
- One independent review (Gemini Helium, high effort) reproduced the result from the raw PGN and log with its own code: nothing blocking or material, three minor findings, resolved.

### [2026-12-23] The owner accepts the H=512 match: `h512_s8_a` is the research incumbent (Synapse #405 / #575)

**Built:** nothing. This entry records the owner's decision on the evidence of #575 and closes that investigation.

**Decisions Made:**
- **`h512_s8_a` is the research incumbent** (H=512, SCReLU, eight material buckets, VNUE version 2, SHA-256 `31adc06fe061b11d2b9bf0575ef6d7973b760fd4d9af3f7d0e7c65548bf58585`).
- **`s512_base` is kept as the previous accepted reference,** and `h512_s1_a` as a network that passed every check and was not played. It was not rejected. Its match is not started, because the plan ends the question with an acceptance.
- **Demonstrated and descriptive stay apart.** Demonstrated are two test decisions at 5+0.05 and one thread: `s512_base` is stronger than Empyrean I (#562), and `h512_s8_a` is stronger than `s512_base` (#575). The Elo figures of these matches are descriptive, are pushed away from zero by the early stop, and are not added up. `h512_s8_a` has no match against Empyrean I, Classical or another engine.
- **The research on output heads is complete.** Next come the engine support for the format (#572) and a plan for the production qualification, each with its own approval. No default changes.

**Broke / Fixed:** nothing.

**Measurements:** none new. They are in section 14 of `docs/engineering/investigations/2026-12-22-h512-output-heads.md`.

### [2026-12-23] The engine support for the accepted network is ready for its merge decision (Synapse #405 / #575, #572)

**Built:** the branch of #572 was brought up to develop at `5a505835`, and two documents were amended. No production code changed, and #572 is not merged by this entry.

**Decisions Made:**
- **No code change is needed before the merge.** The loader, both output kernels, the overflow check, the bucket choice, the score limit and the evaluator selection were read again against the accepted network `h512_s8_a`, and no defect was found.
- **The earlier evidence is reused, not repeated.** Develop has no change under `engine-core`, `engine-uci` or the build files since the branch left it, and a clean build of the merged tree gives the jar that passed the engine checks and played the match, byte for byte.
- **The requirements document was behind the approved design.** `docs/NNUE_PRD.md` still fixed clipped ReLU with one output and allowed only the width to vary. It now names the squared activation, the eight outputs and format version 2, and says that reading such a network does not qualify it as the default. The export contract now names the converter that writes version 2 files.
- **Three limits shared with develop stay as they are:** the accumulator proof covers 32 pieces while UCI accepts boards with more, the stream loader does not notice trailing bytes, and UCI reads a whole `EvalFile` before checking its length. None can affect `h512_s8_a`: its accumulators stay within -25,361 and 10,023 for any 64 pieces, and the engine loads network files through the byte array loader, which does check the length.

**Broke / Fixed:** nothing broke.

**Measurements:**
- Jar SHA-256 `4d7e7a8dc9e3b5d9a26b5c7e84a66f735edeab9e217847ece4c78c54aee61dda`, equal to the qualified jar of commit `1a8822d6`.
- NNUE, KPK and evaluator selection tests: 253 in `engine-core` (3 skipped) and 35 in `engine-uci` (1 skipped), no failure.
- Incremental accumulators against a full rebuild over random games: 1,800 games of up to 60 plies for each of seven combinations of width, scale and head, seed 20261223, no difference.
- `h512_s8_a`: the largest half of a bucket uses 31 percent of the `int` range of the vector kernel. Before the limit of 30,000 cp, no accumulator state can give more than 143,314 cp.

### [2026-12-23] Stage 1 of the production qualification fails for `h512_s8_a`, on short mates and on played endgames (Synapse #405 / #533)

**Built:** the frozen protocol (`9a105098`), its stage 1 (tactical gate, four threads, 20 played endgames), a diagnosis of every failure, and an assessment of the short-mate failures from existing records. No production code changed, and no search, network or requirement was adjusted.

**Decisions Made:**
- **The verdict is a failure for optional use and for the default.** The network still misses `mates-60` and `mirror-4` at 10,000,000 nodes, and in `mates-60` its move gives the forced win away. It keeps 6 of 9 won endings where Classical keeps 8, and the rule allows one fewer.
- **The owner accepted the tactical failure for both levels and held stage 2.** Speed and memory are therefore not measured.
- **The mates are a search interaction, not a defect.** Observed: with reverse futility pruning off everywhere both are found. Inferred: the rule cuts the defender's first reply, because its assumption, that the static score is a floor for the side to move, fails in a zugzwang (`mates-60`, for both evaluators) and in front of a mating threat the network does not see (`mirror-4`). The causal node is shown for `mates-60` with Empyrean I only. For `mirror-4` it is not established.
- **No margin or depth limit is proposed again.** By the derived bounds the cuts clear their margin by 10 to 15 centipawns in one position and by 532 to 815 in the other. Two margin corrections and one depth limit were rejected in December.
- **A stricter zugzwang guard is the only narrow idea left untested.** It has a reason for `mates-60` only and none for the endings.
- **Recommended: stop the production qualification of this network** and keep it as the research incumbent. Decided so in the next entry.
- **Recommended for the next network:** run the tactical gate and the played endgames before a match. Together they took about 40 minutes.

**Broke / Fixed:** the first version of the endgame replay could not see an accumulator desync, because its driver drops the engine's log. It was replaced before its result was used. The original file of the mate suite was not found, was rebuilt from committed records and agrees with them on all 1,070 positions. Its source turned up later, see the next entry.

**Measurements:**
- Tactical suite: 775 known mates against Classical's 729 of 1,049, only the network 75, only Classical 29. Classical's 1,070 searches equal those of 2026-12-18.
- Played endgames: wins 6 against 8, draws 8 against 8, first moves 18 of 18. Lost wins: `queen-knight-pawn` and `imbalance-saavedra`, both to the fifty-move rule. Empyrean I kept both on the same engine rules.
- Four threads: no error, illegal move or desync in 50 searches of 5 seconds (87,234,901 nodes).
- Static score of the defender after the mating move, network against Classical: +420 against +194 in `mates-60`, -636 against -1790 in `mirror-4`. All 19 networks scored at the `mates-60` node in December gave the mated side the better game (+113 to +443).
- Full record: `docs/engineering/investigations/2026-12-23-h512-s8a-production-qualification.md`.

### [2026-12-23] The production qualification of `h512_s8_a` is stopped (Synapse #405 / #533 / #577)

**Built:** nothing in the engine. The record of the qualification was completed and reviewed.

**Decisions Made:**
- **The owner accepted both failed verdicts,** for optional distribution and for the default, and stopped this qualification. Stages 2 (native speed and memory), 3 (matches) and 4 (packaging) are cancelled for this attempt.
- **Unchanged:** `h512_s8_a` is the research incumbent, Empyrean I the released optional evaluator, Classical the default. The requirements stay as frozen, including the memory limit of 30.52 MiB.
- **Speed, start-up and memory of this network against Classical are unmeasured.** They neither passed nor failed.

**Broke / Fixed:**
- The first version of the record stated the pruning cut in `mirror-4` as a fact. It is inferred from derived bounds, and no trace or isolated intervention exists for it. The record now separates observed, inferred and unverified statements.
- The frozen plan said that the source of the mate list was gone. It is on disk, and the list was regenerated from it with its registered hash.
- The record first explained the lost endings by a score that gives the search nothing to follow. The tablebase confirms that the network makes no lasting progress, but the static scores do not prove why. The cause is now stated as open.

**Measurements:**
- One independent review (Gemini Helium, high effort) recomputed the verdicts from the raw records: nothing blocking or material, seven minor findings, resolved.
- 1,069 positions decide the tactical gate: 1,049 with a known mate, which are the denominator of the mate figures, and 20 with only a best move, which count for correctness.

### [2026-12-23] Assessment: what the engine should take over from the network (Synapse #405 / #533)

**Built:** an assessment from code, saved games, earlier records and tablebases. No engine was run, and no code or requirement changed. Record: `docs/engineering/investigations/2026-12-23-nnue-engine-responsibilities.md`.

**Decisions Made:** none. The assessment recommends the following, and the owner has not decided on it:
- **One measurement without a code change:** whether Classical converts endings with four men better than the networks in general. If so, `classicalOwns` could cover all positions with at most four men, which is closed under captures and promotions like today's rule.
- **Defer a zugzwang safeguard** until a candidate fails the tactical gate on a zugzwang alone. It would then be verified null move, an ordinary search candidate for both evaluators. A guard by material is not supported by the rates below.
- **Leave reverse futility pruning alone,** keep local tablebases (#524) as a feature of their own, and start no training for these failures.
- **Run the registered tactical gate, four threads and the played endgames against Classical before a match.** The engine checks of #575 compared `h512_s8_a` with `s512_base` only, so a weakness of both could not show.
- **The default stays out of reach of all of these:** `mirror-4` has no known principled remedy, and Empyrean I exceeds the memory limit.

**Broke / Fixed:** nothing.

**Measurements:**
- Tablebase distance to the win in the two lost endings: with Classical it falls to 1 half-move, with the network it ends at 31 and 27.
- 3,049 games of six matches: 291 reached four men outside today's rule, 25 of them queen against pawn or rook. None of the 25 was given away.
- Zugzwang in positions of those games with four and five men: 7 of 2,522 with pawns only, 4 of 2,386 with a lone knight, 0 of 4,998 with a lone bishop, 0 of 10,097 with a rook or a queen.

### [2026-12-23] Production screening before matches, and the protocol for four-man endings (Synapse #405 / #533)

**Built:** a section on network candidates in `docs/engineering/strength-testing-policy.md`, and the protocol, positions and script for measuring whether Classical converts endings with four men better than the networks (`docs/superpowers/plans/2026-12-23-four-man-endings.md`). No engine was run.

**Decisions Made:**
- **A production-directed network candidate passes the registered tactical gate, four threads and the played endgames against Classical before a competitive match** (owner). A comparison with a research incumbent alone is not enough, because both networks can share a weakness. A research-only match without a passed screening needs its own approval that names the exception. Tools, positions and limits are the existing ones.
- **The four-man measurement is approved with its thresholds** (owner). The unclear "no real harm" is now two counts: no class of won positions more than 2 below either network, and at most 1 of 50 drawn positions fewer.
- **Classical's own games stand for the engine with the wider rule.** The set is closed, and the only search decision that asks for the evaluator calls the same function as the wider rule would.
- **The positions of three classes are at least 11 half-moves from the next step of the win** (owner, after the review and before any search). The rule was added after the first approval and changes what the unchanged thresholds measure: the reliability of difficult conversions, not average play with four men. The random draw is kept and not played.

**Broke / Fixed:**
- The first script took an interrupted run as complete when the time cap prevented the repeat of a faulty game. Found by a test with invented results and by the independent review, and fixed before any game.
- The first draw of the positions was mostly decided within a few half-moves, 50 of 75 in the three classes where the evaluators could differ.

**Measurements:**
- Local tablebase answers equal the saved Lichess answers in 1,038 of 1,038 positions with at most five men, for the position and for every move.
- A perfect player wins 150 of 150 and holds 50 of 50 against the defence of the script. A player who makes no progress wins none of the 150.
- One independent review (Gemini Helium, high effort): nothing blocking, two material findings. One is fixed, the other was decided by the owner as above.

### [2026-12-23] Four-man endings: Classical is better, but not reliable enough (Synapse #405 / #533)

**Built:** the registered run of `docs/superpowers/plans/2026-12-23-four-man-endings.md`, 200 positions with three evaluators against a perfect defence. No code of the engine changed.

**Decisions Made:**
- **The wider rule is dropped** by the registered stopping rule. `classicalOwns` stays as it is. There is no second sample and no adjusted limit.
- **The host check was amended for this run only** (owner). The quiet-machine check had been copied from the match setup without a reason of its own. Searches with a fixed node budget do not change under load, so limits on load and memory replaced it. The rules for SPRTs, matches and native timing are unchanged.
- **A game without an answer in both attempts is unfinished,** and a run with an unfinished game has no verdict (owner). Before, a time-out caused by the machine could have counted against an evaluator.

**Broke / Fixed:**
- The first start was stopped by the script's identity check. One digit of the hash of Empyrean I had been copied wrongly into the protocol. The network file was right. No registered position had been searched.
- The run script would have continued after a failed start-up test, because a pipe hid the exit code. Fixed before the run.

**Measurements:**
- Won of 150: Classical 128, `h512_s8_a` 117, Empyrean I 119. Queen against rook 10, 3 and 6 of 25, queen against pawn 18, 14 and 14. The other four classes are won by everyone, except for one game of Empyrean I.
- Held of 50 drawn: 34, 32 and 34.
- Classical against `h512_s8_a`: 14 positions won only by Classical, 3 only by the network, one-sided p 0.0064.
- Of 86 lost wins, 82 ended by the fifty-move rule. 18 positions were won by nobody.
- 600 games in 478 seconds, no fault. An independent replay of all moves gives the same 600 outcomes.

### [2026-12-23] Phase 25 closed: stronger networks, no new default (Synapse #405)

**Built:** no engine change. The closing records only: this entry, the phase text of `CLAUDE.md` and `dev-entries/README.md`, and the roadmap in `docs/architecture/empyrean/`.

**Decisions Made (owner):**
- **The phase is concluded, with substantial research success and without an NNUE default.** The exit clause for this case asks for the reasons and for what stays unresolved. Both are below and in the table under Exit.
- **Evaluators:** Classical is the default. Empyrean I is the released optional evaluator. `h512_s8_a` is the accepted research incumbent and **not qualified for production**. `s512_base` is the previous accepted reference. `h512_s1_a` is qualified in the engine checks of #575 and unplayed, not rejected.
- **The four-man evaluation policy is closed after its failed measurement.** It is not implemented, repeated or narrowed, and its thresholds are not relaxed.
- **Kept in the engine:** support for version 2 of the network format, with SCReLU and eight material buckets (#572).
- **Kept as a rule:** the production screening before any production-directed match (`docs/engineering/strength-testing-policy.md`). It does not end with the phase.
- **No phase follows.** No milestone, issue or backlog is created for one. The next strategic objective is a separate decision, and until then decisions go to `dev-entries/misc.md`.

**Demonstrated, each at its own setting:**
- Empyrean I is stronger than Classical in self-play, and met the registered rule against two external engines (#536).
- `s512_base` is stronger than Empyrean I (#562: 137-53-98 in 288 games), and `h512_s8_a` is stronger than `s512_base` (#575: 637-532-782 in 1,951 games). Both are accepted sequential tests at 5+0.05 on one thread.

**Descriptive only:** the Elo estimates of these matches. The sequential tests stop at a bound, which biases the estimate, and the matches have different opponents and settings. The estimates are not added up, and no total gain is claimed. `h512_s8_a` has not played Classical, Empyrean I or an external engine.

**Unresolved, deferred and not queued:**
- **#533:** short forced mates that a network misses and Classical finds. The registered gate stays failed for Empyrean I and for `h512_s8_a`. `mates-60` is a null move cut in a zugzwang for `h512_s8_a`. The cutting node in `mirror-4` is not established.
- **Endgame conversion:** weak for every evaluator in queen against rook and queen against pawn, and weaker for the networks.
- **Memory:** the limit of 30.52 MiB above Classical stands. Empyrean I exceeds it. For `h512_s8_a` it is not measured.
- **Several threads, longer time controls and external engines** for `h512_s8_a`: not measured.
- **#524, local tablebases, is a feature of its own.** It was never a requirement of this phase, and it is deferred.

**Preserved.** Nothing was deleted.
- In the working folder outside the repository, with recorded hashes: all networks, checkpoints, training logs, match archives and qualification records.
- As a verified second copy on another drive of the same machine: Empyrean I with its recovery folder, the networks, final weights, sets and match of #575, the qualification of `h512_s8_a`, and the studies of the output heads (#563) and of the training direction with `s512_base` and `s0a`.
- Once only: intermediate checkpoints, the older pilot and successor runs, the raw match folders on the Windows side, and the large prepared training sets (about 40 GB), which were derived from the public Lichess evaluations by recorded steps.
- In the repository: Empyrean I with its raw weights (`networks/empyrean-1/`), and the reports, manifests and checksums of each study.
- A copy off the machine does not exist and is still recommended.

**Broke / Fixed:** the studies of the H=256 output heads and of the training direction, among them the network `s_screlu_ob8`, had no second copy. It was added and verified on 2026-12-23.

**Measurements:** none beyond the entries above. The integrity check of the four-man result is in section 9 of its plan.
