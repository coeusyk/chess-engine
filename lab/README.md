# Search lab

Temporary and never merged. Runs deterministic search diagnostics of an experimental branch on GitHub Actions, for the hours in which the development host plays a registered match and may run no engine.

- This branch, `lab/mate-distance-7b347c2b`, repeats the known-mate measurement of the mate distance bounds on develop `7b347c2b` (merge `d9600555`), with the harness of `lab/mate-distance-a417664c`. A push runs `lab.yml`: `build.sh` builds develop, the merged candidate and the candidate without its move bound, each with the counts of `instrument.py`; `run.sh` searches the screen and the held-out set at 1,000,000 calls with both evaluators in five shards; the last job prints every result to its log (`aggregate.py`). Three more shards run the fixed depth parity, the planted faults of the rule and the planted faults of an interrupted verification.
- Only results that do not depend on the clock count: moves, scores, lines, node counts, call counts at fixed nodes or fixed depth with one thread. Times from a shared runner are not evidence.
- `sig.py JAR classical|NETWORK FENS DEPTH OUT.json [jvm args]` records every line of a fixed-depth search.
- `mates.py STEP1.py JAR NETWORK lab/mates.tsv classical|nnue I N NODES OUT.jsonl` runs shard I of N of the 1,070 positions of the known-mate screen. `STEP1.py` is `docs/engineering/investigations/2026-12-18-empyrean-1-qualification-data/step1.py`.
- `bench31.fens` are the bench positions, `middle40.fens` 40 middlegame positions, `mates.tsv` the known-mate set.
