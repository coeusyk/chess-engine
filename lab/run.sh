#!/usr/bin/env bash
# One shard ($SHARD, a name from lab/shards.json). Results go to lab-out/.
# sig: the probe leaves the tree as it is. classical, nnue: collect records at a node limit and fit them.
set -euo pipefail
NET=networks/empyrean-1/empyrean-1.nnue
export NET
NODES=400000
if [ "$SHARD" = sig ]; then
  for ev in classical nnue; do for jar in base cand; do echo "$ev $jar"; done; done | xargs -P 4 -n 2 bash -c '
    v=classical; [ "$0" = nnue ] && v=$NET
    extra=""; [ "$1" = cand ] && extra="-Dvex.d2.out=/tmp/d2-sig-$0.csv"
    python3 lab/sig.py "lab-jars/$1.jar" "$v" lab/bench31.fens 13 "lab-out/sig-$0-$1.json" $extra'
  python3 - <<'PY'
import json
for ev in ("classical", "nnue"):
    a, b = (json.load(open(f"lab-out/sig-{ev}-{j}.json")) for j in ("base", "cand"))
    print(ev, "identical positions", sum(x["lines"] == y["lines"] for x, y in zip(a, b)), "of", len(a),
          "nodes", sum(x["nodes"] for x in a), sum(y["nodes"] for y in b))
PY
else
  python3 -m pip install -q numpy==2.1.3 scikit-learn==1.5.2
  ev=classical; [ "$SHARD" = nnue ] && ev=$NET
  for i in 0 1 2 3; do echo "$i"; done | xargs -P 4 -I{} \
    python3 lab/d2_collect.py lab-jars/cand.jar "$ev" $NODES {} 4 "/tmp/d2-{}.csv"
  wc -l /tmp/d2-?.csv
  python3 lab/d2_fit.py /tmp/d2-?.csv | tee "lab-out/fit-$SHARD.txt"
  gzip -c <(cat /tmp/d2-?.csv) > "lab-out/records-$SHARD.csv.gz"
fi
