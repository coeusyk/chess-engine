#!/usr/bin/env bash
# One shard ($SHARD, a name from lab/shards.json). Results go to lab-out/. Replace the body for each study.
# This default checks the instrument: the lines of both jars on the 31 bench positions at depth 13, both evaluators.
set -euo pipefail
NET=networks/empyrean-1/empyrean-1.nnue
export NET
for ev in classical nnue; do for jar in base cand; do echo "$ev $jar"; done; done | xargs -P 4 -n 2 bash -c '
  v=classical; [ "$0" = nnue ] && v=$NET
  python3 lab/sig.py "lab-jars/$1.jar" "$v" lab/bench31.fens 13 "lab-out/sig-$0-$1.json"'
python3 - <<'PY'
import json
for ev in ("classical", "nnue"):
    a, b = (json.load(open(f"lab-out/sig-{ev}-{j}.json")) for j in ("base", "cand"))
    assert all(x["lines"] == y["lines"] for x, y in zip(a, b)), ev
    print(ev, "identical positions", sum(x["lines"] == y["lines"] for x, y in zip(a, b)), "of", len(a), "nodes", sum(x["nodes"] for x in a), sum(y["nodes"] for y in b))
PY
for jar in base cand; do echo "== $jar"; python3 lab/bad_fen.py "lab-jars/$jar.jar" | tee "lab-out/bad-fen-$jar.txt"; done
python3 lab/long_game.py lab-jars/base.jar | tee lab-out/long-game-base.txt
grep -q "failing cases 0 of" lab-out/bad-fen-cand.txt
