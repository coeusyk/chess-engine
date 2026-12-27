#!/usr/bin/env bash
# Round 3: the clip in alpha-beta plus "only checks can still raise alpha" (arm checks). Every sixth job per shard.
set -euo pipefail
python3 - <<'PY' > jobs.txt
import json, os
jobs = []
for ev in ("classical", "nnue"):
    for arm in ("base", "off", "checks"):
        jobs.append({"mode": "parity", "arm": arm, "eval": ev, "i": 0, "n": 1})
    for mode in ("named", "after"):
        jobs.append({"mode": mode, "arm": "checks", "eval": ev, "i": 0, "n": 1})
for i in range(6):
    for ev in ("classical", "nnue"):
        jobs.append({"mode": "screen", "arm": "checks", "eval": ev, "i": i, "n": 6})
s = int(os.environ["SHARD"])
for k, j in enumerate(jobs):
    if k % 6 == s:
        name = f"{j['mode']}-{j['arm']}-{j['eval']}-{j['i']}"
        json.dump(j, open(f"lab-out/job-{name}.json", "w"))
        print(name)
PY
cat jobs.txt
xargs -P 4 -I{} bash -c 'python3 lab/matecost.py lab-out/job-{}.json lab-out/{}.jsonl && echo done {}' < jobs.txt
