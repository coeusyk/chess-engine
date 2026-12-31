# Data of the record on rook and bishop against rook

For [the record](../2026-12-31-rook-bishop-classical-score.md). `SHA256SUMS` covers every file here. The scripts expect the lab folder of the study with the jars of `jars.sha256`, `lab.py`, `rook.py` and `grid.py` from [the data of the first record](../2026-12-31-retained-table-and-rook-ending-data/README.md), and the 3 to 5 men tables.

| File | Content |
|---|---|
| `rcset.py`, `same.py`, `ordinary.py` | position sets, their searches, and comparisons that have to be equal |
| `enter.py` | defended games. The version here has the corrected end of the game |
| `verdict_games.py` | the games against Stockfish read again: how each ended, the least favourable reading, losses per move |
| `cross.py` | kept scores into and out of the ending |
| `warm.py` | depth on a table that earlier searches have filled |
| `freq.py` | how often recorded games reach the ending |
| `cost.py`, `quiet_then_cost.sh` | processor time of the bench |
| `registered.sh`, `rcend.py`, `threads50.sh`, `threads_games.py` | the registered endgames and the checks with several threads, as diagnostics |
| `lane.sh`, `lane_test.sh`, `lane-old.sh`, `free.sh` | the queue, its test, the faulty version it reproduces, and the starter for a free host |
| `first-form.patch` | the first form, on #641 before its correction (`d5eccc74`) |
| `narrower-form.patch` | the final form, on the corrected #641 (`0e6d5dd4`) |
| `review-1-*`, `review-2-*` | the two reviews as asked for and answered, before the corrections |
| `records.zip` | the raw searches and games |

**Names in the records:** `alt` is #641 before its correction, `f641` after it, `combo` the first form, `root` the narrower form, `root2` the final form on the uncorrected #641, `final` the final form on the corrected one, `new` the candidate `80d662dc`, `fix` #640. `net` is Empyrean I, `h512` is `h512_s8_a`.

**Not to be used:** `void-first-attacker/` (the attacker gave its rook away), `hold-*`, `enter-*` and `control-*` (the second attacker, which failed its control) and `superseded-repetition/` (games that ended too early). They are kept as the record of these faults.
