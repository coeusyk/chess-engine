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
| P | started | |
| E | started | |
| T | started | |
| Q | waiting for P and E | |

## Order and estimate

The three investigations are independent and run in parallel, each in its own scratch area, and write only their own report and data folder. About half a day of work in total, within the CPU budgets above. Results go to the owner with the proposed experiments, and nothing changes in the engine before the owner approves an experiment.
