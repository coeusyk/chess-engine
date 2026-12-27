#!/usr/bin/env bash
# Round 4: the screen protocol's checks on the guard (krfp). Mate reports of the 1,000,000 entry screen are replayed,
# and every mate the guard loses is searched again with 10,000,000. One shard ($SHARD = s0..s5).
set -euo pipefail
NET=networks/empyrean-1/empyrean-1.nnue
export NET
i=${SHARD#s}
python3 lab/positions.py lab-out > /dev/null
run() {  # evaluator rows budget variants process-index processes out
  net=classical; [ "$1" = nnue ] && net=$NET
  java --add-modules jdk.incubator.vector -Xmx1g -cp lab-jars/cand.jar coeusyk.game.chess.core.search.LabTrace \
    "$2" "$net" "$3" "$4" "$5" "$6" "$7"
}
export -f run
for ev in classical nnue; do for j in 0 1 2 3; do echo "$ev $((i + 6 * j))"; done; done |
  xargs -P 4 -n 2 bash -c 'run "$0" lab-out/tactics.tsv 1000000 base,krfp "$1" 24 "lab-out/screen-$0-$1.jsonl"'
python3 lab/verify.py "lab-out/verify-$i.json" lab-out/lost.tsv lab-out/tactics.tsv lab-out/screen-*.jsonl
for ev in classical nnue; do
  awk -F'\t' -v e="$ev" '$7 == e' lab-out/lost.tsv > "lab-out/lost-$ev.tsv"
  run "$ev" "lab-out/lost-$ev.tsv" 10000000 base,krfp 0 1 "lab-out/again-$ev.jsonl"
done
python3 - <<'PY'
import json
for ev in ("classical", "nnue"):
    for line in open(f"lab-out/again-{ev}.jsonl"):
        r = json.loads(line)
        hit = next(((d, n) for d, s, _, n, _ in r["iters"] if s >= 100000 - 128), None)
        print("AGAIN", ev, r["id"], r["variant"], "found at depth, entries", hit)
PY
rm lab-out/screen-*.jsonl
