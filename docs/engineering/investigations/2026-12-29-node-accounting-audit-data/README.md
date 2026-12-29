# Node accounting audit, 2026-12-29

Records behind [`docs/engineering/node-counting.md`](../../node-counting.md). Counts only. The times and rates in some of the logs come from a shared cloud machine and mean nothing.

| Files | What they are |
|---|---|
| `vex-develop-*-accounting.txt` | bench at depth 13 with `--bench-node-accounting`, develop `7b347c2b`, both evaluators |
| `vex-patched-*-d9/d11/d13.txt` | the same with a line per position, from a build with `per-position-accounting.patch`. Node counts equal the unpatched build's. The patch is a convenience and is not proposed for develop |
| `vex-f757868-*`, `vex-63c497ad-*`, `vex-v090-*` | older builds, compiled from `git archive` of those commits |
| `GoNodesProbe.java`, `vex-gonodes-probe.txt` | what `Searcher.searchNodes` counts against its limit. Run with `-Dvex.nodeAccounting=true` and the engine jar on the class path |
| `TailProbe.java`, `vex-tail-probe.txt`, `vex-uci-tail.txt`, `vex-uci-gonodes.txt` | the last `info` line against the total of the search |
| `stockfish-17.1-counters.patch`, `sf171-*.txt` | counters for Stockfish 17.1 (GPLv3) and their output on its own bench and on `vex-bench31.fen` |
| `chess22k-counters.patch`, `C22kBench.java`, `c22k-*.txt` | counters and driver for chess22k `189434c` (GPLv3) and their output |
| `summarise.py`, `summary.txt` | the ratios and the checks that all counters add up. `python3 -I summarise.py` prints `summary.txt` again |

`SHA256SUMS` lists every file of the folder.
