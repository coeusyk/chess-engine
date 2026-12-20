#!/bin/bash
# Incremental updates against full rebuilds with a trained network. Usage: accumulators.sh JAR NETWORK.nnue FENS N   (N searches to depth 11)
# With NnueDebug the engine rebuilds both accumulators on every 256th evaluation and reports a difference as "desync".
set -eu
out=$({ printf 'setoption name StrictNnue value true\nsetoption name NnueDebug value true\nsetoption name EvalFile value %s\nsetoption name EvalType value NNUE\nisready\n' "$2"
  head -"$4" "$3" | while read -r f; do printf 'ucinewgame\nposition fen %s\ngo depth 11\n' "$f"; sleep 1.2; done; echo quit; } | java --add-modules jdk.incubator.vector -jar "$1" 2>&1)
best=$(grep -c bestmove <<< "$out"); bad=$(grep -ci desync <<< "$out" || true); nodes=$(grep 'depth 11 ' <<< "$out" | grep -o ' nodes [0-9]*' | awk '{s+=$2} END{print s}')
echo "searches $best of $4  nodes $nodes  desync reports $bad"
[ "$best" = "$4" ] && [ "$bad" = 0 ] && grep -q 'NNUE network loaded' <<< "$out"
