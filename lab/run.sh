#!/usr/bin/env bash
# Round 1: the screen. One shard ($SHARD = s0..s5). Parity of the instrumented jar with develop on s0.
set -euo pipefail
NET=networks/empyrean-1/empyrean-1.nnue
export NET
i=${SHARD#s}
sudo apt-get update -qq
sudo apt-get install -y -qq stockfish > /dev/null
python3 lab/positions.py lab-out
if [ "$i" = 0 ]; then
  for ev in classical nnue; do for jar in base cand; do echo "$ev $jar"; done; done | xargs -P 4 -n 2 bash -c '
    v=classical; [ "$0" = nnue ] && v=$NET
    python3 lab/sig.py "lab-jars/$1.jar" "$v" lab/bench31.fens 12 "lab-out/sig-$0-$1.json"'
  python3 - <<'PY'
import json
for ev in ("classical", "nnue"):
    a, b = (json.load(open(f"lab-out/sig-{ev}-{j}.json")) for j in ("base", "cand"))
    print(ev, "PARITY identical positions", sum(x["lines"] == y["lines"] for x, y in zip(a, b)), "of", len(a))
PY
fi
run() {  # evaluator rows budget process-index
  net=classical; [ "$1" = nnue ] && net=$NET
  java --add-modules jdk.incubator.vector -Xmx1g -cp lab-jars/cand.jar coeusyk.game.chess.core.search.LabTrace \
    "lab-out/$2.tsv" "$net" "$3" base "$4" 24 "lab-out/screen-$2-$1-$4.jsonl"
}
export -f run
for set in "tactics 10000000" "quiet 20000000"; do
  for ev in classical nnue; do
    for j in 0 1 2 3; do echo "$ev $set $((i + 6 * j))"; done
  done
done | xargs -P 4 -n 4 bash -c 'run "$0" "$1" "$2" "$3"'
python3 lab/screen.py "lab-out/late-$i.tsv" "lab-out/summary-$i.json" lab-out/screen-*.jsonl
