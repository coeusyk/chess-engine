# Horizon ablation (#412): preparation of the measurement

Phase 23, planning note. 2026-12-07. Reading and planning only: no search, benchmark, build or Windows host command was run for this note, and no production file was changed. Every figure below is marked as measured (with its source file) or estimated. Source line numbers refer to `Searcher.java` on develop 9302f37 unless another file is named.

The measurement is #412 under the Horizon tracker (#401): a fixed depth ablation of the pruning and reduction features of the search, on the 34 external-loss positions, with the 31 position bench at depth 13 for node counts. It is a measurement and changes no default.

## 1. Where things stand

- The Gradient king-safety replay (#408) has run and is closed. Its classification under the rule fixed in advance is mixed. The leading move moved to the Stockfish 19 move in one of five attack positions (lolli-m7) and a rook endgame control moved as well, so nothing was promoted and the queue order of the Gradient, Vertex and Horizon issues stays. #412 is therefore the next item in the Horizon order. Source: #408 comments and section 8 of `2026-12-06-v070-parameter-quality-assessment.md`.
- The evaluation half of #409 is merged (#417). The search half is deferred by #409's own comment until #412 chooses the group. #412 in turn says it needs its switches from the search half of #409. Sections 4 and 8 treat this cycle as the first blocker.
- The replay drivers are on develop, merged with #416 and #418: `x1_positions.py`, `x1_probe.py`, `x1_summarize.py` and `x1_report.py` in `2026-12-06-v070-parameter-quality-assessment-data/`, and `gradient_replay.py` in `2026-12-06-king-safety-sensitivity-replay-data/`. The raw X1 records are local only, at `tools/output/x1-2026-12-06/x1-results.jsonl` (978,780 bytes, SHA-256 `25a419eebdd4b0ae59d454c1281b2b382d794cb104ee26487dc2602f0fd9533b`, which matches the manifest; read for this note).
- Three statements in #412 and #401 do not match the source or the records:
  - #412 says reverse futility pruning (RFP) and late move pruning (LMP) have no switch. Both have one: `-Dvex.rfp=off` (line 63) and `-Dvex.lmp=off` (line 71), read once at class load, present in the v0.7.0 tag as well. They are reachable from the jar today. They fail open: any value other than `off` means on, so a mistyped value runs the production search.
  - #412 and #401 say the exact-zero scores occur in 8 of the 34 positions. The records give 16 of 358 finished iterations at depth 10 or more, in 7 positions (lolli-m9, lolli-m10, sf4_attack-m12, m21, m22, sf4_rook-m43, c22k_g3-m32), recomputed from `x1-results.jsonl`. This agrees with the assessment and not with the issue text.
  - The X1 manifest says determinism was checked on one position. The records allow a wider check: for the 32 positions with a complete depth 16 and a depth 20 record, every iteration the two separate processes share has the same node count (measured, 32 of 32). A fixed depth, one thread search from an empty table is deterministic on this host and the record supports that for all 32.

## 2. Feature inventory of the current `Searcher`

Develop differs from v0.7.0 in five main files (`EvalParams`, `Board`, `MoveOrderer`, `Searcher`, `UciApplication`; `git diff --stat`). For the search these are #419 (the sole move capture no longer reads a stale ordering score, `MoveOrderer`), #420 (pruning decided before the move is made) and #421 (clock polling, timed path only). The 31 position fixed depth signature of the combined tree equals the v0.7.0 signature (measured, `2026-12-07-flux-baseline-and-candidates-data/MANIFEST.md`). That does not show that the 34 X1 positions are unchanged, because the #419 commit message itself reports one mate found before and not after. Section 5 therefore re-runs the production arm on the build under test.

The table lists every pruning, reduction and extension feature in `alphaBeta` and `quiescence`. "Switch today" says what exists in source, and "reach" says whether the jar can use it.

| # | Feature | Where | Constants (value, line) | Switch today | Missing |
|---|---|---|---|---|---|
| 1 | Transposition table cutoff | 1271-1285, `applyTtBound` 2138 | none of its own; fifty-move guard uses `MAX_CHECK_EXTENSIONS` (2134) | none | out of scope, it is the substrate of every arm |
| 2 | Reverse futility pruning | 1324-1328, 1726-1768 | `RFP_MAX_DEPTH` 6 (58), `RFP_MARGIN` 80 (59), improving discount `depth - 1` (1745), improving only at ply > 2 (1325) | `-Dvex.rfp=off` (63, field 191, setter 352). Also gated by the bundle flag of row 3 (1728). Reach: jar. | fail-closed value check |
| 3 | Razoring | 1330-1343, 1775-1792 | `RAZOR_MARGIN_DEPTH_1` 300, `_2` 600 (54, 55), depth <= 2 (1785) | only the bundle `futilityRazoringEnabled` (183, constructor 296-310, test 1777). Reach: none (package-private). | stand-alone switch |
| 4 | Futility pruning | 1469-1486, 1794-1814, 1856-1862 | `FUTILITY_MARGIN_DEPTH_1` 150, `_2` 300 (52, 53), depth 1 and 2 | same bundle (1804) | stand-alone switch |
| 5 | Null move pruning | 1345-1373, 1703-1716 | `NULL_MOVE_DEPTH_THRESHOLD` 4 (48), R = 3 above depth 6 else 2 (literal, 1347), depth gate `depth - 2 - 1 > 0` (literal, 1706) | constructor flag `nullMovePruningEnabled` (181, 306). Reach: none. | jar-reachable switch |
| 6 | Late move pruning | 1458-1467, 1823-1833 | `LMP_MAX_DEPTH` 3 (69), counts `{{0,2,3,5},{0,5,7,11}}` (70) | `-Dvex.lmp=off` (71, field 192, setter 356). Reach: jar. | fail-closed value check |
| 7 | Losing capture pruning (SEE, depth <= 2) | 1437-1456, 1835-1850 | depth <= 2 (literal, 1846) | only `seeEnabled` (186, setter 344), which also disables rows 12 and 19 and needs `moveOrderingEnabled` (1437) | stand-alone switch |
| 8 | Late move reductions | 1511-1573, 1872-1889, 1972-1987 | `LMR_LOG_DIVISOR` 1.7 (102), depth >= 3 and moveIndex >= 4 (literals, 1882-1883), +1 when not improving (literal, 1515), floor of depth 1 (1516) | constructor flag `lmrEnabled` (182, 307). Reach: none. | jar-reachable switch |
| 9 | Singular extension (verification search and the extra ply) | 1391-1417, 1501-1507, 1891-1970 | `SINGULAR_DEPTH_THRESHOLD` 8 (73), `SINGULAR_MARGIN_PER_PLY` 8 (74), `SINGULAR_EXTENSION_MARGIN` -10 (78), TT depth >= depth - 3 (literal, 1907), reduced depth `depth / 2` (literal, 1933) | none (`singularExtensionsEnabled` is `final true`, 185) | a switch |
| 10 | Check extension | 1249-1253, 2029-2034 | `MAX_CHECK_EXTENSIONS` 16 (72), budget `min(16, depth / 2)` (literal, 2033) | constructor flag `checkExtensionsEnabled` (184, 309). Reach: none. | jar-reachable switch |
| 11 | Mating threat leaf extension | 1255-1267 | trigger `alpha >= MATE_SCORE - MAX_PLY` (1260) | none | not an arm: it acts only in mate range |
| 12 | Pawn push to the seventh extension | 1496-1499, 2040-2080 | rank test | coupled to `seeEnabled` (2079) | not an arm |
| 13 | Quiet history reward and malus | 1659-1668, `QuietHistory.java` 28-31, 63-75 | `MAX` 16384, `BONUS_PER_DEPTH` 170, `BONUS_OFFSET` 87, `BONUS_CAP` 1500, malus equal to the bonus, `MAX_QUIETS_TRACKED` 64 (51), `SIDE_AWARE` false (40) | only `moveOrderingEnabled`, which also removes killers and all ordering | a switch |
| 14 | Killer moves | 1660, 2534 | two slots, ordering scores 900,000 and 800,000 (`MoveOrderer.java` 15, 16) | `moveOrderingEnabled` only | not an arm |
| 15 | Correction history | 1306-1311, 1689-1697 | size 4096, grain 256, max 32 x 256 (93-95), update weight `min(256, depth * 16)` (literal, 1693) | none | a switch |
| 16 | Aspiration windows | 687-688, 939-990 | `ASPIRATION_INITIAL_DELTA_CP` 25 (47), from depth 4 (literal, 687), widening `delta << failures` (986) | constructor flag `aspirationWindowsEnabled` (180, 305). Reach: none. | jar-reachable switch |
| 17 | Use of a partial root result | 766 | none | `-Dvex.partialroot=off` (188-190) | not an arm: a completed fixed depth search does not reach it |
| 18 | Quiescence delta pruning (per move and big delta) | 2240-2257, 2282-2288, 2344-2350 | `DELTA_MARGIN` 200 (106), `DELTA_PIECE_VALUES` (107), `DELTA_MIN_PIECE_COUNT` 6 (109) | none | a switch |
| 19 | Quiescence SEE filter | 2266-2275, 2315-2324 | none | shared `seeEnabled` | stand-alone switch |
| 20 | Quiescence depth caps | 2192, 2375 | `MAX_Q_DEPTH` 6 (112), `MAX_Q_CHECK_EXTENSION` 3 (116) | none | not an arm: structural |

Counts. There are 20 features. Six are not arms (rows 1, 11, 12, 14, 17, 20). The remaining 14 are candidate arms, split as follows.

- Core arms, nine: `nmp` (5), `rfp` (2), `razoring` (3), `futility` (4), `lmp` (6), `lmr` (8), `see_prune` (7), `singular` (9), `check_ext` (10). This matches "around nine features" in #412.
- Supplementary arms, five: `aspiration` (16), `corr_hist` (15), `quiet_hist` (13, reward and malus together), `q_delta` (18), `q_see` (19). They change ordering, the evaluation input or the window and are run only if the owner asks for them after the core result.

Switch status of the 14. Two are usable from the jar today (`rfp`, `lmp`). Four exist only as package-private constructor flags that the jar cannot reach (`nmp`, `lmr`, `check_ext`, `aspiration`). Five are bundled or coupled and cannot be switched one at a time (`razoring` and `futility` through one flag that also gates RFP, `see_prune` and `q_see` through `seeEnabled`, `quiet_hist` through `moveOrderingEnabled`). Three have nothing (`singular`, `corr_hist`, `q_delta`). Of the nine core arms, 2 have a usable switch, 3 have a constructor flag, 3 are bundled and 1 has none, so 7 of 9 need work.

The jar creates `new Searcher()` and calls only public setters (`UciApplication.java` 1130-1140, `BenchRunner.java` 262), so package-private constructor flags are not a route to any ablation run.

### Interactions that make a single feature ablation ambiguous

- **One flag, three features.** `futilityRazoringEnabled` gates RFP (1728), razoring (1777) and futility (1804). Turning the existing flag off is a three-feature arm.
- **RFP and null move.** RFP cuts when `staticEval - 80 * depth >= beta`, which is stricter than the null move test `staticEval >= beta`. At depths 4 to 6 a node that RFP no longer cuts is offered to null move, so the RFP arm is partly masked there. At depths 1 to 3 null move is not available (threshold 4).
- **Razoring and futility share a condition.** Their margins are 300 and 600 against 150 and 300, so whenever the razoring condition holds the futility condition holds too. A node where razoring runs quiescence and fails to return at or below alpha then continues, and futility skips every non-checking quiet move. Switching razoring off changes only the nodes whose quiescence verdict was at or below alpha. Futility does not exempt killers or the table move, LMP does.
- **LMP and futility share the loop.** The order inside the move loop is losing capture pruning, then LMP, then futility (1443-1486). A move that LMP skips never reaches futility. With LMP off, the same moves at depth 1 and 2 are skipped by futility whenever its condition holds, so the LMP arm is partly masked at those depths. LMP also reaches depth 3, which futility does not.
- **Pruned moves still count.** Each prune does `moveIndex++` before `continue` (1454, 1464, 1484), and `quietsSeen` counts skipped quiets (1459). Switching a prune off therefore also changes which later moves meet LMR's `moveIndex >= 4` and the reduction table index (`moveIndex + 1`, 1514).
- **Pre-move pruning (#420).** The three prunes now decide before `makeMove`, asking `board.givesCheck` only when they would fire. The decisions are the same as before by construction (`GivesCheckDifferentialTest`), so node ratios are unaffected. The time cost of having a prune switched off is larger than it was before #420, because a pruned move used to pay for make, evaluator update, check test and both undos. Time ratios measured on v0.7.0 do not carry over to a build with #420.
- **One extension budget.** Check extension (1249), mating threat (1260), pawn push (1496) and singular (1501) all draw on `maxExtensions = min(16, depth / 2)` per iteration (2033). Switching one off frees budget for the others, so the `check_ext` and `singular` arms include a second order effect.
- **Correction history feeds everything that reads `staticEval`.** The corrected value (1311) is used by RFP, razoring, futility, the null move gate, `improving` (1315), LMP counts and the LMR reduction. `corr_hist` is a cross-cutting arm, not a pruning arm.
- **Coupled switches in source.** `seeEnabled` also decides the pawn push extension (2079) and both quiescence SEE filters (2270, 2319). `moveOrderingEnabled` removes killers, history and malus updates (1659, 1668) and the losing capture test (1437).
- **Singular extension needs the table.** Its verification search calls `alphaBeta` with `inSingularitySearch = true`, which switches RFP off for the first level replies and skips the correction history update (1691). Its nodes also fill the table, so the arm changes table contents and not only the tree.
- **Table pressure.** Arms with larger trees raise the fill of the 64 MB table and change replacement. The `hashfull` value is printed in every info line (`UciApplication.java` 1405) and the X1 driver drops it; it should be kept.
- **Aspiration** changes nodes and can change the leader through re-search behavior while a fixed depth search still completes the same depth.

### Literals that have no name yet

#409 cannot expose these as constants until they are named, which is work for the later group run and not for #412: null move reduction 2 / 3 and `depth > 6` (1347), the null move depth gate (1706), LMR `depth >= 3`, `moveIndex >= 4` and the non-improving +1 (1882, 1883, 1515), singular TT depth `depth - 3` (1907) and reduced depth `depth / 2` (1933), correction history weight `depth * 16` (1693), aspiration `depth >= 4` (687) and widening shift (986), losing capture pruning `depth <= 2` (1846), razoring `depth <= 2` (1785), futility depths 1 and 2 (1858 to 1861), the check extension budget `depth / 2` (2033).

## 3. What "nodes" means in this measurement

The UCI `nodes` figure is the cumulative sum of `nodesVisited` (lines 694 and 1375). That counter increments after the table cutoff and after the RFP, razoring and null move exits, just before move generation. It excludes quiescence nodes and every call that leaves through one of those exits (`2026-12-04-throughput-after-rfp-and-history.md`). The size of the effect is measured there: with `-Dvex.rfp=off` the counted nodes at bench depth 13 went from 5,001,063 to 21,691,387 (4.34 times, develop 7b6cb75, WSL2) while the number of evaluated nodes went only from 20,234,639 to 24,352,962.

A pruning arm therefore looks partly like an accounting change in the UCI node figure. The measurement uses three quantities and states which can show what:

- **UCI nodes (main search nodes) and iteration time** on the 34 positions at depth 16 and 20. These are the only quantities the UCI path prints. Time per iteration is the quantity that matters for cost and for the 180 s cap.
- **Counted nodes, quiescence nodes and evaluated nodes** from `--bench 13` on the 31 positions, which prints the evaluated total as `PV evals` plus `Cut evals` (BenchRunner, as used by the throughput note). They separate real tree growth from moved work.
- The 34 position run cannot show evaluated or quiescence counts. It can show leading moves and scores, and it can show how the main search tree and time grow.

## 4. Switch specification for #412

### What is needed and where it is tracked

#412 needs on/off feature switches. #409's search half is about UCI spin options for tuned constants with hard bounds, and it is waiting for the ranking that #412 produces. The two are different things and the cycle breaks if they are separated: the feature switches are a small change that #412 needs now, and the spin options stay with #409 after the ranking and can extend the same holder. The performance gate document has a rule that applies here: "a switch that exists only to make an old number comparable is code in the engine for a measurement" (`docs/engineering/performance-regression-gates.md`). That points to carrying the switches as a measurement patch and not as a merged production feature.

Two ways to carry them are proposed for the owner to choose:

- **Merge into develop** as part of #409. It needs the native paired time to depth gate (#409 criterion 5, a Windows window) because the guards sit in `alphaBeta`.
- **Unmerged research branch.** The patch is committed in the evidence pull request with the hash of the built jar, in the way `b2a-a8d1437.patch` is kept in the Flux data. No native gate is needed, because the ablation reads nodes, moves and scores, and reads time only as a ratio inside one session.

The second is the proposal. It keeps #412 independent of the gate window and follows the rule above.

### Specification

- **Property.** One JVM property, `vex.off`, a comma separated list of feature keys. Absent or empty means production. Keys: `nmp`, `rfp`, `razoring`, `futility`, `lmp`, `lmr`, `see_prune`, `singular`, `check_ext`, `aspiration`, `corr_hist`, `quiet_hist`, `q_delta`, `q_see`. The default is production for every key. The property is the same mechanism as the existing `vex.rfp`, `vex.lmp` and `vex.partialroot`, so it reaches both `--bench` and the UCI path and needs no UCI option, which keeps the `uci` reply unchanged. The two reasons for a property over UCI options are that a UCI `setoption` for an unknown name is silently ignored by design (`UciApplication.java` 689), and that the bench path has no `setoption`.
- **Fail closed.**
  - An unknown key, an empty element or a repeated key stops startup with an error naming the key.
  - Any other `vex.` property name that is not on the allowlist stops startup naming the property. The allowlist is the six existing ones (`vex.rfp`, `vex.lmp`, `vex.partialroot`, `vex.smp.diagnostics`, `vex.time.diagnostics`, `vex.test.drainDelayMs`) plus `vex.off`. The six come from the `getProperty`, `getBoolean` and `getLong` calls in the Java sources. A search of `tools/` (scripts, harnesses, JSON variant files) and of the test sources found only the same names in use, plus a placeholder `-Dvex.x=y` in a usage string of `tools/time_diag_measure.py`. Without it a mistyped name such as `-Dvex.of=lmr` is ignored and the run plays as production.
  - `vex.rfp`, `vex.lmp` and `vex.partialroot` accept only `on` or `off`. Today any other value means on.
- **Echo.** When the list is non-empty the engine prints one line, `info string search switches off: <keys in fixed order>`, in reply to `uci` and as the first line of `--bench`. With the default nothing is printed, so default output stays byte identical. The driver compares the echo with the keys it requested and refuses to search on a mismatch.
- **Shape in source.** A new final class `SearchSwitches` in the `core.search` package parses the property once and answers `off(key)`. `Searcher` reads through it. The existing constructor flags are ANDed with it, `rfp`, `lmp` and `aspiration` keep their present fields, and the new guards are instance booleans with package-private setters (the pattern of `setReverseFutilityEnabledForTesting`), which lets a test toggle a feature without a new JVM. Required changes:
  - `razoring` and `futility` get their own booleans. The bundle flag stays and is ANDed, so constructor callers see no change.
  - `see_prune` gets a boolean separate from `seeEnabled` (1437).
  - `singular` stops being `final true` (185).
  - `corr_hist` guards both the read (1311) and the update (1689-1697).
  - `quiet_hist` guards the reward and malus calls (1661-1664) and leaves killers alone.
  - `q_delta` guards `deltaPruningAllowed` (2242).
  - `q_see` guards the two filters (2270, 2319) separately from `seeEnabled`.
  - `check_ext`, `nmp`, `lmr` and `aspiration` AND into their existing flags.
  
  Files touched: `Searcher.java`, the new `SearchSwitches.java`, the two entry points that must stop on a startup error (`UciApplication`, `BenchMain` or `BenchRunner`), and one test class. `StaticExchangeEvaluator` and the transposition table are not touched. The `q_see` guards sit inside lines 2261-2336, the region the lazy quiescence SEE candidate (B3) was planned to edit, so a textual conflict with that work is possible.
- **How it is shown that production is unchanged.**
  1. `--bench 13` with no property reports 4,466,430 nodes (measured on v0.7.0 and on the combined develop tree in every round, `2026-12-07-flux-baseline-and-candidates-data/`).
  2. The per position signature of the 31 positions (index, depth, move, score, nodes, qnodes, tt_hits, pv, without elapsed time) is byte identical to `sig-v070.tsv`, SHA-256 `16e3b7f5173242b6380eb0fb71468c12beb870aeff634aee34ce41e3ba3ffe36`. It is produced the way `flux.ps1 -Mode signature` does, with `tools/ReleaseComparisonHarness.java` on the 31 FEN list of the bench (the list file the flux script reads as `corpus.txt` is not in the data folder and is rebuilt from `BenchRunner`).
  3. The `uci` reply of the patched jar with no property is byte identical to that of an unpatched jar built from the same develop commit.
  4. The 34 position default arm of the patched jar equals the `develop` arm (the unpatched develop jar, a stage 1 arm in section 5) on every iteration (nodes, score, first move). Differences against the v0.7.0 records are allowed only where #419 explains them, and each one is checked by replaying the position on the unpatched develop jar.
  5. If the patch is merged, the native paired gate (`tools/native-bench-pairs.ps1`, `tools/bench_gate.py`, fail above 1.05, warning above 1.03) applies.
- **How it is shown that each switch does what it names.** One test per key: at a position and depth chosen for that key, with the key off, `nodesVisited` differs from the default (a dead switch fails), and the matching counter reads zero where one exists (`lmpSkips`, `futilitySkips`, `nullMoveCutoffs`, `lmrApplications`, `singularExtensionsApplied`, `checkExtensionsApplied`, `deltaPruningSkips`). Singular needs depth 8 and a table hit, so its position and depth cannot be chosen from this reading and are left to the implementer. The run itself adds a check: an arm whose node counts equal the production arm on all positions at depth 12 or more is marked dead and not used.

### Zero code stage

Without any patch the pinned v0.7.0 jar already supports `rfp` and `lmp` through `-Dvex.rfp=off` and `-Dvex.lmp=off`. These fail open, so the driver must check that the arm changed node counts on most positions before the arm is read. The placebo arms of section 5 are deliberately not part of stage 0: the v0.7.0 jar accepted a mistyped override key and a missing override file without a message (#408 application check), so a placebo on that jar could silently run as production, give P = 0 and make the placebo gate as lenient as possible.

## 5. Run protocol

### Inputs

- **Positions.** The 34 positions of `2026-12-06-v070-parameter-quality-assessment-data/x1/x1-positions.tsv` (11,052 bytes, SHA-256 `f82a6522c6222e6bc72b9aa51f98c15a1bf1c17944621ed1f16c3c92809c313e`), each with its full move history from the start position. Groups: 5 lolli, 18 sf4_attack, 6 sf4_rook, 5 c22k_g3 (measured, counted from the file). Hashes were recomputed for this note and match the manifest.
- **Reference moves.** `x1/x1-summary.json` (182,630 bytes, SHA-256 `36729d51354b9e95b03f048da57a6e5f4e03b7922ffef7739ca5b7e112a7d6e0`), field `sf.best` per position id: the pinned Stockfish 19, depth 24, one thread, 64 MB. All 34 searches completed. No reference search is run again.
- **Subsets used in reporting.** The 12 positions where Stockfish 19 scores the played move at least 50 cp below its best (lolli-m5, m7, m9, sf4_attack-m11, m12, m14, m22, m24, sf4_rook-m39, m40, m41, c22k_g3-m26; recomputed from the summary) and the 7 positions where the two engines hold opposite views at a finished depth (lolli-m7, m9, sf4_attack-m11, m12, m14, sf4_rook-m40, m41; assessment section 8, point 5).
- **Engine settings of every search.** One thread, Hash 64, `EvalType Classical`, `OwnBook false`, `SyzygyOnline false`, `go depth N`, a fresh process per search, `ucinewgame` then `position startpos moves <history>`, a 180 s cap enforced with `stop`. These are the settings `x1_probe.py` sends. A search that hits the cap is incomplete, its requested depth is not evidence, and the last iteration line is dropped because the engine prints an aborted iteration like a finished one (`finished()` in `x1_summarize.py`).

### Arms and order

| Stage | Build | Arms | What it needs |
|---|---|---|---|
| 0 | pinned v0.7.0 jar, no code | `base` (re-run of X1), `rfp` and `lmp` through `-Dvex.rfp=off` and `-Dvex.lmp=off` | a driver change, a window |
| 1 | patched jar | `develop` (the unpatched develop jar, the control of equivalence check 4), `base` (patched, no property), `nmp`, `razoring`, `futility`, `lmr`, `see_prune`, `singular`, `check_ext`, and `rfp`, `lmp` again, plus the placebo arms `tempo-` and `tempo+` | the patch, a window |
| 2 | patched jar | `--bench 13` for every arm of stage 1 | a window |
| 3 | patched jar | depth 20, only for arms that qualify (section 7), on the 18 positions with a complete production depth 20 search | stage 1 result |
| 4 (optional) | patched jar | `aspiration`, `corr_hist`, `quiet_hist`, `q_delta`, `q_see` | owner request |

Placebo arms are required for the decision rules. A one centipawn change of `TEMPO` (production 17, `EvalParams.java` 91) perturbs the tree slightly without touching any pruning logic. Two arms, `TEMPO=16` and `TEMPO=18`, give a base rate of leader changes caused by nothing but tree noise. In the Gradient replay the leaders were 8 to 79 cp apart and two of four leader changes were not confirmed by the 5 line searches, so without a base rate a count such as "feature X changed 4 leaders" cannot be read. The placebo arms run on the stage 1 patched jar, which contains #417 and so rejects an unknown key or a missing file, and which is the build the feature arms are compared on. They are also subject to the dead arm check: a `TEMPO` change shifts every static score, so an arm whose scores equal production on most positions is dead and is not used. A Hash change would be a possible alternative, but it is an estimate that trees of this size rarely fill 32 MB or 128 MB and may often reproduce the production tree, so it was not chosen. The rook endgame positions are not controls here, as they were in #408: search features legitimately act in endgames.

Within an arm the positions run in ascending order of their production depth 16 time (known from X1), so the cheap positions are done first and a cost stop (section 6) wastes little.

### The two positions that hit the cap

At depth 16 the production search of sf4_attack-m22 and c22k_g3-m37 hit the 180 s cap in X1 (measured). They give no node ratio, and an arm search of them is of use only if it finishes. Proposed pre-registered rule: they run in the production arm of stage 1 to confirm the cap behavior on the new build and are recorded as "production incomplete" in every other arm without a search. This leaves 32 positions per arm and saves 360 s per arm (measured pair of caps). It departs from "the same 34 positions" in #412 and needs the owner's agreement; the alternative costs 361 s per arm more.

### Recorded per search

- Per iteration: depth, seldepth, score kind and value, UCI nodes (cumulative), `time` in ms, `hashfull`, and the first 10 moves of the PV (`x1_probe.py` keeps all of these except `hashfull`).
- Per arm and position, from those records: node ratio and time ratio against the production arm at the final iteration (both searches complete), per ply growth from the same run (`(nodes at depth 16 / nodes at depth 12)^(1/4)`, free from the iteration records, because iterations are cumulative and deterministic; at depth 20 the growth from 16 to 20), the leading move at every iteration from 10, the score of the leader, the number of leader changes across iterations 10 to 16, and the number of exact zero iterations at depth 10 or more.
- Per arm and position, against the reference: whether the leader at the final iteration equals `sf.best`. Classes: toward (arm leader equals the reference, production leader does not), away (production leader equals it, arm leader does not), lateral (the leader changed and neither equals it), none (leader unchanged). Scores are never compared across engines.
- Incomplete searches are marked. For a position where the arm or production is incomplete, the comparison uses the deepest depth both finished (valid because iterations share a prefix), is used only from depth 12, and is labelled with that depth. It is never counted as depth 16 evidence.
- Bench stage: per arm and per position `nodes`, `qnodes` and the evaluated total, and the total time (diagnostic only).

### Changes the existing drivers need

`x1_probe.py` (446 lines) is the base. `gradient_replay.py` already imports it as a library (`start()` builds the argv, `check_pin()` checks the jar), which is the reuse pattern to follow. A new driver `ablation_probe.py` next to it should do the following.

1. **Jar identity.** `x1_probe.py` refuses any jar whose SHA-256 is not the v0.7.0 pin (lines 297-302). Stage 1 uses a patched jar, so the driver must read a per run manifest with the jar's SHA-256 and the commit, record both in the run record, and still check the pin for stage 0.
2. **Arm definition.** An arm is a name, a list of `-D` flags inserted before `-jar` (the argv is built at line 333) and an optional override file passed as `--param-overrides` (as in `gradient_replay.py` `start()`). Record keys become `<id>|<arm>|depth <d>`.
3. **Fail closed handshake.** `handshake()` sends only options the engine lists and silently skips others (lines 152-155), and `Uci` discards stderr (line 108), so a startup error that names a key is lost. The driver must capture stderr, treat an early exit as a failure, parse the `info string search switches off:` echo from the `uci` reply and compare it with the request, and refuse to continue on any mismatch. For stage 0 properties, which have no echo, it applies the dead switch check of section 4.
4. **Drop what the ablation does not need.** The Stockfish stages, the played move and Vex-choice searches and the static breakdown stage (lines 380-437) are not used. Reference moves come from `x1-summary.json`, as #408 did.
5. **Keep `hashfull`.** Add it to the iteration record (line 230).
6. **Per arm stop rules** replace the single first position rule (lines 404-406): the skip when a lower depth was incomplete (371-378) applies per arm, and the cost stop of section 6 is new.
7. **Host gates.** `host_memory_and_cpu`, `cutechess_running` and `engine_images_running` call `powershell.exe` and `tasklist.exe` (lines 53-85). A native run needs no change. A run on qualified WSL2 needs a Linux path for those gates. The choice of host is open (section 8).
8. **Summarizer.** A new `ablation_summarize.py` reuses `finished()`, `last_finished()`, `cp()` and `load()` from `x1_summarize.py` and adds the common depth comparison, the ratios and growth, the leader classes, the placebo counts, the zero iteration counts and the tier assignment of section 7. It writes one JSON file and one Markdown table. `x1_report.py` (the #397 issue artifacts) is not reused.
9. **Determinism check.** A stage 0 `base` re-run on the v0.7.0 jar is compared iteration by iteration with the X1 records. Any difference stops the run until explained.

## 6. Run time estimate

Measured from `x1-results.jsonl` (v0.7.0, native Windows driven from WSL, 34 positions, the Vex depth records only):

| Quantity | Value |
|---|---|
| Depth 16, complete searches | 32, total 331.6 s, median 3.7 s, maximum 46.2 s |
| Depth 16, hit the cap | 2 (sf4_attack-m22, c22k_g3-m37), 180 s each |
| Depth 14, cumulative iteration time over the 32 | 88.6 s (from the depth 16 records) |
| Depth 12, cumulative over the 32 | 28.5 s |
| Depth 20, complete searches | 18, total 526.1 s, median 21.4 s, maximum 71.1 s |
| Depth 20, hit the cap | 14 (2 further depth 20 searches skipped) |
| Launch overhead per search | about 0.56 s, derived as (559.8 s + 7,022.5 s of run elapsed time, minus 7,454.6 s of search wall time) over 229 launches |
| Bench, 31 positions, depth 13 | 14.6 s median native (baseline-runs.json), 4,466,430 nodes |

Measured earlier effects of switching a feature off, from existing notes: RFP off gave 4.34 times the counted nodes at bench depth 13 (21,691,387 against 5,001,063, develop 7b6cb75, before LMP and #420), and LMP added 28.3 percent of native time at that depth (ratio 0.717 with it on, 5,001,063 to 4,269,228 nodes). No measurement of null move off or LMR off was found. Pruning savings compound per ply, so the multiplier at depth 16 is expected to be larger than at depth 13. These are not predictions for the arms.

Estimated arm cost at depth 16 on the 32 positions, by applying one uniform time multiplier to the measured per position times, capping each search at 180 s and adding 0.56 s of overhead (the multipliers are assumptions, the per position times are measured):

| Multiplier on production time | One arm | Searches at the cap |
|---|---|---|
| 1 | 351 s (5.9 min) | 0 |
| 2 | 682 s (11.4 min) | 0 |
| 4 | 1,341 s (22.3 min) | 1 |
| 8 | 2,048 s (34.1 min) | 6 |
| 16 | 2,833 s (47.2 min) | 8 |

The nine core arms plus one production sweep, at production cost, are 10 sweeps of 351 s, 0.97 h. That is the "roughly an hour" of #412, and it holds only if no arm is more expensive than production. The protocol of section 5 has more sweeps than that. Counting stage 0 and stage 1 together there are 5 sweeps that should cost about what production costs (the v0.7.0 `base`, the unpatched `develop` control, the patched `base` and the two placebo arms) and 11 ablation arms (the nine core arms plus the stage 0 runs of `rfp` and `lmp`). All estimated, 32 positions:

- If every ablation arm costs what production costs, 16 sweeps at 351 s are about 1.6 h.
- If every ablation arm costs twice production: about 2.6 h. If four times: about 4.6 h.
- A mixed case with assumed multipliers (null move 3, RFP 5, LMR 4, razoring 1.2, futility 1.3, LMP 1.2, losing capture pruning 1.3, singular 1, check extension 1, with `rfp` and `lmp` counted in both stages): about 2.8 h.
- Ceiling, if every search hit the cap: 16 arms x 32 positions x 180 s is 25.6 h. It is not expected.
- Running the two capped positions in every arm adds 361 s per arm, about 96 minutes over 16 arms.
- `--bench 13` per jar and arm: about 15 s at production cost and about 60 s for an RFP size effect, plus JVM start; thirteen runs are under 20 minutes.
- Depth 20 on the 18 positions, per arm: 537 s at 1x, 1,063 s at 2x, 1,813 s at 4x (6 searches at the cap), estimated from the measured 526.1 s. Four qualifying arms plus the production arm are about 0.7 to 2.2 h.
- The times above are v0.7.0 times. The combined develop tree measured 0.941 of v0.7.0 on the bench (`2026-12-07-flux-baseline-and-candidates-data/MANIFEST.md`), so the production sweep is likely a little shorter. A WSL2 host is about 18 percent slower in NPS by the project record, which affects only time and the cap.

Cost stop, proposed for pre-registration: positions run in ascending production time, and an arm stops after 4 searches have hit the cap (at most 12 minutes wasted). The positions not run are recorded as "cost stop". The arm is then re-run at depth 14 on all 32 positions (production cost 88.6 s of search measured, about 107 s with overhead) and its ratios are reported as depth 14 figures, labelled as such.

## 7. Decision rules, fixed before any search

These are screening rules. Thirty two positions from lost games give no interval, so the thresholds are stated and not derived, and any change to them is to be recorded before the first search.

**Definitions.** A position is included for a feature when production and the arm both completed depth 16. Ratios are arm over production, at the final iteration. The cost measure is the UCI main search node count, because a fresh JVM per search compresses time ratios: the production searches have a median of 3.7 s and a minimum of 0.69 s (measured), each includes JIT warm-up, and a tree twice as large on the cheaper half will not show twice the time. A feature's cost summary is the geometric mean of the node ratios over the included positions, with the minimum, the maximum and the count of positions with a ratio above 1. Time ratios are reported as a diagnostic and in a second column restricted to positions whose production depth 16 time is at least 5 s (14 of the 32, measured). The bench stage adds a cross-check that separates tree growth from moved work (section 3): the ratio of the evaluated total (`PV evals` plus `Cut evals`) at depth 13 against production. Growth is the median per ply growth over the included positions, compared with the production median (measured in X1: 1.82 for depth 12 to 16 over 32 positions, 1.89 for 16 to 20 over 18). A decision change is a leader that differs from production at the common depth.

**Placebo gate.** Let P be the larger of the leader change counts of the `TEMPO=16` and `TEMPO=18` arms over the 32 positions. If P is 8 or more (a quarter of the positions), leaders are too fragile to read and no decision tier below is applied. The cost ranking still is.

**Tiers.**

- Tier C (cost relevant): geometric mean node ratio of at least 1.25 with a node ratio above 1 on at least 75 percent of the included positions, and a bench evaluated total ratio of at least 1.10. The second condition keeps an arm that only moves work between counted and uncounted exits out of the tier. The feature is doing work that shapes the tree.
- Tier D (decision relevant): at least 2 toward positions that are not also toward positions of a placebo arm (same position, same move), and more toward than away positions.
- Active: leader changes above P + 3 with no net toward. The feature affects decisions on these positions and not in the direction of the reference. It is reported and is not a tier.

**Ranking.** Two lists are reported separately: by geometric mean node ratio (ties within 0.05 broken by the restricted time ratio) and by toward minus away. The list for the group run orders Tier D features first (by toward minus away), then Tier C (by node ratio), then the rest. For each feature in the list the table gives the constants of section 2 with their line numbers and their origin and evidence tier from section 2.2 of the assessment. The later group takes constants from features in list order up to about 12, and leaves out ordering scores.

**Reaching depth 20.** An arm is run at depth 20 on the 18 positions with a complete production depth 20 search when any of these holds at depth 16: Tier D, Active, Tier C, or a growth that differs from the production median by 0.05 or more. An arm that hit the cap on more than 8 of 32 positions at depth 16 is not run at depth 20 and is compared at the deepest depth both finished.

**What the result means for the first tuning target.** The Gradient result is mixed, so neither group is promoted today, and the assessment's rule for the king-safety group ("tune only if the diagnostic and sensitivity replays point at evaluation") is not met.

- A search group is the first tuning target if at least one feature is Tier D, or at least three features are Tier C. Tier C alone orders features inside the group and does not by itself show a strength effect, so the three feature condition is the lowest bar proposed.
- The king-safety group becomes the first target only if no feature is Tier D, fewer than three are Tier C, and the optional per key replay of lolli-m7 (about 10 searches, estimated 5 minutes, #408) shows a key that moves lolli-m7 to the Stockfish 19 move while both rook controls keep their leaders. #412 alone cannot promote king safety.
- Anything else leaves the order unchanged and returns the question to the owner with the result recorded. A result in which no search feature is Tier D and the placebo gate holds weakens pruning as the explanation of the external-loss positions and leaves evaluation features outside king safety as the open candidate, which would be a separate decision.

**Exact zero scores.** For the 7 positions with zero iterations in X1, each arm records whether the zero iterations (16 in the production records) remain, disappear or move. It is descriptive and feeds #287; it has no threshold.

## 8. Dependencies and blockers, in order

1. **Owner decision on the switch route and its tracking.** #412 waits for #409's search half and #409's search half waits for #412. Proposed: separate the feature switches (a measurement patch, section 4) from the spin options (#409, after the ranking), carried on a research branch. Without this decision no code is written.
2. **The patch** (section 4): implementation, a test per key, and the four default equivalence checks. Offline. It depends on item 1. It is the only item that delays stage 1. Stage 0 does not depend on it.
3. **The drivers** (section 5): `ablation_probe.py` and `ablation_summarize.py`. Offline, independent of item 2, needed before stage 0.
4. **Approval of the decision rules and thresholds of section 7**, the 32 or 34 position choice, and the cost stop. They are fixed before the first search.
5. **Owner approval of a compute window**, the host choice (native Windows as in X1, or qualified WSL2 for fixed depth comparisons under section 6 of CLAUDE.md, which needs the Linux gate path of item 3 and runs slower), Cute Chess closed, and the established host gates. One search at a time. The gate floors of X1 apply (host memory 8,192 MiB free, VM memory 8,192 MiB per search, mean host CPU 15 percent, no swap).
6. **A recorded jar.** The patched jar's SHA-256 and commit go into the run manifest, because `tools/external-engines.json` pins only v0.7.0.
7. Stage 0, stage 1, stage 2, then depth 20 for qualifying arms, then the write-up in the assessment and the Phase 23 log (#412 criteria 3 and 4).

Not blockers:

- The harness qualification (#410), which concerns game based runs.
- The per key replay of lolli-m7, which is optional.
- The UCI spin options of #409, which wait for the ranking.
- The repetition issue (#287), which only receives the zero score observation.

### What can start now and what waits

- Without approval and without compute: items 3 and 4 (drafting the drivers and the rule text), and item 2 once item 1 is decided. Building a jar is offline.
- After approval of a window, before the patch exists: stage 0 (production re-run, placebo arms, `rfp` and `lmp`). It needs only the driver.
- After the patch and a window: stage 1 and 2.
- After stage 1: depth 20 for qualifying arms, and optionally the supplementary arms.

## 9. Not found, not verified

- No earlier measurement of null move off or LMR off at depth 13 or 16 was found in the notes read. The arm multipliers for those two are assumptions.
- The jar of the v0.7.0 tag was not rebuilt. The tag source (d4f37f6) contains `vex.rfp`, `vex.lmp` and `vex.partialroot` (read from the tag). The recorded jar hash is the X1 pin and was not compared with the tag.
- Whether `BenchRunner` still prints the evaluated total on current develop was not run. The 2026-12-04 note records that it did at 7b6cb75.
- The location of the 31 FEN `corpus.txt` read by `flux.ps1` is not in the data folder. It can be rebuilt from `BenchRunner`.
- Whether the `BenchMain` and `UciApplication` startup paths can fail with a named key in the same way is not verified. `UciApplication` has `failStartup` for `--param-overrides`; `BenchMain` was not read for this.
- The overhead of 0.56 s per launch includes the static breakdown launches of X1, so it overestimates the per search overhead slightly.
- Cross-host determinism (native against WSL2) is not shown. Node counts are deterministic on this host from the records, and the Flux data reports equal counts on both hosts for the bench signature.
- The effect size of a one centipawn `TEMPO` change on leaders is not known until the placebo arms run, which is the reason for running them first.
- Whether 64 MB saturates for the larger arms is not known. The `hashfull` record answers it during the run.
