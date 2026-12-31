# Data: kept table scores and the rook ending

Belongs to [the record of 2026-12-31](../2026-12-31-retained-table-and-rook-ending.md). The scripts are kept as they ran, in a folder beside the repository. They need the run folder of the v0.10.0 qualification, python-chess and the Syzygy tables listed in [the data of the diagnosis](https://github.com/coeusyk/chess-engine/tree/docs/release-readiness-v0.10.0/docs/engineering/investigations/2026-12-30-endgame-regression-diagnosis-data), which also has `paired.py`, `run.sh` and the reference games `pop*.jsonl`.

| File | Content |
|---|---|
| `diagnostic.patch` | the switches (`diag.*` properties, all off by default) on `80d662dc`. It is the source of `tt5.jar`. `tt3.jar`, which played the held-out games, lacks only the log of old scores. `tt.jar` and `tt2.jar` are earlier states that differ in the exact evaluator |
| `jars.sha256` | `old` v0.9.0, `new` the candidate, `fix` #640, `alt` #641 |
| `task2*.sh`, `task3.sh`, `task4a.sh`, `chain2.sh`, `var.sh`, `lane.sh` | what ran, with every flag. The queues of the last night are `q1` and `q2` in the archive. `lane-times.log` there always says status 0, a fault of the script that is corrected in the copy here |
| `lab.py` | games and single searches |
| `decide.py`, `ttcmp.py`, `clock_bands.py`, `transitions.py` | the comparisons of games. `decide.py` was frozen before the held-out games |
| `causal.py`, `causal_report.py`, `causal_whole.py`, `support.py` | interventions inside one search |
| `surplus.py` | the prediction that was not tested. `log` ran, `check` failed |
| `equal.py`, `contained.py`, `alt_check.sh`, `mutate.sh` | equality of builds, and the wrong versions of the change in #641 |
| `rook.py`, `grid.py`, `static.py`, `other_endings.py` | the rook ending and the other endings |
| `mates_check.py`, `screen.sh` | `h512_s8_a`. The verdicts come from `analyze_stage1.py` of 2026-12-23 |
| `scan.py`, `probe.py`, `verify.py` | the training data. `verify.py` is the second, independent reader |
| `review-prompt.md`, `review.md` | the independent review as it was asked for and answered, before the corrections |
| `records.zip` | all games, searches, positions and logs |

In `records.zip` the folder names are SET-SEED. Held out is seed 101 (`primary` is the frozen form of #641, `alt` its built jar, `variant` both corrections together, `clear` the emptied table). `rook/keep-g-*` are 2,000,000 nodes, `keep-d-*` 20,000,000, `keep-f-*` the fresh set. Local paths were taken out of eight files. The sampled training records (4 MB) and the cache of tablebase answers are not included.

`grid.py` counts positions once. The 300 and 500 positions of rook against rook and bishop that were searched are all different. The set with a bishop against a rook has 197 different ones of 200.
