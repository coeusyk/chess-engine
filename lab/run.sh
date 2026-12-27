#!/usr/bin/env bash
# One shard ($SHARD, a name from lab/shards.json). Round 2 of the study: outcomes at an equal number of search calls
# (known mates), and pruned against searched decisions judged four plies deeper. Counts only, fresh searcher each time.
# Round 1 (tree size at fixed depth, noise, ablation, same-depth audit) is this file at the commit before.
set -euo pipefail
export NET=networks/empyrean-1/empyrean-1.nnue
export JAVA="java --add-modules jdk.incubator.vector -Xmx2g -Dvex.nodeAccounting=true"
export LAB="-cp lab-jars/cand.jar"
export MAIN=coeusyk.game.chess.core.search.LabMain
mkdir -p lab-out/t
cat lab/bench31.fens lab/middle40.fens | grep -v '^[[:space:]]*$' > lab-out/all71.fens

# job line: name eval jvm-arguments...
mate_job() {
  read -r name ev args <<< "$1"
  local e=classical; [ "$ev" = nnue ] && e=$NET
  local t0=$SECONDS
  for calls in 30000 240000; do
    $JAVA $args $LAB $MAIN mates "$e" lab/mates.tsv "$calls" "lab-out/t/$ev-$name-$calls.tsv"
    awk -F'\t' -v n="$ev $name $calls" '{w+=$3; a+=$4; d+=$5} END {printf "%s: solved within length %d, any mate %d, of %d, mean depth %.2f\n", n, w, a, NR, d/NR}' "lab-out/t/$ev-$name-$calls.tsv"
  done
  echo "done $ev $name seconds $((SECONDS - t0))"
}
judge_job() {
  local ev=$1
  local e=classical; [ "$ev" = nnue ] && e=$NET
  $JAVA $LAB $MAIN tree "$e" lab-out/all71.fens 11 "lab-out/t/$ev-judge.jsonl" "lab-out/t/$ev-judge.samples" 3
  $JAVA $LAB $MAIN judge "$e" "lab-out/t/$ev-judge.samples" "lab-out/t/$ev-judge.verified"
}
export -f mate_job judge_job

run_jobs() { printf '%s\n' "${JOBS[@]}" | xargs -P 4 -d '\n' -I{} bash -c 'set -euo pipefail; '"$1"' "$0"' {}; }

case "$SHARD" in
  mates-*)
    ev=$(cut -d- -f2 <<< "$SHARD")
    if [[ $SHARD == *-a ]]; then
      JOBS=("base $ev" "off-lmr $ev -Dvex.off=lmr" "off-static4 $ev -Dvex.off=rfp,razoring,futility,nmp")
      for n in 16 32 64; do JOBS+=("n$n $ev -Dlab.noise=$n -Dlab.seed=1"); done
      if [ "$ev" = classical ]; then JOBS+=("pst $ev -Dlab.eval=pst"); else JOBS+=("blend $ev -Dlab.eval=blend"); fi
    else
      JOBS=()
      for k in lmp rfp nmp check_ext see_prune futility q_see; do JOBS+=("off-$k $ev -Dvex.off=$k"); done
    fi
    run_jobs mate_job
    ;;
  judge)
    JOBS=(classical nnue)
    run_jobs judge_job
    for ev in classical nnue; do python3 lab/analyze.py prune "$ev" judge; done
    ;;
esac
rm -f lab-out/t/*.samples
