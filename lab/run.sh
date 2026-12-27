#!/usr/bin/env bash
# One shard ($SHARD, "1".."6" from lab/shards.json): one sixth of the 71 positions, both evaluators, Hash 16 and 128.
# Shard "1" first checks that the instrumented build, with its switches off and with statistics on, gives develop's lines.
set -euo pipefail
NET=networks/empyrean-1/empyrean-1.nnue
BUDGET=$(cat lab/budget)
VARIANTS=$(cat lab/variants)
export NET BUDGET VARIANTS CHUNK=$((SHARD - 1))
if [ "$SHARD" = 1 ]; then
  for ev in classical nnue; do for jar in base cand stats; do echo "$ev $jar"; done; done | xargs -P 4 -n 2 bash -c '
    v=classical; [ "$0" = nnue ] && v=$NET
    if [ "$1" = stats ]; then python3 lab/sig.py lab-jars/cand.jar "$v" lab/bench31.fens 13 "lab-out/sig-$0-$1.json" -Dlab.stats=true
    else python3 lab/sig.py "lab-jars/$1.jar" "$v" lab/bench31.fens 13 "lab-out/sig-$0-$1.json"; fi'
  python3 - <<'PY'
import json
for ev in ("classical", "nnue"):
    base = json.load(open(f"lab-out/sig-{ev}-base.json"))
    for j in ("cand", "stats"):
        b = json.load(open(f"lab-out/sig-{ev}-{j}.json"))
        print(ev, j, "identical positions", sum(x["lines"] == y["lines"] for x, y in zip(base, b)), "of", len(base))
PY
fi
printf '%s\n' "classical 16" "classical 128" "nnue 16" "nnue 128" | xargs -P 4 -n 2 bash -c '
  v=classical; [ "$0" = nnue ] && v=$NET
  python3 lab/study.py "$v" "$1" "$CHUNK" "$BUDGET" "$VARIANTS" "lab-out/study-$0-$1-$CHUNK-$BUDGET.jsonl"'
