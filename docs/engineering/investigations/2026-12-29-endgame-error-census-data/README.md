# Endgame error census, records

For [`2026-12-29-endgame-error-census.md`](../2026-12-29-endgame-error-census.md).

The scripts ran from fixed folders. `@REPO@` stands for the repository at `7b347c2b`, `@SHARED@` for a folder with the tables, python-chess 2.1.0, Fathom, Stockfish 17.1 and the engine jar, `@WORK@` for scratch space. Replace them before running.

The tables are not here. Those with 3 and 4 men come with python-chess. Those with 5 were made with the generator of https://github.com/syzygy1/tb. All 75 equal its published checksums. `census/tables5_full.txt` names them. `census/tables5.txt` names the 26 of the first count, which the analysis of causes uses, and `census/tables5_extended.txt` the 58 of a run in between.

| Folder | Content |
|---|---|
| `census` | inventory of the PGN files, removal of duplicates, replay (`pass1.py`), judging of every move with the tables (`pass2.py`), totals (`aggregate.py`). `out_full` has every error of the full count with position, move, clock, outcome before and after. `out` is the same for the first count, and the error numbers in `cause` refer to it |
| `cause` | searches of the error positions at three budgets, static scores, play-outs of the four-man positions, probing inside the search. `raw` has the outputs. The label "evaluation" in these files was withdrawn, see the page |
| `check` | the independent check: its own replay (`recount*.py`), comparison with the census (`compare_all.txt` for the full count), Fathom on 20 errors, the split of causes by kept outcome (`keepsplit.txt`) and the test of the evaluation label (`evalclass.txt`) |
| `kbnk` | bishop and knight against king with and without a term for the right corner: patch, player, 25 positions, both results. Both builds are develop `da1ae749`. `tables-*` is the proof of concept of #524 with tables of 4 men |

`SHA256SUMS` lists every file.
