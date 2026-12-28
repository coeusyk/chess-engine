#!/usr/bin/env bash
# Shards 0 to 4 each take every fifth position of both sets and run the three builds on it with both evaluators.
set -euo pipefail
python3 - <<'PY' > jobs.txt
import json, os
s = int(os.environ["SHARD"])
jobs = [(mode, a, ev) for ev in ("classical", "nnue") for mode in ("screen", "heldout")
        for a in ("base-i", "node-i", "both-i")]
for mode, arm, ev in jobs:
    name = f"{mode}.{arm}.{ev}.{s}"
    json.dump({"mode": mode, "arm": arm, "eval": ev, "k": s, "n": 5}, open(f"lab-out/job-{name}.json", "w"))
    print(name)
PY
cat jobs.txt
xargs -P 4 -I{} bash -c 'timeout 3000 python3 lab/measure.py lab-out/job-{}.json lab-out/{}.jsonl && echo done {}' < jobs.txt
python3 lab/shorter.py lab-out
