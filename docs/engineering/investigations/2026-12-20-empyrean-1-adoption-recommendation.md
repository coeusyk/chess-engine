# Empyrean I: adoption recommendation

Date: 2026-12-20. Plan: revision 6, slice E10, of `docs/superpowers/plans/2026-12-18-empyrean-1-reliability-investigations.md`. Tracking: #537 (the default decision), under #405. The decision is the owner's. This record compares the three ways of introducing Empyrean I and recommends one.

**Decision (2026-12-20, plan revision 7).** The owner chose option B. #541 was merged into develop as `ea4ea189`, so Empyrean I is an optional evaluator and Classical stays the default. The owner accepted the +53.3 MiB peak cost for optional use as a product trade-off, with the memory gate kept as failed. The owner also accepted the three tactical categories but did not approve the proposed replacement thresholds (`2026-12-20-empyrean-1-adoption-policies.md`, owner decisions). Distribution is prepared in `2026-12-20-empyrean-1-distribution-readiness.md`, section 10. The analysis below is unchanged.

## Recommendation

**Introduce Empyrean I as an optional evaluator (option B), with Classical as the default. Do not make it the default now (option A), and do not defer it (option C).**

- The strength evidence is decisive and consistent.
  - Against Vex's own Classical on the same jar, 200 games at 20+0.2 gave 164 wins, 14 draws and 22 losses, +308 Elo (95 percent interval +251 to +383). This is self-play.
  - Against two engines outside the project, at the openings and conditions of the published v0.8.1 baselines, the candidate scored +0.4225 points per game more than v0.8.1's Classical over 100 opening pairs (interval +0.350 to +0.495). The gain holds against each engine on its own.
- No correctness defect is open:
  - The independent review found one, in option handling. `setoption name EvalFile value`, with nothing after `value`, was ignored, so a GUI that cleared the option kept the old file. It is fixed on #541 (`9b354335`), with a regression test, and the fix changes no search.
  - The network's scores are exact on 2,000 positions and their colour flips, and the accumulators showed no desync in 100 searches.
  - No illegal move, false mate, crash or desync occurred in 2,569 tactical positions, re-searches included.
  - An explicit NNUE request never plays Classical in its place.
  - Classical's search and evaluation are unchanged.
- One practical defect blocks the default and does not block an opt-in:
  - In `mates-60` the network's move turns a forced mate in 3 into a draw (Stockfish 19: 0.00). The registered tactical gate fails on it, and so does the proposed replacement policy.
  - On every other aggregate measure of the proposed policy the network is at least as good as Classical, on the registered suite and on 1,499 further positions. An earlier experiment had already used those positions, so the policy's independent validation (2d) is not established.
- The peak-memory rule failed (+53.3 MiB against 30.52 MiB). The cost is fixed and does not grow, and no deployment of Vex states a ceiling it would break. Whether to accept it is a budget decision, which only matters for a default.

No further research result is needed to choose between A, B and C. Option B rests on results that are measured. What a later default (A) needs is a fix for the `mates-60` class, the qualification measurements listed under A (among them, if the tactical policy is approved, a validation set no experiment has used), owner decisions on two policies and on distribution, and a release route. The first version of this record (`d8c02e3e`) said more: that the research phase was complete and nothing remaining needed another research result. The independent review showed that 2d had no unused set behind it, so that statement went beyond the evidence. Empyrean II is not started and is not part of this recommendation.

## The evidence, criterion by criterion

| Criterion | Evidence on the frozen candidate (`e5db07c7`, jar `aa49aa65...`, network `490f8216...`) | Status |
|---|---|---|
| Playing strength against Vex's own evaluator | 200 games, 20+0.2, same jar: 164, 14, 22, +308 (+251 to +383) | Strong. Accepted through a documented protocol deviation; the original void verdict stays recorded |
| Playing strength against other engines | chess22k 1.14: 48, 23, 29, +67 (+9 to +128). Carballo 1.8: 83, 8, 9, +330 (+247 to +462). Registered paired rule over both: +0.4225 points per game (+0.350 to +0.495), met | Progress over v0.8.1 Classical against both. Two engines, 100 games each, one thread, 10+0.1: not a rating |
| Implementation correctness | Parity 2,000 of 2,000 exact; 0 desyncs in 100 searches; full build and the three CI groups green; four threads 50 of 50 without error; category 1 of the tactical policy clean on 2,569 positions | Met |
| Selection and packaging | 13 packaging cases on the frozen jars as intended; a failed explicit request ends with status 2 and a reason. The review's case: a bare `value` did not clear `EvalFile`; fixed in `9b354335` | Met after the fix. CI never builds a bundled jar |
| Endgames | Simple mates 25, 25, 25, 17 (equal to Classical), KPK 15 of 15 and static checks, endgame assessment 8 of 9 wins and 8 of 9 draws | Met, rules unchanged |
| Tactics, registered gate | Practical misses after re-search: `mates-60`, `src-3`; unreachable `mates-438` | Failed, stays failed |
| Tactics, proposed policy (not approved) | 2a, 2b and category 1 pass, 2b under the registered meaning of a found mate (a forced mate of any length); 2d not established, because the further set was already used; 2c fails on `mates-60` | Fails on one position |
| Memory | +53.3 MiB peak at Hash 64, one thread; flat over 30 s; no allocation per call after compilation | Registered rule failed; a budget question, not a leak |
| Speed and start-up | 0.863 of Classical's nodes per second; start-up +91 ms; time-to-depth gate 0.9955 | Met |
| Distribution | Weights' licence undecided; the release workflow cannot ship the network; no NOTICE file; recovery bundle verified, single machine | Owner decisions and a release route needed |

Sources: `2026-12-19-empyrean-1-reliability-fixes.md`, `2026-12-19-empyrean-1-v8-full-engine.md`, `2026-12-19-empyrean-1-informational-match.md`, `2026-12-20-empyrean-1-external-matches.md`, `2026-12-20-empyrean-1-adoption-policies.md`, `2026-12-20-empyrean-1-distribution-readiness.md`.

## The three options

### A: Empyrean I as the default

**Blocked.** Four real blockers stand against it:
1. **`mates-60`:**
   - The network gives away a forced win in a practical position that Classical solves at once (751 printed nodes).
   - The defect fails the registered gate. It also fails the proposed policy's severity rule under any reading of that rule (`2026-12-20-empyrean-1-adoption-policies.md`, part 3).
   - Fixing it is engineering work on the network path's selective search (#533). That work needs its own authorization, because further reverse futility pruning experiments are not authorized now.
2. **Memory:** the registered peak-memory rule failed. The default needs either the owner's acceptance of +53.3 MiB under the proposed resource contract or a smaller cost.
3. **Distribution:** the weights' licence, the release route and the notice file are undecided (`2026-12-20-empyrean-1-distribution-readiness.md`).
4. **Evidence at default conditions:** no strength measurement exists with more than one thread or above 20+0.2. The four-thread smoke test shows correctness only.

### B: Empyrean I as an optional evaluator, Classical the default

**Recommended.** It has no engineering blocker. The independent review of the production PR (#541) found one correctness defect, the `EvalFile` clear above. It is fixed on the branch before any merge. What B needs is owner decisions:
1. **Merge PR #541.**
   - What merging does:
     - The code is inert unless a user asks for NNUE.
     - Classical stays the default, with its search and evaluation unchanged.
     - The network stays outside the repository.
   - The one behaviour change for existing users: a named `EvalFile` that fails to load now ends the engine instead of falling back to Classical.
2. **Accept the documented limitations for users who opt in:**
   - the `mates-60` class of tactical miss;
   - about 53 MiB more memory per process at the default Hash;
   - 0.86 of Classical's search speed;
   - exit on a failed explicit request.

   These belong in the README's option description and in any release note.
3. **Decide distribution:**
   - the licence of the weights;
   - a separate asset, a bundled jar, or no public file yet;
   - the attribution text.

   Until then, a merged #541 serves only those who hold the file.

Its risks are small and visible. A user must choose NNUE explicitly. Choosing it without the network fails loudly. Classical remains one setting away.

### C: Defer

**Not justified.** Deferral would keep the code unmerged and the evidence unused while nothing that is pending can be resolved by waiting:
- the strength result does not depend on further research;
- the open defect gates only the default;
- the other open items are decisions.

The cost of deferral is a drifting branch and a demonstrated gain left out of the engine.

## Real blockers and documented trade-offs

| Item | For A | For B |
|---|---|---|
| `mates-60`, a forced win given away | blocker | trade-off, documented |
| `src-3`, a mate in 2 found by Classical only; the network's move keeps a forced mate in 5 | trade-off (a budget miss under the proposed policy) | trade-off |
| `mates-438`, a position no game can reach | reported only | reported only |
| Peak memory +53.3 MiB, fixed | blocker until the owner accepts a budget | trade-off |
| Speed 0.863 of Classical's | trade-off (equal-time matches include it) | trade-off |
| Exit on a failed explicit NNUE request | trade-off | trade-off |
| `StrictNnue` option still listed | small open item | small open item |
| Weights' licence and release route | blocker | blocker for public distribution, not for the merge |
| CI never builds a bundled jar | gap to close before a release | gap to close before a release |

## The smallest path

1. **Owner:** review PR #541 and this record, and choose B or C.
2. **Owner, if B:** approve merging #541. Decide the two prospective policies of `2026-12-20-empyrean-1-adoption-policies.md` (approve, amend or reject); they govern a later default decision. Decide the weights' licence and how the file reaches users. Make the off-machine backup, which does not wait on anything.
3. **Later, for A:**
   - authorize the work on the `mates-60` class under #533;
   - measure strength with more than one thread and at a longer time control;
   - make the default decision (#537) against the policies the owner approved.

## What would change this recommendation

- **B to C:**
  - the review of #541, or any later check, finds a correctness defect in the integration;
  - or the owner decides that an opt-in evaluator with a known severe tactical miss is not acceptable even with documentation.

  The first of these conditions was met once, after this record was first written: the review found the `EvalFile` clear defect. It was fixed on the branch before any merge, with a regression test and unchanged bench nodes. Deferral would add nothing to a fix that is already made, so the recommendation stays B. The condition is left as written, so the owner can weigh this reading of it.
- **B to A:**
  - the `mates-60` class is fixed and the approved tactical policy passes;
  - the memory budget is accepted;
  - distribution is decided;
  - multi-thread and longer time-control measurements show no reversal.
