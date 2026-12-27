#!/usr/bin/env bash
# One shard ($SHARD, a name from lab/shards.json). Round 3 of the study: the same size of evaluation error with and
# without parent against child inconsistency, and repeats of the mate results. Counts only, fresh searcher each time.
# Rounds 1 and 2 are this file at the two commits before.
set -euo pipefail
export NET=networks/empyrean-1/empyrean-1.nnue
export JAVA="java --add-modules jdk.incubator.vector -Xmx2g -Dvex.nodeAccounting=true"
export LAB="-cp lab-jars/cand.jar"
export MAIN=coeusyk.game.chess.core.search.LabMain
mkdir -p lab-out/t
cat lab/bench31.fens lab/middle40.fens | grep -v '^[[:space:]]*$' > lab-out/all71.fens

tree_job() {
  read -r name ev depth args <<< "$1"
  local e=classical; [ "$ev" = nnue ] && e=$NET
  local t0=$SECONDS
  $JAVA $args $LAB $MAIN tree "$e" lab-out/all71.fens "$depth" "lab-out/t/$ev-$name.jsonl" - 0
  echo "done $ev $name depth $depth seconds $((SECONDS - t0))"
}
mate_job() {
  read -r name ev args <<< "$1"
  local e=classical; [ "$ev" = nnue ] && e=$NET
  for calls in 30000 240000; do
    $JAVA $args $LAB $MAIN mates "$e" lab/mates.tsv "$calls" "lab-out/t/$ev-$name-$calls.tsv"
    awk -F'\t' -v n="$ev $name $calls" '{w+=$3} END {printf "%s: solved within length %d of %d\n", n, w, NR}' "lab-out/t/$ev-$name-$calls.tsv"
  done
}
export -f tree_job mate_job

run_jobs() { printf '%s\n' "${JOBS[@]}" | xargs -P 4 -d '\n' -I{} bash -c 'set -euo pipefail; '"$1"' "$0"' {}; }

case "$SHARD" in
  struct-classical|struct-nnue)
    ev=${SHARD#struct-}
    JOBS=("base $ev 12")
    for n in 32 64; do for s in 1 2; do JOBS+=("p${n}s$s $ev 12 -Dlab.noise=$n -Dlab.seed=$s -Dlab.pawnkey=true"); done; done
    run_jobs tree_job
    python3 lab/analyze.py tree "$ev" 12
    ;;
  mates-extra)
    JOBS=("off-razoring classical -Dvex.off=razoring" "off-rfp-razoring classical -Dvex.off=rfp,razoring"
      "off-rfp-razoring-futility classical -Dvex.off=rfp,razoring,futility" "off-rfp-nmp classical -Dvex.off=rfp,nmp"
      "n16s2 classical -Dlab.noise=16 -Dlab.seed=2" "n16s3 classical -Dlab.noise=16 -Dlab.seed=3"
      "p64s1 classical -Dlab.noise=64 -Dlab.seed=1 -Dlab.pawnkey=true" "p64s1 nnue -Dlab.noise=64 -Dlab.seed=1 -Dlab.pawnkey=true")
    run_jobs mate_job
    ;;
esac
