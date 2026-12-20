# Empyrean I reliability investigations

**Goal:** explain three failures of the Empyrean I production qualification well enough to propose the smallest justified experiments, without running them. The failures are recorded in `docs/engineering/investigations/2026-12-18-empyrean-1-qualification.md`, against the rules of `docs/superpowers/plans/2026-12-18-empyrean-1-qualification.md`.

Status: investigation plan, written before any investigation result. It needs no approval of its own, because nothing in it changes engine behaviour. Every experiment it leads to is proposed to the owner with its own bounds and is not run here.

## Owner decisions of 2026-12-18 that bound this work

- The qualification result is accepted. Classical stays the default until every production gate passes.
- Neither KPK variant that failed (the network score plus Classical's 400 win bonus, or draws only) is chosen for production. The conflict between exact KPK knowledge and the network's scores is investigated first, and the simplest justified solution is proposed.
- Whether Classical's existing mop-up knowledge can be reused selectively with the network is investigated.
- The short-mate failures and possible interactions between the network's score scale and search pruning are investigated separately.
- These are hypotheses, not established root causes.
- No new network, no broad search retuning, no relaxed criteria, and none of the three blocked matches.

## Rules common to all three investigations

**Allowed:** reading code and records; offline computation with the unchanged network and evaluators (static evaluations, enumeration of exact tables, the existing node-limited searches through UCI or the engine API); instrumentation that records what the search decides without changing any decision, built in a scratch worktree and never committed to a production branch; Lichess tablebase requests, sequential, cached, at most one a second, within the budget of each investigation.

**Not allowed:** any change to a search or evaluation decision, even in a scratch build; a new or retrained network; a match; a native timing run; changes to the registered rules.

**Outputs:** one report per investigation under `docs/engineering/investigations/`, with a `-data/` folder holding the programs and records it used, a `SHA256SUMS` file and no local paths. Each report separates measured facts, explanations that the measurements support, and hypotheses still open. Each proposed experiment states its hypothesis, the single change, the registered checks it would be judged by (unchanged), its compute budget, its stop condition and what result would support or refute the hypothesis.

**Ownership,** so that no two investigations answer the same question:

| Question | Owner |
|---|---|
| KPK positions, the promotion case of `KpkSearchTest`, the network's scores right after a promotion from KPK | KPK |
| Bare-king endings (queen, rook, two bishops, bishop and knight against a king), Classical's mop-up term, the four wins the network did not keep in the endgame assessment | Mop-up |
| Missed mates in the tactical set, the network's score scale against Classical's, every pruning rule with a centipawn margin | Short mates |

The scale measurement of the short-mates investigation is the one the other two cite.

## 1. KPK: why exact KPK knowledge conflicts with the network's scores

**Question.** Why do both failed variants fail the registered KPK compatibility check (step 3 of the qualification plan), and which treatment of exact KPK knowledge on the network path is the simplest one that can meet that check?

**Hypotheses.**
- K1. The one won position at -36 with the bonus is the network scoring a won position at -436. An additive bonus cannot keep every won position above 0 while the network's own error in KPK is larger than the bonus.
- K2. The promotion case (`8/4P3/8/8/8/8/5k2/K7 w`, depth 4, rule "move e7e8, score > 900") is decided by the network's score of the queen ending after the promotion, not by the KPK table. If so, no KPK treatment can change it, and its threshold of 900 is a constant chosen on Classical's scale.
- K3. The inversions (a won pawn ending scored above the network's own score after the promotion) come from adding a fixed bonus to a network score whose level in KPK differs from its level in the resulting queen endings.
- K4. A treatment that replaces the network's score in exact KPK wins by a bounded score (above 0, rising with the pawn's progress, below the network's own scores after promotion) meets every static part of the check. Draws stay at 0, as in both variants.

**Allowed work.** Enumerate every legal KPK position with the committed `Kpk` table and the network (as `KpkScale.java` does). Enumerate the queen endings reachable by a promotion from won KPK positions and record the network's scores there. Evaluate candidate KPK formulas offline against the static parts of the check: won positions above 0, inversions, distance from the mate and tablebase ranges. Run the `KpkSearchTest` positions on the unchanged jars to read the principal variations and leaf scores. No tablebase requests (the KPK table is exact, and a queen ending after a safe promotion is a known win).

**Budget.** 2 hours of CPU. No search-based test of a candidate formula, because that needs a changed evaluator and is an experiment.

**Stop.** When K1 to K3 are each confirmed or refuted from the enumerations, and either a candidate meets every static part of the check or it is shown that no function of the KPK table alone can.

## 2. Mop-up: can Classical's mop-up knowledge be reused selectively with the network?

**Question.** What does Classical's mop-up term do, when does it apply and on what scale, does the network's score already guide the attacker in bare-king endings, and could the term, or a part of it, be added to the network's score without breaking the network path's contracts?

**Hypotheses.**
- M1. The network's score in KBNK and KBBK does not rise as the defending king is driven to the mating corner or edge, so the search has no gradient to follow. This would explain 0 of 25 KBNK and 13 of 25 KBBK mates against Classical's 17 and 25.
- M2. In KQK and KRK the network's score gives enough guidance, which would explain 24 and 25 of 25.
- M3. Two of the four wins the network did not keep in the endgame assessment (bishop and knight, two bishops) are mop-up positions. The other two (`queen-knight-pawn`, `imbalance-saavedra`) are not, and mop-up would not reach them.
- M4. Classical's term is a function of the board alone, so adding it on the network path, restricted to bare-king endings, leaves the accumulator contract, the mirror symmetry and the mate range untouched. Its scale has to be checked against the network's.

**Allowed work.** Read Classical's term and its conditions. For each of the four endings draw 2,000 legal positions with a fixed seed, and record the network's score, Classical's score and the term's own value against the defending king's distance to the mating corner or edge and against the distance between the kings. Read the recorded games of the simple-mates run and the endgame assessment (`step1-results.zip`, `endgame-results.zip`). Up to 100 tablebase requests for positions of the four lost wins that the cached answers do not cover.

**Budget.** 2 hours of CPU, 100 tablebase requests.

**Stop.** When M1 to M3 are each confirmed or refuted for every ending and every lost win, and the compatibility questions of M4 are answered from the code.

## 3. Short mates: the missed mates and the score scale in pruning

**Question.** Why does the search with the network miss four mates in 3 or less that Classical finds, and does the network's score scale interact with the search's centipawn margins?

**Hypotheses.**
- S1. The network's scores are larger than Classical's on the same positions (about 1.3 times, a figure that predates this work and is untested here).
- S2. In `mates-438-row551320` and `mates-443-row56660` the search stalls in quiescence (about 25 quiescence nodes per main-search node were measured), and a margin in centipawns, such as delta pruning, behaves differently under the network's scores.
- S3. `mates-704-row374842` stalls in the registered UCI search but found its mate in the measurement through the engine API. The difference comes from a setting or state that differs between the two (hash size, a new game, threads, time control or search entry point), not from the evaluator alone.
- S4. `mates-60-row1144629` reaches depth 21 without the mate in 3 that Classical finds at depth 5. A reduction or pruning rule removes the mating line, or the network's scores order moves so that the line is never searched at full depth. This position does not stall and is kept apart from S2.

**Allowed work.** Static evaluations of both evaluators on one fixed set of positions (the 1,070 tactical positions of step 1 and the 2,000 parity positions), with the ratio and its spread reported. An inventory of every search rule that compares a score with a centipawn margin, with file and line. Instrumentation in a scratch build that records, along the known mating line of each of the four positions, whether each move was searched, reduced or pruned and by which rule, and the static scores and margins involved, at the registered node limits. Searches of the four positions on the unchanged jars through UCI and the API with the settings recorded side by side.

**Budget.** 3 hours of CPU, no tablebase requests (the mates are known from the positions file).

**Stop.** When S1 is measured, and each of the four positions is attributed to a named rule or setting, or recorded as not attributable within the budget.

## Revision 2: overnight implementation (2026-12-19)

**Approval reference.** The owner's instruction "Empyrean I: Overnight autonomous engineering session", received at 2026-12-18T21:26Z, authorizes routine engineering decisions, local branches and commits, justified fixes with regression tests, bounded diagnostics, the original qualification gates on a coherent candidate, and the three approved matches only if those gates pass. It forbids training, changes to the network or its metadata, switching the default, publishing the network, pushing or merging production changes, uploads, and larger external request budgets. Deadline 2026-12-19T03:26Z, with the last 30 minutes (from 02:56Z) reserved for verification, evidence and the report. Every delegated agent, experiment and review ends before the deadline.

**Findings this revision builds on** (sections 1 to 3, reported in the three investigation reports): the network scores bare-king endings with no gradient towards the mating edge (falling in KQK and KBBK, the wrong corner in KBNK); an additive KPK bonus keeps the network's error, and the KPK promotion case is decided by the network's queen-ending score; the short mates are removed by razoring and late move pruning on mating lines the network scores far below alpha, and the deep iteration that finds them runs out of budget; `mates-60` is lost to reverse futility and null move in a zugzwang. The measured static scale ratio is 1.00.

**Slices, in dependency order.**

| Slice | Branch | Change | Seam and test | Checks |
|---|---|---|---|---|
| P. Packaging gaps | `feat/empyrean-bundled-packaging` | An explicit `EvalType=NNUE` never plays Classical in its place: a named `EvalFile` that fails to load ends the engine with status 2 and a reason, as the bundled path does (the owner's instruction supersedes the PRD US-2 fallback for explicit requests). The bundled-network profile fails the build when the network file is missing or its SHA-256 differs. | UCI child-process tests: named missing or corrupt file with `EvalType=NNUE` exits 2 and never searches. Build with a wrong `-Dvex.networkDir` fails | full build, CI groups, packaging cases |
| E. Exact-knowledge endings | `fix/empyrean-reliability`, on top of P | On the network path, positions decided by exact or specialised endgame knowledge are scored by Classical's evaluation, which holds that knowledge: king and pawn against king (the exact table), and pawnless endings in which one side has only its king and the other has mating material (a queen, a rook, bishop and knight, bishops on both colours, or more). Every other position keeps the network's score. Parity and the oracle keep testing the raw network score. | `NnueEvaluator.evaluate` with a committed fixture network: covered positions equal `ClassicalEvaluator` for both colours and sides to move; uncovered positions equal the raw network score; the oracle reads the raw score | KPK compatibility check (static and the 15 `KpkSearchTest` cases), simple mates, endgame assessment, symmetry tests, desync run, Classical bench unchanged |
| T. Tactical ablation | none (measurement) | The network with `-Dvex.off=razoring` (an existing switch) on the 1,070 registered positions and their 10,000,000-node re-search, and on a disjoint set of mates (rows after the registered 1,000 of `mates.tsv`) for Classical, the network and the network without razoring. | none | registered tactical rule, computed the same way on both sets |
| Q. Qualification of the candidate | `fix/empyrean-reliability` | none | none | every original gate that applies, the native speed and memory step on a quiet host, and the matches only if every gate passes and the time left covers them |

**Semantics of slice E, fixed before any result.** The network is not asked to evaluate positions whose evaluation is decided by exact or specialised knowledge that Classical already carries. In those positions Classical's score is the evaluation, so there is one owner per position and no blend of the two. Within KPK and across the promotion into a queen ending, Classical's scores are bounded by its own tests (`KpkTest`: every won pawn ending above a draw and below every queen ending, every pawn step raising the score). With slice E the queen ending after a promotion is a covered position too, so that bound holds on the network path as well. The network's score jumps where play enters a covered ending. This is reported and not tuned.

**Decision rule for slice T, fixed before any result.** Razoring off becomes a production proposal for the network path only if all of these hold: on the registered set the net missed-mate gap falls to 2 percent or less, or the sign test reaches p of 0.05 or more; no mate that the network found before is lost, net, on either set; and on the disjoint set the network without razoring closes at least half of its net gap to Classical. Even then it is only proposed, because it changes playing strength and no strength match is authorized unless every gate passes. `mates-60` is not addressed by any slice. A change aimed at its zugzwang would be a fix for one position.

**Amendment of 2026-12-18T21:45Z to the slice T rule, recorded before slice T reported any result.** As first written, a passing slice T could only be proposed, so the tactical gate could not pass tonight by construction and the approved matches could never start. That made the rule circular: the approved 200-game match against Classical is the measurement of the production build's strength, and it is authorized only once every gate passes. The rule is therefore: if slice T's decision rule holds, and the gates slice E can change (simple mates, endgame assessment, KPK compatibility) pass on the slice E candidate, razoring is switched off on the network path only, Classical's search stays as it is (its bench stays at 4,393,349 nodes), and the registered tactical gate is run again on that build with its original rule. If either condition fails, the search is not changed tonight, and the evidence is reported. Whether the full path still fits before 02:56Z is checked before each step is started.

**Not in this revision:** margin retuning, mate distance pruning and any other change to the search shared with Classical (they change the default evaluator's search, whose strength could only be checked with an unapproved match), the fixed KPK score proposed in section 1 (superseded by slice E, which keeps Classical's tested bound across the promotion), new networks.

### Execution record of revision 2

Start 2026-12-18T21:26Z. Deadline 2026-12-19T03:26Z.

| Slice | Status | Evidence |
|---|---|---|
| P | done: `5b8e6410` (an explicit NNUE request ends with status 2 on a load failure, whatever `StrictNnue` says), `3178edd9` (the bundled profile fails the build without the network file; existence check only) | the implementer's report and the builds of the integrated heads |
| E | done: `73356778` (KPK and pawnless endings with a bare king against mating material scored by Classical), `40da8fd2` (the set closed under every move: KPK, or no pawns and a bare king). Candidate A is `40da8fd2` | `2026-12-19-empyrean-1-reliability-fixes.md` |
| T | done: the decision rule held; `0e2e2750` (22:03:52Z) switched razoring off when the simple mates and KPK had passed on the closed slice E candidate and the endgame assessment only on the first one (7 of 9 wins); the closed candidate's assessment passed with the same counts at 22:18:36Z, which completed the amendment's condition after the commit; that change regressed the KBNK simple mates (13 against 17); `ee0b7d7b` keeps razoring where Classical scores the node. Candidate C is `ee0b7d7b` | `2026-12-19-empyrean-1-razoring-ablation.md`, `2026-12-19-empyrean-1-reliability-fixes.md` |
| Q | done, with two gates failing on the candidates: the tactical gate (three mates in 3 or less still missed on C, four on A) and step 4's peak memory rule (110.2 MiB more on C; 116.5 MiB more on develop's network path, measured afterwards). Every other gate passes on C. The matches are not started. One independent review ran (seven findings: two fixed in code, one fixed in comments, the timing of `0e2e2750` recorded above, three recorded as limits) | `2026-12-19-empyrean-1-reliability-fixes.md` |

Deviation from the slice table: slice E's first form (`73356778`) left out the positions a capture leads to from its endings (a lone minor piece, two knights, bishops on one colour, bare kings). Quiescence reached them, the network path's search inside KBNK was then not Classical's, and the KBNK simple mates fell three short of the rule (14 against 17). The closure in `40da8fd2` was added for that reason, and the same reasoning gave `ee0b7d7b`.

After the review, `78ed9507` (the build checks the network's SHA-256), `cf9f9423` (the golden generator writes the network's own score) and `6c6ade41` (comments) were added, and step 4 measured `6c6ade41`. After step 4, two packaging fixes were added: the command line reads the evaluator name as `setoption` does, and `vex.networkDir` is accepted by the test JVMs. Neither touches the search or the evaluation, and both benches keep their node counts.

Diagnostics after slice Q, not experiments of this plan: switching reverse futility pruning off on candidate C finds each of the three remaining short mates at Classical's depth or below, and mates-60's tree departs from the razoring ablation's at depth 14 because of the slice E handover. No change followed, because a mate suite rewards less pruning by construction and no remaining gate measures playing strength. For the memory failure, WSL diagnostics support the hypothesis that the vector code allocates before the JIT compiles it, but they reproduce only about half of the native difference, so the cause is not established.

Outstanding and next action: none inside this plan. The owner decides the tactical and memory criteria questions, whether a preregistered reverse futility experiment with a strength measurement is wanted, and the push scope.

## Revision 3: the two remaining blockers (2026-12-19)

**Approval reference.** The owner's instruction of 2026-12-19, received at 15:44Z, accepts the overnight outcome and approves: the documentation PR of `research/empyrean-1-qualification-record` at `48efd475` with issue links and embedded figures; candidate C (`ee0b7d7b`) as the working qualification candidate with candidate A (`40da8fd2`) as the experimental control; a bounded, preregistered trace of the reverse futility pruning decisions behind the three remaining short-mate misses and the smallest justified evaluator-aware correction; an investigation of the network path's peak-memory overhead on the native host; and a rerun of the applicable gates if both blockers are resolved. It forbids retraining, speculative architecture changes, publishing weights, merging production changes, switching the default, relaxing the +32 MB rule or excluding startup peaks without a separate decision, broad search retuning, disabling reverse futility pruning globally, a general rewrite of Classical's endgame, and any strength match beyond the three approved ones without approval. The production branch stays local. The owner keeps a game running on the measurement host (2026-12-19), so the native preflight may refuse timing runs. It is not bypassed.

**Slices, in dependency order.**

| Slice | Where | Work | Checks |
|---|---|---|---|
| D. Evidence and tracking | `research/empyrean-1-qualification-record`, GitHub | Push at `48efd475`, open the documentation PR, update the bodies of #405 and #533 to #537 to the measured status with figures pinned to `48efd475`, attach the benchmark report and a deck link to #405 | diff audit: documentation only, no weights, checkpoints, datasets, credentials or local paths |
| R1. Reverse futility trace | scratch worktree at `ee0b7d7b` plus the record-only `instrumentation.diff` of the short-mates investigation, extended to print each reverse futility exit's margin, `improving` flag and side to move | For `mates-60` (root move `c3c4`), `mates-438` (`e8c6`) and `src-3` (`d8b7`): trace the mating root move's subtree to ply 6 in every iteration from 3 to the first iteration in which C with `vex.off=rfp` finds the mate, plus one. Run the same traces on C with `vex.off=rfp`, on Classical (same jar) and on A. For every reverse futility exit in a traced subtree, record ply, side to move relative to the mating side, depth, window, the network's static evaluation, margin and clearance (`se - margin - beta`), Classical's static evaluation of the same position, and Stockfish 19's verdict on that position (`go depth 18`, local, mate or not) | record-only: the instrumented jar's bench counts equal C's (4,393,349 and 4,511,289) and its untraced UCI results on the three positions equal C's |
| R2. Correction, conditional | `fix/empyrean-reliability` | Only if R1 meets the rule below: the smallest change that removes the classified causal cuts, on the network path only | the validation rule below, the full build and CI groups, Classical's bench unchanged |
| M. Memory overhead | native host and WSL, scratch folders, the run folder of step 4 | M1: the method, units, Java, heap defaults and reproducibility of the step 4 memory rule. M2: working set, private bytes and paged memory sampled every 100 ms through a 30-second search for Classical, the vector network path and the scalar network path, natively, to separate the load, the first second and the sustained search. M3: attribution natively with Native Memory Tracking, the GC log and a JFR allocation profile, and the static size of the accumulators and the network. M4: launcher settings (young generation size, fixed initial heap, C1 only) as diagnostics, never adopted | the registered script's memory rule, unchanged |
| Q3. Requalification, conditional | the exact final candidate | Only if R2 and M resolve both blockers: the gates the changes can affect, again with their rules unchanged; unchanged components keep their evidence | as in revision 2 |

**Classification of a reverse futility cut, fixed before any trace.** A cut is causal for a miss when all of these hold: it is in the mating root move's subtree in an iteration at or beyond the depth at which Classical finds that mate; Stockfish 19 reports a forced mate for the mating side in the cut node's position; the cut returns a centipawn bound where the same node in the `vex.off=rfp` trace, in the same iteration, returns a mate score or lies on the line that does. Each causal cut is then labelled with one of three mechanisms. Calibration: the network's static evaluation clears `beta + margin` and Classical's static evaluation of the same position does not. Shared: both evaluations clear it, so Classical would cut there too and finds the mate by another route. Other: neither applies, with the reason recorded. "Necessary" stays what the switch searches showed. The trace adds where and why, and any reading beyond these labels is reported as a hypothesis.

**Rule for a correction, fixed before any trace.** A correction is made only if, in at least two of the three positions, every causal cut carries the same mechanism label, and that mechanism names a condition the engine can test at the node without knowing the position (no position list, no constant fitted to these three positions). The correction applies only where the network scores the node, so Classical's search and bench stay unchanged, and it changes the reverse futility decision only, not its margin table for Classical. If no such correction exists, none is made and the report hands the mechanism to the owner. A correction is kept only if all of these hold on the corrected build:

1. The registered tactical rule passes as written: the net gap within 2 percent or a sign test p of 0.05 or more, and no mate in 3 or less still missed after the 10,000,000-node re-search.
2. On the disjoint set of the razoring ablation (500 known mates after the registered 1,000 rows of `mates.tsv`), it finds at least as many mates as C, and loses none of C's mates in 3 or less.
3. Classical's bench is 4,393,349 nodes, and the full build and the three CI groups pass.
4. Its network bench node count to depth 13 and, if the native preflight admits it, its native time to depth are reported against C. They are not limits, but they feed the strength proposal.

A kept correction still shows nothing about playing strength. A preregistered match proposal (the corrected build against C, and against A as the control, at equal thinking time, with sample size, resource cost, acceptance rule and stopping conditions) is written and not launched.

**Rule for the memory work, fixed before any measurement.** The +32 MB rule and its inclusion of startup and warm-up peaks stay. A cause counts as established only when a native measurement shows it: the share of the native difference it accounts for is reported, and the unexplained rest is stated. A JVM launch option is a diagnostic only, because the jar cannot set it and a setting that lowers the peak by moving or hiding the cost is not a fix. An engine change is considered only when the attribution puts the overhead in Vex's own code or in how that code drives the vector library. It is kept only if parity stays exact on the 2,000 positions and their colour flips, the accumulator check shows no desync, the network's native time to depth is not worse than C's beyond the gate's 1.05 ratio, and the registered memory rule passes on the step 4 script.

**Stopping conditions.** Work stops when both blockers are resolved and the affected gates pass, when a consequential decision falls to the owner (a strength match, a change to a rule, a performance trade-off), or when the next step cannot change a decision. Specifically, R2 is not attempted if R1's rule fails, and M stops after M3 if the overhead sits in the JDK itself with no engine-side handle.

**Evidence.** R1 and R2: `docs/engineering/investigations/2026-12-19-empyrean-1-rfp-trace.md` with its data folder. M: `docs/engineering/investigations/2026-12-19-empyrean-1-nnue-memory.md` with its data folder. Both on the local branch `research/empyrean-1-rfp-and-memory`, which starts at `48efd475`. This revision is committed there before any R1 or M result exists.

### Execution record of revision 3

Start 2026-12-19T15:44Z.

| Slice | Status | Evidence |
|---|---|---|
| D | done: PR #538 at `48efd475` (101 files, documentation only, audited), bodies of #405 and #533 to #537 updated with figures pinned to `48efd475`, the benchmark report and a deck link attached to #405 | PR #538 |
| R1 | in progress. The instrumented jar (`ee0b7d7b` plus `instrumentation.diff` plus the extended reverse futility line) gives C's bench counts and C's UCI results on the three positions, iteration for iteration. Correction made before any trace ran: the range "from 3 to the first iteration in which C with `vex.off=rfp` finds the mate, plus one" cannot reach Classical's own depth in src-3 (Classical at depth 5, C without the pruning at depth 3), which the causal rule requires, so each range runs from 3 to one past the later of the two: mates-60 3 to 6, mates-438 3 to 5, src-3 3 to 6. Done: mates-438 has three causal cuts, all calibration; mates-60 and src-3 have none. Two deviations, both recorded in the report: Stockfish 19 cannot load mates-438 (an impossible material count), so the exact check of the short-mates investigation gave condition 2 there; and the classification rule cannot be met where the search without reverse futility stops at its mate before Classical's mate depth (src-3, and mates-60 except iteration 5). That defect is recorded and the rule left unchanged | `2026-12-19-empyrean-1-rfp-trace.md` |
| R2 | not attempted: the rule for a correction needs causal cuts with one mechanism in at least two positions, and only mates-438 has any. The tactical gate stays failed on C | `2026-12-19-empyrean-1-rfp-trace.md` |
| M | done. M1: the rule reads MiB against a limit written in MB (30.5 MiB), and each measured process lives under 1.1 s, so the rule's peak is the start-up and warm-up peak; the failure reproduces (+108.2 MiB with the registered script rerun unchanged, +110.2 in step 4). M2: the excess persists, about 79 MiB from 10 to 30 s. M3: about 83 of the 101 MiB are heap pages touched by garbage from the vector output layer (`dotCrelu`) before C2 compiles it with the intrinsics; about 18 MiB lies outside the heap; the table-clearing confound is refuted. M4: launch options only as diagnostics, none adopted. Engine-side, an allocation-free output layer cuts the gap to +24.5 MiB but searches 1.50 or 2.15 times slower to the same depth (WSL screen), so the rule's 1.05 condition rejects it and no engine change was kept. The owner was gaming on the host during every native run (CPU 11.1 to 15.0 percent); no timing gate was judged | `2026-12-19-empyrean-1-nnue-memory.md` |
| Q3 | not started: neither blocker is resolved, so no gate is rerun and the matches stay blocked | |

Outstanding and next action: owner decisions. For the tactical gate: whether to preregister a new experiment on the calibration mechanism seen in mates-438 and src-3, given that the rule of this revision could not judge two of the three positions. For the memory rule: keep the vector output layer and decide on the rule, take an exact allocation-free output layer that is 1.5 times slower, or open separate performance work on a faster allocation-free kernel. Push of `research/empyrean-1-rfp-and-memory` (documentation only) is not approved yet.

Superseded on 2026-12-19 by revision 4: the push was approved and the branch merged through PR #538, and the owner opened workstreams A and B below. The results and the rules of revision 3 stay as recorded, including the failed attribution rule.

## Revision 4: an allocation-free output layer and a corrected reverse futility attribution (2026-12-19)

**Approval reference.** The owner's instruction of 2026-12-19, received after revision 3 reported, accepts its findings and approves:

- workstream A: keep vectorized inference speed while removing or materially reducing the output layer's allocation, screened by microbenchmarks and verified in the full engine, with final acceptance on a quiet, qualified native host;
- workstream B: a new preregistered reverse futility investigation with an attribution method that survives early mate termination and different search trees, treating scale disagreement, margin assumptions and zugzwang as possibly distinct mechanisms.

It forbids retraining, new datasets, relaxed thresholds, publishing weights, merging production changes and switching the default. It also excludes general throughput work, the closed tenfold track, position-specific exceptions, unrestricted tuning, disabling pruning wholesale, and any match beyond the three approved without a separate frozen proposal. The memory blocker stays in #535 and the tactical blocker in #533. #272 keeps its own scope. Measurements made while the owner's game runs on the host are diagnostics only.

### Workstream A: the output layer

**Facts it starts from** (revision 3): the vector kernel `NnueAccumulatorVectorOps.dotCrelu` builds Vector API objects on the heap until C2 compiles it with the intrinsics. About 83 of the 101 MiB of excess are heap pages touched by that garbage, and the excess persists. The exact `int` loop gives +24.5 MiB at 1.50 times the time to depth (WSL), and the `long` reference 2.15 times. The network has QA 255, QB 64 and width 256. The vector kernel is used only when `dotFitsInt` holds, so any `int`-accumulating kernel is exact under the same check.

**A1, inspection** (diagnostic, no engine change): the compilation history of `dotCrelu` in a bench run (`-XX:+PrintCompilation`; `-XX:+UnlockDiagnosticVMOptions -XX:+PrintInlining` for intrinsics that fail to inline), to see when it reaches C2, whether it deoptimizes, and which operations run outside the intrinsics. No disassembler is installed, so generated code is judged by those logs and by measured speed.

**A2, microbenchmark screen.** A harness compiled against the engine jar, one fresh JVM per variant, with inputs taken from real accumulators of at least 2,000 positions. For each variant it records:

- exactness against `dotCreluScalar` on every input;
- the bytes the calling thread allocates over its first 100,000 calls (`ThreadMXBean.getThreadAllocatedBytes`);
- steady-state time per call, the median of 7 batches of 1,000,000 calls after 2,000,000 warm-up calls.

Variants, in this order:

| Variant | Kernel |
|---|---|
| V0 | the current vector kernel, the control |
| V1 | the `long` reference loop |
| V2 | the `int` loop of revision 3 |
| V3 | the clamp into a reused `short[]` buffer held by the evaluator, then a plain `int` dot product |
| V4 | V3 with the dot product in the paired multiply-add form that C2 can map to a widening multiply-add instruction |
| V5 | the vector kernel restructured to fewer temporary vectors per lane block, such as weights widened to `int` once at network load and the clamp folded into the widening step |

At most four more variants may be added during the screen, each recorded before it is run. A variant passes the screen if it is exact, allocates at most 1 MiB over its first 100,000 calls (V0's figure is reported for comparison), and costs at most 1.25 times V0's steady-state time per call.

**A3, full-engine screen** (WSL, qualified relative comparison) of at most three screened variants. The candidate is the production head `0a1abb9d` with the variant swapped in. The network bench to depth 13, 5 alternating pairs against `0a1abb9d`, must give:

- the same node count (4,511,289), which shows exactness in the search;
- a median time ratio of at most 1.05.

A3 is followed by a native memory diagnostic with `mem-series.ps1` under the registered protocol, whatever the host state.

**A4, implementation.** For the best variant that passes A3, on a local branch from `fix/empyrean-reliability`, test first:

- `NnueAccumulatorVectorOpsEquivalenceTest` or its successor extended to the new kernel at widths 8, 16, 32, 256 and 264 with the bounds -32767 and 32767;
- the scalar fallback (no vector module) giving the same bench node count;
- parity 2,000 of 2,000 exact with colour flips;
- the accumulator desync check;
- the full build and the three CI groups;
- Classical's bench unchanged at 4,393,349;
- the network format untouched.

**A5, final acceptance** on a quiet, qualified native host: the registered preflight passes, and no game or other heavy process runs on the host (the owner's game counts). The rules are step 4's, unchanged, applied to the exact final jar:

- the repository gate, Classical's median time ratio at most 1.05;
- the network's NPS at least 0.80 of Classical's;
- start-up at most 300 ms more;
- peak working set at most 32 MB more at one thread, read in one unit: 32 MB is 30.52 MiB, and the script reports MiB.

The plan's own condition also applies: the network's native time to depth is not worse than C's beyond 1.05. If the host cannot be made quiet, A5 waits, and its absence is reported.

**Stopping rules for A.**

- If no variant passes A2, A stops and reports what each design costs.
- If no variant passes A3, A stops after the native memory diagnostic of the best one.
- A never changes the search, the accumulator update kernels, the network format or the launch options.

### Workstream B: reverse futility and the three missed mates

**What it replaces.** Revision 3's causal rule compared iterations of two searches, and it fails whenever the comparison search stops at its mate. It stays recorded as it is. Revision 4 attributes by intervention: a pruning decision is causal for a miss if removing it, and only it, lets the registered search find the mate.

**B1, interventions** on candidate C, A as the control, with the registered re-search (`go nodes 10000000 movetime 120000`, Threads 1, Hash 64, `ucinewgame`). A diagnostic build adds a switch that disables reverse futility pruning, null move pruning, or both, only at positions whose Zobrist key is listed in a file. It is checked to search exactly as the base jar when the file is empty. For each of `mates-438`, `mates-60` and `src-3`, the target set S is the positions of the reverse futility exits that revision 3's traces put on the mating track (the mate still holds from them). Each position gets these runs:

- **I-S:** reverse futility off at S only.
- **I-R:** three runs, each with reverse futility off at a random set of the same size, drawn with fixed seeds 1, 2 and 3 from that search's reverse futility exits off the mating track.
- **mates-60 only:** null move off at S, and both off at S, because its traces show null move cutting the same node from iteration 5.

A set S is causal for a miss when I-S finds the mate within the budget and none of the I-R runs does. When I-S does not find it, the trace of the I-S run names the next decision that blocks the mate. That decision's position joins S once, and the test is rerun. That makes at most two rounds per position.

**B2, evaluation scale on independent positions.** The positions are rows 1,001 to 1,500 of `mates.tsv` (seen by the razoring ablation, never used for a scale decision) and the 2,000 parity positions. For each, Classical's and the network's static evaluations are compared, in bins of Classical's absolute evaluation: 0 to 200, 200 to 500, 500 to 1,000, 1,000 to 2,000, and above 2,000. The report gives the median ratio and the spread per bin. A scale difference alone justifies no change, because what matters is how each evaluator's static evaluation relates to its own search result (B3).

**B3, reverse futility error rates on independent positions.** Searches of the same independent positions sample reverse futility cuts for C and for Classical: every cut with probability p, fixed before the run so that each evaluator yields 1,000 to 2,000 sampled cuts, seed 20261219. A sampled cut is false when a search of its position without reverse futility, to the cut's depth with the window (beta minus 1, beta), scores below beta. If the engine API cannot set that window, a full-window search to the same depth replaces it, and the report states which was used. The report gives false-cut rates per evaluator by depth, by bin of static evaluation, and by material (pawn endings and positions with at most one minor piece per side reported apart, for zugzwang).

Hypothesis H-margin: the network's false-cut rate exceeds Classical's at the same margin. Fisher's exact test per depth and overall, alpha 0.05. It counts as supported only when the overall rate ratio is also at least 1.5.

**B4, zugzwang.** From B1's mates-60 runs and B3's material bins: whether reverse futility or null move in reduced material accounts for mates-60, and whether that pattern is specific to the network.

**Rule for a correction**, fixed now. Each mechanism is judged on its own; no two defects need share one. A correction may be proposed when all of these hold:

1. B1 shows a causal set in at least one of the three positions whose cuts the correction would remove.
2. B3 (or B2 for a scale mechanism) shows the same mechanism on the independent positions, at the significance and size above.
3. The correction is a condition the engine tests at the node, derived from the B3 measurements and not from the three positions. It applies only where the network scores the node, so Classical's bench stays 4,393,349. It is not a list of positions and not a free parameter tuned on the qualification suite.

**Validation of a proposed correction:**

- the registered tactical rule as written, unchanged;
- the held-out rows 1,501 to 3,000 of `mates.tsv`, never used for any decision until then: the corrected build finds at least as many mates as C at 1,000,000 nodes, and loses no mate in 3 or less that C finds;
- the full build, the CI groups and Classical's bench;
- a frozen match proposal (configuration, openings, sample size, acceptance rule, stopping rule and resource cost), written and not launched, because the change alters selective search.

**Stopping rules for B.**

- If B1 finds no causal set in any position, no correction is proposed.
- If H-margin is not supported, no margin or calibration change is proposed.
- Zugzwang findings that are not specific to the network lead to no change in this revision.

### Shared resources and budgets

The two workstreams run independently: B mostly in a subagent, A in the coordinating session.

- A's timing runs (A2, A3) and B's searches never overlap. The job's `locks/` folder holds `timing.lock` while A times, and `heavy-b.lock` while B searches. Each waits for the other's lock to clear.
- Native runs are A's only.
- No match is played.
- A has at most 10 microbenchmark variants and 3 full-engine screens. B has at most 2 intervention rounds per position, 2,000 sampled cuts per evaluator, and one validation run of one correction on the held-out set.
- One independent review (Codex, GPT-6.2 Sol, medium effort) covers any engine change A4 or B produces, after integrated verification.

**Evidence.** A: `docs/engineering/investigations/2026-12-19-empyrean-1-output-layer.md` with its data. B: `docs/engineering/investigations/2026-12-19-empyrean-1-rfp-interventions.md` with its data. This revision is committed before any A or B result exists.

### Execution record of revision 4

| Slice | Status | Evidence |
|---|---|---|
| Evidence PR | `6330b007` pushed to the PR branch after a diff audit; merge after CI | PR #538 |
| A1 to A5 | A1's compilation logs were taken while this revision was being written, before its commit. They feed no decision rule of A2 to A5. Variants added to A2 before it ran: V6, the clamp into a reused `int[]` buffer and then an `int` dot product with the weights widened to `int` once at network load (all-`int` loops, which JDK 21's auto-vectorizer handles); V7, V6 fused into one loop that loads `short` activations and multiplies by the `int` weights. Added after V0 to V7 had run and none had passed: V8, the V5 kernel split into one small method per perspective that returns an `int` partial sum, to measure whether a smaller compile unit shortens the window before C2; and a diagnostic (not a variant) of V6 with `-XX:-UseSuperWord`, to see whether C2 vectorizes the plain loops at all. Done through A2, stopped by rule: no variant passed. The plain-Java kernels allocate nothing but cost 8.9 to 12.9 times V0 per call. The vector kernels are exact and as fast or faster (V5 0.81 to 0.88, V8 0.97) but allocate 33 to 63 MiB over their first 100,000 calls, against V0's 125 to 152. A3 to A5 were not run, and no engine code changed. Whether V8 or V5 meets step 4's memory rule in the full engine is untested and needs an amendment the owner decides | `2026-12-19-empyrean-1-output-layer.md` |
| Evidence PR | merged: `51b7d11c` (merge commit of #538, head `6330b007`, CI green); the two evidence branches deleted locally and on origin | PR #538 |
| B1 to B4 | done, in a subagent, with ten recorded deviations (among them: whole-search exits for the random controls, full-window B3 verification, a discarded first sampling run, a zero denominator read as unbounded after the fact). B1: S causal in all three positions under the registered controls (a supplementary matched control found `mates-60` once in three). B2: no general scale difference from 500 cp up; five extreme positions compressed. B3: 7 of 1,534 network cuts false, 0 of 1,519 Classical, one-sided Fisher p 0.0080, all false cuts at clearance 62 or less; H-margin supported on that reading. B4: zugzwang not specific to the network. The rule for a correction held for the margin mechanism, not for `mates-438` (causal cuts at clearance 604 to 869) | `2026-12-19-empyrean-1-rfp-interventions.md` |
| B validation | the clearance correction (63 cp, network path only) implemented as `2407f24f` (local branch `fix/empyrean-rfp-clearance`; bench network 6,253,572 and Classical 4,393,349, equal to the diagnostic). Validation frozen in `327a294d` and run once. Held-out rows 1,501 to 3,000: 1,139 mates against C's 1,125, but `mates-1506` (mate in 3) lost at 1,000,000 nodes, so the rule fails and the correction is rejected. Registered set: 781 against Classical's 730; still missed `mates-438` only, so the tactical gate still fails. No match proposal, no review (no engine change kept). The held-out rows are spent | same report, `validation/` |
| Outstanding | Both blockers remain. Tactical: `mates-438`, outside every measured mechanism, plus whatever a cheaper margin correction would need, which can no longer be validated on unused rows of `mates.tsv`. Memory: no kernel passes A2. Each next step is an owner decision; see the reports. Superseded by revision 5 | |

## Revision 5 (2026-12-19): full-engine measurement, one shallow reverse futility experiment, a tactical policy proposal, one informational match

**Approval.** The owner's batch "Qualification resolution and competitive measurement" of 2026-12-19 accepts revision 4's outcomes and authorizes, within six hours: merging the documentation PR of `research/empyrean-1-output-layer-and-rfp` (#539); a prospective amendment of workstream A so that V8 is measured in the full engine; one bounded, preregistered shallow-depth reverse futility experiment on genuinely independent positions; a prospective tactical qualification policy proposal; and one informational 200-game match against Classical even with gates failed. Unchanged: Classical stays the default; the network's weights are untouched; no training, new large dataset, publication, upload, production merge or relaxed criterion; the external matches stay unlaunched. Session: 11:12 PM IST (17:42 UTC) to 5:12 AM IST (23:42 UTC), with the last 40 minutes kept for evidence and the report.

**Resource rule.** Revision 4's two locks did not keep its workstreams apart: B checked for A's lock only before long batches, and A waited for B's lock only at its start. In this revision every resource-intensive step (a Maven build or test run, an engine batch, a native measurement, the match) is run by the coordinator, one at a time, through `flock` on one lock file in the job's `locks/` folder for its whole duration. No subagent runs engine work. Writing, analysis and the review run beside the match.

### M: V8 in the full engine (amends workstream A prospectively)

The A2 screen result stays as recorded: V8 failed its 1 MiB proxy. The screen measured cumulative allocation, while step 4 measures added peak working set; the two are not interchangeable, so V8 is now measured directly.

- **M1, integration** on the local branch `fix/empyrean-output-layer-v8` from `fix/empyrean-reliability` (`0a1abb9d`). `NnueAccumulatorVectorOps.dotCrelu` takes V8's form: one small method per perspective that loads half-width `short` vectors, clamps, widens once to `int` and multiplies by `int` weights widened once when the evaluator is built, returning an `int` partial sum. The `dotFitsInt` gate and the scalar kernel stay. The vector path also requires a preferred vector of at least 128 bits, since a half-width species does not exist below that; otherwise the scalar kernel runs. The network file format and the `NnueNetwork` API are unchanged.
- **M1 checks:** the existing equivalence tests (widths 8, 16, 32, 256, 264 and the bounds) against `dotCreluScalar`; network bench 4,511,289 and Classical 4,393,349 unchanged; the same network bench without the vector module; parity on the 2,000 positions and their colour flips with the step 1 harness; the desync check; `mvn -B clean verify` and the three CI groups.
- **M2, controlled per-call repeat:** V0 and V8 of the A2 harness, three fresh JVMs each, run serialized on an idle WSL, to replace the session that overlapped workstream B. Reported, not a gate.
- **M3, acceptance, native Windows, step 4 unchanged,** for C (`0a1abb9d`, bundled) and V8 (bundled) in one session through `run-step4`'s scripts, only when the host qualifies: no other Java application, no other engine, the scripts' own refusal on a busy host. Step 4's rules: repository gate at most 1.05 (seven pairs); network NPS at least 0.80 of Classical's; startup at most 300 ms more; peak working set at most 32 MB (30.52 MiB) more at one thread. Added and reported: the 10 to 30 second memory series of revision 3's script, and V8's network time to depth against C's, which must not exceed 1.05 for V8 to be retained (revision 4's A5).
- **Decision.** V8 passes when M1 holds and every M3 rule holds; it is then the working implementation (local). A narrow failure is a peak excess between 30.52 and 45.78 MiB (1.5 times the limit) with every other rule held; then one JFR allocation profile of the V8 jar decides whether one further change is supported, and at most one is tried. Otherwise the remaining trade-off is quantified with a recommendation on whether the budget is proportionate to deployment; the threshold is not changed. The 1.5 times slower allocation-free kernel is not adopted. If the host never qualifies, M3 stays pending and nothing is claimed from WSL.

### S: one shallow-depth reverse futility experiment

- **What the evidence says before the run.** All 7 false network cuts of B3 lie at remaining depths 1 and 2 (3 of 1,206 at depth 1, 4 of 217 at depth 2). That is where 93 percent of the sampled cuts lie, because B3 sampled 50,000-node searches; at depths 3 to 6 the network had 0 false cuts in 111, which is what its overall rate predicts (0.5). The causal low-clearance cuts of `mates-60` (depth 3) and `src-3` (depths 3 to 5) in B1 are deeper. So the correction below is predicted not to remove any causal cut of the three registered misses, and the registered tactical gate is predicted to stay failed. The experiment asks a different question: whether the restriction keeps the coverage gain of the 63 cp correction at a lower search cost and without short-mate losses.
- **Correction S2,** local branch `fix/empyrean-rfp-shallow` from `0a1abb9d`: where the network scores the node and the remaining depth is 1 or 2, a reverse futility cut needs a clearance of at least 63 cp. The threshold keeps B3's derivation (largest false-cut clearance plus 1) so that the depth restriction is the only change against the rejected correction `2407f24f`; no other value is tried.
- **Positions.** A new set drawn by `pick9.py`'s own rule from the same source (`stage1-lichess-ladder-1p3m/stage1.csv`, SHA-256 `52ce9117...`, same salt): the reproduced ordering of mate pawn structures is checked to give `mates.tsv` exactly in its first 3,000 entries, and entries 3,001 to 4,500 form the new set. By construction no new position shares a pawn structure with any of the 3,000 used rows. Also checked before any search: no FEN in common with `mates.tsv`, `pool.tsv`, the parity positions or the registered tactical positions. Nobody has searched these positions.
- **Arms,** at `go nodes 1000000` with the registered harness (`ablation.py` over `step1.py`), one fresh process state per position: C (control), S2, and as references A (`40da8fd2`) and the rejected `2407f24f`. S2 also runs the registered set and its 10,000,000-node re-search.
- **Acceptance, all required:** on the new set, S2 finds at least as many mates as C; S2 loses no mate in 3 or less that C finds; S2's network bench to depth 13 is below the rejected correction's 6,253,572 nodes; Classical's bench stays 4,393,349. Positions are the independent unit. The paired comparison with C is also reported as an exact two-sided sign test on the discordant positions; zero counts are reported as counts with exact intervals, never as ratios.
- **Outcome.** If S2 fails, this line of margin experiments stops. If it passes, it stays a local candidate and gets a written match proposal against C (not launched); it is not part of the informational match, because that match measures the evaluator against Classical, not a search change against C.

### P: tactical qualification policy (proposal only)

`mates-438` stays in the suite and its failure stays recorded. P checks its legality, provenance and material, classifies every position of the registered tactical set by reachability and material, and proposes for the owner's approval a prospective, evaluator-neutral policy that separates engine correctness defects, practical tactical reliability under finite budgets, and extreme-position stress tests, with exact criteria. The original verdict is not changed and the gate is not declared passed.

### G: one informational internal match

- **Configuration:** step 5's internal match exactly: 200 games as 100 colour-reversed pairs, 20+0.2, `EvalType=NNUE` with the bundled network and `StrictNnue=true` against `EvalType=Classical`, the same jar on both sides, one thread, Hash 64, no book, no tablebases, Java 21 with the vector module and `-Xms256m -Xmx512m`, concurrency 6, `noob_3moves.epd` in random order with seed 20261222, no adjudication. Statistic: the mean pair score with its 95 percent interval, converted to Elo. Void rules, evaluator check and host gates as registered.
- **Candidate, fixed now:** the bundled V8 jar if M1 holds and V8's native network time to depth is within 1.05 of C's (V8 searches exactly as C, so only speed differs); otherwise the bundled jar of `0a1abb9d`. S2 is never included. Commit, network SHA-256 and jar SHA-256 are recorded in a frozen decision record with `FROZEN.sha256` before the first game.
- **Launch only** with the host qualified, after M3, and with at least 90 minutes left before the reporting reserve; a run still going at 4:45 AM IST is stopped and void. It is informational: no gate is waived, and its result does not transfer to a changed candidate.

### Review and records

One Codex review (GPT-6.2 Sol, medium) covers whatever engine change is retained. Evidence: `docs/engineering/investigations/2026-12-19-empyrean-1-v8-full-engine.md`, `2026-12-19-empyrean-1-rfp-shallow.md`, `2026-12-19-empyrean-1-tactical-policy.md` and the match record, each with its data. Visuals change only if the match result is added.

### Execution record of revision 5

| Slice | Status | Evidence |
|---|---|---|
| Evidence PR | #539 merged as `ceb03c8f` (head `2f3ec692`, CI green); its branch deleted locally and on origin; the #533 and #535 comments now link the merged files | PR #539 |
| M1 | done: `e178d26f` on `fix/empyrean-output-layer-v8`. Equivalence tests 8 of 8; network bench 4,511,289 with and without the vector module, Classical 4,393,349; parity scores identical to the base on 2,000 positions and their flips; 100 of 100 debug searches without desync; `mvn -B clean verify` (970, 173, 45, 210 tests, 0 failures) and the groups (40, 52, 5) green. Bundled jars of V8 and of `0a1abb9d` built and checked (network SHA-256 verified, bench 4,511,289) | `2026-12-19-empyrean-1-v8-full-engine.md` |
| Review | done: one Codex review of `e178d26f` (`gpt-6.2-sol`, medium effort, confirmed from the session record). Fixed in `e5db07c7`: the half-width species came from `VectorShape.forBitSize(preferred / 2)`, which has no result on a non-standard SVE length (class initialization would fail), so it is now chosen only for the 128, 256 and 512-bit shapes, with a lane-count check; and the three tests that call the vector kernel now assume it is used. Recorded without change: allocation before C2 compiles the kernel (measured, the subject of M3) and the evaluator's snapshot of output weights that no caller mutates. On `e5db07c7`: `mvn -B clean verify` and the three groups green with the same counts; parity identical on both position sets; 100 of 100 debug searches without desync; bench counts unchanged. The bundled V8 jar was rebuilt at `e5db07c7` before any native run | `2026-12-19-empyrean-1-v8-full-engine.md` |
| M2 | done, serialized: V8 32.7 ns per call against V0's 33.6 (0.97); 32 to 35 MiB over the first 100,000 calls against 117 to 140 | same |
| M3 | done, 1:47 to 2:04 AM IST on 2026-12-20, after the host qualified (from 11:12 PM to 1:45 AM a heavy desktop application held every 30-second CPU mean at 16.1 to 29.3 percent). V8 against Classical on its bundled jar: repository gate 0.9955 (pass), network speed 0.863 (pass), start-up +91 ms (pass), peak working set +53.3 MiB (**fail**, limit 30.52; C +104.4 in the same session). V8's network time to depth against C's: 0.984, so V8 is kept as the working implementation and is the match candidate. Outside the narrow-fail band, so no further change; the trade-off and the budget question go to the owner | `2026-12-19-empyrean-1-v8-full-engine.md` |
| S | done: S2 (`e68ae600`, local) rejected. On 1,499 new positions (one dropped for overlap with the parity set) it finds 1,144 mates against C's 1,138 but loses four mates in 3 that C finds; bench 5,208,839. All 13 losses are found at 10,000,000 nodes. Registered: still missed `mates-438`, `mates-60`, `mates-929`. Candidate A finds 58 fewer new mates than C. The margin line stops | `2026-12-19-empyrean-1-rfp-shallow.md` |
| P | proposal written: `mates-438` fails the reachability conditions (nine pawn units for white), the only registered position that does; three categories proposed; C would still fail category 2 on `mates-60` and `src-3` | `2026-12-19-empyrean-1-tactical-policy.md` |
| G | played, **void by its frozen evaluator check**. Frozen at 2:05 AM IST (`FROZEN.sha256` of 27 files, SHA-256 `7f506624...`), candidate V8 `e5db07c7` bundled (`aa49aa65...`), 200 games from 2:06 to 2:37 AM, no faults. Score 164-14-22, 0.855, +308 Elo (+251 to +383). The frozen check replays at Hash 16 while the match ran at the registered Hash 64 (the check script was not adapted), and failed: 9 and 13 of 100. A diagnostic with that one line set to 64 gives 100 of 100 for each side's own evaluator. The void verdict stands; whether the diagnostic resolves it is the owner's decision | `2026-12-19-empyrean-1-informational-match.md` |

## Revision 6 (2026-12-20): consolidation, external measurement and adoption readiness

**Approval.** The owner's batch "Overnight consolidation, external validation and adoption readiness" of 2026-12-20 accepts revision 5's outcomes. It runs within eight hours, 3:02 AM to 11:02 AM IST, with the last 45 minutes kept for evidence, cleanup and the report. It authorizes the following:

- merging the documentation PR of `research/empyrean-1-qualification-resolution` (#540);
- the corrected verification of the internal match, and its acceptance through a documented protocol deviation if the Hash setting was the sole cause of the failed check;
- an automated check, with a regression test, that a match runner and its identity verifier use the same engine settings;
- freezing the integrated V8 candidate;
- the two registered external matches on that candidate, chess22k 1.14 first and then Carballo 1.8;
- a prospective resource contract to replace the flat +32 MB rule as an adoption requirement, with the original result kept as failed;
- a prospective tactical acceptance policy;
- a distribution, licensing and backup readiness review, without uploads or publication;
- pushing the production implementation PR without merging it;
- one Codex review;
- an adoption recommendation comparing default, optional and deferred adoption.

It does not authorize any of these: training, any change to Empyrean I's weights or metadata, new large datasets, speculative search or memory optimization, publishing weights, uploads, switching the default, merging production changes, a release, destructive operations, further matches, or rewriting historical outcomes.

**Resource rule.** Revision 5's rule stands: every resource-intensive step runs through `flock` on the job's one host lock, by the coordinator, one at a time. During a match nothing starts a JVM or a build on the host. Documents, analysis and research run beside it.

### Slices

- **E1, evidence PR.** Push `d7ed5cf2`, verify its scope (documentation only, no weights, paths or names), merge once CI is green.
- **E2, the internal match's verification.** Acceptance needs all of the following, and any other material discrepancy leaves the match unaccepted:
  - From the original records: the match ran at Hash 64 on both sides, and only the check used Hash 16.
  - The diagnostic differs from the frozen check in that one line, and every option it left unsent has an engine default equal to the match's value.
  - The same jar, network, PGN and sampled positions were used.
  - The statistics recompute from the PGN to 164-14-22 with the recorded interval.
  - Added when the records showed it: the frozen check and the diagnostic ran on the WSL side's OpenJDK, not the match's runtime. So the corrected procedure is repeated natively by the hardened check of E3, which replays with the match's own command, jar and options.
- **E3, harness.**
  - `tools/evaluator_check.py` replays first moves from the match's own Cute Chess argument manifest and changes only the evaluator. Its preflight refuses any replay option that differs from the match's.
  - `tools/external_match.py` runs that preflight before any game and takes a named Vex profile from `tools/external-engines.json`.
  - A regression test shows that a Hash 16 replay against a Hash 64 match is refused before games, checked red without the preflight. The check is exercised on the internal match's manifest and in prepare-only for both external matches.
  - Local branch `infra/match-identity-preflight`.
- **E4, candidate freeze.** `e5db07c7289506002ce59486c43006277ab71f1d`: candidate C (`0a1abb9d`) plus V8 and its review fix, with no rejected experiment in its ancestry.
  - Jar `aa49aa65...`, network `490f8216...`. The build command is in the frozen decision record.
  - M1's and the review's verification on `e5db07c7` is reused.
  - The packaging cases are re-run on the frozen jars, because `5b8e6410` changed how a failing named network is handled after the recorded packaging checks.
- **E5, the external matches.** Step 5's registered conditions and rules, a frozen decision record and `FROZEN.sha256` in the run folder before the first game, and the analysis fixed in advance there. chess22k runs first. Carballo starts only after chess22k completes with a passing evaluator check. A match that cannot finish before 10:17 AM IST is not started.
- **E6, policies.** A prospective resource contract and tactical policy, for the owner's approval. The original results stay recorded.
- **E7, distribution readiness.** Licence table, provenance of the weights, verification of the recovery folder, an off-machine backup procedure for the owner, packaging behaviour on the frozen jars, and release blockers.
- **E8, production PR.** `fix/empyrean-output-layer-v8` into develop, pushed with CI green and not merged. Its description states that the original production gates did not pass.
- **E9, review.** One Codex review (GPT-6.2 Sol, medium) of the new harness, the production diff's integration, packaging and selection guarantees, platform compatibility, and the claims of the PR and the recommendation. Reviews of unchanged code are reused.
- **E10, recommendation and records.**
  - The adoption recommendation.
  - Issue, milestone and visual updates where results change their content.
  - The second evidence PR.

### Execution record of revision 6

| Slice | Status | Evidence |
|---|---|---|
| E1 | done: PR #540 at `d7ed5cf2` (155 files, all under `docs/` and `dev-entries/`, no weights, paths or names; CI green) merged as `aa7c99aa`; the branch was deleted on origin by the merge and locally after the ancestry check | PR #540 |
| E2 | done: accepted through the documented protocol deviation. The match ran at Hash 64 on both sides (arguments and provenance). Only the check sent Hash 16, and every option it left unsent defaults to the match's value. Jar, network, PGN and positions are unchanged (`FROZEN.sha256` and `RESULTS.sha256` verify). Statistics recompute to 164-14-22, +308.2 (+251.0 to +383.2). The frozen check and the diagnostic had run on WSL's OpenJDK 21.0.13, not the match's Zulu 21.0.10. The native repeat with the match's own command, options and runtime gave 100 of 100 (other 3) and 100 of 100 (other 2). The original void verdict and failed check stay recorded | `2026-12-19-empyrean-1-informational-match.md`, protocol deviation section |
| E3 | done on the local branch `infra/match-identity-preflight`: `1d856eb1`, then `b0873add`, which tells Vex from external engines that are Java jars too. Found while preparing the external run folder, before any game. Tools suite 891 tests green (the PyYAML-dependent release workflow test needs CI's install). The regression test fails with the preflight removed. Preflight passes on the internal manifest and in prepare-only for both external matches | this plan |
| E4 | done: candidate frozen as above; ancestry inspected (`git log develop..e5db07c7`, 15 commits) | frozen decision record of the external run folder |
| E5 | done: both matches valid. chess22k 48-23-29 (2026-12-19, 21:59 to 22:08 UTC), Carballo 83-8-9 (22:09 to 22:18 UTC). Evaluator checks 50 of 50 each, no faults, all 50 openings matched for both. Registered paired rule met: +0.4225 points per game (+0.350 to +0.495) over 100 pairs | `2026-12-20-empyrean-1-external-matches.md` |
| E6 | done: policy text committed (`60afa4f8`, section hash recorded) before its effect was computed. Under part 2, V8's search fails 2c on `mates-60`. 2a, 2b (3 against 3; 0 against 4), category 1 and 2d pass (2d corrected to not established after E9). Recorded alongside: the node-budget definition, the castling-flag classification and an informational mirror of 2c. The first background attempt deadlocked on the host lock before any search and was rerun alone | `2026-12-20-empyrean-1-adoption-policies.md`, part 3 |
| E7 | done: 13 packaging cases on the frozen jars as intended. Recovery folder 20 of 20 OK, anchor hash unchanged. The jar's only licence file is an MIT notice; no NOTICE file | `2026-12-20-empyrean-1-distribution-readiness.md` |
| E8 | done: PR #541 opened (base develop, not merged) at `e5db07c7`, CI green; its description states that the original production gates did not pass. After E9 its head is `9b354335`, the review fix, which changes only how a bare `setoption name EvalFile value` is parsed: bench nodes and the 13 packaging outcomes unchanged, so the match results apply to the new head | PR #541 |
| E9 | done: one independent Codex review (GPT-6.2 Sol, medium, confirmed from the session rollout; its processes stopped afterwards) of the harness, the production integration, packaging and selection, and the claims of #541 and the records. Five findings, all substantiated. 1, a bare `value` did not clear `EvalFile`: fixed in `9b354335` with a regression test (red, then green, its bundled branch run too). 2, rule 2d's set had decided the shallow correction, so it is not independent: 2d corrected to not established, and the recommendation's research-complete statement narrowed. 3 and 4, preflight and replay gaps in the harness: fixed on the local branch `infra/match-identity-preflight`, and the archived matches are unaffected (the reviewer's replay reproduced their counts). 5, 2b counted any forced mate as found: the definition stated, and the stricter readings recounted (12, 7, 6 and 8 results without a re-search; `strict_recount.py`). No fix changes playing behaviour | `dev-entries/misc.md`, the review entry of 2026-12-20; `2026-12-20-empyrean-1-adoption-policies.md`, corrections after the review |
| E10 | done: recommendation written (option B) and corrected after E9. Visual record regenerated: two match figures, the memory figure, three new slides and, after E9, slide 21's footnote; `build.py --check` passes. Issues #533 to #537 and #405 updated, with figures pinned to `b5841105`; #405 has the report and deck artifacts at `b5841105` beside the older ones. Records in the second evidence PR #542. #536's criteria are met once #542 is on develop | `2026-12-20-empyrean-1-adoption-recommendation.md`, PR #542 |
| Outstanding | Owner decisions, none of which needs another research result. (1) Merge #541 and introduce Empyrean I as an optional evaluator (option B), or not. (2) Approve, amend or reject the two prospective policies; if the tactical one is approved, its 2b definition of a found mate and a validation set that no experiment has used for 2d. (3) Accept +53.3 MiB as the network's memory cost, or not. (4) Distribution: the weights' licence, the release route and the notice file. (5) The off-machine backup of the recovery folder. (6) Push `infra/match-identity-preflight` (`15545d49`) as its own PR, and decide how a Classical side on a jar without a network is verified (a `--check-network` option or a rule). (7) For a later default: authorize work on the `mates-60` class (#533), and matches with more than one thread and above 20+0.2. Next action: the owner's decision on #541 and option B | this plan; `2026-12-20-empyrean-1-adoption-recommendation.md` |

## Revision 7 (2026-12-20): optional adoption and distribution readiness

**Approval.** The owner's batch "Empyrean I: Optional adoption and distribution readiness" of 2026-12-20 accepts revision 6's results and its recommendation: Empyrean I becomes an optional evaluator and Classical stays the default. The research on Empyrean I's strength is closed. This revision delivers a usable, reproducible optional evaluator and prepares distribution. The batch authorizes the following:

- merging #541 into develop after the stated checks;
- recording the owner's acceptance of the +53.3 MiB peak-memory cost for optional desktop use, as a product trade-off with the failed gate kept as failed;
- recording the evaluator-neutral distinction between correctness failures, practical tactical performance and extreme-position stress tests, with every original tactical case and failure kept;
- the remaining distribution-readiness work: a licence and provenance review with the owner's preference of MIT for the weights, NOTICE and attribution material, release workflow changes, and local packaging tests, delivered as one implementation PR for review;
- verifying the recovery bundle and writing the off-machine backup procedure;
- continuing `infra/match-identity-preflight` from `15545d49` with an evaluator-aware verification contract, and pushing it as its own PR;
- updating the milestone `Empyrean: Ascension` and its issues;
- one focused independent review of the consequential new changes.

It does not authorize any of these: training, any change to the network, RFP experiments, memory optimization, any match, switching the default, approving the proposed replacement tactical thresholds, tactical-margin experiments, new validation data, committing or uploading the network, uploading backups, a release or deployment, merging the distribution or harness PRs, and the older `SyzygyPath` and `BookFile` clearing behaviour (kept for separate consideration).

### Slices

- **F1, merge #541.** Before the merge: the head, the whole diff, CI, mergeability and the review's disposition; only the approved reliability, packaging and V8 changes, with no rejected experiment in the ancestry and no weights, checkpoints or datasets in the diff; Classical the default; an explicit NNUE request never falls back. Merge commit, as the repository's history uses. After it: post-merge CI on develop, then branch cleanup after the ancestry check.
- **F2, optional-evaluator records.** The memory decision with its consequences for constrained environments and for several engine processes at once. The tactical decisions: the replacement thresholds stay unapproved, 2d stays not established because its positions were used before, and `mates-60` and `src-3` are known practical weaknesses accepted for the opt-in only. User documentation of the option in the README.
- **F3, licences.** The repository's licence, the training data's terms, the trainer's licence, the shaded dependencies and the network's provenance, read from primary sources. Conflicts with MIT for the weights are listed before the licence is proposed. NOTICE and attribution text, without obligations from training-only dependencies unless they are required.
- **F4, the jar.** Licence material inside every UCI jar, the network's licence inside a bundled one, and reproducible jars. A CI job shows that the bundling profile refuses a missing network and a corrupted one.
- **F5, the release workflow.** An opt-in bundled release built from a private copy of the exact network, its checksum checked by the build, a missing or corrupted copy failing the release, smoke tests of the default and of explicit NNUE selection, and the network named in the release manifest. Without the option the release stays Classical-only and unchanged.
- **F6, preservation.** A fresh read-only check of the recovery folder; what is recoverable; the smallest sufficient off-machine set, its size, the copy instructions and a restore check. Nothing is uploaded.
- **F7, harness.** An evaluator-aware contract. A Classical side on a valid jar without a network is verified on its own evaluator, and the network arm that cannot start is recorded as unavailable. An NNUE side needs its network identity pinned, and fails closed when the network is absent, corrupted or another one. Every other setting is still compared both ways. Focused tests that add no coverage the 41 existing tests already give. A bounded real preflight on a plain and a bundled jar, no games. Pushed as its own PR, not merged.
- **F8, review and records.** One Codex review (GPT-6.2 Sol, medium) of F4, F5 and F7. Issues and the milestone updated where the merge or the distribution work changes their content. `dev-entries/misc.md`. The final report.

### Test seams and acceptance

| Slice | Seam | Accepted when |
|---|---|---|
| F4 | Maven build of `engine-uci` with and without `-Dvex.networkDir` | A missing file and a one-byte-corrupted file each fail the build before packaging. The correct file gives a jar with `nnue/empyrean-1.nnue` and the licence files. The plain jar has no `nnue/` entry and still carries its licence files. Two clean builds of the same commit give the same SHA-256. CI runs the two refusals. |
| F5 | `tools/tests/test_release_workflow.py` on the workflow file; the packaging commands run locally with the local network copy | The bundled path is off by default, fails without its network source, checks the checksum through the build, smoke-tests Classical as the default and NNUE loading `490f8216...`, and records the network in the manifest that the publish job verifies. The Classical-only path is unchanged. |
| F7 | `tools/tests/test_evaluator_check.py` and `tools/tests/test_external_match.py`; `evaluator_check.py --preflight-only` on real jars | A Classical match on a plain jar passes preflight with the network arm recorded as unavailable. An NNUE side with an absent, corrupted or other network, or with no pinned identity, is refused. Hash, Threads and the other options still refuse on any difference. Each new test fails with its fix removed. |

Verification commands: `mvn -B clean verify` (the full reactor, as the release workflow runs it); `python3 -m unittest discover -s tools/tests` with PyYAML available; the bundled build `mvn -B -pl engine-core,engine-uci -am package -DskipTests -Dvex.networkDir=DIR` with the local copy, a missing copy and a corrupted copy; `sha256sum` of two builds; the UCI smoke sessions of the release workflow run by hand on both jars.

### Execution record of revision 7

| Slice | Status | Evidence |
|---|---|---|
| F1 | done: head `9b354335` (16 commits); the rejected `2407f24f`, `e68ae600`, `3e0e4daa`, `d2117c2a` and `b0591ede` are not ancestors; 25 files, no binary file and no network, checkpoint or dataset; CI `build-and-test` green on the head; `git merge-tree` clean into `db3f7995`; review disposition: revision 6's E9, five findings, all addressed. A plain jar built from the head advertises `EvalType` with default Classical and plays; `EvalType=NNUE` on it ends with status 2, `NNUE network unavailable: ...`, and no move. Merged as `ea4ea189` with `--match-head-commit`. The head branch was deleted on origin by the merge. Locally `fix/empyrean-output-layer-v8`, `feat/empyrean-bundled-packaging` (`3178edd9`) and `fix/empyrean-reliability` (`0a1abb9d`) were deleted with `git branch -d` after the ancestry check, with their worktrees. Post-merge CI on develop (`ea4ea189`) passed | PR #541 |
| F2 | done: the owner's decisions recorded in the policy record (new section before part 1, parts 1 to 3 unchanged) and in the recommendation; README: the opt-in, the bundled build, its costs, current limits and a licence section | `2026-12-20-empyrean-1-adoption-policies.md`, owner decisions; `README.md` |
| F3 | done: MIT proposed for the weights, no conflicting source found; three corrections to section 2 of the distribution record; Logback's copy distributed under the GPL-3.0 through LGPL 2.1 section 3 (after review finding 2); `NOTICE` and `licenses/` written. Questions left for the owner: the copyright line, copyright in weights, publishing the checkpoint | distribution record, sections 10.1 and 10.2 |
| F4 | done: licence material in every jar, the network's licence beside it, reproducible jars (three clean builds each: plain `53ee3323...`, bundled `12c0589b...`), CI step for the two refusals and the licence entries; full reactor `mvn -B clean verify` green plain and bundled | distribution record, section 10.3 |
| F5 | done: `network` input (`none` default, `empyrean-1`), secret-only fetch, POM as the single hash source, jar check, two-engine smoke test, `network_sha256` in the manifest and the publisher; `test_release_workflow.py` 33 of 33 (new tests red first: 11 failures, 5 errors); the scripts pass on real jars of their own flavour and refuse the other | distribution record, section 10.4 |
| F6 | done: recovery folder 20 of 20 OK at 2026-12-20T06:15:02Z, anchor unchanged, trainer bundle verifies; the smallest sufficient off-machine set is the whole folder (11,227,453 bytes); restore check extended with a bundled build and a UCI load; anchor recorded in `empyrean-1.md`. Nothing uploaded | distribution record, section 10.6 |
| F7 | done: `a4b8a3ad`, `7b463c68` and, after the review, `dfd797b1` on `infra/match-identity-preflight`, pushed as #543 (not merged); tools suite 985 tests OK, 37 skipped; real-jar preflight 9 cases as required, no games | PR #543 |
| F8 | done: one Codex review (GPT-6.2 Sol, medium effort, confirmed from the session record) of F4, F5 and F7, ten findings, all confirmed; nine fixed and one narrowed claim kept with its reason, each fix with a test or a direct check, review not repeated; the first CI run's own failure fixed; issues and milestone updated | distribution record, section 10.8 |

## Revision 8 (2026-12-20): GPL-3.0 for the weights, both PRs merged

Approval: the owner's batch of 2026-12-20 that follows revision 7. It licenses Empyrean I under GPL-3.0, the same designation as Vex, with the copyright line "Copyright (c) 2026 Yash Karecha (coeusyk)", and it does not approve MIT. It approves merging #543 and, once verified with CI green, #544. It asks for the backup commands and the tracking updates. Publishing the network, a checkpoint or a backup, and any release, still need separate authorization. No strength research and no match.

| Slice | Done | Evidence |
|---|---|---|
| G1 | #543 merged as `af49ef2b` after its head `dfd797b1`, its scope (five files under `tools/`) and its mergeability were checked | PR #543 |
| G2 | GPL-3.0 on the distribution branch: MIT file and its packaging removed, `NOTICE`, README and network page updated, the jar check holds `nnue/` to the network alone (tests red first), the release manifest unchanged with its reason; the corresponding-source question flagged | distribution record, section 10.9 |
| G3 | backup commands, dry-run read-only against the recovery folder | distribution record, section 10.10 |
| G4 | #544 merged once the full verification passed and CI was green; the merge commit is recorded on the PR and in the issues, which were updated | PR #544, issues |

Outstanding after revision 8, all owner decisions: whether to publish `raw.bin` with a bundled release (10.9); the private network location for the release runner; the off-machine backup; authorization to distribute; the release itself.

## Order and estimate

The three investigations are independent and run in parallel, each in its own scratch area, and write only their own report and data folder. About half a day of work in total, within the CPU budgets above. Results go to the owner with the proposed experiments, and nothing changes in the engine before the owner approves an experiment.
