#!/usr/bin/env bash
# Round 3: class wide forms of the leading rule (reverse futility). test: the late positions of the test half with a
# 20,000,000 limit. price: bench31 and middle40 to depth 13. screen: the 1,070 known mate positions at 1,000,000.
# One shard ($SHARD = s0..s5).
set -euo pipefail
NET=networks/empyrean-1/empyrean-1.nnue
export NET
i=${SHARD#s}
python3 lab/positions.py lab-out > /dev/null
for ev in classical nnue; do awk -F'\t' -v e="$ev" '$6 == e && $9 == 1' lab/late.tsv > "lab-out/test-$ev.rows"; done
cat lab/bench31.fens lab/middle40.fens | awk 'NF {printf "p%d\t%s\tprice\t-\t-\n", NR, $0}' > lab-out/price.rows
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
run() {  # set evaluator process-index
  net=classical; [ "$2" = nnue ] && net=$NET
  case $1 in
    test) rows=lab-out/test-$2.rows; budget=20000000 ;;
    price) rows=lab-out/price.rows; budget=d13 ;;
    screen) rows=lab-out/tactics.tsv; budget=1000000 ;;
  esac
  java --add-modules jdk.incubator.vector -Xmx1g -cp lab-jars/cand.jar coeusyk.game.chess.core.search.LabTrace \
    "$rows" "$net" "$budget" base,rfpoff,orfp,krfp "$3" 24 "lab-out/$1-$2-$3.jsonl"
}
export -f run
for set in test price screen; do for ev in classical nnue; do for j in 0 1 2 3; do echo "$set $ev $((i + 6 * j))"; done; done; done |
  xargs -P 4 -n 3 bash -c 'run "$0" "$1" "$2"'
python3 lab/compact.py "lab-out/compact-$i.jsonl" lab-out/test-*.jsonl lab-out/price-*.jsonl lab-out/screen-*.jsonl
rm lab-out/test-*.jsonl lab-out/price-*.jsonl lab-out/screen-*.jsonl
