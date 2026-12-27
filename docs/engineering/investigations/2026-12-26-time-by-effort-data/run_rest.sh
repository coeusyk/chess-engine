#!/usr/bin/env bash
# Everything that remained when the host was handed to the match at 21:10Z. Run from the evidence folder once the host
# is free. Every job takes the shared lock and lasts under 10 minutes. usage: run_rest.sh <worktree, relative>
set -eu
export PYTHONDONTWRITEBYTECODE=1 # compiled caches would store local paths
wt=$1
lock=$wt/../vex-host.lock
jar=${SLF4J_JAR:?set SLF4J_JAR to the slf4j-api jar of the Maven repository}
cp="harness/classes:$wt/engine-core/target/classes:$jar"
net="$wt/networks/empyrean-1/empyrean-1.nnue"
jvm=(flock -s "$lock" java -Xmx512m --add-modules jdk.incubator.vector -Dorg.slf4j.simpleLogger.defaultLogLevel=off -cp "$cp")

part() { # evaluator network first last
  sed -n "$3,$4p" "data/$1.pos.tsv" > "data/$1.$3.in"
  "${jvm[@]}" Trace "data/$1.$3.in" "$1" "$2" 1000000 3 "data/$1.$3.out" 2>"data/$1.$3.err"
  echo "$1 $3..$4 done $(date -u +%H:%M:%SZ)"
}
# Logged before the stop: classical lines 1..500, nnue lines 1..387.
test "$(cat data/classical.1.out | wc -l)" = 500
test "$(cat data/nnue.1.out | wc -l)" = 387
part classical - 501 1000
part nnue "$net" 388 887
part nnue "$net" 888 1387
part nnue "$net" 1388 1956

# Simulator check against the real search (hard limit and partial root result).
flock -s "$lock" javac -d harness/classes -cp "$cp" harness/Hard.java
python3 check_sim.py data write
"${jvm[@]}" Hard data/hard.in > data/hard.out
flock -s "$lock" python3 check_sim.py data compare | tee check-sim.txt

# The registered analysis: fit grid, held out decision, sensitivity.
flock -s "$lock" python3 analysis.py data childin | tee analysis.txt

# Static loss of changed moves (description).
for ev in classical nnue; do
  network=-
  [ "$ev" = nnue ] && network=$net
  "${jvm[@]}" Trace "data/child.$ev.in" "$ev" "$network" 1000000 3 "data/child.$ev.out" 2>"data/child.$ev.err"
done
python3 loss.py data | tee loss.txt
