# Empyrean I: reverse futility interventions behind the three remaining short mates

Date: 2026-12-19. Plan: revision 4, workstream B, of `docs/superpowers/plans/2026-12-18-empyrean-1-reliability-investigations.md` (slices B1 to B4, then the validation of the correction). Tracking: #533.

## Summary

Candidate C (`ee0b7d7b`) still misses three mates in 3 or less after the registered 10,000,000-node re-search: `mates-60`, `mates-438` and `src-3`. Revision 3 tried to explain them by comparing traces and its rule could not judge two of the three. This revision uses interventions: reverse futility pruning is switched off at chosen positions only, and a set of positions is causal when that alone lets the registered search find the mate and the same switch at random positions does not.

- **B1.** In all three positions the target set S is causal for C. Switching reverse futility off at S finds the mate (`mates-60` at depth 5, `mates-438` at depth 4, `src-3` at depth 2). The registered random controls (three per position) find nothing. Candidate A, the control, finds `mates-60` the same way and does not find `mates-438` after two rounds. One round was enough for C, so no second round was needed there.
- **B2.** On 485 mate positions (rows 1,001 to 1,500 of `mates.tsv`) and 1,841 parity positions, the network's static evaluation is about equal to Classical's from 500 centipawns upward (median ratio 1.00 to 0.95) and larger in magnitude below that. Five positions with |Classical| of 4,000 or more are scored at 0.09 to 0.72 of Classical's value. No change follows from B2 alone.
- **B3.** Among 1,519 sampled Classical reverse futility cuts, none was false. Among 1,534 sampled network cuts, 7 were false (0.46 percent). One-sided Fisher exact p is 0.0080 (two-sided 0.0155). The rate ratio is unbounded because Classical's count is zero (14.9 with a continuity correction). All 7 false network cuts have a clearance (static evaluation minus margin minus beta) below 63 centipawns and a verified score within 50 centipawns of beta, and none verifies to a mate score. H-margin is supported under the preregistered rule, on 7 events.
- **B4.** In `mates-60` the node after `c3c4` is cut by reverse futility in iterations 3 and 4 and by null move from iteration 5. Switching off either decision at that node is enough for C to find the mate. Classical's own trace cuts the same node by null move in iteration 5 as well, so the null move part is not specific to the network. The reverse futility part is the low-clearance mechanism of B3. In the material classes of B3, the network's false-cut rate is higher with at most one minor piece per side (2 of 47 against 0 of 40) but not significantly (p 0.29).
- **Rule for a correction.** It holds, for a margin mechanism, under the readings stated below. A candidate derived from B3 alone (an extra 63 centipawns of reverse futility clearance on the network path) finds `mates-60` (depth 5) and `src-3` (depth 4) in the registered search, and leaves `mates-438` unfound. It raises the network bench node count to depth 13 from 4,511,289 to 6,253,572 (+38.6 percent) and leaves Classical's 4,393,349 unchanged. It would therefore not clear the tactical gate by itself, since `mates-438` remains. The causal cuts of `mates-438` clear the margin by 604 to 869 centipawns, far outside the mechanism measured in B3.

- **Validation: rejected.** The correction was implemented in production form (`2407f24f`, local, searching exactly as the diagnostic) and run once through the plan's validation, frozen beforehand. On the held-out rows 1,501 to 3,000 of `mates.tsv` it finds more mates than C at 1,000,000 nodes (1,139 against 1,125: 31 gained, 17 lost), but it loses `mates-1506`, a mate in 3 that C finds, and the rule allows no such loss. On the registered set it finds 781 mates against Classical's 730 (C: 771) and no longer misses `mates-60` and `src-3`, but `mates-438` stays missed, so the tactical gate still fails. The correction stays local and is not proposed.

The candidate is described in "A correction candidate" below; its validation follows it.

## Method

### Diagnostic builds

Record-only trace instrumentation of revision 3 plus these switches, read from system properties (passed through `JDK_JAVA_OPTIONS`). The full diffs against the candidates are `builds/diagnostic-C.diff` and `builds/diagnostic-A.diff`.

- `diag.off.file`, `diag.off.mode` (`rfp`, `null` or `both`): at a node whose engine hash (`Board.getZobristHash()`, hexadecimal, one per line in the file) is listed, the named pruning is skipped. `diag.off.maxclear`: with the file, the skip applies only where the clearance is below this value.
- The trace lines print `h=` (the engine hash) on every node level exit. `diag.rfp.dump` appends the hash, ply and remaining depth of every reverse futility cut to a file.
- `diag.sample.p`, `diag.sample.seed` (20261219): each reverse futility cut is recorded with probability p, from a splitmix64 stream keyed on the seed and on the position, and counted. Recording changes no decision.
- `diag.rfp.minclear` (candidate C only): on the network path, a reverse futility cut needs a clearance of at least this value. This is the correction candidate used as a diagnostic.

Checks, made on the final jars (C `df6f147a...`, A `35012f08...`, SHA-256 prefixes):

- With an empty list the bench node counts equal the base jars': Classical 4,393,349 and network 4,511,289 for C, network 3,770,100 for A (`builds/bench-*.txt`).
- The untraced UCI results of the registered re-search on the three positions equal the base jars', every info line except nps, time and hashfull, for C and for A (`b1/identity.zip`, made with `scripts/identity.sh`).
- The first B1 round ran on an earlier build that lacked the later switches (the generator key, the clearance gate). It was repeated on the final build and gave the same results, run for run (nodes, outcome and best move for all 25 runs).
- With p above zero and with p equal to zero, the best move, score, depth and node count of all 2,500 positions are identical for both evaluators.

### B1: target sets and runs

The position set S of each mate is the distinct set of positions behind the reverse futility exits of revision 3's classification rows with `sf_mate = 1` (the mate still holds from the position). A position cut in several iterations or windows counts once. Hashes were taken from a new trace of C that prints them; that trace equals revision 3's line for line apart from `h=`.

| Position | Mating root move | Positions in S | Rows left out |
|---|---|---|---|
| `mates-60` | `c3c4` | 1 (`c3c4`) | `c3c4-null-c2d3` (reached through a null move, not a position of a real game) |
| `mates-438` | `e8c6` | 3 (`e8c6 a8a7 e5c7`, `e8c6 a8a7 g7g8q`, `e8c6 a8a7 g7g8r`) | none |
| `src-3` | `d8b7` | 1 (`d8b7`) | none |

The registered re-search is `go nodes 10000000 movetime 120000`, Threads 1, Hash 64, `ucinewgame`, the options of `step1.py`, network `empyrean-1.nnue`. A mate counts as found when the last info line carries a positive mate score, as in the registered harness; the principal variation is then reported as verified, truncated or wrong.

Runs per position on C: I-S (reverse futility off at S), I-R1 to I-R3 (reverse futility off at a random set of the size of S, seeds 1, 2 and 3, drawn with Python's `random.Random(seed).sample` from the sorted distinct reverse futility exits of the whole baseline search, minus S and minus every exit revision 3 classed on the track), and for `mates-60` also null move off at S and both off at S. A: I-S for `mates-60` and `mates-438` (A already finds `src-3`).

### B2 and B3 positions

Rows 1,001 to 1,500 of `mates.tsv` (read by line number, never past line 1,500) and the 2,000 parity positions `par.fens` (SHA-256 `ea31b556e07e3b79...`, the set recorded in the 2026-12-18 investigation, taken from the 2026-12-17 work folder; it is not copied). B2 uses the static evaluations of `StaticScale.java` (positions in check left out: 15 of the mate rows and 159 of the parity positions).

## B1 results

| Run | `mates-60` | `mates-438` | `src-3` |
|---|---|---|---|
| Classical's mate depth | 5 | 4 | 5 |
| C, nothing switched | not found | not found | not found |
| I-S (reverse futility off at S) | found, depth 5, 642 nodes, verified | found, depth 4, 12,223 nodes, verified | found, depth 2, 111 nodes, PV truncated, best move `d8b7` |
| I-R1, I-R2, I-R3 (random, registered) | not found, not found, not found | not found, not found, not found | not found, not found, not found |
| Null move off at S | found, depth 5 | | |
| Both off at S | found, depth 5 | | |
| Supplementary matched control I-M1, I-M2, I-M3 | not found, not found, **found at depth 16** | not found (3 of 3) | not found (3 of 3) |
| A, I-S | found, depth 5 | not found (depth 7 reached, 2,337 cp) | not needed |
| A, round 2: null move and reverse futility off at S | | not found (stopped at depth 5, 2,107 cp) | |

For all three positions S is causal under the registered definition: I-S finds the mate and none of the three registered I-R runs does.

The registered random sets are drawn from thousands of exits (35,577, 934 and 14,871 candidates), most of them deep in the tree. The control searches differ from the baseline by 0 to 113,000 nodes (`mates-60`: 1,212,017 baseline; 1,223,847, 1,325,221 and 1,212,018 in the controls; `mates-438` and `src-3` within about 130 nodes), so a random exit rarely touches the part of the tree the mate lives in. The registered control is therefore weak. A supplementary control matched on ply and remaining depth (one exit per member of S, drawn from exits of the whole search with the same ply and one of the same remaining depths, 14, 35 and 31 candidates) found `mates-60` once in three at depth 16 and nothing else. The matched control is reported beside the registered one. The rule uses only the registered one.

S cuts, from the classification rows (clearance is static evaluation minus margin minus beta):

| Position | Iteration | Depth | Network static evaluation | Margin | Clearance | Classical clearance |
|---|---|---|---|---|---|---|
| `mates-60` | 3 | 2 | 256 | 160 | +160 | +98 |
| `mates-60` | 4 (three windows) | 3 | 256 | 240 | +55, +30, +23 | -7, -32, -39 |
| `mates-438` | 4 and 5 (three positions) | 2 and 3 | -1108 to -1363 | 80 and 160 | +604 to +869 | -850 to -1867 |
| `src-3` | 3 | 2 | -32 | 160 | +150 | -165 |
| `src-3` | 4, 5 | 3, 4 | -64 | 240, 320 | +26, +53 | -257, -230 |
| `src-3` | 6 (three windows) | 5 | -64 | 400 | +47, +22, +43 | -236, -261, -240 |

Candidate A in `mates-438`. The trace of A's I-S run lists, in its last traced iteration (7), the on-track nodes left without a search: the same three positions of S, now cut by null move at ply 3 (null scores -1251, -1335, -1475). That decision's position was already in S, so the second round switched both pruning types off at S. The search then stopped at depth 5 (171,123 nodes) without a mate score. Why it stopped there was not examined. Null move alone off at S found nothing either (depth 7, 2,337 cp). A therefore needs more than S in `mates-438`, and two rounds are used up.

## B2 results

Ratio of the network's static evaluation to Classical's, per bin of |Classical| (`b2/b2-stats.tsv`). Both sets together:

| |Classical| | n | Median |C| | Median |N| | Median |N|/|C| | Quartiles | 10th to 90th percentile |
|---|---|---|---|---|---|---|
| 0-200 | 1,384 | 57 | 59 | 1.22 | 0.57 to 2.62 | 0.23 to 5.82 |
| 200-500 | 354 | 311 | 364 | 1.16 | 0.64 to 1.79 | 0.29 to 2.39 |
| 500-1000 | 288 | 718 | 737 | 1.00 | 0.75 to 1.19 | 0.36 to 1.72 |
| 1000-2000 | 261 | 1353 | 1505 | 1.00 | 0.93 to 1.27 | 0.56 to 1.51 |
| 2000+ | 39 | 2441 | 2479 | 0.95 | 0.77 to 1.19 | 0.64 to 1.25 |

By set, the mate rows differ from the parity positions in the two lowest bins (median ratio 3.31 and 1.44 against 1.15 and 1.07), since the mate positions score far larger in the network below 500 centipawns of Classical. From 500 upward the sets agree within 0.1 (mates 0.90, 1.19, 0.95; parity 1.00, 1.00, 1.00). The signs of the two evaluations disagree in 397 of 1,384 positions in the lowest bin and in 58 of 354 in the next, and in none above 1,000.

The medians show no compression at high Classical values. The extremes do: the five positions with the largest |Classical| (16,471; 9,230; 5,769; 4,593; 4,104) are scored by the network at 1,401; 1,773; 689; 2,175 and 2,953. A difference of scale alone justifies no change, as the plan says, and the sample has too few extreme positions to say more.

## B3 results

Setup, fixed before the sampling run (`B3-PREREGISTRATION.md`): the 2,500 positions, a one-thread 50,000-node search per position and evaluator, p = 7.8e-5 for Classical and 6.9e-5 for the network (chosen from a cut count on 500 positions, projecting about 19.2 and 21.9 million cuts, for about 1,500 samples each). The runs saw 18,395,355 and 21,580,425 cuts and sampled 1,519 and 1,534. A cut is false when a search of its position with reverse futility off (`-Dvex.off=rfp`, same evaluator, fresh Searcher) to the cut's remaining depth scores below the cut's beta. The engine API has no root window, so a full-window iterative deepening to that depth replaces the window (beta - 1, beta). Every verification search made zero reverse futility cuts, as counted by the instrumentation.

| | Classical | Network |
|---|---|---|
| Sampled cuts (distinct positions) | 1,519 (967) | 1,534 (988) |
| False cuts | 0 | 7 |
| Rate (95 percent Wilson interval) | 0 (0 to 0.25 percent) | 0.46 percent (0.22 to 0.94 percent) |

Decision rule (fixed before the run): one-sided Fisher exact test, network rate greater, alpha 0.05, plus an overall rate ratio of at least 1.5. One-sided p is 0.0080 and two-sided p is 0.0155. The ratio is x over zero and the preregistration did not say how that is read. It is taken as unbounded, hence at least 1.5; with 0.5 added to each count and 1 to each total it is 14.9. H-margin is supported on that reading, on 7 events.

By remaining depth, false network cuts are 3 of 1,206 at depth 1 and 4 of 217 at depth 2, none at depths 3 to 6 (one-sided p 0.126 and 0.072; descriptive, not corrected for six tests). By clearance, all 7 lie in the 0 to 100 bin (7 of 420 against Classical's 0 of 477, p 0.0048); none among the 1,114 network cuts with a clearance of 100 or more. Their clearances are 62, 0, 35, 11, 16, 19 and 35. The verified score lies 9 to 50 centipawns below beta (median 19), and none is a mate score. By |static evaluation| they spread over the three lowest bins (3, 3, 1). By material, the class with at most one minor piece per side and no rook or queen has 2 of 47 (Classical 0 of 40, p 0.29) and the rest has 5 of 1,487 (Classical 0 of 1,479, p 0.032). There are no pawn-ending cuts, since reverse futility needs non-pawn material for the side to move. All 7 false cuts come from the parity positions; the 500 mate rows contributed 68 sampled cuts in all and no false one.

Limits. Cuts from one position are not independent and the test treats them as if they were. The sample comes from 50,000-node searches, so most cuts are at depth 1 (79 percent). The false cuts are marginal ones and a verification at the exact window (beta - 1, beta) could differ from the full-window search used. The first sampling run was discarded: the generator was restarted at the same state in every position, so every position drew the same cut ordinals (2,298 and 2,697 samples, above the cap of 2,000). Only its counts were read. 17 verifications of the final run end early because the verified side has a proven mate (positive mate scores, so the cut was correct); they count as finished, in line with the preregistered definition of incomplete (node limit exhausted, which never happened; the largest verification used 729,008 nodes).

## B4: zugzwang

`mates-60` (Bd6, pawns a3 and c3 and Kc2 against Be1, four pawns and Ka5) is a zugzwang in which both evaluations have the wrong sign after `c3c4`: +2.56 for the network and +1.94 for Classical, where the truth is a forced mate for white.

- At the node after `c3c4` C cuts by reverse futility in iteration 3 (clearance +160, Classical +98, a shared cut) and iteration 4 (network clearance +55, +30, +23; Classical would not cut by -7, -32, -39). From iteration 5 it cuts by null move (null scores 850 and 132). In the traced iterations (3 to 6) C never expands the node, so `c3c4` is never found best.
- Switching reverse futility off at that node finds the mate at depth 5. Switching null move off at that node finds it at depth 5 as well, and so does both. Each decision alone suffices; the node is covered by one of them in every iteration.
- Classical's own trace cuts the same node by null move in iteration 5 (null score 621, in two aspiration windows). It had already expanded the node in iteration 4, because its static evaluation did not clear the margin, and `c3c4` was the best root move by then (169 cp for white), so the node was searched in full in iteration 5. Null move in this zugzwang behaves the same way in both evaluators. The part that differs is the reverse futility cut in iteration 4, which is the low-clearance mechanism of B3 (clearance below 63).
- B3 gives no significant material pattern for the network: 2 of 47 false cuts with at most one minor piece per side against 5 of 1,487 elsewhere, one-sided p 0.29 against Classical for the first class. That is a higher point rate and too few events to say it is specific.

Zugzwang is therefore not shown to be specific to the network in this revision, and the stopping rule applies to it: no change is proposed on that account. The reverse futility part of `mates-60` falls under the margin mechanism.

## Rule for a correction

The plan lists three conditions, each judged for one mechanism.

1. B1 shows a causal set whose cuts the correction would remove. The plan does not say which correction, so one was defined from B3 alone before any test (`CANDIDATE-PREREGISTRATION.md`) and tested in B1's positions. Reverse futility was switched off at S only where the clearance is below 63 (T1): `mates-60` is found at depth 5 and `src-3` at depth 4. `mates-438` is not found, since its S cuts have clearances of 604 or more and T1 changes nothing there. Condition 1 holds for `mates-60` and `src-3`.
2. B3 shows the same mechanism at the significance and size above. It does, on the reading of a zero denominator stated above, and on 7 false cuts. The false cuts and the T1 cuts are the same kind: reverse futility cuts with a clearance below about 60 centipawns.
3. The condition is tested at the node, derived from B3 and not from the three positions, on the network path only. It is.

The rule holds for a margin mechanism. It does not hold for `mates-438`, whose cause the measurements do not cover: its S cuts clear the margin by 604 to 869 centipawns, B3 found no false network cut above a clearance of 62 (0 of 1,114 from 100 up), and B2 shows no general compression in the independent sample apart from a handful of extreme positions.

## A correction candidate

For the owner and the coordinator to implement and validate. Not implemented in the engine.

- **Node condition.** On the network path only (the evaluator is the network and Classical does not own the position, `NnueEvaluator.classicalOwns(board)` is false), a reverse futility cut needs `staticEval - margin - beta >= 63`, where the margin is the existing one for the depth and the improving flag. That is an extra margin of 63 centipawns on that path. The value returned by a cut stays `staticEval - margin`. Classical's path and its margin table stay as they are. `diag.rfp.minclear=63` is exactly this in the diagnostic build.
- **Derivation.** 63 is one more than the largest clearance among the 7 false network cuts of B3 (62). It is the smallest threshold that would have removed every false cut in the independent sample. No other value was tried, and nothing was fitted to the three positions.
- **Measured effect.** The three positions with the candidate on everywhere on the network path: `mates-60` found at depth 5 (770 nodes), `src-3` at depth 4 (9,029 nodes), `mates-438` not found (332,820 nodes, 2,419 cp, best move `e8c6`). Network bench to depth 13: 6,253,572 nodes against 4,511,289 (+38.6 percent). Classical's bench: 4,393,349, unchanged (`builds/bench-K63-*.txt`).
- **Expected effect on the plan's checks (hypothesis, not measured).** The tactical gate still fails because of `mates-438`. The extra search has a time cost that the 1.05 condition of the time-to-depth gate would need to judge on the quiet native host. All 7 false cuts of B3 have a remaining depth of 1 or 2, so a version limited to those depths would cost less; it was not tested and is not part of the preregistered candidate.
- **Validation** is the coordinator's and is unchanged from the plan: the registered tactical rule, rows 1,501 to 3,000 of `mates.tsv` (read by nobody in this workstream), the full build and CI groups, Classical's bench, and a frozen match proposal. No match is proposed here.

## Validation of the correction

**Production form.** Commit `2407f24f` in the tag `archive/empyrean-rfp-clearance` (a local branch `fix/empyrean-rfp-clearance` until 2026-12-29) (parent `0a1abb9d`, the production candidate) adds the condition to `Searcher.canApplyReverseFutility`. The gate's last test becomes: the clearance is at least 0, and it is at least 63 unless Classical's evaluator is in use or `NnueEvaluator.classicalOwns(board)` holds. Two tests in `ReverseFutilityTest` fix the boundary at 62 and 63 cp on the network path (also from the improving margin) and Classical's unchanged boundary, both for Classical and for an ending Classical owns. The first failed before the change and passed after it. The jar's bench counts equal the diagnostic's exactly: network 6,253,572, Classical 4,393,349.

**Preregistration.** `validation/PREREGISTRATION.txt`, committed (`327a294d`) before any held-out search, fixes the jars by SHA-256, the run order, the harness (`ablation.py` of the razoring ablation over `step1.py`, unchanged) and three readings the plan left open: "finds" is `step1.found`; the loss of a mate in 3 or less is judged at the plan's 1,000,000 nodes, with no re-search; a failed held-out condition rejects the correction.

**Runs.** The first launch stopped at import, before any search: the interpreter named in the runner had no `python-chess`. It was rerun unchanged with the interpreter the earlier harness runs used (17:25 to 17:27 UTC, six engine processes).

| Check | C (`0a1abb9d`) | Corrected build | Rule | Result |
|---|---|---|---|---|
| Held-out rows 1,501 to 3,000, mates found at 1,000,000 nodes (1,500 known) | 1,125 | 1,139 (31 gained, 17 lost) | at least as many as C | holds |
| Held-out mates in 3 or less found by C and lost | | `mates-1506` (mate in 3) | none | **fails** |
| Registered set, mates found at 1,000,000 nodes (1,050 known; Classical 730) | 771, gap -3.90 percent | 781, gap -4.86 percent, sign test p 1.0 | gap within 2 percent or p of 0.05 or more | holds |
| Registered mates in 3 or less still missed at 10,000,000 nodes | `mates-438`, `mates-60`, `src-3` | `mates-438` | none | **fails** |

The 17 lost held-out mates are mates in 3 to 6; the 31 gained are mates in 2 to 6. The 1,000,000-node searches of the held-out rows reported 24,941,699 nodes for C and 24,583,087 for the corrected build in all.

**The lost mate.** On `mates-1506` C completes depth 5 within the budget and finds the mate (`f4e5`, 16,331 reported nodes). The corrected build's last completed depth is 4 (850 reported nodes, best move `g2h3`, +20 pawns). One diagnostic re-search at the registered 10,000,000 nodes, made after the rule had been applied, finds the same mate at depth 5 (18,263 reported nodes). The two searches differ only in the node limit, so the loss comes from the budget running out inside a larger depth-5 tree, not from a pruned mate. That is the cost side of the correction, and the rule judges at 1,000,000 nodes as written. The outcome stands.

**Disposition.** Rejected by the preregistered rule. The branch and commit stay local, and the patch is kept in `validation/correction-2407f24f.patch`. No match proposal is written, because the plan writes one only for a correction that passes. The held-out rows are now used, so a later correction cannot be validated on them.

## Deviations from the plan

1. **Parity positions.** The brief says they are drawn from `pool.tsv` as in `step1.py`. `step1.py` does not draw them; they are `par.fens` of the 2026-12-17 work folder, whose SHA-256 equals the one recorded in the 2026-12-18 investigation. That file was used.
2. **Random controls.** The plan draws I-R from the search's reverse futility exits off the mating track. Revision 3's traced subtree has 6 exits for `mates-60` and `src-3`, too few to draw from, so the whole search's exits (a dump of every cut of the baseline search) were used for all three positions. A matched control was added as a supplement and judged separately.
3. **Candidate A.** The plan names A as the control without saying what is run on it. The same I-S switch was run on A for the two positions A misses, with S taken from C's trace (A cuts the same nodes, as revision 3 found), and one second round on `mates-438`.
4. **B3 window.** Full-window iterative deepening replaces the window (beta - 1, beta), as the plan allows.
5. **Sampling.** The first sampling run was discarded (generator bug, see B3). The sampling probabilities were fixed before it and kept for the repeat; the preregistration was amended with the record before any verification ran.
6. **Zero denominator.** The decision rule did not say how a zero denominator is read, and the first version of the analysis script printed `supported = False` for it. The reading that x over zero is unbounded was applied afterwards and is stated; the result is fragile to it (a two-sided p of 0.0155 and 7 events).
7. **Verification completeness.** The first analysis counted as incomplete the verifications that stopped early on a proven mate, through a flag that tested the depth reached. The preregistered definition is the node limit. The analysis was corrected to it. The first output (10 and 7 incomplete cuts) is superseded.
8. **Correction candidate.** The plan's rule needs a correction to test condition 1. K was defined and its test was fixed before it was run; the tests T1 and T2 are additions to the plan.
9. **`mates-60`.** The null-path row `c3c4-null-c2d3` is left out of S, as the brief says.
10. **Stockfish.** No Stockfish verdict was needed. For the on-track check of A's trace in `mates-438` the exact check of the short-mates investigation was used.

Nothing waited on `timing.lock`: it did not exist at any check.

## Records

In `2026-12-19-empyrean-1-rfp-interventions-data/`. The scripts expect a work folder with `jars/`, `sets/`, `runs/` and `b2/` beside them (the paths inside the scripts are relative to that folder, which is not part of this repository).

- `builds/diagnostic-C.diff`, `builds/diagnostic-A.diff`: the diagnostic builds against `ee0b7d7b` and `40da8fd2` (A's diff has no clearance gate: that candidate does not have the evaluator flag it uses). `builds/bench-*.txt`: the bench checks, including the candidate.
- `scripts/`: runner, set builders, B1 driver, next-block finder, identity script, B2 and B3 programs and analysis.
- `sets/`: S, the random sets (`R-*`), the matched sets (`M-*`) and the paths of S.
- `b1/`: `summary-r1.jsonl` (registered runs and controls), `summary-r2.jsonl` (A, round 2), `summary-r3.jsonl` (T1 and candidate runs), `runs.zip` (every search's output and trace), `baseline-traces.zip`, `rfp-dumps.zip`, `identity.zip`.
- `b2/`: `static-scale-b2.tsv`, `b2-stats.tsv`, the FENs of rows 1,001 to 1,500.
- `b3/`: samples, verifications, per-position sampling results, pilot counts and `b3-stats.txt`.
- `validation/`: `PREREGISTRATION.txt`, `run-validation.sh`, `records.zip` (the held-out rows, every search record of both builds, the registered run and re-search, the diagnostic re-search of `mates-1506`), `heldout-compare.json` and `registered-stats.json` (the harness's own `compare` and `stats` output), `correction-2407f24f.patch`.
- `B3-PREREGISTRATION.md`, `CANDIDATE-PREREGISTRATION.md`, `SHA256SUMS`.
