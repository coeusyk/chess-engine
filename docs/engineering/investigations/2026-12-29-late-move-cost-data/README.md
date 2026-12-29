# Data of the late move measurement

Record: [2026-12-29-late-move-cost.md](../2026-12-29-late-move-cost.md). Native Windows, 2026-12-29.

- `no_increment.py`: the script of #601, unchanged. `session.ps1` ran all registered settings, `session.txt` is its output without local paths, `games/` has one line for each game.
- `late_diag.py`, `run-diag.ps1`, `split.py`: the driver with stamps and its evaluation. `stamps/diag-*` is develop `8a1e33a5` with the rule of #603, `stamps/after-*` the candidate, `p6` with six games at a time and `p1` with one. `stamps/stamps.patch` is the instrumentation, `stamps/Cost.java` the probe of the parts of a searcher with its output `cost.txt` (WSL).
- `stamps/split.txt` is the output of `split.py` for all eight files. Under load a stamp line can reach `late_diag.py` too late and is then written to the next row of that engine. `split.py` leaves such rows out.
- `bench/`: the runs of the time to depth gate, judged with `tools/bench_gate.py`.
- `quality/`: `quality.py` with its two results and `First.java`, which gives the first legal move, and `fixed.py`, the comparison of fixed searches (both WSL).
- `reuse/`: random UCI sessions sent to develop and to the candidate (`Streams.java`, `compare.py`) with their result.
- Openings: `noob_3moves.epd`, not copied here. The held-out openings are the same script's choice after the first 1,234 lines were dropped. None is in the original sample.

`SHA256SUMS` covers every other file of this folder.
