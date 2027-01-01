### Verdicts

1. **Retained TT score compatibility (`Searcher.java`, `TranspositionTable.java`, `NnueEvaluator.java`, `UciApplication.java`): `unsound`** (as claimed in `record.md`)
   - Entering `KRBvKR`: `bareKingRoot` ([Searcher.java:855](src/Searcher.java#L855)) is `false`, and `AGE_THRESHOLD = 4` ([TranspositionTable.java:87](src/TranspositionTable.java#L87)) only governs eviction, not probing. So network-scored entries (`mean -139.6 cp` for `net`, `-64.3 cp` for `h512`) remain fully trusted inside Classical-scored `KRBvKR` searches (`mean -377.0 / -376.9 cp`) via `applyTtBound` (exact/lower/upper), **singular extensions** ([Searcher.java:1753](src/Searcher.java#L1753), [Searcher.java:2408](src/Searcher.java#L2408)), and indirectly **aspiration windows** (via depth 1–3 scores).
   - Leaving `KRBvKR` by capture: no mix in TT (5-man positions cannot recur; 4-man `KRvKR`/`KBvKR` were network-scored in both searches). `QuietHistory` / continuation history ([UciApplication.java:105-107](src/UciApplication.java#L105-L107)) persist across the transition until `ucinewgame` or evaluator-identity change; `correctionHistory` and `killerMoves` are fresh per `go` in UCI (new `Searcher()` at [UciApplication.java:1126](src/UciApplication.java#L1126), [UciApplication.java:1168](src/UciApplication.java#L1168)), but persist on a reused `Searcher` (all pawnless positions share `pawnKey = 0`).
   - **Pondering (unmentioned in-game path):** if Vex ponders a capture into `KRBvKR` (`go ponder` writes Classical `~-377 cp` scores to `sharedTT`) and the opponent plays another move, the next `KRBPvKR` search probes those Classical scores **in a normal game**, without stepping back or analysis.
   - Multi-thread / helpers: each thread gets its own `NnueEvaluator` reset on `snapshot.newBoard()` ([UciApplication.java:1126-1143](src/UciApplication.java#L1126-L1143), [UciApplication.java:1168-1176](src/UciApplication.java#L1168-L1176)), and `sharedTT.clear()` runs before helpers spawn. No cross-thread evaluator mismatch within a `go`.
   - `EvalType` / network change: clears `sharedTT` and quiet histories sequentially via `tableEvaluatorIdentity` ([UciApplication.java:1072-1079](src/UciApplication.java#L1072-L1079)), though `evalFile` is read twice without snapshotting (non-atomic if `setoption` violates UCI mid-`go`), replacing a file at the same path does not reload (`evalFile.equals(loadedNnueFilePath)`), and non-UCI `Searcher.setEvaluatorStrategy` callers are unprotected.
   - Recomputed `records/cross/in-*.jsonl` (200 positions, 2M nodes):
     - `net`: `alt-kept` **185/200**, `root-kept` **190/200** (mean depth **15.98**, mean score **-375.3 cp**), `root-emptied` **193/200** (mean depth **16.25**, mean score **-377.0 cp**). `root-kept - alt-kept`: `+9 -4`, **+2.5 [-1.0, +6.0]**, `p=0.2669`. `root-kept - root-emptied`: `+1 -4`, **-1.5 [-3.7, +0.7]**, `p=0.3750`.
     - `h512`: `alt-kept` **188/200**, `root-kept` **191/200** (mean depth **15.87**, mean score **-376.4 cp**), `root-emptied` **195/200** (mean depth **16.14**, mean score **-376.9 cp**). `root-kept - alt-kept`: `+8 -5`, **+1.5 [-2.0, +5.0]**, `p=0.5811`. `root-kept - root-emptied`: `+1 -5`, **-2.0 [-4.4, +0.4]**, `p=0.2188`.
     - `records/cross/out-*.jsonl` (150 positions, 2M nodes): refused captures `root` **4/150** (`net`), **4/150** (`h512`); `combo` **6/150** (`net`), **5/150** (`h512`); empty-table `alt` **1/150** (`net`), **0/150** (`h512`).
   - "No harm was found against #641" matches plan rule F2b (`interval below 0`). Saying `sf-enter` (25 vs 53) "show[s] that it does not matter for the outcome" is **not justified** because `sf-enter` has no `root-emptied` control.

2. **Narrower form as code: `sound with a correction`**
   - [NnueEvaluator.java:64,128,323-336,596](src/NnueEvaluator.java#L64) is minimal, right for both colours and both sides to move (`allOccupancy == 5`, `whiteRooks == 1`, `blackRooks == 1`, `whiteBishops | blackBishops == 1`), reset once at the top of `Searcher.iterativeDeepening` ([Searcher.java:766](src/Searcher.java#L766)), and never called mid-search (the only other `.reset(` call on `NnueEvaluator` is [UciApplication.java:533](src/UciApplication.java#L533) for `eval`/`nnue`).
   - Test gaps: `NnueEndgameKnowledgeTest` has no 5-piece `KRRvKB` negative test (so `bitCount(whiteRooks | blackRooks) == 2` would pass), no `explainEval` assertion, and no test running `Searcher` with `NnueEvaluator` together (`OldScoresAtBareKingRootTest` uses `ClassicalEvaluator`).

3. **Packages B and F rules vs data, and fairness of section 4: `sound with a correction`**
   - Recomputed all run sets:
     - `defence-221-20M` (300): `alt` **270** `net` / **273** `h512`; `combo` **281** (`+20 -9`, **+3.7 [+0.2, +7.2]**, `p=0.0614`) / **283** (`+18 -8`, **+3.3 [+0.0, +6.6]**, `p=0.0755`); `root` **280** (`+19 -9`, **+3.3 [-0.1, +6.8]**, `p=0.0872`) / **283** (`+19 -9`, **+3.3 [-0.1, +6.8]**, `p=0.0872`). Note `combo` vs `root` differs in **kept result** in **5** (`net`) / **8** (`h512`), in **move** in **9** (`net`) / **10** (`h512`), and in move/score/depth/nodes in **all 300**.
     - `defence-221-2M` (300): `alt` **254**/**254** (`classical` **276**); `combo` **279**/**277**; `root` **275** (`+7.0 [+3.0, +11.0]`, `p=0.0011`) / **274** (`+6.7 [+2.4, +10.9]`, `p=0.0037`).
     - `attack-222-2M` (300): `alt` **284**/**286** (`classical` **293**); `combo` **293**/**293**; `root` **293** (`+3.0 [+0.9, +5.1]`) / **292** (`+2.0 [-0.1, +4.1]`).
     - `take-224-20M` (150): `alt` **150**/**150**; `combo` **146** (`+0 -4`, **-2.7 [-5.2, -0.1]**, `p=0.1250`) / **147** (`+0 -3`, **-2.0 [-4.2, +0.2]**, `p=0.2500`).
     - `take-224-2M` (150): `alt` **149**/**150** (`classical` **141**); `combo` **144**/**146**; `root` **149**/**150** (0 differences vs `alt`).
     - `won-225-2M` (150): `alt` **150**/**150**; `combo` **148** (`-1.3 [-3.2, +0.5]`) / **150**; `root` **150**/**150** (0 differences vs `alt`).
     - `before-223-2M` (150): `alt` **150**/**150** (`classical` **149**); `combo` **147** (`-2.0 [-4.2, +0.2]`) / **149** (`-0.7 [-2.0, +0.6]`); `root` **150**/**150** (0 differences vs `alt`).
     - Seed 211 (797 total): `krkb` (197) **190/188**, `krkn` (200) **196/197**, `krnkr` (200) **193/192** — all 0 differences `combo` vs `alt`. `krpkr` (200): `net` **193 vs 193** (`diff_move=1`, `diff_any=151`), `h512` **195 vs 194** (`+0 -1`, `diff_move=1`, `diff_any=155`).
     - Equality checks: `root` vs `alt` across `take-224-2M`, `won-225-2M`, `before-223-2M` (900 searches) and `ordinary-root.txt` (800 searches) all have **0 differences**.
   - Section 4 states the F3 verdict ("defer") honestly up front and "missed by one position" is numerically right for the Wald CI (`+20 -9` gives `[+0.17, +7.16]`), **but** it omits that the exact sign test is non-significant even for `combo` (`p=0.0614`/`0.0755`), rounds `combo-h512` CI upper bound to `6.7` instead of `6.6`, omits `won-225` `combo` results, and understates the ponder/analysis exposure.

4. **Defended games, controls, `enter.py`, pairing: `sound with a correction`**
   - `records/void-first-attacker/`: `alt-net` **39/40** (mean 4.8 hm), `combo-net` **40/40** (5.0), `alt-h512` **40/40** (4.7), `combo-h512` **40/40** (4.5), **0** games `>=20` hm — matches `record.md` exactly.
   - Second attacker: `control-random` **0/40** held (mean 6.2 hm), `control-2000` **37/40** held (31.1 hm), `hold-alt-net` **39/40**, `hold-root-net` **40/40**, `hold-alt-h512` **39/40**, `hold-root-h512` **40/40**, `enter-alt-net` **59/60**, `enter-root-net` **59/60** (51/60 traded pieces). Reported accurately as failed/deciding nothing.
   - Third attacker (Stockfish 19, 200k nodes, no TB): controls **1/40** held (random, 39 lost `>= 36`) and **11/40** held (2,000 nodes, 29 lost `>= 8`) — passes pre-set bar.
   - Paired comparisons (all 40 `hold-202` starts distinct, 0 overlap with `defence-221`; `sf-enter` uses first 60 of `take-224`, 0/60 differing entry moves, 0 lost on entry):
     - `sf-hold net`: **21 -> 38/40** (`+18 -1`, `p=0.000076`).
     - `sf-hold h512`: **22 -> 39/40** (`+17 -0`, `p=0.000015`).
     - `sf-enter net`: **25 -> 53/60** (`+28 -0`, `p<0.0001`).
   - All `BKRk` trade-ending `held` games were independently verified via board replay to be either legal king recaptures or stalemates; no 3-fold or 50-move draw was misclassified in these runs (max halfmove clock 80, max repetition 2). However, `enter.py` has **two latent scoring bugs** (lines 41 and 49) that affect draw claims/50-move clock if triggered, and Stockfish at 200k/no-TB hung or stalemated Vex in 5–12 games per run and allowed 14–22 threefold-repetition claims.

5. **Frequency table and "less than 1 Elo": `sound with a correction`**
   - Recomputed `records/freq.jsonl` (22 matches, **64,346** games, **7,397,807** plies, 0 errors): `reach` **349** (**0.54%**; 344 drawn first position, 1 decided, 4 last move), `results given away inside` **126** (**0.20%** of games as upper bound — counts moves, not distinct games), `lone rook capture draws` **50** (**0.08%**), `not taken` **12** (**0.02%**).
   - Over all 64,346 games: preventing 126 at `+0.5` pt = **+0.68 Elo** (at `+1.0` pt = **+1.36 Elo**); defending all 344 drawn games against Stockfish's 42.5 pp swing = **+0.79 Elo** (half defended = **+0.39 Elo**; if SF won 50% and fix won 100%, all defended = **+0.93 Elo**).
   - **However**, the 64,346-game pool mixes earlier/Classical matches with NNUE-era matches. Splitting by directory/date (9 likely-NNUE matches, **21,661** games vs 13 earlier/Classical, **42,685** games): likely-NNUE reaches KRBvKR in **160/21,661 = 0.74%** (vs **0.44%**) with **60** blunders (**0.28%** vs **0.15%**) -> `+0.5` pt on 60 moves = **+0.96 Elo**, and defending all 158 drawn games at 42.5 pp = **+1.08 Elo** (half = **+0.54 Elo**). Early draw adjudication further lowers observed counts (only 26.9% end with `<= 6` men).

6. **Checks of #641 in section 1: `sound with a correction`**
   - All recomputed tablebase-subset endgame counts match: `alt-classical` **7/9** wins, **8/9** draws, **18/18** & **18/18** first moves, `mate-kbbk` **59** plies; `alt-net` **7/9** wins, **8/9** draws, **18/18** & **17/18** (`imbalance-rook-bishop` plays `b2d2` at 20M, `dtz_after=27`); `threads50` (`alt-net`, `alt-h512`) **50/50** pass (`depths [1, 29]`); `alt-kbbk-2` **20/20** won (mean 34.6, max 53); `alt-krk-4` **20/20** won (mean 23.8, max 33); `pr641.diff` adds **14** test cases.
   - "Nothing was found that outweighs" is a fair summary given `earlier-record.md`'s held-out `KBBvK` gain (`-4.19` plies, 0 games > 60 vs 9 for #640), with small caveats: `canAttemptSingularity` *can* receive a stored mate score (so #641 blocks deeper old mate scores there even though `applyTtBound` never returned them), the 8-bit generation wraps every 256 searches, and the 4-thread check ran 4 threads on 2 logical CPUs.

7. **`h512_s8_a` in section 3, overstatements, and missing limits: `sound with a correction`**
   - Recomputed `root-h512` endgames: **7/9** wins, **9/9** draws, **18/18** & **18/18** first moves (`imbalance-rook-bishop` held, 101 plies). `root-net`: **7/9** wins, **9/9** draws, **18/18** & **18/18**. (`combo-h512` degraded on `imbalance-rook-bishop` at ply 55.)
   - `record.md` contains an unfinished `TIMING_NOTE` placeholder, several overstatements (detailed below), and omits key limits (no multi-thread check for `root`, no `root-emptied` control for `sf-enter`, no `h512` run for `sf-enter`, no `cross/in` at 20M, incomplete `plan.md` section C / execution record).

8. **`lane.sh` and `lane_test.sh`: `unsound`**
   - `lane.sh` fixes the old exit-code bug for simple commands, **but** `wait` can still **report success wrongly (exit 0)** or **hang**, and queued pipelines without explicit `PIPESTATUS[0]` still hide failures.

---

### Findings (ordered by severity)

#### Blocking
1. **In-game reverse evaluator transition via pondering is unmentioned and contradicts "no game can lead back"**
   - [record.md:6](record.md#L6), [record.md:95](record.md#L95), [record.md:133](record.md#L133): *"removes the harm completely."* / *"**Out of the ending** no game can lead back."* / *"The narrower form removes the harm in play, and what is left concerns stepping back in an analysis."*
   - Why wrong: On a `go ponder` after a predicted capture into `KRBvKR`, `NnueEvaluator.reset` sets `rootIsRookAndBishopAgainstRook = true` and writes Classical (`~-377 cp`) scores into `sharedTT`. If the opponent plays another move (ponder miss), `UciApplication` stops the ponder search without clearing `sharedTT`, so the real `KRBPvKR` search immediately probes those Classical entries.
   - Correction: Name ponder misses as an in-game path that reproduces the out-of-ending harm (or qualify every claim to non-pondering play).

2. **`lane.sh wait` can hang or falsely exit 0**
   - [lane.sh:6-12](lane.sh#L6-L12) (`mark`), [lane.sh:15-28](lane.sh#L15-L28) (`wait`), [lane.sh:35](lane.sh#L35) (`bash -c "$c"`), [lane_test.sh:8](lane_test.sh#L8).
   - Why wrong:
     - `mark()` opens the queue file with `"w"` (truncating it in place), so a poll during `mark` sees no `#failed`/`#running`/unmarked lines and exits `0` while work is still running.
     - A missing queue filename fails `grep -Hn` (ignored) and `grep -q` (returns 2, treated as "no work left"), causing `wait` to exit `0`.
     - Calling `lane.sh wait MINUTES` with no queue files blocks `grep` on stdin forever.
     - A non-numeric `MINUTES` breaks arithmetic for `end`, leaving `[ "$(date +%s)" -ge ]` failing and hanging while the runner is alive.
     - `bash -c "$c"` runs without `set -o pipefail`, so piped commands that fail on the left are recorded `#done` unless the command appends `; exit ${PIPESTATUS[0]}` (which is the only thing `lane_test.sh:8` tests).
   - Correction: Write queue updates atomically (temp file + `os.replace`); require `$# -ge 1`, numeric `$2`, and `[ -e "$q" ]` in `wait`; enable `set -o pipefail` in `bash -c` (or document/test without manual `PIPESTATUS`).

#### Material
3. **`sf-enter` does not test whether stale TT scores matter for the outcome**
   - [record.md:93](record.md#L93): *"The 60 games that enter the ending with the table kept (25 against 53) show that it does not matter for the outcome."*
   - Why wrong: `sf-enter` compares `root-kept` (53/60) against `alt-kept` (25/60), not against `root-emptied`. It shows the kept table does not erase `root`'s net gain over `alt`, not that the 1.5–2.0 pp delay (or the 0.27-ply lower mean depth in `cross/in`) did not affect the 7 losses of `root-net`.
   - Correction: Reword to say the net gain over `#641` holds even with the table kept, and note the absence of a `root-emptied` control for `sf-enter`.

4. **Unmentioned TT and non-TT interaction paths when evaluators mix**
   - [record.md:82-98](record.md#L82-L98), [Searcher.java:1753,2379-2409](src/Searcher.java#L1753), [Searcher.java:258](src/Searcher.java#L258), [UciApplication.java:105-107,1072-1079](src/UciApplication.java#L1072-L1079).
   - Why wrong: `record.md` discusses only TT cutoffs and bounds. It omits: (a) **singular extensions** comparing a retained network `ttScore` (`~-94 cp` for defender) against Classical child searches (`~-377 cp`) shifted by `getSingularMargin` (biasing defender toward false singular extensions and attacker toward suppressed ones); (b) **aspiration windows** indirectly seeded by mixed depth 1–3 scores; (c) **`QuietHistory` / continuation history** persisting across the boundary until `ucinewgame`; (d) **`correctionHistory` / `killerMoves`** persisting on a reused non-UCI `Searcher` (all pawnless positions share `pawnKey = 0`); (e) **`AGE_THRESHOLD = 4` not gating probes**, so stale entries survive until overwritten; and (f) non-atomic `evalFile` read between `resolveNnueNetworkForSearch` and `tableEvaluatorIdentity` plus path-only cache key in `UciApplication`.
   - Correction: Document these paths and qualify "Changing the evaluator by `EvalType` or a new network empties the table, so no other mix arises" to sequential UCI changes of `EvalType` or network path.

5. **`"less than 1 Elo"` drops the NNUE-era dilution, adjudication, and move-vs-game caveats**
   - [record.md:9](record.md#L9), [record.md:116](record.md#L116).
   - Why wrong: In the 9 likely-NNUE matches (`21,661` games), reach rate is **0.74%** (vs 0.44% in the other 13) and blunders are **0.28%** (vs 0.15%). Against a Stockfish-strength attacker (42.5 pp swing × 0.5 pt), defending all 158 drawn games gives **+1.08 Elo** (half = **+0.54 Elo**); preventing all 60 blunders at `+0.5` pt gives **+0.96 Elo** (and at `+1.0` pt win→loss, **+1.36 Elo** overall / **+1.92 Elo** NNUE-era). Also `126` counts moves, not distinct games.
   - Correction: Keep "less than 1 Elo" tied explicitly to the 64,346-game mix and `+0.5` pt/blunder, report the NNUE-era subset separately, and clarify the 126 count is plies rather than games.

6. **Section 4 omits exact sign-test p-values and `root`'s untested paths**
   - [record.md:127](record.md#L127), [record.md:129](record.md#L129).
   - Why wrong: Even for `combo`, the exact two-sided sign test is non-significant (`p = 0.0614` `net`, `0.0755` `h512`); it met the rule only on the asymptotic Wald CI (`+0.17`, `+0.02`). Saying "equal to #641, search for search, so there is little to lose" omits ponder misses, analysis step-back, and that `root` was never run with multiple threads.
   - Correction: Note both exact sign-test p-values and the caveats on "little to lose".

7. **Latent draw-classification bugs in `enter.py` (did not affect these runs)**
   - [enter.py:40-41,49](enter.py#L40-L49).
   - Why wrong: Line 41 does not check `is_fifty_moves()`/`is_repetition(3)` and probes `wdl(board)` without `halfmove_clock`. Line 49 uses `not board.is_game_over()` (without `claim_draw=True`), so a 50-move/3-fold draw on a capture leaving `< 5` pieces would be scored `"lost"`.
   - Correction: Check explicit draw conditions and halfmove-adjusted WDL before calling `lost`.

#### Minor
8. **Leftover draft marker `TIMING_NOTE`**
   - [record.md:142](record.md#L142): `- Processor time and native time to depth are not measured. TIMING_NOTE`
   - Correction: Remove `TIMING_NOTE` or replace it with the intended note.

9. **Rounding error on `combo-h512` CI upper bound**
   - [record.md:52](record.md#L52): `(0.0 to 6.7)` -> exact Wald CI for `+18 -8` on `n=300` is `[+0.02, +6.64]` -> `(0.0 to 6.6)`.

10. **Ambiguous "differ in 5 of 300 positions ... and in 8"**
    - [record.md:58](record.md#L58): `root` vs `combo` at 20M differ in **kept result** in 5 (`net`) / 8 (`h512`), in **move** in 9 / 10, and in move/score/depth/nodes in **all 300**. Clarify "in whether the saving move is found".

11. **Omitted `combo` results on `won-225` and `before-223`, and `alt-classical` on `take-224`**
    - [record.md:40-48](record.md#L40-L48): omits `won-225` `combo` (`148/150 net`, `150/150 h512`), `before-223` `combo-h512` (`149/150`), and `take-224-2M` `alt-classical` (`141/150`).

12. **Minor inaccuracy on stored mate scores in #641**
    - [record.md:20](record.md#L20): *"Stored mate scores were never used for a cutoff and are not affected."* True for `applyTtBound` ([Searcher.java:2580-2582](src/Searcher.java#L2580-L2582)), but `canAttemptSingularity` ([Searcher.java:2379-2409](src/Searcher.java#L2379-L2409)) only guards `isMateWindow(alpha, beta)`, not the stored score, so `ttScoreUsable` now blocks deeper old mate scores there too.

13. **Minor wording on `h512_s8_a` and `lane_test.sh` timing**
    - [record.md:122](record.md#L122): *"is no better than Empyrean I"* -> prefer *"is not shown to be better"* (raw counts are 273 vs 270 and 22 vs 21).
    - [record.md:137](record.md#L137): *"in 10 seconds"* vs [lane_test.sh:2](lane_test.sh#L2) (`About 25 seconds`).

14. **Unit test gaps in `NnueEndgameKnowledgeTest.java`**
    - [NnueEndgameKnowledgeTest.java:47-58](src/NnueEndgameKnowledgeTest.java#L47-L58): add a 5-piece `KRRvKB` negative case (e.g. `3k4/8/3K4/8/8/8/1b6/3RR3 w - - 0 1`), an `explainEval` check, and one `Searcher`+`NnueEvaluator` integration test covering the root transition.

15. **Missing limits in `record.md` section 6**
    - Note that `root` was not run through `threads50`/`threads_games` (only `alt` and `combo` are in `records/threads/`), `cross/in` ran at 2M only, `sf-enter` ran for `net` only without a `root-emptied` control, and 4-thread checks ran 4 threads on 2 logical CPUs. Also note `plan.md` section C and the Execution record remain unfilled.

---

### What Could Not Be Checked
- Running the chess engine, Maven test suites (`engine-core` 1,271 / `engine-uci` 239), the 6 mutant checks on `OldScoresAtBareKingRootTest`, or `lane_test.sh` against live processes.
- Re-probing Syzygy tablebases (`python-chess` and tables unavailable), so the second attacker's "0.5 single saving moves per game", `freq.py`'s classification accuracy on PGNs, and `rcset.py` set-generation constraints were not re-verified directly.
- Which exact matches in `records/freq.jsonl` used Classical vs NNUE (the split above used directory names/dates).
- External files not in this folder: `v0.9.0` and `#640` raw `results.jsonl`, `BenchRunner.java`, the earlier two `h512_s8_a` matches, and the `h512_s8_a` stage-1 screen data.
- Processor time and native Windows time-to-depth (not measured in the study).
