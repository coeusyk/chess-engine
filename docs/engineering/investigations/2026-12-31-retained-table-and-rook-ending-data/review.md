## Verdicts

1. **Held-out comparison (`kbbk-101`, `kqk-101`, `krk-101`, `kbnk-101`) — sound with a correction.**
   Recomputed with `cost = plies` for wins and `101` for non-wins, two-sided 95% Student's *t* intervals (matching [decide.py](data/decide.py)):
   - `kbbk-101` (n=160): `primary` 32.76 (0 >60, max 57), `fix` 36.95 (9 >60, max 89), `candidate` 43.26 (25 >60 including 2 non-wins at 101; 23 won >60). `primary - fix`: **-4.1875** (`[-6.1822, -2.1928]`, SD 12.78, SE 1.01, *p* = 5.5e-5; bootstrap 95% CI `[-6.200, -2.325]`; sign test 78/56/26, *p* = 0.069). 0 wins lost; `old` matches `fix` 40/40; `alt` matches `primary` 60/60.
   - `kqk-101` (n=60): `primary` 17.30, `fix` 17.13, `candidate` 17.40. `primary - fix`: **+0.1667** (`[-0.9839, +1.3172]`), 0 wins lost.
   - `krk-101` (n=60): `primary` 24.87, `fix` 26.00, `candidate` **30.83** (rounds to **30.8**, not 30.9). `primary - fix`: **-1.1333** (`[-2.3676, +0.1009]`), `candidate - fix`: **+4.8333** (`[+1.4968, +8.1698]`), 0 wins lost. `alt` matches `primary` 60/60.
   - `kbnk-101` (n=40): 0 wins by any build; closest distance `primary` 38.10, `fix` 38.40, `candidate` 38.25. `primary - fix`: **-0.3000** (`[-1.0463, +0.4463]`).
   - All five conditions in [plan.md](plan.md) task 3 pass (including containment: 500/500 searches equal and bench 4,119,334 / 4,010,286 unchanged). **"Passes, narrowly"** is right: SE is 1.01 plies, so at a true mean of -4.19 a second sample of n=160 has ~43% chance of exceeding -4.0 or placing the upper CI bound above -2.0. (Also, `kbbk-101` `clear` is 32.49, `variant` 31.46; `kqk-101` `clear` is 15.50, `variant` 18.60 with one 65-ply game; `kbbkp-1` wins 40/40 for all builds: `alt` 27.55, `fix` 30.25, `new` 30.15, `old` 34.10.)

2. **The mechanism (`records/causal/support.jsonl`, `deeper.jsonl`, `whole.jsonl`) — unsound (for the label "demonstrated").**
   Numbers recompute exactly:
   - `deeper.jsonl` (60 active / 73 total, 23 games): `better` == `clear` 9, `control` == `clear` 14 (only `better` 6, only `control` 11, exact McNemar *p* = 0.332). `chosen` vs `control` gave up `recorded`: 57 vs 48 (11 vs 2, *p* = 0.022).
   - `support.jsonl` (60 active / 198 total, 32 games): `chosen` gave up `recorded` in **59**, `control` in **42** (only `chosen` 18, only `control` 1, exact McNemar *p* = 7.63e-5; game-clustered sign test 15 vs 0, *p* = 6.10e-5). Distance left: `chosen` 21.23 vs `control` 21.53 (diff -0.30, SE 0.29).
   - `whole.jsonl` (60 positions, 23 games, post-hoc on seed 1): `deeper` vs `shallow` == `clear` 24 vs 17 (15 vs 8, *p* = 0.210); distance left 19.77 vs 20.40 (diff **-0.633**, 2 SE = 0.430).
   - Why **unsound**: [plan.md](plan.md) defines *demonstrated* as *"an intervention inside the tree changes the outcome **and a matched control does not**."* In `support.jsonl`, the control changes the outcome (abandons `recorded`) in **42 of 60 (70%)** positions. Moreover, [support.py](data/support.py) compares `deeper` below the **PV/played move** against `deeper` below a **non-played move**, not `deeper` against `shallow` (exact-depth old scores) below the played move—so it does not isolate *deeper* old scores from generic perturbation of the PV subtree, and it shows no significant improvement in mate distance left.

3. **The rook ending (`records/rook/keep-*.jsonl`, `static.jsonl`, `scores-*.jsonl`, `alone-net.jsonl`, `training-data/*`) — sound with a correction.**
   - 2M nodes (n=300): `cls` 272, `net` 251, `net-lqs` 261, `cls-lqs` 271, `net25` 260, `net25-lqs` 265, `net100` 284, `net100-lqs` 283, `h512` 249. Paired: `cls - net` **+7.00** (`[+2.50, +11.50]`, *p* = 0.004), `cls - h512` **+7.67** (`[+3.37, +11.96]`), `net-lqs - net` **+3.33** (`[+0.02, +6.64]`, *p* = 0.076), `cls-lqs - cls` **-0.33** (`[-3.47, +2.80]`), `net25 - net` **+3.00** (`[-0.50, +6.50]`), `net100 - net` **+11.00** (`[+7.01, +14.99]`).
   - 20M nodes (n=300): `cls` 284, `net` 264, `net-lqs` 272, `h512` 260, `old` 270. Paired: `cls - net` **+6.67** (`[+2.82, +10.51]`, *p* = 0.0012), `cls - h512` **+8.00** (`[+4.30, +11.70]`), `net-lqs - net` **+2.67** (`[-0.09, +5.42]`, *p* = 0.096), `old - net` **+2.00** (`[-1.32, +5.32]`).
   - Fresh 500 (2M): `cls` 467 vs `net` 417 (**+10.00**, `[+6.74, +13.26]`).
   - 10x node gains (2M→20M): `net` +13/300 (**+4.33** pp), `cls` +12/300 (**+4.00** pp, **not** 7.0), `h512` +11/300 (**+3.67** pp), `net-lqs` +11/300 (**+3.67** pp).
   - Four other endings (2M): `krnkr` (n=200) 190 vs 193 vs 192 (`cls-net` -1.50 `[-4.43, +1.43]`); `krpkr` (n=200) 179 vs 193 vs 195 (`cls-net` **-7.00** `[-10.54, -3.46]`); `krkb` (n=197 unique) 189 vs 190 vs 188 (`cls-net` -0.51 `[-3.49, +2.48]`); `krkn` (n=200) 190 vs 196 vs 197 (`cls-net` -3.00 `[-6.07, +0.07]`).
   - Disagreement rates: 20M pairs are 6.0%–12.0%, but **2M evaluator pairs are 14.8%–16.3%** (`cls-net` 16.3%, `cls-h512` 15.0%, `net-h512` 15.3%, fresh `cls-net` 14.8%).
   - `alone-net.jsonl`: 38/49 within 25 cp. `static.jsonl` AUC: `net` 0.553, `cls` 0.835. `scores-*.jsonl` (mate-adjusted) AUC: `net` 0.842, `cls` 0.976, `h512` 0.920.
   - Training labels ([probe.json](records/training-data/probe.json)): `KRBvKR` 275/476 (**57.8%**) <100 cp, median 60.5 (~2,746 decisive, ~1,177 lone rook to move); `KRNvKR` 29/136 (**21.3%**), median 3150.5 (~514 decisive); `KRPvKR` 2/5562 (**0.04%**), median 627.5; `KQvKR` 519/18960 (**2.7%**), median 250 (Spearman <1000 cp = -0.2037); `KQvKP` 32/1937 (**1.7%**), median 7658.
   - The three pre-registered conclusions (evaluation weakness in one class, pruning undecided, does not generalize) follow the rules in [plan.md](plan.md), though the four other endings ran at 2M only. The training-label explanation is correlational and overstated in places (see findings).

4. **The queen endings (`records/kqkr-301`, `records/kqkp-301`) — sound.**
   - `net` total (n=60): kept **38**, emptied **37** (+8 gained / -9 lost; 8/22 = 36.4% of losses recovered; sign *p* = 1.0, CI `[-9.1, +7.1]`). Split: `kqkr` 15→10 (+4/-9, *p* = 0.267), `kqkp` 23→27 (+4/-0, *p* = 0.125).
   - `h512` total (n=60): kept **34**, emptied **35** (+10/-9; 10/26 = 38.5% recovered; sign *p* = 1.0, CI `[-7.5, +9.5]`). Split: `kqkr` 13→7 (+3/-9, *p* = 0.146), `kqkp` 21→28 (+7/-0, *p* = 0.0156).
   - Under task 8's rule ("undecided" unless ≥8 wins with *p* < 0.05 or <25% recovered with CI < 8), **"undecided"** is right and the split is correctly labelled as after the fact.

5. **The screen of `h512_s8_a` (`records/screen`) — sound with a correction.**
   - Recomputed: 1,100 `nnue` and 1,145 `classical` searches, 0 illegal/missing/desync/false-PV/static-mate; 50 4-thread searches (69,815,563 nodes, 1 single-legal-move position), 0 errors; `any+` mates **778 vs 732** of 1,049 (`<=mate` is 758 vs 717); short mates (<=3, `any+`, excl `mates-438`) **564 vs 555** of 585; `mates-60` found at 1M (`c3c4`, mate 3, verified, 124,912 nodes) and at 10M in [mates-check.jsonl](records/mates-check.jsonl) on both `fix` and `new`; `mirror-4` still missed at 10M (`d2e4`, cp 1648, depth 7, nodes 679); endgames: `h512_s8_a` 7/9 wins (lost `mate-knbk`, `queen-rook`), 9/9 draws (held `imbalance-rook-bishop`), Classical 7/9 wins (lost `mate-knbk`, `queen-knight-pawn`), 8/9 draws (lost `rook-side-defence`) and unresolved/lost on `rook-four-three`; `first_move` and `first_move_deep` 18/18 each; `mate-kbbk` won in 45 plies by both.
   - Under [h512-2026-12-23.md](h512-2026-12-23.md), **"default level: fails"** and **"optional level: would pass"** are right: [severity-2026-12-23.json](severity-2026-12-23.json) evaluates Stockfish 19 on the exact position after `d2e4` (`mate -3`, `severe: false`), which does not depend on re-running the judge. Corrections: task 8 in [plan.md](plan.md) said the severity tool would be run again (it wasn't), the screen ran on `#640` (`fix.jar`) with 2 CPUs for 4 threads, and the 4-thread check is time-limited rather than node-limited.

6. **The implementation in `pr641.diff` vs `pr640.diff` — sound with a correction.**
   - **Correctness & scope:** clean. `bareKingRoot` is computed once in `searchDepth` ([Searcher.java](Searcher.java#L855)); `ttScoreUsable` gates both `applyTtBound` and `canAttemptSingularity`, while `ttMoveInt` uses `ttHit` so ordering keeps the TT move ([Searcher.java](Searcher.java#L1641-L1645), [#L1761](Searcher.java#L1761), [#L1777](Searcher.java#L1777)); `quiescence` does not probe the TT; `isFromEarlierSearch` returns `ageOf(currentGeneration, (byte)(data & 0xFF)) != 0` ([TranspositionTable.java](TranspositionTable.java#L252-L254)).
   - **Concurrency:** race-free under the JMM (`currentGeneration` is `volatile`, `ttData` is a local `long`). If a Lazy SMP helper runs across `incrementGeneration()`, it safely treats its own current-search deeper entries as old (conservative). Multi-thread testing was not run.
   - **8-bit generation wrap:** aliases age 256 to 0 (documented existing limit at [TranspositionTable.java](TranspositionTable.java#L83)); very unlikely given `AGE_THRESHOLD = 4`, though theoretically possible in long sparse games. Also depends on callers calling `incrementGeneration()` between searches.
   - **Hot-path cost:** on ordinary roots, one predictable boolean branch (short-circuit `&&` skips `isFromEarlierSearch` and its volatile read). On bare-king roots, an extra shift/mask and a volatile load of uncontended `currentGeneration` only when `depthOf(ttData) > effectiveDepth`.
   - **Tests:** `OldScoresAtBareKingRootTest` catches all four mutations in [mutate.sh](data/mutate.sh), and `otherScoresCountAsBefore` catches `>`→`>=` and `!= 0`→`>= AGE_THRESHOLD` (via `SEARCHES_AGO = 1` vs `0`). Gaps: does **not** test resetting `bareKingRoot` when reusing a `Searcher` instance (unlike `BareKingRootTest.theDecisionIsTakenAnewForEverySearch` in [pr640.diff](pr640.diff)), does **not** test wrap/signed-byte bugs, and plants only `TTBound.EXACT`.
   - **vs `pr640.diff`:** `#640` is 8 prod lines (vs 10), leaves `TranspositionTable.java` and the TT probe path untouched, has no generation-counter coupling, and matches v0.9.0 exactly. `#641` keeps both search features on and eliminates the 9 long KBBK games (max 57 vs 89 plies).

7. **Recommendation (#641 over #640), overclaims, and missing limits — sound with a correction.**
   Preferring `#641` is defensible (passes all five task 3 criteria, including condition 4 via the ablation and `whole.jsonl`, removes KBBK tail games, keeps both features on), but [record.md](record.md) omits that `#640` passed the stage 1 screen and `mate-kbbk` while `#641` did not, that `alt.jar` matched `primary` on only 60/160 KBBK and 60/60 KRK games, and that `#641` adds coupling to `TranspositionTable.java`'s generation contract.

---

## Findings

### Blocking
None.

### Material
1. **Mislabelled "demonstrated" mechanism with failing matched control** — [record.md](record.md#L62): `"**demonstrated**: given up in 59, below a control move in 42, 18 against 1, p 0.0001"`.
   - Why wrong: [plan.md](plan.md) requires that *"a matched control does not"* change the outcome; here the control abandons `recorded` in 42/60 (70%) positions. It also compares `deeper` under the played move vs `deeper` under a non-played move, not `deeper` vs `shallow` under the played move, and shows no significant gain in distance left (21.2 vs 21.5).
   - Correction: downgrade from *demonstrated* to *supported*/*observed* and narrow the claim to: disabling deeper old scores below the played move abandons it more often than disabling them below a non-played move (depth specificity below the played move is not isolated).

2. **Wrong 10x-node gain for Classical in rook-bishop ending** — [record.md](record.md#L86): `"Ten times the nodes give Empyrean I 4.3 points, the other evaluator 7.0."`
   - Why wrong: Classical goes from 272/300 (2M) to 284/300 (20M), a gain of **+4.0 points** (+12/300), not 7.0 (7.0 is the 2M gap `cls - net`).
   - Correction: change `7.0` to `4.0` (and optionally note `h512_s8_a` gains +3.7). The conclusion that more search does not close the gap still holds (+7.0 → +6.7).

3. **Training-label explanation stated stronger than correlational evidence allows** — [record.md](record.md#L8) (`"The training data give the reason"`) and [record.md](record.md#L113) (`"This is supported by the comparison across classes."`).
   - Why wrong: [plan.md](plan.md) defines *supported* as switching a property off on held-out positions. A 5-class comparison is correlational and confounded by Classical's own strength across classes; notably `KRNvKR` has even fewer decisive positions in the training file (~514 vs ~2,746 in `KRBvKR`) with 21% still labelled <100 cp, yet the networks score 96.0%–96.5% there.
   - Correction: soften line 8 to *"The training data point to a likely reason"* / *"fit the pattern"* and note in line 113 that the evidence is correlational across classes (consistent with *observed* / cross-class hypothesis, not an interventional *supported* test).

4. **Missing trade-offs in the #641 recommendation and Limits** — [record.md](record.md#L163) and [record.md](record.md#L168): `"#641 is recommended. It acts on the cause that the tests single out, removes the long games and costs no more code."`
   - Why wrong/incomplete: omits that (a) the stage 1 screen and `mate-kbbk` ran on `#640`, not `#641`; (b) `#641` expands the change surface to `TranspositionTable.java` (volatile read on bare-king deeper hits, 8-bit generation wrap, dependence on callers calling `incrementGeneration()`); (c) `alt.jar` was only compared with `primary` on 60/160 KBBK and 60/60 KRK games; (d) the four other rook endings ran at 2M nodes only, not 20M.
   - Correction: add those limits to section 4 and qualify line 168 (equal line count, slightly wider surface area and less end-to-end screen coverage than `#640`).

### Minor
5. **Undisclosed dropped lost wins in `kbbk-1` ablation table** — [record.md](record.md#L30), [#L32](record.md#L32), [#L34](record.md#L34), [#L37](record.md#L37).
   - Why wrong: these four rows report won-only means/differences (n=39) without saying so, whereas the held-out table imputes `101` for lost wins. With `101` imputed: `replace` 44.85 (-2.90, *p*=0.55), `nomove` 46.75 (-1.00, *p*=0.81), `noroot` 47.60 (-0.15, *p*=0.93), `shallow` 51.35 (+3.60, *p*=0.41).
   - Correction: either impute `101` consistently or add a table footnote stating the lost game is excluded from those four rows.

6. **Rounding error on `krk-101` candidate mean** — [record.md](record.md#L48) (and [plan.md](plan.md)): `30.9` vs recomputed `30.8333` (**30.8**).
   - Correction: change `30.9` to `30.8`.

7. **Disagreement range omits 2M evaluator pairs** — [record.md](record.md#L90): `"The disagreement between builds was 6 to 12 percent"`.
   - Why wrong: 6.0%–12.0% holds at 20M (and for pruning/25 cp pairs at 2M), but 2M evaluator pairs disagree by **14.8%–16.3%**.
   - Correction: specify *"6 to 12 percent at 20,000,000 nodes (15 to 16 percent between evaluators at 2,000,000)"*.

8. **Overbroad "Every search had a node limit"** — [record.md](record.md#L3).
   - Why wrong: the 4-thread check in `records/screen/threads.jsonl` uses a 5-second time limit per move (`h512-2026-12-23.md` line 30; 69.8M nodes here vs 87.2M on 2026-12-23 on different CPU count).
   - Correction: say *"Every search except the 4-thread check had a node limit"*.

9. **Test gaps in `OldScoresAtBareKingRootTest`** — [pr641.diff](pr641.diff).
   - Why weak: creates a fresh `Searcher` per call, so it would not catch forgetting to reset `bareKingRoot` across reused searches; does not test generation wrap or signed-byte comparison (`> 0` vs `!= 0`); plants only `TTBound.EXACT`.
   - Correction: add a reused-searcher test (ordinary→bare→ordinary), a wrap test across generation `127→128` / `255→0`, and optionally a bound variety check.

10. **Small wording nits** — [record.md](record.md#L11) (`"no better"` should read *"not shown better"* per the doc's own rule for intervals across 0); [record.md](record.md#L46) (`candidate` `25` above 60 plies includes 2 non-wins at 101; 23 won >60); [record.md](record.md#L154) (for Empyrean I, KQKP +4/-0 has *p*=0.125, so note it is undecided on its own); [record.md](record.md#L135) (note task 8's early check said the severity tool would be re-run, though the FEN+move is identical).

---

## Could Not Check

- `NnueEvaluator.classicalOwns(board)` implementation and the UCI search loop's call site for `incrementGeneration()` (files not in this folder).
- Running any chess engine or Stockfish: therefore could not independently re-verify `mates-60`/`mirror-4` severity, `surplus.py` (which failed during the study), `engine-core`/`engine-uci` unit test suites, `mutate.sh`, or multi-threaded execution of `#641`.
- Raw 2026-12-23 stage 1 files (only `h512-2026-12-23.md` and `severity-2026-12-23.json` are present), so the comparison to `775 vs 729` and earlier endgame traces could not be recomputed from raw records.
- The 254M-record training file (`train.bf`) and Syzygy tables themselves (only `scan.json`, `probe.json`, and the reader scripts are present), so tablebase probes and training-data counts could not be re-derived from scratch.
- Checksums of jars, `h512_s8_a.nnue`, and external corpora/position files outside this folder.
