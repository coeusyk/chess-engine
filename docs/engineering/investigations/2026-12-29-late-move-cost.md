# What a late move costs without an increment

Issue #601. Status: registered, results follow below the line.

## Question

With the rule of #603 the last moves of a long game without an increment each take a few milliseconds, although their limits are 1 to 5 ms. A reserve of 200 ms (#628) did not cover them. Where does the time go, and can a move be made cheaper?

## Where the time goes

An instrumented build of develop `8a1e33a5` with the rule of #603 stamps nine points between reading `position` and writing `bestmove`. The driver of #601 plays the same 24 games at 10+0 as before on native Windows, six at a time. Late moves are those with a hard limit of 5 ms or less.

| Part, mean in ms | Classical, 1,618 moves | Empyrean I, 1,630 moves | Classical, one game at a time | Empyrean I, one game at a time |
|---|---|---|---|---|
| Replay of the whole game from `position` | 1.74 | 1.75 | 1.18 | 1.13 |
| New searcher and evaluator | 0.86 | 1.08 | 0.51 | 0.59 |
| **Search** | **0.60** | **0.48** | **0.73** | **0.96** |
| Start of the search thread | 0.48 | 0.49 | 0.12 | 0.12 |
| `go`: parsing, copy of the board, legal moves, limits | 0.11 | 0.12 | 0.04 | 0.05 |
| Bookkeeping of network and table, writing the answer | 0.07 | 0.09 | 0.03 | 0.03 |
| Whole move, seen by the driver | 4.00 | 4.18 | 2.65 | 2.94 |

- The engine controls nearly all of it. Pipes and the driver take 0.1 ms or less.
- The replay grows with the game: 1.4 ms before ply 160 and 2.4 ms after ply 340.
- Of 0.49 ms for a new searcher 0.41 ms compute 28,000 logarithms for the table of late move reductions, the same ones every time (probe in the data folder, one machine, warm).
- Six games at once cost about 1.3 ms a move over one game alone. That is the machine.
- Stamps of two processes differ by up to several ms in 10 of 48 loaded engines. The loaded columns therefore use differences inside one process and the driver's own total.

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
