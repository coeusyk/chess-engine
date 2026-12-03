# Time management candidates on game clocks (2026-12-03)

Issue #356. Three changes to how the search spends its time were built as separate branches off the same base, and this note records how each one behaves on the clocks of played games, and the commands I would use to test their strength. No match has been run.

## The candidates

| branch | commit | change |
|---|---|---|
| `feat/time-management-instrumentation` | `cb9a39a` | baseline: TIMEDIAG output and the measurement tool, no behavior change |
| `fix/stability-scale-move-identity` | `1f37858` | the move stability comparison used reference equality on `Move`, which has no `equals`, so a repeated best move always counted as changed and the 0.85 and 0.75 scales were unreachable. It now uses `Searcher.sameMove` |
| `feat/safe-partial-root-result` | `4523626` | when a root pass is cut off, return the best move of that pass when its score is exact, instead of the previous depth's move |
| `feat/iteration-start-policy` | `4ba740d` | do not start an iteration that the elapsed time and the last iteration's cost say cannot finish before the soft limit |

All four descend from `develop` at `f74a264`, so none of them contains the RFP or persistent history work.

## Method

`tools/time_diag_measure.py --pgn` replays 300 positions from the games of the persistent-history SPRT after a warm-up of 20 searches, gives each the clock the game had at that move (5+0.05 games, mean clock 2,045 ms at the move) and parses the TIMEDIAG line. Each build ran twice, once in each order. The host has 16 cores and one unrelated pytest was running at about 20 percent of one core.

## Results

| build | time per move, rounds 1 and 2 | completed depth | last iteration cut | other |
|---|---|---|---|---|
| baseline | 122.7 / 121.1 ms | 9.46 / 9.52 | 57 / 53 percent | |
| stability fix | 97.7 / 97.6 ms | 9.27 / 9.30 | 25 / 26 percent | scale below 1.0 in 87 percent of searches |
| safe partial root | 122.4 / 121.8 ms | 9.50 / 9.51 | 56 / 53 percent | adopted 32 / 29 percent, changed the move 6.0 / 5.7 percent |
| iteration start | 91.0 / 93.1 ms | 9.15 / 9.15 | 18 / 20 percent | iteration skipped 56 / 52 percent, 11 percent of the soft limit unused |

The two rounds agree within about 3 percent on every build. In all eight runs the longest search ended 0 ms past its hard limit, none ended more than 15 ms past it, and every search returned a move.

The stability fix and the iteration start policy both spend less time per move and give up a fraction of a ply. Whether that is a gain depends on what the time is worth elsewhere in the game, which only a match can say. The partial root result keeps the time and the depth and changes the returned move in about one search in seventeen.

## Test results

On `feat/safe-partial-root-result` engine-core runs 610 tests and engine-uci 110, with 6 and 8 skipped and no failures. On `feat/iteration-start-policy` the first run had one failure in 611: `RequestOriginTimingTest.searchSpendsItsBudgetFromTheRequestOrigin` asserted that elapsed time reached the whole 300 ms movetime, and with the policy the search ended at 273 ms because the next iteration could not finish. The first assertion of that test (the search ran under 200 ms of wall time with about 50 ms left) is the one that proves the budget runs from the request origin, and the second now checks that elapsed time counts from the origin (at least 250 ms). The test passes after that change (`4ba740d`). I have not rerun the whole suite since the one-assertion edit.

## Strength validation commands (not run)

The baseline for all three is the instrumentation build, which has the behavior of `develop`. Run them one at a time on native Windows, never beside another match, with the same preflight and monitoring as the earlier SPRTs, and keep `prepared-arguments.json` for each as the identity record. `<assets>` is the folder holding the jars and their checksums.

```
.\tools\sprt.ps1 -New <assets>\tm-partial.jar   -Old <assets>\tm-base.jar -Tag tm-partial-root   -Elo0 0 -Elo1 5 -TC "5+0.05" -Concurrency 6 -EngineThreads 1 -StrictInputs -OpeningsFile tools\noob_3moves.epd -MaxGames 30000
.\tools\sprt.ps1 -New <assets>\tm-stability.jar -Old <assets>\tm-base.jar -Tag tm-stability-fix  -Elo0 0 -Elo1 5 -TC "5+0.05" -Concurrency 6 -EngineThreads 1 -StrictInputs -OpeningsFile tools\noob_3moves.epd -MaxGames 30000
.\tools\sprt.ps1 -New <assets>\tm-iterstart.jar -Old <assets>\tm-base.jar -Tag tm-iteration-start -Elo0 0 -Elo1 5 -TC "5+0.05" -Concurrency 6 -EngineThreads 1 -StrictInputs -OpeningsFile tools\noob_3moves.epd -MaxGames 30000
```

Alpha and beta stay at the defaults of 0.05. The order I would run them in is the partial root result first (same time, same depth, a different returned move: the cleanest test), then the stability fix, then the iteration start policy. A pair of changes that both save time may not add, so a candidate that passes should be rerun against the new baseline before the next one is tested.

The jars are built with `mvn -pl engine-core,engine-uci -am package -DskipTests` on each branch (the test suites above are the check for the same commits), and the SHA-256 of each goes in the checksum file next to them.
