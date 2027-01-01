# Data of the endgame diagnosis

Belongs to [the diagnosis of 2026-12-30](../2026-12-30-endgame-regression-diagnosis.md). The scripts are kept as they ran, in a folder beside the repository. They need the run folder of the qualification (`RUN`), python-chess, the jars of `jars.sha256` in `jars/` and the tables of `tables.sha256` in `tables/`.

| File | Content |
|---|---|
| `lab.py` | repeats recorded games, plays corpus positions and random populations, judges single moves against exact tables |
| `paired.py` | paired comparison of the populations with a sign-flip test |
| `jitter.py`, `jitter_kqkr.py` | a position at 20 node budgets from 1,810,000 to 2,190,000. The second starts from the queen against rook position of the saavedra games |
| `kbbk-*`, `ttclear.sh` | the trace of two bishops against a king. The files had no `kbbk-` prefix when they ran, in a subfolder of the lab |
| `krbkr.sh`, `d2lab.py`, `d2-skips.py` | the trace of rook against rook and bishop |
| `rootgate.sh` | the checks of the prototype |
| `kbbk-and-gates.patch`, `rook-bishop.patch` | the diagnostic builds, on `80d662dc`. Every switch is off unless a `diag.` property is set. `diag.root.gate` is the correction described in the record, `diag.cont.gate` with `diag.late.gate` the wider form |
| `run.sh` | two slots at low priority for every engine process |
| `records.zip` | every game and search, with the logs. `pop*.jsonl` are the populations, `quality.jsonl` and `d3-quality.jsonl` the single moves, `diag-skeptic/` the runs of the second pair |

In `quality.jsonl` the field `nodes` is the count of the search, because the search overwrote the budget. The blocks are in the order of `quality.log`: four of 150 (rook ending, 2,000,000), four of 300 (two bishops, 2,000,000) and two of 80 (rook ending, 20,000,000).

Local tables round distances by up to one ply, so a win that the fifty-move rule takes away at exactly the limit can count one ply late. This is the same for every build. The corpus games use the online service of the registered tool.
