#!/usr/bin/env bash
# Mate cost study. Shard $SHARD (0..5) runs every sixth job, four at a time.
set -euo pipefail
python3 - <<'PY' > jobs.txt
import json, os
jobs = []
for ev in ("classical", "nnue"):
    for arm in ("base", "off", "mdp", "noq", "stop", "prune"):
        jobs.append({"mode": "parity", "arm": arm, "eval": ev, "i": 0, "n": 1})
for mode, n in (("named", 1), ("after", 1), ("screen", 4)):
    for i in range(n):
        for ev in ("classical", "nnue"):
            for arm in ("off", "mdp", "noq", "stop", "prune"):
                jobs.append({"mode": mode, "arm": arm, "eval": ev, "i": i, "n": n})
s = int(os.environ["SHARD"])
for k, j in enumerate(jobs):
    if k % 6 == s:
        name = f"{j['mode']}-{j['arm']}-{j['eval']}-{j['i']}"
        json.dump(j, open(f"lab-out/job-{name}.json", "w"))
        print(name)
PY
cat jobs.txt
xargs -P 4 -I{} bash -c 'python3 lab/matecost.py lab-out/job-{}.json lab-out/{}.jsonl && echo done {}' < jobs.txt
