# Data of the search efficiency study of 2026-12-29

The report is [2026-12-29-search-efficiency-gap.md](../2026-12-29-search-efficiency-gap.md).

| File | Content |
|---|---|
| `PREREGISTRATION.md` | questions, measures and reading rules, written before the first run, with four addenda |
| `HARNESS.md` | unit, counters, knock-out groups and the checks of the instrumented engines |
| `patches/` | the instrumentation of Vex develop, Vex v0.9.0, Stockfish 19 and chess22k 1.14 (`patch -p0`) |
| `vex/`, `sf19/`, `c22k/` | harness classes, the bridge that calls Stockfish's network from Java, build and run scripts |
| `corpus/corpus.py`, `corpus/tb.py` | how the position sets were drawn |
| `run_arms.py` | every arm with its options |
| `judge/` | the judging of moves, and the independent judge |
| `analyse_*.py`, `swap_scale.py`, `check/recompute.py` | the analysis, and a second computation of the headline figures without shared code |
| `results/` | their output, all figures of the report |
| `raw.tar.xz` | position sets, runs and judgements with the fields the analysis reads (written by `pack.py`) |

## Reproduce the figures

In a copy of this folder, with python-chess and numpy:

```
tar -xJf raw.tar.xz
python -I analyse_growth.py | cmp - results/growth.txt
python -I analyse_quality.py | cmp - results/quality.txt
python -I analyse_tb.py | cmp - results/tb.txt
python -I swap_scale.py | cmp - results/swap-scale.txt
python -I judge/independent.py report | cmp - results/independent.txt
python -I check/recompute.py | cmp - results/recompute.txt
```

All six were equal on 2026-12-29 from a fresh copy. `sha256sum -c SHA256SUMS` checks the files.

## Run it again

The runs need the four source trees at the commits of `HARNESS.md` with the patches applied, in `vex/src-dev`, `vex/src-090`, `sf19/src-lab` and `c22k/src-lab`, and Stockfish 18 as judge. `run_arms.py REPO SET THREADS` then writes `runs/SET/ARM.jsonl`. Every limit is a count of moves or nodes, so the load of the host changes the times and no result. The whole set took about five and a half hours on this host with 4 to 14 processes. The independent judge is Bagatur 5.5c with the jar hash in `tools/external-engines.json`.

The patches change GPL-3.0 programs: Stockfish and chess22k by their authors, Vex by this repository.
