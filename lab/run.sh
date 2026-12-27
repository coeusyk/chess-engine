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
    print(ev, "identical positions", sum(x["lines"] == y["lines"] for x, y in zip(a, b)), "of", len(a), "nodes", sum(x["nodes"] for x in a), sum(y["nodes"] for y in b))
PY
# Long games: develop and the fix, classical; the fix with the network too.
python3 lab/long_game.py lab-jars/base.jar classical | tee lab-out/long-base.txt
python3 lab/long_game.py lab-jars/cand.jar classical | tee lab-out/long-cand.txt
python3 lab/long_game.py lab-jars/cand.jar "$NET" | tee lab-out/long-cand-nnue.txt
python3 lab/bytecode.py lab-jars/base.jar lab-jars/cand.jar | tee lab-out/bytecode.txt
# The UCI test on develop's sources (red expected) and on this branch (green expected).
cp engine-uci/src/test/java/coeusyk/game/chess/uci/UciLongGameTest.java ../base-src/engine-uci/src/test/java/coeusyk/game/chess/uci/
for side in ../base-src .; do
  echo "UciLongGameTest in $side"
  (cd "$side" && mvn -B -pl engine-core,engine-uci -am test -Dtest=UciLongGameTest -Dsurefire.failIfNoSpecifiedTests=false 2>&1 || true) \
    | grep -E 'Tests run:|UciLongGameTest\.|BUILD|^Exception' | tee "lab-out/uci-test-$(basename "$side").txt"
done
