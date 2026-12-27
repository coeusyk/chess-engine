#!/usr/bin/env bash
# Shard x runs the mutants. Shards 0 to 4 each take every fifth position of every set and run all arms on it.
set -euo pipefail
if [[ $SHARD == x ]]; then
  python3 lab/mutants.py lab-out/mutants.txt
  exit 0
fi
python3 - <<'PY' > jobs.txt
import json, os
s = int(os.environ["SHARD"])
jobs = []
for ev in ("classical", "nnue"):
    jobs += [("parity", a, ev) for a in ("base", "off", "on", "base-i", "both-i")]
    for mode in ("screen", "heldout", "after"):
        noext = () if mode == "heldout" else ("base-noext-i", "both-noext-i")
        jobs += [(mode, a, ev) for a in ("base-i", "node-i", "both-i", *noext)]
    if s == 0:
        jobs += [("named", a, ev) for a in ("base-i", "node-i", "both-i", "base-noext-i", "both-noext-i")]
for mode, arm, ev in jobs:
    name = f"{mode}.{arm}.{ev}.{s}"
    json.dump({"mode": mode, "arm": arm, "eval": ev, "k": s, "n": 5}, open(f"lab-out/job-{name}.json", "w"))
    print(name)
PY
cat jobs.txt
xargs -P 4 -I{} bash -c 'timeout 3000 python3 lab/measure.py lab-out/job-{}.json lab-out/{}.jsonl && echo done {}' < jobs.txt
python3 lab/shorter.py lab-out
