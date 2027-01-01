# Review of change 1 (bare-king roots) and change 2 (rook and bishop against rook)

**There is no blocking defect in either change.** Change 1 can be merged. Change 2 is correct code, but it missed the primary rule fixed for it, and its strongest evidence is inflated by a scoring fault in `enter.py`.

## Material findings

### 1. `enter.py` ends games as "held" when only the attacker could repeat
- **Where:** `enter.py:40`, evidence for change 2.
- **Fault:** After Vex's move the script calls `is_game_over(claim_draw=True)`. In python-chess this is also true when the side to move, here Stockfish, has a legal move that would make a third occurrence. The attacker can simply play something else.
- **Failure scenario:** A position is about to repeat, Stockfish would deviate and play on, and the game is already booked as a draw.
- **Effect:** I replayed all the games. The fault favours the changed build:

| Games | Held, change vs #641 | Ended by this fault | Pairs without such an end | Worst case* |
|---|---|---|---|---|
| Inside, Empyrean I | 38 vs 21 of 40 | 13 vs 5 | 23 vs 15 of 25, p 0.02 | 25 vs 21, p 0.42 |
| Inside, `h512_s8_a` | 39 vs 22 of 40 | 13 vs 5 | 23 vs 14 of 24, p 0.004 | 26 vs 22, p 0.42 |
| Entering, final version | 51 vs 25 of 60 | 13 vs 7 | 32 vs 15 of 40, p 0.0001 | 38 vs 25, p 0.01 |

*Worst case: every such game counts as lost for the change and as held for #641.

- **What survives:** The direction very probably does. Cutting these games off as open, Vex loses 0.27 times per 100 of its moves against 3.53 (inside the ending, Empyrean I).
- **What does not:** The counts 38, 39, 53 and 51, and their p-values, are not established. That includes the pass "at its limit" of 51 against 53 (`record.md:104`).
- **Correction:** After Vex's move, end only on `board.is_game_over() or board.is_repetition(3) or board.is_fifty_moves()`. Then continue the affected games. The four main sets took 12 to 24 minutes each.

### 2. `enter.py` calls losses without looking at the fifty-move clock
- **Where:** `enter.py:45`. `lab.Local.probe` (`lab.py:71`) handles the clock correctly, but `enter.py` uses the raw table value.
- **Failure scenario:** A table win reached at clock 78 that needs more than 22 plies is really a draw, but it is scored as lost.
- **Effect:** This also hurts #641 more. Losses at a clock of 40 or more number 6 vs 1 (inside, Empyrean I), 5 vs 0 (inside, `h512_s8_a`) and 16 vs 6 (entering, final version). Counting all of these as held still leaves a clear gain (39 vs 27 of 40, p 0.002).
- **Correction:** Use `local.probe(board)[0] == "win"`.

### 3. Change 1 ignores old deep entries but does not let the search replace them
- **Where:** `Searcher.java:1643` together with `TranspositionTable.java:286`.
- **Failure scenario:** The previous search left a position at depth 12. The new search needs depth 4, so the entry is set aside. Its own depth-4 result is then refused, because the old entry is deeper and less than 4 searches old. Every later transposition to that position is searched again until the depth reaches 12. Before change 1 this did no harm, because the old entry was usable.
- **Why the tests miss it:** `OldScoresAtBareKingRootTest` avoids the case on purpose. `SEARCHES_AGO = 4` is used "so nothing of the planted ones stays in its way", while consecutive moves of a game have ages 1 to 3.
- **Consequence:** This costs efficiency, not correctness. The held-out games were played with it and still improved. I could not measure the cost.
- **Correction:** State it in the code and the record now, and measure nodes to depth on warm bare-king roots. Letting such entries be replaced is the natural fix, but it changes the tested behaviour and would need the held-out games again.

### 4. The record overstates how change 2 behaves outside the ending
- **Where:** `record.md:141` and `record.md:109`.
- **"Equal to #641, search for search, after any order of roots":** The 300 searches after leaving the ending equal #641 **from an empty table**, as `record.md:101` says correctly. In the same situation #641 would keep its warm table.
- **"Once per game":** This is wrong with pondering. Vex ponders an expected capture into the ending and the table is emptied. The opponent plays something else and it is emptied again. Each such miss loses the whole table and the quiet histories. Stepping back and forth in an analysis does the same.
- **Correction:** Fix both sentences. The behaviour is acceptable for so rare an ending.

### 5. Change 2 makes drawn positions look lost, and match rules may act on it
- **Evidence:** On the 300 drawn defence positions at 20,000,000 nodes, the median score moves from -170 to -413 (Empyrean I) and from -85 to -412 (`h512_s8_a`). 233 and 238 positions are at -400 or below, against none before.
- **Failure scenario:** A one-sided resign rule at 400 cp turns held draws into losses.
- **Correction:** Name it in the record, and check the resign settings of the match tools and target GUIs.

## Minor findings

- **Playing strength is overstated by about a factor of two (`record.md:128`).** The 126 errors come from both sides of Vex against Vex games. A change repairs only its own side's errors, so the 0.7 Elo ceiling is nearer 0.34. The 1.0 and 1.1 figures shrink the same way. Games adjudicated early push in the other direction.
- **The gain on entering the ending is not shown for `h512_s8_a` (`record.md:102`).** With the final version it is 190 vs 188 (+1.0, -2.4 to +4.4). For Empyrean I it is 193 vs 185 (+4.0, 0.4 to 7.6, p 0.057). The record does not give these intervals.
- **An arm is missing from the record.** `cross.py:69` empties the table through `Hash`, which leaves the quiet histories in place. That arm found 195 with `h512_s8_a`, against 190 for the shipped form (p 0.125). It should be reported, because the shipped form also clears the histories.
- **The four-thread check barely touches change 1 (`record.md:18`).** Only 2 of its 50 positions are bare-king roots. The 40 threaded games are the real evidence.
- **The new test in `UciEvaluatorSwitchTest` only counts a printed message.** It would pass if `sharedTT.clear()` were removed and the message kept. Comparing score and nodes with a cold search, as the helper in that file already allows, would close this.
- **Clearing costs little.** The loop alone took about 14 ms at 64 MB and 55 ms at 256 MB on this machine, and the table never grows beyond 256 MB (`TranspositionTable.java:65`). `setPlain` was about five times faster. The comment on `clear()` ("only called on `ucinewgame` or explicit resize") is out of date.

## Verdicts

### A. Code
- **Change 1:** Correct in what it uses and ignores. Exact scores, bounds and singular extensions are all covered, and stored mate scores were never used for cutoffs. The generation is raised before any helper thread starts, so the threads agree. The hot-path cost is one boolean test.
- **Change 2:** Also correct. Every thread resets its evaluator with the same root. The table is cleared after the old search has drained and before helpers start. New game, ponder hit and miss, `EvalType` changes and stepping back all lead to a consistent table.
- **Scope:** Both are small. I see no simpler form of change 2 that is as safe.

### B. Evidence
- **Position sets:** Every paired figure I recomputed matches the record. At 20,000,000 nodes the primary result is 270 to 280 (+19, -9, interval -0.10 to +6.77, p 0.087). At 2,000,000 nodes the gain is clear for both networks (p 0.001 and 0.004).
- **Equality claims:** The 900 searches outside the ending are identical, and the summary files show no difference in the 800 ordinary ones.
- **`rcset.py`:** I found no flaw that could create the effect. Positions are chosen by exact tables without looking at any engine result.
- **`cross.py`:** Sound for its question, apart from the arm named above.
- **`enter.py`:** Has a real flaw that inflates the result.
- **Rules of the plan:** Applied honestly. The record says that the plan's own order means defer. The arguments for overriding it lean mainly on the inflated games.

### C. Recommendation
- **Merge change 1.** It passes the registered endgames with Classical (7 of 9 wins, 8 of 9 draws), and nothing I found outweighs its benefit. It does not fix `imbalance-rook-bishop`, which still fails with Empyrean I at the deep budget.
- **Do not merge change 2 yet.** I believe the gain is real, but it missed its rule, the supporting games need rescoring, and the value in play is a fraction of an Elo. Merging now would be an owner exception and should be called one.
- **A clean way to settle change 2:** With the owner's approval, run one fresh set of about 900 positions at 20,000,000 nodes, judged alone by the same rule. That gives roughly 90 percent power if the true gain is 3.3 points. From the recorded run times it needs about 1.2 to 1.8 hours per build and network.

**Before a release candidate contains them:**
1. **Change 1:** native time to depth, including warm bare-king roots.
2. **Change 2:** `enter.py` corrected and its games completed.
3. **Change 2:** the registered endgames on the final version with `h512_s8_a`, if that network ships.
4. **Change 2:** a real `go ponder` miss with several threads.
5. **Change 2:** the resign settings.

## What I could not check
- I ran no engine and did not compile the code or run its tests. "Six wrong versions are each caught" and the suite totals are unverified.
- Change 1's held-out games are not in the folder, so its main benefit rests on `earlier-record.md`.
- There were no endgame tables or python-chess here. I could not verify the "good" move labels, nor how many late losses are really fifty-move draws. I classified the game endings with my own small move generator, and every game fell into a known category.
- I did not check the 0.74 percent share for network matches, or the control figure of 0.5 critical moves per game.
- `QuietHistory`, `BenchRunner`, the registered judge and the match settings are not in the folder.

My scripts and their output are in `scratch/`. No other file was changed.

The background search for an installed `python-chess` library and local endgame tables hit its time limit and was stopped before it found anything. I'm not restarting it, because the review doesn't depend on it.

One correction to my report: I wrote that there were no endgame tables or `python-chess` here. What I actually know is that `python-chess` isn't available to the default Python, and that the wider search never finished. Either could still be installed somewhere else on this machine.

The findings and verdicts are unchanged. I classified how the games ended with my own move generator in `scratch/ends.py`. These two points are still unchecked, and both need the endgame tables:
- **Move labels:** whether the "good" moves in the position sets are correct.
- **Late losses:** how many of the losses at a high fifty-move clock are really draws (finding 2).
