#!/usr/bin/env bash
# Round 2. Shard 5 runs the engine test suites (alone) and the Stockfish check. Shards 0..4 run every fifth job, four at a time.
set -euo pipefail
if [ "$SHARD" = 5 ]; then
  sudo apt-get update -qq && sudo apt-get install -y -qq stockfish > /dev/null
  python3 lab/sfcheck.py | tee lab-out/sfcheck.txt
  mvn -B -ntp -pl engine-core,engine-uci -am test > lab-out/mvn-test.txt 2>&1 || echo "suite exit $?"
  grep -E "Tests run:|FAIL|BUILD" lab-out/mvn-test.txt | grep -E "FAIL|ERROR|BUILD|^\[INFO\] Tests run|^\[WARNING\] Tests run" | tail -60
  exit 0
fi
python3 - <<'PY' > jobs.txt
import json, os
jobs = []
for ev in ("classical", "nnue"):
    for arm in ("nt", "nt+mdp", "lq", "lq+mdp"):
        jobs.append({"mode": "named", "arm": arm, "eval": ev, "i": 0, "n": 1})
for arm in ("off", "noq", "mdp", "stop", "prune"):
    jobs.append({"mode": "named", "arm": arm, "eval": "nnue", "i": 0, "n": 1})
for arm in ("off", "noq", "prune"):
    jobs.append({"mode": "named", "arm": arm, "eval": "classical", "i": 0, "n": 1})
for i in range(2):
    for ev in ("classical", "nnue"):
        for arm in ("nt", "nt+mdp", "lq", "lq+mdp"):
            jobs.append({"mode": "screen", "arm": arm, "eval": ev, "i": i, "n": 2})
s = int(os.environ["SHARD"])
for k, j in enumerate(jobs):
    if k % 5 == s:
        name = f"{j['mode']}-{j['arm']}-{j['eval']}-{j['i']}"
        json.dump(j, open(f"lab-out/job-{name}.json", "w"))
        print(name)
PY
cat jobs.txt
xargs -P 4 -I{} bash -c 'python3 lab/matecost.py lab-out/job-{}.json lab-out/{}.jsonl && echo done {}' < jobs.txt
