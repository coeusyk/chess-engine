# Local Syzygy tables, records

For [`2026-12-29-local-syzygy-probing.md`](../2026-12-29-local-syzygy-probing.md).

The scripts ran from fixed folders. `@REPO@` stands for the repository, `@SHARED@` for a folder with the reference tables, python-chess, Fathom and the engine jar, `@WORK@` for scratch space. Replace them before running. Times in the logs come from a shared cloud machine and mean nothing.

The reference tables are not here. The set of 3 and 4 men comes with python-chess. The tables of 5 men were made with the generator of https://github.com/syzygy1/tb. All 75 equal its published checksums (`decoder/checksums-*.txt`). The expected values are written by `gen_diff.py` with a fixed seed.

| Folder | Content |
|---|---|
| `decoder` | `gen_diff.py` writes positions and the values of python-chess, `Diff.java` compares the Java prober with them or with Fathom's output. `diff_*.log` are the results by table, `diff_pawn_tables.log` for 5 men with pawns on both sides. `fake_ep.py`, `split_fake.py`, `widen.py` and `wide_py.py` build the constructed tables for the two cases that no small table has |
| `root` | `rank.c` prints the moves that Fathom keeps, `RankDiff.java` those of Vex, `gen.py` and `gen_ep.py` the positions. `rankdiff*.txt` are the results |
| `conversion` | `convert.py` plays the four-man positions against the longest table defence, `summary.py` counts the games in the `.jsonl.gz` files. `*-tables` is with `SyzygyPath`, `*-notables` without, `*-draws2` the drawn positions against an attacker that keeps its material, `pilot-*` the four endings of 2026-12-15. `bishop_knight.py` and `tables-*-200k.txt`: bishop and knight against king with tables of 4 men |
| `cost` | probe counts, bytes and mapped files, and the bench node lines of develop and of the branch |
| `online-root` | the end to end run for `fix/syzygy-root-answers`: a local stand-in for the server with a delay, and the driver |
| `check` | harnesses of the second check, for the decoder and for the search |
| `semantics` | `survey.md`: the implementations that were read, with file and line. `hooks-on-develop.md`: the existing hooks, tested with exact answers, with the scripts and the patch used |

`stage1` holds the engine check of the first stage: `syzygy_check.py`, `ordinary_search.py` and `SyzygyCost.java` with their Windows and Linux outputs, the 1,010 positions, the answers, and the hashes of the 40 table files, which are not in the repository. `stage1/fathom` compares the packaged engine with the C source. The files named `*-final` are from the final build.

`SHA256SUMS` lists every file but itself. Nine `*.log` files of `decoder` are not here, because the repository ignores that ending. They are in the commit [`706a5450`](https://github.com/coeusyk/chess-engine/commit/706a5450b32a5065d0febc61ab58f2adc727315e) (tag `archive/evidence-cloud-logs-621`), whose `LOGS-MANIFEST.md` names the source of each. Five were written before the decoder was committed. `NOT-COMMITTED.sha256` has the hashes, and all nine files match. The acceptance of the first stage rests on `stage1/fathom` instead.
