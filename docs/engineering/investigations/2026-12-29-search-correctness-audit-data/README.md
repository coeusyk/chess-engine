# Search correctness audit, records

For [`2026-12-29-search-correctness-audit.md`](../2026-12-29-search-correctness-audit.md), on develop `7b347c2b`.

The scripts were written for one session and ran from fixed folders. Four placeholders stand for them: `@M2@` is the local Maven repository, `@REPO@` is the repository, `@SHARED@` holds the engine jar, a Python environment with python-chess, Stockfish 17.1 and the 3 and 4 man Syzygy tables, and `@WORK@` is a scratch folder with these files. Replace them before running. Lines that a Java launcher prints about its options were removed from the logs. Times and rates in the logs come from a shared cloud machine and mean nothing.

| Folder | Content |
|---|---|
| `mate-and-table` | `fuzz.py` writes the searches, `verify.py` and `vmoves.py` check every mate line, `repro_q50.py` shows defect 1 on 12 positions, `check_*.py` are the second look. `out/` has all outputs, larger ones compressed. `bad_*.jsonl` are the claims that failed or stayed open |
| `draws` | `drawref.py` is the reference for the draw rules, `rootdraw.py`, `twofold.py`, `fifty*.py` and `longgame.py` drive UCI, `*.java` call the board and quiescence directly. `check/` is the second look, with the three candidate corrections it tested |
| `interruption` | `CutHarness.java` cuts searches, `PrefixHarness.java` compares writes and needs `instrumentation.patch`, `uci_fuzz.py`, `uci_chaos.py` and `quit_test.py` drive UCI, `TtStress.java` stresses the table |
| `pruning` | `repro_delta.py` shows defect 2, `C4QScan.java` and `C4DeltaFreq.java` count it, `C4Mirror.java` and `C4Inc.java` are the mirror and evaluation checks. They need `hooks.patch`, which is for the study only. `check/` holds the exact references of the second look |

`SHA256SUMS` lists every committed file. The logs of 31 runs under `interruption/` and `mate-and-table/out/` were left out of the repository by its ignore rule for `*.log`, which the first version of the list did not show. Their hashes are in `NOT-COMMITTED.sha256`, so that a recovered log can be checked. Until then the figures that rest on them alone, the counts of cuts and of the UCI runs, are in the document without their raw output.
