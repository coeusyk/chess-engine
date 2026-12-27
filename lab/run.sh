#!/usr/bin/env bash
# One shard ($SHARD, a name from lab/shards.json). Study: is the tree shaped by selectivity, by evaluation noise or by
# how it is counted. Counts only, one thread per process, fixed depth, fresh searcher per position.
set -euo pipefail
export NET=networks/empyrean-1/empyrean-1.nnue
export JAVA="java --add-modules jdk.incubator.vector -Xmx2g -Dvex.nodeAccounting=true"
export LAB="-cp lab-jars/cand.jar"
export MAIN=coeusyk.game.chess.core.search.LabMain
mkdir -p lab-out/t
cat lab/bench31.fens lab/middle40.fens | grep -v '^[[:space:]]*$' > lab-out/all71.fens

# job line: name eval depth jvm-arguments...
tree_job() {
  read -r name ev depth args <<< "$1"
  local e=classical; [ "$ev" = nnue ] && e=$NET
  local t0=$SECONDS
  $JAVA $args $LAB $MAIN tree "$e" lab-out/all71.fens "$depth" "lab-out/t/$ev-$name.jsonl" - 0
  echo "done $ev $name depth $depth seconds $((SECONDS - t0))"
}
prune_job() {
  read -r name ev depth args <<< "$1"
  local e=classical; [ "$ev" = nnue ] && e=$NET
  local t0=$SECONDS
  $JAVA $args $LAB $MAIN tree "$e" lab-out/all71.fens "$depth" "lab-out/t/$ev-$name.jsonl" "lab-out/t/$ev-$name.samples" 3
  echo "sampled $ev $name $(wc -l < "lab-out/t/$ev-$name.samples") seconds $((SECONDS - t0))"
  $JAVA $args $LAB $MAIN verify "$e" "lab-out/t/$ev-$name.samples" "lab-out/t/$ev-$name.verified"
  echo "verified $ev $name seconds $((SECONDS - t0))"
}
export -f tree_job prune_job

run_jobs() { printf '%s\n' "${JOBS[@]}" | xargs -P 4 -d '\n' -I{} bash -c 'set -euo pipefail; '"$1"' "$0"' {}; }

case "$SHARD" in
  parity)
    for ev in classical nnue; do for jar in base cand; do echo "$ev $jar"; done; done | xargs -P 4 -n 2 bash -c '
      v=classical; [ "$0" = nnue ] && v=$NET
      python3 lab/sig.py "lab-jars/$1.jar" "$v" lab/bench31.fens 13 "lab-out/sig-$0-$1.json"'
    for ev in classical nnue; do
      e=classical; [ "$ev" = nnue ] && e=$NET
      $JAVA $LAB $MAIN tree "$e" lab/bench31.fens 13 "lab-out/t/$ev-harness.jsonl" - 0
    done
    python3 lab/analyze.py parity
    ;;
  noise-classical|noise-nnue)
    ev=${SHARD#noise-}
    JOBS=("base $ev 12")
    for n in 8 16 32 64; do for s in 1 2; do JOBS+=("n${n}s$s $ev 12 -Dlab.noise=$n -Dlab.seed=$s"); done; done
    JOBS+=("scale0.75 $ev 12 -Dlab.scale=0.75" "scale1.5 $ev 12 -Dlab.scale=1.5")
    if [ "$ev" = classical ]; then JOBS+=("pst $ev 12 -Dlab.eval=pst"); else JOBS+=("blend $ev 12 -Dlab.eval=blend"); fi
    run_jobs tree_job
    python3 lab/analyze.py tree "$ev" 12
    ;;
  ablate)
    JOBS=()
    for ev in classical nnue; do
      JOBS+=("base $ev 10")
      for k in nmp rfp razoring futility lmp lmr see_prune singular check_ext aspiration corr_hist quiet_hist q_delta q_see; do
        JOBS+=("off-$k $ev 10 -Dvex.off=$k")
      done
      JOBS+=("off-static4 $ev 10 -Dvex.off=rfp,razoring,futility,nmp")
      JOBS+=("n16s1 $ev 10 -Dlab.noise=16 -Dlab.seed=1" "n64s1 $ev 10 -Dlab.noise=64 -Dlab.seed=1")
    done
    run_jobs tree_job
    python3 lab/analyze.py tree classical 10
    python3 lab/analyze.py tree nnue 10
    ;;
  prune-classical|prune-nnue)
    ev=${SHARD#prune-}
    JOBS=("p0 $ev 11" "p16 $ev 11 -Dlab.noise=16" "p48 $ev 11 -Dlab.noise=48")
    run_jobs prune_job
    if [ "$ev" = classical ]; then
      $JAVA $LAB $MAIN consist "$NET" lab-out/t/classical-p0.samples lab-out/t/consist.tsv 4000
      python3 lab/analyze.py consist
    fi
    python3 lab/analyze.py prune "$ev" p0 p16 p48
    ;;
esac
rm -f lab-out/t/*.samples
