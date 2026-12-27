#!/usr/bin/env bash
# Round 2: the late positions of the screen (lab/late.tsv), traced with develop's rules and searched again with one rule
# off along the solution line only. One shard ($SHARD = s0..s5).
set -euo pipefail
NET=networks/empyrean-1/empyrean-1.nnue
export NET
i=${SHARD#s}
python3 lab/positions.py lab-out > /dev/null
for ev in classical nnue; do
  awk -F'\t' -v e="$ev" '$6 == e && $7 != "quiet"' lab/late.tsv > "lab-out/late-$ev.tsv"
  awk -F'\t' -v e="$ev" '$6 == e && $7 == "quiet"' lab/late.tsv > "lab-out/quiet-$ev.tsv"
done
export ALL=lmr+prune+null+rfp+razor+tt
run() {  # rows(late|quiet) evaluator process-index
  net=classical; [ "$2" = nnue ] && net=$NET
  variants=base,lmr,prune,null,rfp,razor,tt,order,$ALL; [ "$1" = quiet ] && variants=base,lmr,prune,null,rfp,$ALL
  java --add-modules jdk.incubator.vector -Xmx1g -cp lab-jars/cand.jar coeusyk.game.chess.core.search.LabTrace \
    "lab-out/$1-$2.tsv" "$net" 20000000 "$variants" "$3" 24 "lab-out/trace-$2-$1-$3.jsonl"
}
export -f run
for set in late quiet; do for ev in classical nnue; do for j in 0 1 2 3; do echo "$set $ev $((i + 6 * j))"; done; done; done |
  xargs -P 4 -n 3 bash -c 'run "$0" "$1" "$2"'
for ev in classical nnue; do
  python3 lab/classify.py lab/late.tsv "$ev" "lab-out/causes-$ev-$i.jsonl" lab-out/trace-"$ev"-*.jsonl
done
gzip lab-out/trace-*.jsonl
