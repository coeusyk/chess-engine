#!/usr/bin/env bash
# Slice A2: each variant in a fresh JVM, rounds rotate the order. Holds the timing lock; waits for B's heavy lock.
# Usage: run.sh JAR NETWORK POSITIONS OUT ROUNDS VARIANT...
set -eu
jar=$1; net=$2; pos=$3; out=$4; rounds=$5; shift 5
locks=../../locks
waited=0
while [ -e "$locks/heavy-b.lock" ]; do
  [ $waited -ge 2700 ] && { echo "gave up waiting for heavy-b.lock" >&2; exit 3; }
  sleep 30; waited=$((waited + 30))
done
echo "A2 microbenchmark screen" > "$locks/timing.lock"
trap 'rm -f "$locks/timing.lock"' EXIT
variants=("$@")
n=${#variants[@]}
for r in $(seq 1 "$rounds"); do
  for i in $(seq 0 $((n - 1))); do
    v=${variants[$(( (i + r - 1) % n ))]}
    printf 'round=%s ' "$r" >> "$out"
    java --add-modules jdk.incubator.vector -cp "$jar:classes" coeusyk.game.chess.core.eval.nnue.OutputLayerBench \
      "$net" "$pos" 20001 2000 "$v" 2>/dev/null >> "$out"
  done
done
