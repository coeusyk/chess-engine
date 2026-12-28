# Node counts in Vex, Stockfish and chess22k

Written 2026-12-29 against Vex develop `7b347c2b`, Stockfish 17.1 and master `2d917461`, and chess22k `189434c`. Every figure here is a count. No speed was measured.

## The rule

Vex `nodes` and `nps` are a different unit from Stockfish's and chess22k's. Never set them side by side.

- Vex `nodes` are alpha-beta calls that reach move generation, on the main thread.
- Stockfish and chess22k `nodes` are moves made on the board, on all threads.

The Vex figure in their unit is **moves**: root, main search, singular and quiescence moves, without null moves and without the generator's legality probes. One command prints it, on the line `Node-accounting-moves`:

```
java --add-modules jdk.incubator.vector -jar engine-uci/target/engine-uci-0.9.0.jar --bench-raw 13 --bench-node-accounting
```

Add `--eval-type NNUE --eval-file networks/empyrean-1/empyrean-1.nnue` for Empyrean I.

There is no fixed factor between the two units. On the 31 bench positions at depth 13:

| Vex evaluator | nodes | moves | moves per node, suite | min | median | max |
|---|---:|---:|---:|---:|---:|---:|
| Classical | 4,119,334 | 13,914,028 | 3.38 | 2.42 | 3.14 | 6.32 |
| Empyrean I | 4,010,286 | 12,458,537 | 3.11 | 2.09 | 2.89 | 4.10 |

Four things the rule does not fix:

- The figure exists for the bench only, on one thread. Nothing under `go`, in a match or with `Threads` above 1 can be compared with another engine's nodes. With 4 threads the printed Vex `nodes` covered less than a tenth of the moves made in two trial runs.
- Vex's last `info` line is not the total of the search. When a search is cut off before the current iteration has finished its first root move, no line is printed for that iteration. After `go nodes 300000` from the start position (`Hash` 16) the last line says 72,039 nodes, and the search had counted 84,616. Take totals from the bench.
- The trees differ. "Depth 13" is another tree in each engine, so moves per second on different trees does not rank engines by the cost of a move.
- Bench totals differ in more than the unit. Vex starts each position with an empty table. Stockfish's `bench` keeps one table through its own list of positions.

## What each engine prints

| | Vex | Stockfish | chess22k |
|---|---|---|---|
| UCI `nodes` | alpha-beta calls that reach move generation, main thread | moves made by the search, all threads | moves made through `doMove`, all threads |
| UCI `nps` | that count over elapsed time | that count over elapsed time | that count over elapsed time |
| `go nodes N` | stops after N entries of main search and quiescence together, shared by all threads | stops once `nodes` reaches N, checked at intervals, so it overshoots | not supported, silently ignored |
| Counter | `Searcher.java:1628` | `search.cpp:779` (17.1: `:948`, `:1188`, `:1698`) | `ChessBoard.java:111` |

`--bench` and the UCI `bench` command print Vex's UCI `nodes`, summed over the positions.

## Event by event

"In" means that the move leading there was counted when it was made, and the event adds nothing.

| Event | Vex `nodes` | Vex `moves` | Stockfish `nodes` | chess22k `nodes` |
|---|---|---|---|---|
| Root position | no | no | no | no |
| Move made at the root | no | yes | yes | yes |
| Entry of main search | only if it reaches move generation | in | in | in |
| Entry of quiescence | no | in | in | in |
| Main search hands over to quiescence at depth 0 | no | in | in | in |
| Transposition table cutoff | no | in | in | in |
| Early returns (reverse futility, razoring, null move cutoff, ProbCut) | no | in | in | in |
| Move pruned before it is made | no | no | no | no |
| Illegal pseudo-legal move | filtered inside the generator, not counted | no | no (17.1 rejects it first, master generates legal moves only) | no |
| Null move itself (the search below it counts as usual) | no | no, separate field | no | no |
| Singular or excluded search | its calls that reach move generation | yes | yes | no such search |
| Re-search (LMR, PVS, aspiration) | subtree counted again | subtree counted again | same | same |
| Move made in quiescence | no | yes | yes | yes |
| ProbCut move | no ProbCut | no ProbCut | yes | no ProbCut |
| Make and unmake for a legality test | no | no, separate field | none made | none made |
| Helper threads | not in `info nodes` | bench is one thread | summed | summed |
| Perft | separate code, no counter | no | `go perft` prints leaf paths as "Nodes searched" | test programs only |
| Tablebase hit | no | in | in, with `tbhits` apart | no tablebase code |
| Moves made to rebuild the principal variation | none | none | not counted | counted, about 0.1% |

Vex, in `Searcher.java`: root move `:1299`, move loop `:1775`, singular `:2294`, quiescence moves `:2597`, `:2679` and `:2742`, null move `:1597`, quiescence entry `:2558`, budget `:1444` and `:2564`. Legality probes are in `MovesGenerator.java:152` and `:1017`. Stockfish 17.1, in `search.cpp`: the wrappers `do_move` (`:557`) and `do_null_move` (`:566`) count nothing, and `pos.legal` rejects at `:940`, `:1009` and `:1644`. chess22k: `doNullMove` `ChessBoard.java:85`, sum over threads `ChessBoardUtil.java:233`, principal variation moves `PVUtil.java:13` and `:25`. Line numbers are those of the commits named at the top.

## `go nodes` is a third unit in Vex

The budget is charged at every entry of main search and of quiescence. A position handed from one to the other is charged twice, at depth 0 and in a razoring probe.

Through the Java call `Searcher.searchNodes` with a budget of 100,000 and a 16 MB table, the start position reports 28,015 `nodes` and makes 74,107 moves. Kiwipete reports 15,832 and makes 83,845. Over UCI the figures differ slightly with `Hash`, for example 28,080 for the start position at the default 64 MB. Stockfish 17.1 given `go nodes 100000` stopped at 100,061 of its own nodes.

So the same `go nodes N` gives the two engines different amounts of work. At depth 13 Vex makes 4.49 entries per reported node with Classical (3.25 to 10.39 by position) and 4.00 with Empyrean I (2.66 to 6.47). Moves are 0.75 and 0.78 of the entries.

## Why one factor is wrong

It changes with depth (suite value, range over the positions):

| Depth | Classical | Empyrean I |
|---|---|---|
| 9 | 3.86 (2.28 to 7.23) | 3.38 (2.11 to 5.21) |
| 11 | 3.38 (2.30 to 4.72) | 3.15 (2.11 to 4.41) |
| 13 | 3.38 (2.42 to 6.32) | 3.11 (2.09 to 4.10) |

It changes with the build (depth 13):

| Build | Classical nodes | Classical moves | per node | Empyrean I per node |
|---|---:|---:|---:|---:|
| `f757868` (accounting added, #473) | 4,439,253 | 19,500,605 | 4.39 | not run |
| `v0.9.0` | 4,393,349 | 18,915,192 | 4.31 | 4.30 |
| `63c497ad` | 4,387,839 | 18,770,609 | 4.28 | 4.27 |
| `7b347c2b` | 4,119,334 | 13,914,028 | 3.38 | 3.11 |

From `v0.9.0` to `7b347c2b` the reported nodes with Classical fell 6 percent and the moves fell 26 percent. A pruning change moves the two counts by different amounts, so the reported node count alone understates what such a change saves.

The other engines have factors of their own. Counting the search calls that reach the move loop, Stockfish 17.1 makes 2.84 moves per call on Vex's 31 positions (2.41 to 4.41) and chess22k 4.54 (3.01 to 7.02).

## Older figures that rest on this

The 4.39 was right for its build. Multiplied with a current `nps` it overstates moves per second by 30 percent (Classical) or 41 percent (Empyrean I). It is used in:

- `dev-entries/phase-23.md:721` and `:753`
- `docs/engineering/investigations/2026-12-10-runtime-candidates-time-to-depth-data/MANIFEST.md:16`
- `docs/engineering/investigations/2026-12-15-tenfold-efficiency-research.md:102`, `:119` and `:145`
- `docs/architecture/research/2026-12-10-tt-architecture-research.md:45` and `:52`
- `docs/superpowers/plans/2026-12-15-tenfold-efficiency-research.md:18`, `:30` and `:31`
- `docs/superpowers/plans/2026-12-20-throughput-initiative-evidence.md:20`

These mix units or need care, under `docs/engineering/investigations/` unless a path says otherwise:

- `2026-12-06-v070-parameter-quality-assessment.md:442` sets Vex nodes to depth beside Stockfish nodes to depth, and `:433` compares `nps` between groups of positions. Moves per node varies by position, so that gap is not a difference in the cost of a move.
- `2026-12-09-chess22k-comparative-assessment-data/assessment.txt:149` proposes counting in `Board.makeMove` to match chess22k. That would add the generator's legality probes, 2 to 3 percent.
- `2026-12-15-tenfold-efficiency-research.md:145` puts "about 2 million moves per second" beside the nodes per second of Dumb and Leorik, whose counting rules were not established.
- `2026-12-28-where-the-search-effort-goes.md:50` gives 5.37 and 5.38 calls per node, and 4.49 and 4.36 without the double count at the horizon. All reproduce on `63c497ad`. On `7b347c2b` the same measures are 4.49 and 4.00, and 3.59 and 3.19. The two 4.49 are different measures.
- `README.md:101`, `CHANGELOG.md:17` and `:38`, and `docs/releases/v0.9.0-release-body.md:12` say that Empyrean I searches 0.86 times the nodes per second of Classical. At `v0.9.0` both made 4.3 moves per node, so that held for moves too. On `7b347c2b` a ratio of reported `nps` reads about 9 percent above the ratio of moves.

## How it was checked

The counts come from counters that were already in Vex and from temporary counters added to copies of Stockfish 17.1 and chess22k. In all three engines the counters add up without a remainder. The Stockfish copy still reports the official bench of 2,030,154, and the chess22k copy gives the same nodes, best move and score as the original on all 31 positions. A second pass put its own counters into `Board.makeMove` and into Stockfish's `Position::do_move` and got the same totals.

The records, patches and small drivers are in [`investigations/2026-12-29-node-accounting-audit-data`](investigations/2026-12-29-node-accounting-audit-data/README.md).

Limits: Stockfish master was read and not run, since its network could not be downloaded here. chess22k was compiled with `javac` and driven by a small harness. All runs used one thread and no tablebases, except the 4 thread trials named above.
