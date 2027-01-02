# Strength testing budgets

Phase 22, validation infrastructure. Written 2026-12-03 after the #267 quiescence ordering SPRT, which played 5,005 games over 3 h 17 min for a change that saves 1.3 percent of the nodes, ended level (Elo -1.8 +/- 7.9, LLR -1.33 against a lower bound of -2.94) and was stopped by hand with no verdict. A full SPRT is the right instrument for a change that might be worth 5 Elo or more. For a change worth about 0 it is a very expensive way to learn that.

This document picks the test a change gets by what the change is expected to do, and fixes the budget before the run. It does not change anything the repository already settled: six concurrent games with one thread per engine, the host gate and its thresholds, the native and qualified-WSL rules in `CLAUDE.md` section 6, release comparisons, and Lazy SMP or thread-scaling work all stay as they are. It does not apply to NNUE training experiments. Matches between networks follow their own plans and the section on network candidates below.

**A registered match names the evaluator of both sides, and the launcher verifies it** (decided by the owner on 2027-01-02). That covers every research and qualification match whose result decides something. The default of a jar depends on its version, so an omitted evaluator can compare two evaluators or test a change that neither engine runs. `sprt.ps1 -StrictInputs`, `sprt_linux.py --strict-inputs` and `fixed_count_match.py --strict-inputs` refuse a side without `EvalType` and start both engines before the match to check which evaluator they use. A segmented campaign always names them. Without these switches a match still starts. The launchers warn when no side names an evaluator, and check both engines when only one side does. Such a run is no registered evidence.

## What a game costs here

Throughput on this host at 5+0.05, concurrency 6, one thread each, is about 1,500 games an hour (5,005 games in 3 h 17 min for the #267 SPRT, a little over 1,600 an hour at the start of the v0.6.0 comparison). Match time is the scarce resource, and only one match runs at a time.

With a draw rate near 33 percent, one game's score has a standard deviation of about 0.41, which is about 284 Elo per game. The standard error of an Elo estimate over N games is 284 / sqrt(N): 11.6 at 600 games, 9.0 at 1,000, 6.4 at 2,000, 4.5 at 4,000, 2.8 at 10,000. Opening pairs with reversed colors lower the real variance a little, so these are on the safe side.

For an SPRT between Elo0 and Elo1 the expected LLR gained per game, when the true strength is theta, is about

    (Elo1 - Elo0) * (theta - (Elo0 + Elo1) / 2) * 1.24e-5

and the test ends when the LLR crosses a bound, ln(beta / (1 - alpha)) or ln((1 - beta) / alpha), which is -2.944 and +2.944 for alpha = beta = 0.05. This was checked against two real runs. The #267 SPRT had played 5,005 games at a measured -1.8 Elo, and the formula gives an LLR of -1.33, which is what its log printed. The persistent history SPRT measured +21.3 Elo and the formula says 2,530 games to the bound, where it stopped at 2,390.

These game counts are planning approximations, not predictions. They assume the trinomial per-game variance, a fixed draw rate and a known true effect, and the real run varies around them. Where the tooling reports paired opening (pentanomial) statistics, use their uncertainty for the standard error and for the pass rule of a screen, and treat the figures here as the fallback.

Games to a decision for the bounds [0, 5]: about 47,600 / |theta - 2.5|. A change that is truly worth 0 or 5 Elo takes about 19,000 games (12.7 hours). At -2 Elo it is about 10,600, at +8 about 8,700, at +10 about 6,400, at +15 about 3,800 and at +21 about 2,600. A change with a small true effect, in either direction, usually does not finish inside any reasonable budget. That is the problem a budget has to plan for.

## What binds a change

Adopted by the owner on 2026-12-26. It applies to changes registered after that. Earlier registrations keep their criteria. The mate verification correction (PR #584) is the case at hand: it failed the gate that its own registration required, and it was accepted by an explicit owner exception under that registration. Its result stays a FAIL and is no pass under this section.

| Change | Question | Evidence | What binds | Who decides |
|---|---|---|---|---|
| Tree-preserving optimization | Same tree, is it faster? | kind 1 | equivalence, and the time to depth gate with its limits unchanged | the gate, then the owner's merge |
| Tree-changing search improvement | Is it stronger at equal time? | kind 4 or 5, `search-development.md` | the match and the tactical defects. Time to depth is advisory | the owner approves each match and the merge |
| Correctness correction | Is the defect real, is the correction right, and is there no large loss at equal time? | stated invariant, reproduction, failing test, all suites, cost, and kind 2, or kind 3 when the rewiring is large. No match only when the equivalence of kind 1 is established | the definition below, the tests and the rule of the match. Time to depth is advisory and has to be explained | the owner decides the class, the match, a material cost and the merge |
| Production resource limits, for all three | Does a user still get what they need? | start time, memory and its growth, allocation in the search, time losses, thread behaviour, and for a network its registered node rate | the limits in force that stand for a real need in use, such as those of section 3 of the [network qualification](../superpowers/plans/2026-12-23-h512-s8a-production-qualification.md), whatever happens to the tree. Node rate between two builds stays a diagnostic | only the owner makes an exception |
| Release | Is it stronger than the last release, and does it run within its resources? | the games against the last release in `search-development.md`, and the resource limits of the row above, with Empyrean I and with Classical | those two. Time to a fixed depth against the last release is measured and reported for both evaluators, each against itself | the owner releases |

A change of the evaluator, the table or time handling that alters the tree and is no correction keeps the binding gate, as `performance-regression-gates.md` says, and gets its match by the kinds below.

**A correctness correction** restores a rule of chess, the truth of a reported score or line, the protocol, or a stated contract of the code, for example that every reported line consists of legal moves. It comes with a reproduction of the violation and a test that fails without the change, and it changes nothing else about how the engine plays. A change to a margin, a reduction, an ordering rule, a time decision, a pruning or extension condition, table replacement or storage, or an evaluation or history update filter is an improvement unless it restores one of those four. The owner decides the class before any time or match is measured, it is not changed after a result, and in doubt it is an improvement.

**Time to a fixed depth does not outrank strength at equal time.** That holds at a release too: the sum of what accepted improvements and corrections cost at a fixed depth is reported and does not block by itself. Tree-preserving changes pass the gate on their own.

**The cost of a correction** is measured with both evaluators and explained: which positions, how much is tree size and how much is cost per node. Cost that a better implementation would avoid is removed. An increase above the failure limit of the gate (5 percent) with either evaluator is material. It does not reject the correction. Where the match is a screen of kind 2, it is the 2,000-game one with that evaluator, and the owner's decision has to name the figure, the part of it that stays unexplained included. A passed screen never proves non-regression.

Nothing here changes a limit for tree-preserving changes or the production screening of network candidates.

## The four kinds of test

**1. Behavior-preserving performance check.** The search visits the same nodes and returns the same moves and scores: allocation removal, cheaper bookkeeping, caching, a faster encoding of the same evaluation. There is no strength question, so no games. Evidence: the deterministic 31 position depth 13 bench gives the identical node count, the node count pins and `SearchRegressionTest` pass unchanged, and the paired native time to depth gate in `docs/engineering/performance-regression-gates.md` shows no slowdown and the speedup that is claimed (relative NPS comparisons are allowed on qualified WSL2 as diagnostics, the gate is native Windows only). Budget about 30 minutes. If the node count changes at all, the change is not in this class.

An identical node count is necessary and is not sufficient. A change can keep the count and still alter the moves, scores, principal variations, mate distances or table contents that the bench does not report. The claim of equivalence therefore also needs the moves and scores of the bench positions compared one by one (or the existing pins and regression tests, which assert them), the relevant PV or table behavior checked where the change touches it, and a read of the diff for any path the bench positions cannot reach, such as concurrent access, time handling and mate scores near the horizon. If that evidence cannot be produced, the change moves to kind 2.

A correction that changes how the engine plays is not kind 1 even when it is a bug fix. A fix to a mate score, a table replacement rule, a move ordering or a time decision needs the strength test that matches the size of the change in behavior: usually kind 2, kind 3 when the rewiring is large. A correction that leaves the played moves unchanged, which the evidence above establishes, needs none.

**2. Bounded screen.** A fixed number of games with no stopping rule and a pass rule written before the run, used when a change should not hurt and nobody claims it helps: a minor ordering change, a correction of a measurement, a time policy that leaves depth alone. It catches a real regression and says nothing about a gain. The default is 1,000 games (500 opening pairs, 40 minutes) with the rule: fail if the estimate is below -1.645 x its standard error, which is about -15 Elo at 1,000 games. That keeps the false failure rate at 5 percent for a change worth 0 and fails a true -30 about 95 percent of the time and a true -20 about 70 percent of the time. Use 2,000 games (80 minutes, threshold about -10 Elo, true -20 fails 93 percent of the time) when the change touches the root, time handling or anything else that scales with game length. A pass means that no large regression was detected: a loss of about 15 Elo (1,000 games) or 10 Elo (2,000 games) or more would usually have been caught, and a smaller loss would not. It does not show that the change is neutral, and it is never reported as a neutrality result or as a gain. The change may merge on a pass together with its node and time evidence. A fail is evidence of harm at the stated threshold and holds the change until the owner decides. The standard error behind the threshold should come from the paired opening results (reversed color pairs) when the tooling reports them, since pairs are less variable than the per-game figure above.

**3. Non-regression experiment.** An SPRT with bounds [-10, 0], alpha = beta = 0.05, for a change that should not lose strength but whose risk is large enough that a 1,000 game screen is not enough: a refactor of pruning code that is meant to be neutral, or a fix that rewires move ordering. H0 is that the change costs 10 Elo or more, H1 that it costs nothing. It decides in about 4,800 games (3.2 hours) when the true effect is 0, and about 11,900 games when it is -3. The cap is 8,000 games (5.3 hours). Reaching the cap without a valid LLR boundary is recorded as inconclusive and the change is held back until the owner decides. An SPRT the owner stops early is recorded the same way unless a valid boundary had already been reached. Accepting H1 supports a no-regression claim only.

**4. Full strength SPRT.** Bounds [0, 5], alpha = beta = 0.05, for a change meant to gain 5 Elo or more or to move the search at its core: pruning families, reduction rules, history-driven decisions, new evaluation terms, anything that trades tactical accuracy for depth. Choose it when the expected gain is at least about 8 Elo, which keeps the expected length under about 9,000 games. The cap is 10,000 games (6.7 hours). Reaching the cap without a valid LLR boundary is recorded as inconclusive and the change is treated as having no demonstrated gain. An SPRT that the owner stops earlier is recorded the same way, as owner-terminated and inconclusive, whatever the LLR was at that moment, unless a valid boundary had already been reached before the stop. Its interim numbers are never read as support for either hypothesis (the #267 record does exactly this).

**5. New search feature.** Since 2026-12-23 a new search feature is tested with bounds [0, 10] and at most 8,000 games (5.3 hours) with Empyrean I, and after H1 with bounds [-10, 0] and at most 8,000 games with Classical. `docs/engineering/search-development.md` is the protocol and says how to read each outcome. In a simulation with the formula above and an assumed spread of true effects (mean 4 Elo, standard deviation 7), a candidate costs 3.0 hours on average this way, the Classical check included, against 5.2 with [0, 5] and 10,000 games in the gain test, and the accepted Elo per host hour is about 1.7 times as high. The spread is an assumption, so the bounds are an initial policy and are reviewed once about ten candidates have been played. Kind 4 stays for other changes meant to gain, such as evaluation terms. The segmented runner is qualified for [0, 5] only, so these matches use the ordinary one.

Placing a change: a new search feature is kind 5. The same node count on the bench means kind 1. If the expected effect is below about 3 Elo, or the change refines something already accepted, it is kind 2. If it should be neutral but could plausibly lose strength by accident, kind 3. If it is meant to gain, kind 4, but only when the expected gain is large enough for the formula above to finish inside the cap. When two kinds both fit, take the cheaper one first. A passed screen can still be followed by an SPRT, and a failed one saves 6 hours.

## Before any match launches, verify the hypotheses

The launch note for every screen and SPRT states these, and each one is checked against the actual command or argument manifest, not against the plan:

1. Which engine is the new one. In the arguments it is the first `-engine`, and the log says `Score of NEW vs OLD`. A positive Elo means the new engine is stronger.
2. The test itself. For an SPRT: `elo0`, `elo1`, `alpha`, `beta` as they appear in the `-sprt` group, the LLR bounds computed from alpha and beta (-2.944 and +2.944 at 0.05), and H0 and H1 written out in words. For a screen: the game count and the pass rule with its numeric threshold. No `-sprt` group may appear in a screen.
3. The cap. `-games` equals the budget of the kind and the value the launcher reports as its maximum. An SPRT never runs to the launcher's default 30,000.
4. Identities. SHA-256 of both jars (and of any network), the opening book hash, the opening seed or order, and the option lists on both sides, which differ only where the change under test requires it.
5. The unchanged constraints: concurrency 6, one thread per engine, 5+0.05, `-repeat`, Hash 16, and the host gate passing with its current thresholds.
6. The prediction: the expected game count at the effect the change is believed to have, from the formula above. A run that sits near LLR 0 after twice that many games is telling you the effect is small, not that something is wrong.

7. For a match of a network candidate: whether it is production-directed or research only, and the result of the production screening (see "Network candidates" below).

8. CI. Every check on the exact commits of both builds has completed and passed, for the change the head that holds its registration. The launch script of the match runs `python3 tools/ci_gate.py <commit of the change> <reference commit>` before it reserves the host, and does not start on any other exit status than 0. A run that is still in progress is no pass, also when the commit changes only tests or documents. Added on 2026-12-29, after the screen of #609 had been started while the checks of its last commit were running.

The prepared argument manifest (`--prepare-only`) and the provenance record already hold items 1 to 4, and the manifest can be read before the first game. Items 5 to 8 are in the note.

## Stopping a run early

Use `python tools/match_stop.py <the run's --log-path>` (or Ctrl+C in the launcher's console) with `sprt_linux.py` or `fixed_count_match.py`. The launcher finalizes the archive and exits with status 2. See `tools/README.md`. `sprt.ps1` has no stop path.

## Network candidates: production screening before a match

Decided by the owner on 2026-12-23. `h512_s8_a` won a match of 1,951 games against the research incumbent before it was known that it fails two registered production requirements. The checks before that match compared it with the incumbent only. A weakness that both networks share cannot show up that way.

**Every match of a network candidate is one of two kinds, and its plan and launch note say which.**

| | Production-directed | Research only |
|---|---|---|
| Purpose | a step towards optional distribution or the default, or the choice of the network that takes this step | to learn which of two networks is stronger at one setting |
| Production screening | **passed before the match,** at the level the candidate aims for | run or not run, and the launch note says so |
| Authorization | the usual approval of the match | an approval by the owner that names the exception and the reason why the match is worth playing without a passed screening |
| What the result can support | the strength requirement of the qualification | a research incumbent. It is never cited as production evidence, and the candidate still has to pass the screening before any production-directed step |

A match without a stated kind counts as production-directed. A candidate that has failed the screening does not become a research match by relabelling: the exception needs its own approval.

**The screening** is stage 1 of the registered production qualification. Its rules and limits are those of section 3 of `docs/superpowers/plans/2026-12-23-h512-s8a-production-qualification.md` and are not restated or changed here.

| Check | Reference | Existing tool |
|---|---|---|
| Tactical gate of #533, with the severity of missed short mates | Classical | `stage1.sh tactics`, `analyze_stage1.py severity` and `tactics` |
| Four threads | none, no fault allowed | `stage1.sh threads`, `analyze_stage1.py threads` |
| Played endgames | Classical | `stage1.sh endgames`, `analyze_stage1.py endgames` |

- **The references are the production evaluators.** Classical is the reference of the registered rules, also since Empyrean I became the default on 2027-01-02. A candidate that is meant to replace Empyrean I as the bundled network is also reported beside the saved results of Empyrean I. A comparison with a research incumbent can be added and never replaces these.
- **The tools** are in `docs/engineering/investigations/2026-12-23-h512-s8a-production-qualification-data/`, and they call the registered harnesses. For another network only the pinned hashes and the file name of the network change. The three parts take about 40 minutes on WSL.
- **Saved results of Classical can be reused** when the jar, the positions, the harness, the options and the opponent have the same hashes. The searches are limited by nodes and repeat exactly. Otherwise Classical is run again.
- **Order for a candidate:** offline selection, exact checks of the inference, production screening, native speed and memory session, match.
- **A failure** is recorded with its diagnosis. The rules are not changed for a candidate, and the search or the network is not tuned to the suite.

## Queue order

Candidates wait in order of expected Elo times probability of being real, divided by the host hours their kind needs. Correctness corrections go first, since their match asks nothing about a gain. The order of the search directions and the ledger of earlier candidates are in `docs/engineering/search-development.md`. An order is a proposal, and nothing in it launches a match.

## What this does not settle

The 1,000 and 2,000 game screens, the -10 Elo non-regression lower bound and the 8,000 and 10,000 game caps were approved by the owner as the default budgets on 2026-12-04. They come from the measured throughput and standard errors above, and the owner can still adjust them. The formula assumes a draw rate near 33 percent and a trinomial score, and it should be rechecked when the draw rate moves, for example at a different time control.
