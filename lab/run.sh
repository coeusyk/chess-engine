#!/usr/bin/env bash
# Round 6: exactness of the two distance rules. All selective pruning off, known mates in 4 or less, three arms.
set -euo pipefail
python3 - <<'PY' > jobs.txt
import json, os
jobs = [{"mode": "exact", "arm": arm, "eval": "classical", "i": i, "n": 8} for i in range(8) for arm in ("off", "noq", "checks")]
s = int(os.environ["SHARD"])
for k, j in enumerate(jobs):
    if k % 6 == s:
        name = f"{j['mode']}-{j['arm']}-{j['eval']}-{j['i']}"
        json.dump(j, open(f"lab-out/job-{name}.json", "w"))
        print(name)
PY
cat jobs.txt
xargs -P 4 -I{} bash -c 'timeout 900 python3 lab/matecost.py lab-out/job-{}.json lab-out/{}.jsonl && echo done {}' < jobs.txt
