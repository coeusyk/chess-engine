#!/usr/bin/env bash
# Shards 0 to 4 each take every fifth position of both sets and run the three builds on it with both evaluators.
# parity: 71 positions to a fixed depth, develop against the key off and on. mutants, interrupt: the planted faults.
set -euo pipefail
data=docs/engineering/investigations/2026-12-28-mate-distance-bounds-data/a417664c
case $SHARD in
mutants)
  python3 "$data/mutants.py" lab-out/mutants.txt
  exit 0 ;;
interrupt)
  sed 's/^DEVELOP = .*/DEVELOP = "7b347c2b0176e1ad3cc6994d2e038d0ccc0c6359"/' "$data/interrupt_mutants.py" > lab/interrupt_mutants.py
  python3 lab/interrupt_mutants.py lab-out/interrupt_mutants.txt
  exit 0 ;;
esac
python3 - <<'PY' > jobs.txt
import json, os
shard = os.environ["SHARD"]
if shard == "parity":
    s, n = 0, 1
    jobs = [("parity", a, ev) for ev in ("classical", "nnue") for a in ("base", "off", "on", "base-i", "both-i")]
else:
    s, n = int(shard), 5
    jobs = [(mode, a, ev) for ev in ("classical", "nnue") for mode in ("screen", "heldout")
            for a in ("base-i", "node-i", "both-i")]
for mode, arm, ev in jobs:
    name = f"{mode}.{arm}.{ev}.{s}"
    json.dump({"mode": mode, "arm": arm, "eval": ev, "k": s, "n": n}, open(f"lab-out/job-{name}.json", "w"))
    print(name)
PY
cat jobs.txt
xargs -P 4 -I{} bash -c 'timeout 5000 python3 lab/measure.py lab-out/job-{}.json lab-out/{}.jsonl && echo done {}' < jobs.txt
if [[ $SHARD == parity ]]; then
  ln -s lab-out out
  python3 "$data/parity_report.py" | tee lab-out/parity.txt
  for jar in base both; do
    java --add-modules jdk.incubator.vector -jar "lab-jars/$jar.jar" --bench 13 | grep -i 'nodes' | tail -1 | tee -a lab-out/parity.txt
  done
else
  python3 lab/shorter.py lab-out
fi
