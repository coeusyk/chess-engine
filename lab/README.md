# Search lab

Temporary and never merged. Runs deterministic search diagnostics of an experimental branch on GitHub Actions, for the hours in which the development host plays a registered match and may run no engine.

- Push to `lab/<study>`. The workflow `lab.yml` builds the branch (`lab-jars/cand.jar`) and develop `22735a51` (`lab-jars/base.jar`), runs `lab/run.sh` once for each name in `lab/shards.json` with that name in `$SHARD`, and keeps `lab-out/` as the artifact `lab-out-<shard>` for 14 days.
- Only results that do not depend on the clock count: moves, scores, lines, node counts, call counts at fixed nodes or fixed depth with one thread. Times from a shared runner are not evidence.
- `sig.py JAR classical|NETWORK FENS DEPTH OUT.json [jvm args]` records every line of a fixed-depth search.
- `mates.py STEP1.py JAR NETWORK lab/mates.tsv classical|nnue I N NODES OUT.jsonl` runs shard I of N of the 1,070 positions of the known-mate screen. `STEP1.py` is `docs/engineering/investigations/2026-12-18-empyrean-1-qualification-data/step1.py`.
- `bench31.fens` are the bench positions, `middle40.fens` 40 middlegame positions, `mates.tsv` the known-mate set.
