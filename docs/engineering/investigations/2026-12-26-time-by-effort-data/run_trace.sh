#!/usr/bin/env bash
# The logging run of the plan, in locked parts of under 10 minutes each. Run from the evidence folder.
# usage: run_trace.sh <worktree, relative> ; needs harness/classes (Trace.java and the trace.patch Searcher).
set -eu
wt=$1
jar=${SLF4J_JAR:?set SLF4J_JAR to the slf4j-api jar of the Maven repository}
cp="harness/classes:$wt/engine-core/target/classes:$jar"
lock=$wt/../vex-host.lock
part() { # evaluator network first last
  sed -n "$3,$4p" "data/$1.pos.tsv" > "data/$1.$3.in"
  flock -s "$lock" java -Xmx512m --add-modules jdk.incubator.vector -Dorg.slf4j.simpleLogger.defaultLogLevel=off \
    -cp "$cp" Trace "data/$1.$3.in" "$1" "$2" 1000000 3 "data/$1.$3.out" 2>"data/$1.$3.err"
  echo "$1 $3..$4 done $(date -u +%H:%M:%SZ)"
}
part classical - 1 500
part nnue "$wt/networks/empyrean-1/empyrean-1.nnue" 1 500
part classical - 501 1000
part nnue "$wt/networks/empyrean-1/empyrean-1.nnue" 501 1000
part nnue "$wt/networks/empyrean-1/empyrean-1.nnue" 1001 1500
