# Empyrean I: reliability fixes after the production qualification

Date: 2026-12-18 and 2026-12-19 (UTC), 21:26Z to the end of the session. Revision 2 of `docs/superpowers/plans/2026-12-18-empyrean-1-reliability-investigations.md`. Issues #533 (tactical and mate reliability), #534 (endgame conversion and exact KPK), #535 (bundled build), under #405.

## Result

The production qualification of 2026-12-18 failed four registered gates on develop: missed mates, simple mates, the endgame assessment and KPK compatibility (`2026-12-18-empyrean-1-qualification.md`). After tonight's changes three of them pass on the candidate builds, with their rules unchanged. The tactical gate still fails on its own rule, because three mates in 3 or less stay missed under the registered 10,000,000-node re-search (four on develop). Step 4, speed and memory on native Windows, ran for the first time and fails its peak memory rule: the network path's peak working set is 110.2 MiB above Classical's, against a limit of 32 MB. develop's network path measures 116.5 MiB above, so this failure is older than tonight's changes. No candidate passes every gate, so the three approved matches were not started, and the network's playing strength on the changed search is not measured. Classical stays the default evaluator, and its search and evaluation are unchanged (bench 4,393,349 nodes on every build).

Two candidates are kept, both on the local branch `fix/empyrean-reliability`:

- Candidate A, `40da8fd2`: the packaging fixes and the endings scored by Classical on the network path. The network path's search is develop's everywhere else (bench 3,770,100 nodes against develop's 3,776,737, the difference coming from the covered endings).
- Candidate C, `ee0b7d7b`: candidate A plus razoring switched off on the network path wherever the network scores the node. Bench 4,511,289 nodes. The branch head `0a1abb9d` carries C's engine code and five later commits: three after the independent review (`78ed9507` a build check, `cf9f9423` a test generator, `6c6ade41` comments; step 4 measured `6c6ade41`) and two after step 4 (`0ca4dd19` the command line's evaluator name, `0a1abb9d` a build property the test JVMs must accept). Both bench counts stay 4,393,349 and 4,511,289 on every one of them. At `0a1abb9d` the full build passes with and without the bundled network (engine-core 970 tests, engine-uci 173, API 45, tuner 210), and so do the three CI groups (40, 52, 5).

## Gates

Rules are the registered ones of `docs/superpowers/plans/2026-12-18-empyrean-1-qualification.md`. "Develop" is the registered result of 2026-12-18.

| Gate | Develop | Candidate A | Candidate C |
|---|---|---|---|
| Full build and CI groups | pass | pass (engine-core 967, engine-uci 171, API 45, tuner 210; groups 40, 52, 5; 0 failures) | pass at `ee0b7d7b` (970, 171, 45, 210; 40, 52, 5) |
| Parity, 2,000 positions and their colour flips | 2,000 of 2,000 exact | not run (same network code as C) | 2,000 of 2,000 exact on both sets, scores byte-identical to develop's |
| Accumulators, 100 searches with NnueDebug | 100 of 100, 0 desync | not run | 100 of 100, 5,470,131 nodes, 0 desync |
| Tactics, 1,000,000 nodes, 1,050 known mates | 708 against Classical's 730, net gap 2.10 percent, p 0.0244 | 708, gap 2.10 percent, p 0.0224 | 771, gap -3.90 percent, p 1.0 |
| Tactics, mates in 3 or less still missed at 10,000,000 nodes | 4 (mates-438, mates-443, mates-60, mates-704): FAIL | the same 4: FAIL | 3 (mates-438, mates-60, src-3): FAIL |
| Simple mates, registered seed (KQK, KRK, KBBK, KBNK of 25) | 24, 25, 13, 0 against Classical's 25, 25, 25, 17: FAIL | 25, 25, 25, 17: pass | 25, 25, 25, 17: pass |
| Simple mates, fresh seed 20261219 | not run | 25, 25, 25, 14, equal to Classical | 25, 25, 25, 14, equal to Classical |
| KPK cases over UCI (15) | move and score assertions failed | 15 of 15 | 15 of 15 |
| KPK static check | won KPK at -36, promotion case below 900: FAIL | every won KPK above 0 (lowest 335), every promotion raises the score (at least +316), every won KPK (highest 921) below every queen ending (lowest 967) | the same (same evaluation) |
| Endgame assessment, 20 positions | wins kept 5 of 9 against Classical's 8: FAIL | wins 7 of 9, draws 8 of 9, first moves 18 of 18: pass | wins 8 of 9, draws 8 of 9, first moves 18 of 18: pass |
| Four threads, 50 searches | pass | 50 of 50, no error, illegal move or desync | 50 of 50, no error, illegal move or desync |
| Step 4, time to depth: Classical on the candidate against develop, median time ratio (fail above 1.05) | not run | not run | 0.9945, the same 4,393,349 nodes: pass |
| Step 4, network nodes per second against Classical's, same jar (at least 0.80) | not run | not run | 410,303 against 488,041, 0.841: pass |
| Step 4, start to the first `bestmove` of `go depth 1`, median of 10 (at most 300 ms more) | not run | not run | 333.0 against 243.5 ms, 89.5 more: pass |
| Step 4, peak working set at depth 13, one thread, Hash 64, median of 3 (at most 32 MB more) | not run (measured afterwards on `4320584e`: 288.3 against 171.8 MiB, 116.5 more) | not run | 280.3 against 170.1 MiB, 110.2 more: FAIL |

Candidate A's simple mates, KPK and endgame rows come from the jars `cand-E2-71dbf55e` and `candA-40da8fd2`, whose engine code is the same (both benches 3,770,100 nodes; `71dbf55e` is the same change before the packaging commits were placed under it). In the simple-mate rows, every one of the network's 100 games on each seed is move for move the same as Classical's, for A and for C.

## What was changed

### Endings scored by Classical on the network path (`73356778`, `40da8fd2`)

`NnueEvaluator.evaluate` returns Classical's evaluation in king and pawn against king and in every pawnless position where one side has only its king. Everywhere else it returns the network's score. One evaluator owns each position, so there is no blend. The accumulators are updated as before and simply not read in those positions. `networkScore` is the network's own output, which the oracle, the debug explanation, the golden tests and the parity check read, so parity still tests the network.

The set is closed under every move: a capture or a promotion from it stays in it. A search that starts inside these endings is therefore Classical's search, which is why the simple-mate games are identical. The first form of the change (`73356778`) covered only the endings that can force mate. Quiescence then reached the positions a capture leads to (a lone minor piece, two knights, bishops on one colour, bare kings), which the network still scored. The network path's KBNK games diverged from Classical's within the first moves (the first position's depth 9 already differed by 35 nodes), and KBNK finished 14 against 17, outside the rule. The closure in `40da8fd2` removed the difference.

The reasons are those of the investigations of 2026-12-18. The network's score has no gradient towards the mating edge in bare-king endings (it falls towards the edge in KQK and KBBK, and prefers the wrong corner in KBNK). An additive KPK bonus keeps the network's error. And the KPK promotion case is decided by the network's queen-ending score, which Classical's tested bound replaces.

### Razoring on the network path (`0e2e2750`, `ee0b7d7b`)

The razoring ablation (`2026-12-19-empyrean-1-razoring-ablation.md`) met its decision rule, fixed before the run, on the registered and on a disjoint set of mates. Under the plan's amendment, `0e2e2750` switched razoring off on the network path. That regressed the KBNK simple mates to 13 against Classical's 17 (8 against 14 on the fresh seed), because the search inside the covered endings was no longer Classical's. `ee0b7d7b` keeps razoring wherever `classicalOwns` holds, so razoring's margins, which were set on Classical's scores, apply where Classical scores the node. The check runs only on the network path and only after the other razoring conditions pass.

When `0e2e2750` was committed (22:03:52Z), the amendment's condition on the endgame assessment had been met by the first slice E candidate (7 of 9 wins), not yet by the closed one. The closed candidate's run finished at 22:18:36Z and passed with the same counts. The commit message says that its run was still going.

### Packaging (`5b8e6410`, `3178edd9`, `78ed9507`)

An explicit `EvalType=NNUE` never plays Classical in its place. A named `EvalFile` that cannot be loaded ends the engine with status 2 and a reason before any search, whatever `StrictNnue` says. This supersedes the fallback of PRD US-2 for explicit requests, and a dated note in `docs/NNUE_PRD.md` records it. The bundled-network profile fails the build when the network file is missing (`3178edd9`) and, after the independent review, when the file's SHA-256 is not Empyrean I's (`78ed9507`). `BundledNetworkTest` asserts that the build's expected hash equals the run-time constant. Checked: a random file of the network's size fails the build, an empty folder fails it, and the real network builds.

Two further gaps from the packaging work were closed after step 4. The command line's `--eval-type` is now read the way `setoption` reads `EvalType`, so `--eval-type nnue` is an NNUE request and fails closed like `NNUE` (it played Classical before; the new test failed on the old parsing and passes on the new). And `vex.networkDir` joins the properties `SearchSwitches` accepts, because Maven hands every `-D` property to the test JVMs, where the unknown `vex.` name had made a bundled build's own test run fail (1 failure and 320 errors in engine-core). The full build with `-Dvex.networkDir` set now passes. Neither change touches the search or the evaluation, and both benches keep their node counts.

## Score jumps on entering a covered ending

A capture that enters a covered ending changes which evaluator scores the position. For 13 material classes (2,000 random legal positions each, seed 20261219, the side ahead to move), every legal capture by the side ahead that enters a won covered ending and leaves its material safe was scored before (the network, uncovered) and after (Classical, covered), both from the side ahead. An inversion is a capture that the static scores make look worse than the position it leaves. Over 7,226 such captures there are 455 inversions with Classical's scores in the covered endings, against 2,186 with the network's own scores on develop for the same captures. Every class has fewer inversions, except three that have none either way (KQ against KQ, KR against KR, KR against KB). The largest remaining are in KQ against KP (123 of 919), KR against KP (169 of 585) and KBB against KP (85 of 319), with the worst gap 444 centipawns. These are static comparisons, not searches.

## Speed and memory

Step 4 ran on native Windows with the registered script (`run-step4.sh` with only the jar and the output folder changed), on the jar of `6c6ade41`, after a preflight at 9 percent mean CPU and 12,416 MiB free. Classical's time to depth equals develop's (ratio 0.9945, same nodes). The network path searches 4,511,289 nodes to depth 13 in 10,995 ms, against Classical's 4,393,349 in 9,002 ms, and starts 89.5 ms later because the network loads at the first `go`.

The memory rule fails as written. The figures below explain the failure and do not replace the rule:

- The failure is older than tonight's changes. The earlier production jar `4320584e`, whose network path searches as develop's, measures 288.3 against 171.8 MiB in the same script.
- At `go depth 1` the difference is about 24 MiB, so it grows with the search, not with the network's 394,828 bytes.
The following diagnostics ran in WSL, on OpenJDK 21.0.13 rather than the native host's Java, and bear on the cause without establishing it:

- Peak resident memory of the same depth 13 search (`/usr/bin/time -v`, medians of 3): Classical 250,184 KiB, the network with the vector module 306,792 KiB (55.3 MiB more), the network without it 258,032 KiB (7.7 MiB more). WSL reproduces about half of the native difference, and almost all of WSL's difference belongs to the vector path.
- Native Memory Tracking shows the same committed heap for both evaluators (199,229,440 bytes) and committed totals 5 MB apart. It measures committed, not resident, memory.
- GC logs: the vector network path ends with 111,252 KiB of heap in use against Classical's 81,941 KiB, after one extra young collection at 0.42 seconds. Over a 15-second search of about 7.5 million nodes neither path collects again. The scalar network path has no extra collection and ends with 85,777 KiB in use.
- A JFR allocation profile of the vector network search attributes an estimated 43.9 MB to 132 samples with a `jdk.incubator.vector` frame (the Java fallbacks of shuffles, lane conversions and lane-wise operations), all between 0.33 and 0.43 seconds after the first sample. JFR's weights are estimates, and 43.9 MB covers only part of the native difference.
- One confound is not separated: only the network runs send an `EvalType` change, which clears the transposition table.

The working hypothesis is that the vector code allocates while it runs before the JIT compiles it, and that the heap pages this touches stay resident. It fits the WSL measurements, but the native peak was not attributed and the scalar path's peak was not measured natively. Nothing was changed. Whether a launcher setting or an earlier warm-up lowers the peak, and whether the rule should measure warm-up, are questions for the owner.

The first capture of the times without the vector module lost its time lines (its `Select-String` pattern matched only the node counts). The six benches were rerun with an unanchored pattern, and `no-vector-times.txt` is the record: Classical 8,998 ms, the network 29,774 ms (medians of 3). These figures have no limit.

## The three short mates still missed on candidate C

Bounded single searches on candidate C (the registered harness's options, `go nodes 10000000`) with one search technique switched off through the existing `vex.off` switch:

| Position (Classical: depth, nodes) | C | null move off | reverse futility off | late move pruning off | futility off |
|---|---|---|---|---|---|
| mates-60, mate in 3 (5, 751) | missed (depth 19) | mate at depth 5, 772 nodes | mate at depth 5, 811 nodes | not run | not run |
| mates-438, mate in 3 (4, 10,554) | missed | missed | mate at depth 4, 11,953 nodes | missed | missed |
| src-3, mate in 2 (5, 16,190) | missed | mate at depth 8, 429,109 nodes | mate at depth 3, 638 nodes | missed | missed |

Reverse futility pruning is necessary for each of the three misses: with it switched off, each mate is found at Classical's depth or below. The switches do not show at which nodes it cuts or why the network's scores clear its margins where Classical's do not. That was not traced. The razoring trace of the short-mates investigation does not carry over to it. These are diagnostics on three positions chosen because they fail, and a mate suite rewards less pruning by construction. They do not show that switching reverse futility pruning off would be right for play, and nothing was changed.

mates-60 is also sensitive to the slice E handover. Searched with razoring off on develop's evaluation and on the slice E build (same switch), the two trees are identical through depth 13 (26,729 nodes) and part at depth 14 (45,545 against 45,342 nodes), the first iteration that reaches a Classical-scored ending. develop's scores then find the mate at depth 15 (372,226 nodes), while the slice E build, B and C still miss it at depth 19 or 20. The razoring ablation therefore had two short misses and C has three. The extra one comes from the handover changing this tree under the same pruning that hides the mate. B and the slice E build with the switch search the same tree node for node, which also confirms that `0e2e2750` switches razoring off exactly as the switch does.

## Causes established and hypotheses left open

Established, with the evidence above or in the investigation reports:

- The failed simple mates and the fifty-move draws came from the network's score in bare-king endings. With Classical scoring them the network path mates exactly as Classical does, on the registered seed and on a fresh one.
- The KPK incompatibility came from adding a bonus to the network's error. With Classical's exact table and bounded scores the registered KPK conditions hold.
- The KBNK divergence of the first slice E form came from network-scored positions reached by quiescence after a capture, and the KBNK regression of `0e2e2750` from switching razoring off inside Classical-scored endings.
- The "10,000,000-node" re-search of src-3 stops early because the node budget of `go nodes` counts every alphaBeta and quiescence entry, while the reported nodes do not (about 15 to 1 there). By time, the network without razoring finds its mate in 2 at depth 8.
- On candidate C, reverse futility pruning is necessary for each of the three remaining short misses: with it switched off, each mate is found at Classical's depth or below. Null move pruning is necessary for mates-60 as well. mates-60's loss relative to the razoring ablation comes from the slice E handover changing the tree from depth 14 on.
- The peak memory failure is older than tonight's changes: develop's network path measures 116.5 MiB above Classical in the same script.

Open:

- Where and why reverse futility pruning cuts the mating lines on the network path (mates-438 is a composed position with eight white bishops, scored +21 to +23 pawns by the network and about +38 by Classical). Whether it costs mates across a wider set, and what any change to it would cost in play, was not measured; a mate suite cannot answer the second question.
- The cause of the extra peak memory. The working hypothesis, vector code allocating before the JIT compiles it, fits the WSL diagnostics but leaves half of the native difference unattributed.
- The playing strength of A and of C. The network path of C searches about 20 percent more nodes to bench depth 13 than A.

## Independent review

One read-only review of `4320584e..ee0b7d7b` and of the records ran with Codex, from 22:14:56Z, in a fresh thread. Its three session records name the model `gpt-6.2-sol` with reasoning effort `medium`. Its findings and their disposition:

1. The tactical gate still fails on C: confirmed, reported above, no fix.
2. The razoring commit preceded the closed candidate's endgame result: correct, recorded above and in the plan's execution record.
3. The bundled build accepted any file named `empyrean-1.nnue`: fixed in `78ed9507`.
4. A game that enters a Classical-scored ending can still search differently, through tables kept from earlier searches: correct. The comments now claim identical search only for a search that starts inside the ending (`6c6ade41`).
5. Classical scores one side's same-coloured bishops against a bare king (a dead draw) as a win, and `Board.isInsufficientMaterial` misses that case; the network path now inherits it (+938 instead of the network's +311, both wrong). Not changed tonight, because the fix belongs in the draw rule that both evaluators share. Recorded under limits.
   Corrected on 2026-12-28: `Board.isInsufficientMaterial` now covers bishops on one square colour, however many and whoever owns them (see `dev-entries/misc.md`).
6. The golden-corpus generator still wrote `evaluate`: fixed in `cf9f9423`.
7. The harness's static-score check reads the network's own line even where the search uses Classical: correct. The eight registered roots in covered endings were checked against the registered Classical records, whose static score is the score the network path now uses there: the largest magnitude is 1,545, far from the mate range, so the registered result stands.

## What this does not show

- Playing strength of either candidate, and any external strength. The +312 Elo of the training experiment was measured on develop's search, not on A or C.
- Whether the remaining tactical misses matter in games.
- Pawnless endings that cannot be won (two knights, bishops on one colour) are scored by Classical's mop-up term as if won, on both paths.
- The fresh-seed simple mates and the random transition positions are independent of the registered positions, but the endgame assessment's 20 positions are the registered ones.
- The memory attribution ran in WSL on OpenJDK 21.0.13, not on the native host's Java, and JFR's allocation weights are estimates. The native measurements are the step 4 records.

## Data

`2026-12-19-empyrean-1-reliability-fixes-data/`:

- `records.zip`: the records of every run named in this report, under `simple/`, `kpk/`, `tactics/`, `endgame/`, `threads/`, `transitions/`, `parity/`, `builds/`, `step4/` (both bench summaries and runs, the gate's verdict, start-up and memory for the candidate and for `4320584e`, the times without the vector module) and `diagnostics/` (`mates/`: the switch searches and the mates-60 tree comparison with the script that ran them; `memory/`: the GC, Native Memory Tracking, JFR allocation and peak resident memory outputs).
- `summarize.py`: computes the numbers of this report from `records.zip` into `summary.json`.
- `transitions.py`, `EvalFens.java`: the score-jump measurement. `simple_fresh.py`: the registered simple-mates harness with another seed.
- `SHA256SUMS`.
