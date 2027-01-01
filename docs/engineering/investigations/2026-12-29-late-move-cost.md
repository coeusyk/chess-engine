# What a late move costs without an increment

Issue #601. **The registered checks pass. No side runs out of time in 228 games without lag, and searches are unchanged. With 10 or 20 ms of lag a move, long games are still lost.** The candidate was merged on 2026-12-29 as `ca7850cf` (#631) without a match, by the owner's decision. The games of the next release qualification cover it. The text above the line was fixed before the first measurement.

## Question

With the rule of #603 the last moves of a long game without an increment each take a few milliseconds, although their limits are 1 to 5 ms. A reserve of 200 ms (#628) did not cover them. Where does the time go, and can a move be made cheaper?

## Where the time goes

An instrumented build of develop `8a1e33a5` with the rule of #603 stamps nine points between reading `position` and writing `bestmove`. The driver of #601 plays the same 24 games at 10+0 as before on native Windows, six at a time. Late moves are those with a hard limit of 5 ms or less.

| Part, mean in ms | Classical, 1,419 moves | Empyrean I, 1,623 moves | Classical, one game at a time | Empyrean I, one game at a time |
|---|---|---|---|---|
| `position`: its pipe and the replay of the whole game | 1.81 | 1.85 | 1.22 | 1.18 |
| New searcher and evaluator | 0.81 | 1.08 | 0.51 | 0.59 |
| **Search** | **0.63** | **0.48** | **0.73** | **0.96** |
| Start of the search thread | 0.42 | 0.49 | 0.12 | 0.12 |
| `go`: parsing, copy of the board, legal moves, limits | 0.11 | 0.12 | 0.04 | 0.05 |
| Bookkeeping of network and table, writing the answer, pipe back | 0.12 | 0.15 | 0.04 | 0.05 |
| Whole move, seen by the driver | 3.89 | 4.17 | 2.65 | 2.94 |

- The engine controls nearly all of it. Pipes and the driver take less than 0.1 ms with one game and about 0.2 ms with six.
- The replay grows with the game: 1.4 ms before ply 160 and 2.4 ms after ply 340.
- Of about 0.5 ms for a new searcher about 0.4 ms go into the table of late move reductions, which takes 65,000 logarithms, the same ones every time (`stamps/Cost.java` in the data folder, on WSL, warm, noisy. Its loop has 55,000).
- Six games at once cost about 1.3 ms a move over one game alone. That is the machine.
- The table was corrected after the review of the candidate. Under load a stamp line could reach the driver late and was then taken for the next move of that engine. The first version called this a shift between the clocks of two processes. Rows whose stamps lie outside the driver's own are now left out, 199 of the late Classical moves and 7 of Empyrean I. The largest change of a mean is 0.11 ms, and no conclusion changes. The registered checks do not use the stamps.

## Emergency path

The fallback of #608 gives the answer of a depth that was cut, or the first legal move. Entering it on purpose would save the search, 0.5 to 0.6 ms of 4, and give up the move. The other 3 ms would stay. It is not used.

## Candidate

`d5e5b8de` on develop `8a1e33a5`: the rule of #603, and two pieces of repeated work removed.

1. A `position` command that continues the last one plays only the new moves, on the board that is there. Any other command is replayed as before.
2. The logarithms are computed once.

No limit, no rule for time and no search decision changes beyond #603.

## Registered checks

Fixed before the first measurement of the candidate. There is one candidate, and nothing is changed after a result.

1. Both suites pass. The board after a continued command equals the board of a full replay (random games, takebacks, illegal moves, new game).
2. Fixed depth: node counts, moves and scores equal develop's with both evaluators, and the native time to depth gate passes.
3. The measurement of #601, unchanged script and games: 10+0 with 24 games and 60+0 with 18, lag 0, 10 and 20 ms, both evaluators. **Passes when no side runs out of time at lag 0.** The settings with lag are reported.
4. Held-out games: 48 openings at 10+0 and 24 at 60+0, lag 0, both evaluators, none of them in the original sample. **Passes when no side runs out of time.** The number of games beyond 150 moves is reported, because short games prove nothing here.
5. Quality of late moves, reported without a threshold: up to 300 late positions for each evaluator from the instrumented games. Stockfish 18 at depth 16 values the move that was played, the move of the same engine with 50 ms (develop's floor), and the first legal move.

If 3 or 4 fails, the candidate is recorded as failed and is not tuned.

---

## Results

Native Windows, one session with an exclusive host, candidate `d5e5b8de` (jar `a91f1171`) and develop `8a1e33a5` (jar `f04a7857`). [Data and scripts](2026-12-29-late-move-cost-data/README.md).

**1. Tests.** Engine-core 1,236 and engine-uci 237, no failure. Four deliberate mistakes in the continuation (always replaying, not forgetting at `ucinewgame`, no check of the next character, keeping a command with an illegal move) each fail a test.

**2. Same searches.** The bench nodes are equal: 4,119,334 with Classical and 4,010,286 with Empyrean I. Time to depth over develop, 7 rounds: 0.995 (Classical) and 1.002 (Empyrean I), PASS. Develop a second time gives 0.997 and 0.995. In addition to the registered check, 944 searches at depth 8 and at 20,000 nodes over 24 whole games, with extended position commands, give the same 11,633 lines apart from times.

**3 and 4. Time losses without lag: none.**

| Games | Classical | Empyrean I | Beyond 150 moves | Least clock left to a side |
|---|---|---|---|---|
| Original, 10+0 | 0 of 24 | 0 of 24 | 10 | 201 ms |
| Original, 60+0 | 0 of 18 | 0 of 18 | 11 | 354 ms |
| Held-out, 10+0 | 0 of 48 | 0 of 48 | 23 | 161 ms |
| Held-out, 60+0 | 0 of 24 | 0 of 24 | 16 | 333 ms |

A count of losses alone is weak evidence: the rule of #603 alone lost 1 of 84 in its own measurement and 2 of 48 in the instrumented games here. The clocks say more. In the same instrumented games at 10+0, a side that reached move 200 had 6 to 144 ms left with the rule of #603 (7 games, and two more ran out before) and 245 to 377 ms with the candidate (7 games).

**Late moves after the change,** same games, six at a time:

| Mean in ms | Classical before | after | Empyrean I before | after |
|---|---|---|---|---|
| `position` with its pipe | 1.81 | 0.19 | 1.85 | 0.20 |
| New searcher and evaluator | 0.81 | 0.42 | 1.08 | 0.54 |
| Start of the search thread | 0.42 | 0.49 | 0.49 | 0.59 |
| Search | 0.63 | 0.73 | 0.48 | 0.78 |
| Whole move, seen by the driver | 3.89 | 2.06 | 4.17 | 2.38 |

With one game at a time an Empyrean I move takes 1.27 ms instead of 2.94. The four Classical games of that setting ended before their late phase, so there is no figure.

**With lag** the driver takes 10 or 20 ms off the clock for every move, and the engine is not told. Sides out of time:

| Setting | Lag | #603, earlier session | #628, earlier session | Candidate |
|---|---|---|---|---|
| Classical 10+0 | 10 ms | 9 of 24 | 12 | 8 |
| Classical 10+0 | 20 ms | 13 of 24 | 10 | 13 |
| Classical 60+0 | 10 ms | 5 of 18 | 8 | 5 |
| Classical 60+0 | 20 ms | 4 of 18 | 13 | 11 |
| Empyrean I 10+0 | 10 ms | 14 of 24 | 15 | 8 |
| Empyrean I 10+0 | 20 ms | 14 of 24 | 8 | 14 |
| Empyrean I 60+0 | 10 ms | 6 of 18 | 11 | 4 |
| Empyrean I 60+0 | 20 ms | 10 of 18 | 8 | 10 |

The candidate does not solve this. Lag of 10 ms costs 2 seconds over 200 moves, which is outside the engine. Between the columns the games differ, so they show no ranking.

**The board that is kept, end to end.** Before the merge the packaged candidate and develop, which replays every position, got the same random sessions: 6,393 commands with games that continue, are taken back or take another way, new games, other starts with and without `ucinewgame`, repetitions, high halfmove clocks, illegal moves, refused positions and changes of options between moves (evaluator, table size, MultiPV, contempt, tables, threads). All 2,055 compared searches give the same lines apart from times, and so do 20 more after illegal moves. Three deliberately broken builds are found ([result](2026-12-29-late-move-cost-data/reuse/result.txt)).

**5. Quality of late moves.** 300 positions for each evaluator, from 12 and 15 games. Expected score given away by the move, in percentage points, valued by Stockfish 18 at depth 16:

| Move | Classical | Empyrean I |
|---|---|---|
| Played in the late phase | 2.21 | 0.26 |
| Develop with its floor of 50 ms | 0.44 | 0.21 |
| First legal move | 10.58 | 5.67 |

The late phase costs something with Classical: 1.8 percentage points a move more than develop's floor (95 percent over games 0.5 to 4.2). With Empyrean I the difference is 0.05 (0.0 to 0.2). This is the price of the limits of #603 and not of the cheaper path. It is paid only where develop would use up its clock. An emergency answer without a search would cost several times as much and save 0.7 ms.

The positions were picked by the same stamps, so a few may lie one move outside the late phase.

## Review

One independent review (Gemini Helium, high effort) of the change and of the text above the line. Nothing blocking, and nothing found against the engine change: it traced every command that touches the board. Its material finding is the wrong attribution of late stamp lines, corrected above. Of its minor findings the pipe figure, the number of logarithms, the missing probe output and the missing tests (a continued FEN, a game beyond the first size of the history, repeated spaces) are corrected. The order of two declarations in `Searcher` stays as it was measured.

## Criteria of #601

| Criterion | Result |
|---|---|
| Limits with an increment of 50 ms or more unchanged over a grid | met, `TimeManagerClockFloorTest` |
| 200 moves at the hard limit at 10+0, 60+0, 180+0 and 60+0.01 without using up the clock | met in the model of the same test |
| No side out of time at 10+0 and 60+0 without lag, lag reported | met |
| Fixed depth output unchanged | met |

## Limits

- **This is no general promise for games without an increment.** What is shown is 10+0 and 60+0 without lag, up to 200 moves a side, on one host. Every millisecond that a GUI, an adapter or a network takes from the clock is lost to the engine, and long games are still lost with 10 ms a move.
- An increment below 50 ms also gets the floors of #603. No game was played with one.
- A move of 1 to 5 ms depends on the host. On a slower or busier machine the margin at move 200 is smaller, and games beyond 200 moves a side were not played.
- The start of a thread for every search, 0.12 ms on an idle host and 0.5 ms with six games, is left as it is.
- The change of strength in play is not measured. The faster start applies to every `go`, by about 0.4 ms, and the shorter limits only without an increment or with a small one.
