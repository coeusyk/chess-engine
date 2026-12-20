#!/bin/bash
# Local packaging checks of the bundled network. Usage: packaging.sh BUNDLED.jar PLAIN.jar NETWORK.nnue
# Each case starts a fresh engine in a new empty folder (a clean install) and prints what the engine answered.
set -u
B=$(realpath "$1") P=$(realpath "$2") N=$(realpath "$3")
W=$(mktemp -d); trap 'rm -rf "$W"' EXIT
VEC="--add-modules jdk.incubator.vector"

run() {  # run NAME JAR JAVA_FLAGS COMMANDS...
  local name=$1 jar=$2 flags=$3; shift 3
  local d="$W/$name"; mkdir "$d"; cp "$jar" "$d/vex.jar"
  local out; out=$(cd "$d" && { printf '%s\n' "$@"; sleep 4; echo quit; } | java $flags -jar vex.jar 2>&1); local rc=$?
  echo "== $name (exit $rc)"
  grep -E '^info string (NNUE|Failed|transposition)|^bestmove|^readyok|^option name (EvalType|EvalFile)|^Nodes searched' <<< "$out" | sed "s#$W#TMP#g"
}

run clean-install-default "$B" "$VEC" uci isready "position startpos" "go depth 6"
run clean-install-nnue "$B" "$VEC" "setoption name EvalType value NNUE" isready "position startpos" "go depth 6"
run empty-marker "$B" "$VEC" "setoption name EvalType value NNUE" "setoption name EvalFile value <empty>" isready
run no-vector-module "$B" "" "setoption name EvalType value NNUE" isready "position startpos" "go depth 6"
run plain-jar-nnue "$P" "$VEC" "setoption name EvalType value NNUE" isready "position startpos" "go depth 6"
run plain-jar-named-file "$P" "$VEC" "setoption name EvalType value NNUE" "setoption name EvalFile value $N" isready "position startpos" "go depth 6"
run named-missing-file "$B" "$VEC" "setoption name EvalType value NNUE" "setoption name EvalFile value $W/none.nnue" isready "position startpos" "go depth 6"

# One changed byte in the bundled network, inside an otherwise identical jar.
mkdir "$W/x" && (cd "$W/x" && unzip -q "$B" nnue/empyrean-1.nnue && printf '\x01' | dd of=nnue/empyrean-1.nnue bs=1 seek=200000 conv=notrunc status=none \
  && cp "$B" "$W/corrupt.jar" && jar uf "$W/corrupt.jar" nnue/empyrean-1.nnue)
run corrupt-network "$W/corrupt.jar" "$VEC" "setoption name EvalType value NNUE" isready "position startpos" "go depth 6"

# Each bench prints java's own exit status, so a run that fails after its first lines cannot pass for a good one.
bench() {  # bench NAME JAR ARGS...
  local name=$1 jar=$2; shift 2
  echo "== bench ($name)"
  (cd "$W" && java $VEC -jar "$jar" --bench 13 "$@" 2>&1 | grep -E 'Nodes searched|NNUE|evaluator'; echo "exit ${PIPESTATUS[0]}")
}
bench "bundled, NNUE" "$B" --eval-type NNUE
bench "bundled, NNUE, EvalFile <empty>" "$B" --eval-type NNUE --eval-file '<empty>'
bench "bundled, Classical" "$B"
bench "plain, NNUE" "$P" --eval-type NNUE
bench "plain, NNUE, EvalFile <empty>" "$P" --eval-type NNUE --eval-file '<empty>'
